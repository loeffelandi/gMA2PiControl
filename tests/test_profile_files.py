"""``profiles_dir``: one file per profile, merged into the configuration."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest
import tomlkit

from ma2pi.config import ConfigError, load_config, parse_config
from ma2pi.web.serialize import redacted_config

FILE_PROFILES = ("midicraft-enc", "midicraft-push")


def _redacted(config) -> dict:
    return json.loads(json.dumps(redacted_config(config)))


def _split(raw: dict, names=FILE_PROFILES) -> tuple[dict, dict[str, dict]]:
    """Main table (without the named profiles/layouts) and one file table per profile."""

    main = copy.deepcopy(raw)
    files: dict[str, dict] = {}
    for name in names:
        content = {"profile": main["profiles"].pop(name)}
        layout = main.get("layouts", {}).pop(name, None)
        if layout is not None:
            layout.pop("profile")
            content["layout"] = layout
        files[f"{name}.toml"] = content
    main["profiles_dir"] = "profiles.d"
    return main, files


def _write_set(base: Path, main: dict, files: dict[str, dict], directory="profiles.d") -> Path:
    base.mkdir(parents=True, exist_ok=True)
    (base / directory).mkdir(parents=True, exist_ok=True)
    for name, content in files.items():
        (base / directory / name).write_text(tomlkit.dumps(content), encoding="utf-8")
    path = base / "config.toml"
    path.write_text(tomlkit.dumps(main), encoding="utf-8")
    return path


def _reader(files):
    return lambda directory: files


def test_without_profiles_dir_nothing_else_is_read(raw_config):
    config = parse_config(raw_config, source_path="<test>")
    assert config.profiles_dir is None and config.profile_files == {}


@pytest.mark.parametrize("value", ["/etc/ma2pi/profiles.d", "../other", "a/../../b", "C:/x", "", "."])
def test_profiles_dir_must_be_a_relative_path_inside(raw_config, value):
    main, files = _split(raw_config)
    main["profiles_dir"] = value
    with pytest.raises(ConfigError) as caught:
        parse_config(main, read_profile_files=_reader(files))
    assert caught.value.path == "profiles_dir"


def test_profiles_dir_must_be_a_string(raw_config):
    main, files = _split(raw_config)
    main["profiles_dir"] = 5
    with pytest.raises(ConfigError, match="profiles_dir"):
        parse_config(main, read_profile_files=_reader(files))


def test_symlinked_directory_leaving_the_config_dir_is_rejected(tmp_path, raw_config):
    main, files = _split(raw_config)
    outside = tmp_path / "outside"
    _write_set(outside, main, files, directory="profiles.d")
    base = tmp_path / "etc"
    base.mkdir()
    (base / "profiles.d").symlink_to(outside / "profiles.d")
    (base / "config.toml").write_text(tomlkit.dumps(main), encoding="utf-8")
    with pytest.raises(ConfigError, match="Konfigurationsverzeichnis"):
        load_config(base / "config.toml")


def test_symlinked_file_leaving_the_profile_dir_is_rejected(tmp_path, raw_config):
    main, files = _split(raw_config)
    path = _write_set(tmp_path / "etc", main, files)
    stray = tmp_path / "stray.toml"
    stray.write_text(tomlkit.dumps(files["midicraft-push.toml"]), encoding="utf-8")
    target = path.parent / "profiles.d" / "midicraft-push.toml"
    target.unlink()
    target.symlink_to(stray)
    with pytest.raises(ConfigError) as caught:
        load_config(path)
    assert "profiles.d/midicraft-push.toml" in str(caught.value)
    assert "Symlink" in str(caught.value)


def test_missing_directory_names_the_directory(tmp_path, raw_config):
    main, _ = _split(raw_config)
    path = tmp_path / "config.toml"
    path.write_text(tomlkit.dumps(main), encoding="utf-8")
    with pytest.raises(ConfigError, match="profiles.d"):
        load_config(path)


def test_profiles_from_files_give_the_same_merged_view(tmp_path, raw_config):
    monolith = parse_config(raw_config, source_path="x")
    main, files = _split(raw_config)
    path = _write_set(tmp_path, main, files)
    split = load_config(path)
    assert _redacted(split) == _redacted(monolith)
    assert split.profiles["midicraft-enc"] == monolith.profiles["midicraft-enc"]
    assert split.layouts["midicraft-enc"] == monolith.layouts["midicraft-enc"]
    assert split.profile_files == {
        "midicraft-enc": "profiles.d/midicraft-enc.toml",
        "midicraft-push": "profiles.d/midicraft-push.toml",
    }
    assert split.profiles_dir == "profiles.d"


def test_a_reader_replaces_the_file_system(raw_config):
    monolith = parse_config(raw_config, source_path="x")
    main, files = _split(raw_config)
    config = parse_config(main, read_profile_files=_reader(files))
    assert _redacted(config) == _redacted(monolith)


def test_without_a_reader_profiles_dir_is_refused(raw_config):
    main, _ = _split(raw_config)
    with pytest.raises(ConfigError, match="profiles_dir"):
        parse_config(main)


def test_empty_directory_is_valid_when_main_defines_every_profile(raw_config):
    main = copy.deepcopy(raw_config)
    main["profiles_dir"] = "profiles.d"
    assert parse_config(main, read_profile_files=_reader({})).profile_files == {}


def test_foreign_section_in_a_profile_file_is_rejected(raw_config):
    main, files = _split(raw_config)
    files["midicraft-push.toml"]["mapping"] = {}
    with pytest.raises(ConfigError) as caught:
        parse_config(main, read_profile_files=_reader(files))
    assert caught.value.file == "profiles.d/midicraft-push.toml"
    assert caught.value.path == "mapping"
    assert "profiles.d/midicraft-push.toml:mapping" in str(caught.value)


def test_profile_file_needs_a_profile_section(raw_config):
    main, files = _split(raw_config)
    files["midicraft-push.toml"].pop("profile")
    with pytest.raises(ConfigError, match=r"profiles\.d/midicraft-push\.toml: Abschnitt \[profile\] fehlt"):
        parse_config(main, read_profile_files=_reader(files))


def test_file_name_must_be_a_profile_name(raw_config):
    main, files = _split(raw_config)
    files["mein profil.toml"] = files.pop("midicraft-push.toml")
    with pytest.raises(ConfigError, match="Profilname"):
        parse_config(main, read_profile_files=_reader(files))


def test_layout_in_a_file_must_not_name_its_profile(raw_config):
    main, files = _split(raw_config)
    files["midicraft-push.toml"]["layout"]["profile"] = "midicraft-push"
    with pytest.raises(ConfigError, match="Dateinamen"):
        parse_config(main, read_profile_files=_reader(files))


def test_mixed_operation_is_valid(raw_config):
    main, files = _split(raw_config, ("midicraft-enc",))
    config = parse_config(main, read_profile_files=_reader(files))
    assert "cherry-g86" in config.profiles and "midicraft-enc" in config.profiles
    assert set(config.profile_files) == {"midicraft-enc"}


def test_duplicate_definition_names_both_locations(raw_config):
    main, files = _split(raw_config)
    main["profiles"]["midicraft-enc"] = {}
    with pytest.raises(ConfigError) as caught:
        parse_config(main, read_profile_files=_reader(files))
    message = str(caught.value)
    assert "Hauptdatei" in message and "profiles.d/midicraft-enc.toml" in message


def test_duplicate_layout_names_both_locations(raw_config):
    main, files = _split(raw_config)
    main.setdefault("layouts", {})["midicraft-enc"] = {"profile": "midicraft-enc"}
    with pytest.raises(ConfigError) as caught:
        parse_config(main, read_profile_files=_reader(files))
    assert "Hauptdatei" in str(caught.value) and "profiles.d/midicraft-enc.toml" in str(caught.value)


def test_error_in_a_profile_file_names_file_and_inner_path(tmp_path, raw_config):
    main, files = _split(raw_config)
    files["midicraft-push.toml"]["profile"]["controls"][0]["kind"] = "zauberstab"
    path = _write_set(tmp_path, main, files)
    with pytest.raises(ConfigError) as caught:
        load_config(path)
    message = str(caught.value)
    assert message.startswith("profiles.d/midicraft-push.toml:profile.controls[0].kind")
    assert str(tmp_path) not in message


def test_error_in_a_layout_file_uses_the_layout_path(raw_config):
    main, files = _split(raw_config)
    files["midicraft-push.toml"]["layout"]["columns"] = 0
    with pytest.raises(ConfigError) as caught:
        parse_config(main, read_profile_files=_reader(files))
    assert caught.value.file == "profiles.d/midicraft-push.toml"
    assert caught.value.path == "layout.columns"


def test_invalid_toml_in_a_profile_file_names_the_file(tmp_path, raw_config):
    main, files = _split(raw_config)
    path = _write_set(tmp_path, main, files)
    (tmp_path / "profiles.d" / "midicraft-push.toml").write_text("[profile\n", encoding="utf-8")
    with pytest.raises(ConfigError, match=r"profiles\.d/midicraft-push\.toml: ungültiges TOML"):
        load_config(path)


def test_main_file_errors_keep_their_text(tmp_path, raw_config):
    main, files = _split(raw_config)
    main["ma2"]["port"] = 70000
    path = _write_set(tmp_path, main, files)
    with pytest.raises(ConfigError) as caught:
        load_config(path)
    assert str(caught.value).startswith(f"{path}:ma2.port")


def test_unknown_profile_reference_is_reported_in_the_main_file(tmp_path, raw_config):
    main, files = _split(raw_config)
    main["devices"]["midicraft-push"]["profile"] = "gibt-es-nicht"
    path = _write_set(tmp_path, main, files)
    with pytest.raises(ConfigError) as caught:
        load_config(path)
    assert str(caught.value).startswith(f"{path}:devices.midicraft-push")
