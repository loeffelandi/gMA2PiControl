"""Write normalisation of ``banks`` for profiles that declare ``bank_count``.

The UI always sends every bank of a profile.  For a profile written compactly
(``bank_count``) the banks equal to the generated ones are left out so the file
stays compact; every other key of the profile is untouched.
"""

from __future__ import annotations

from typing import Any, Mapping


def _is_generated(bank: Any, count: int) -> bool:
    if not isinstance(bank, Mapping):
        return False
    number = bank.get("number")
    if isinstance(number, bool) or not isinstance(number, int) or not 1 <= number <= count:
        return False
    channel = bank.get("channel", number)
    return channel == number and not bank.get("notes")


def _effective_count(profile_patch: Mapping[str, Any], existing: Mapping[str, Any]) -> Any:
    if "bank_count" in profile_patch:
        return profile_patch["bank_count"]
    return existing.get("bank_count")


def compact_banks(patch: Mapping[str, Any], current: Mapping[str, Any]) -> dict[str, Any]:
    """Return ``patch`` with generated banks removed from compact profiles.

    ``current`` is the active raw configuration (before the patch).  A profile
    whose resulting ``bank_count`` is not a valid integer keeps its banks as
    sent, so the validator reports the actual problem.
    """

    profiles = patch.get("profiles")
    if not isinstance(profiles, Mapping):
        return dict(patch)
    existing_profiles = current.get("profiles")
    existing_profiles = existing_profiles if isinstance(existing_profiles, Mapping) else {}
    changed: dict[str, Any] = {}
    for name, profile_patch in profiles.items():
        banks = profile_patch.get("banks") if isinstance(profile_patch, Mapping) else None
        if not isinstance(banks, list):
            changed[name] = profile_patch
            continue
        existing = existing_profiles.get(name)
        count = _effective_count(profile_patch, existing if isinstance(existing, Mapping) else {})
        if isinstance(count, bool) or not isinstance(count, int):
            changed[name] = profile_patch
            continue
        kept = [bank for bank in banks if not _is_generated(bank, count)]
        # An empty list is written as "no banks key" (merge patch: None removes it).
        changed[name] = {**profile_patch, "banks": kept or None}
    return {**patch, "profiles": changed}


def drop_deprecated_profile_keys(patch: Mapping[str, Any]) -> dict[str, Any]:
    """Remove ``led_feedback.refresh_interval_ms`` from every profile that is saved.

    The key is superseded by software banks; a merge patch would otherwise keep
    it in the file for ever.  A patch that does not touch ``led_feedback`` of a
    profile leaves the file alone.
    """

    profiles = patch.get("profiles")
    if not isinstance(profiles, Mapping):
        return dict(patch)
    changed: dict[str, Any] = {}
    for name, profile_patch in profiles.items():
        feedback = profile_patch.get("led_feedback") if isinstance(profile_patch, Mapping) else None
        if isinstance(feedback, Mapping):
            profile_patch = {
                **profile_patch,
                "led_feedback": {**feedback, "refresh_interval_ms": None},
            }
        changed[name] = profile_patch
    return {**patch, "profiles": changed}
