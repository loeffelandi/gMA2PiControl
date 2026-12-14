#!/usr/bin/env bash
# Push committed main to the Pi and let its post-receive hook install it.
# The Pi does not contact GitHub. Details: docs/deploy.md.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "${ROOT}"

# Gitignored .env in the repo root. Variables already set in the environment win.
if [[ -f "${ROOT}/.env" ]]; then
    while IFS= read -r line || [[ -n "${line}" ]]; do
        [[ "${line}" =~ ^[[:space:]]*# ]] && continue
        [[ "${line}" =~ ^[[:space:]]*$ ]] && continue
        line="${line#export }"
        key="${line%%=*}"
        value="${line#*=}"
        key="${key#"${key%%[![:space:]]*}"}"
        key="${key%"${key##*[![:space:]]}"}"
        if [[ -z "${!key:-}" ]]; then
            printf -v "${key}" '%s' "${value}"
            export "${key}"
        fi
    done < "${ROOT}/.env"
fi

# SSH target and key come from the environment. A terminal asks when they are
# missing, so the script is not tied to one Pi. Bare repo and work tree
# default to that user's home unless MA2PI_BARE / MA2PI_WORKTREE are set.
ask_if_empty() {
    local var_name="$1"
    local env_name="$2"
    local label="$3"
    local value="${!var_name:-}"
    if [[ -n "${value}" ]]; then
        printf -v "${var_name}" '%s' "${value}"
        return
    fi
    if [[ ! -t 0 ]]; then
        echo "${label} fehlt. Setze ${env_name}, oder starte das Script in einer Konsole." >&2
        exit 1
    fi
    read -r -p "${label}: " value
    if [[ -z "${value}" ]]; then
        echo "${label} fehlt." >&2
        exit 1
    fi
    printf -v "${var_name}" '%s' "${value}"
}

if [[ "$(git rev-parse --abbrev-ref HEAD)" != "main" ]]; then
    echo "Deploy nur von main. Aktuell: $(git rev-parse --abbrev-ref HEAD)" >&2
    exit 1
fi
if [[ -n "$(git status --porcelain)" ]]; then
    echo "Arbeitsbaum ist nicht sauber. Erst committen. web/dist muss im Commit liegen." >&2
    exit 1
fi
if ! git cat-file -e HEAD:web/dist/index.html; then
    echo "web/dist/index.html fehlt in HEAD. cd web && npm run build && npm run check:offline, dann committen." >&2
    exit 1
fi

PI_HOST="${MA2PI_HOST:-}"
PI_KEY="${MA2PI_SSH_KEY:-}"
ask_if_empty PI_HOST MA2PI_HOST "SSH-Ziel (user@host)"
ask_if_empty PI_KEY MA2PI_SSH_KEY "SSH-Schlüssel"
unset -f ask_if_empty

PI_KEY="${PI_KEY/#\~/${HOME}}"
if [[ ! "${PI_HOST}" =~ ^[^[:space:]@]+@[^[:space:]@]+$ ]]; then
    echo "SSH-Ziel muss user@host sein: ${PI_HOST}" >&2
    exit 1
fi
if [[ ! -f "${PI_KEY}" ]]; then
    echo "SSH-Schlüssel fehlt: ${PI_KEY}" >&2
    exit 1
fi

# Login keychain item. The password is not stored in the repo.
KEYCHAIN_SERVICE="gMA2PiControl-deploy"
KEYCHAIN_ACCOUNT="sudo"

load_sudo_password() {
    if [[ -n "${MA2PI_SUDO_PASSWORD:-}" ]]; then
        return
    fi
    local stored
    stored="$(security find-generic-password -a "${KEYCHAIN_ACCOUNT}" -s "${KEYCHAIN_SERVICE}" -w 2>/dev/null || true)"
    if [[ -n "${stored}" ]]; then
        MA2PI_SUDO_PASSWORD="${stored}"
        export MA2PI_SUDO_PASSWORD
    fi
}

load_sudo_password
unset -f load_sudo_password

export GIT_SSH_COMMAND="ssh -i $(printf '%q' "${PI_KEY}") -o BatchMode=yes -o IdentitiesOnly=yes -o ConnectTimeout=15 -o ServerAliveInterval=15"

ssh_pi() {
    # shellcheck disable=SC2086
    ssh -i "${PI_KEY}" -o BatchMode=yes -o IdentitiesOnly=yes -o ConnectTimeout=15 "$@"
}

if [[ -z "${MA2PI_BARE:-}" || -z "${MA2PI_WORKTREE:-}" ]]; then
    remote_home="$(ssh_pi "${PI_HOST}" 'printf %s "$HOME"')"
    if [[ -z "${remote_home}" || "${remote_home}" != /* ]]; then
        echo "Home-Verzeichnis auf ${PI_HOST} nicht ermittelt." >&2
        exit 1
    fi
fi
PI_BARE="${MA2PI_BARE:-${remote_home}/gMA2PiControl.git}"
PI_WORK="${MA2PI_WORKTREE:-${remote_home}/gMA2PiControl}"

if git remote get-url pi >/dev/null 2>&1; then
    git remote set-url pi "${PI_HOST}:${PI_BARE}"
else
    git remote add pi "${PI_HOST}:${PI_BARE}"
fi

echo "Bare-Repo und Hook auf ${PI_HOST} prüfen."
ssh_pi "${PI_HOST}" "bash -s" -- "${PI_BARE}" "${PI_WORK}" <<'EOF'
set -euo pipefail
bare="$1"
work="$2"
if [[ ! -d "${bare}" ]]; then
    git init --bare --initial-branch=main "${bare}"
    echo "Bare-Repo angelegt: ${bare}"
fi
# main is checked out in the work tree, so a normal bare-repo push would be refused.
git --git-dir="${bare}" config receive.denyCurrentBranch ignore
git --git-dir="${bare}" config core.bare true
if [[ -d "${work}" ]] && ! git -C "${work}" rev-parse --is-inside-work-tree >/dev/null 2>&1; then
    stamp="$(date +%Y%m%d-%H%M%S)"
    echo "Kein Git-Checkout, verschiebe ${work} nach ${work}.pre-git-${stamp}"
    mv "${work}" "${work}.pre-git-${stamp}"
fi
mkdir -p "${bare}/hooks"
EOF

scp -q -i "${PI_KEY}" -o BatchMode=yes -o IdentitiesOnly=yes -o ConnectTimeout=15 \
    "${ROOT}/deploy/post-receive" "${PI_HOST}:${PI_BARE}/hooks/post-receive"
ssh_pi "${PI_HOST}" "chmod 755 ${PI_BARE}/hooks/post-receive"

expected="$(git rev-parse HEAD)"
echo "Pushe $(git rev-parse --short HEAD) nach pi main."
# The password stays in this process and the remote receive-pack environment.
# It is not written to a file, the repo, or the Pi checkout.
# The hook installs into this work tree. Passing it avoids a machine-specific default.
receive_env="MA2PI_WORKTREE=$(printf '%q' "${PI_WORK}")"
if [[ -n "${MA2PI_SUDO_PASSWORD:-}" ]]; then
    receive_env="MA2PI_SUDO_PASSWORD=$(printf '%q' "${MA2PI_SUDO_PASSWORD}") ${receive_env}"
fi
push_args=(--receive-pack="env ${receive_env} git-receive-pack" pi HEAD:main)
git push "${push_args[@]}"
unset MA2PI_SUDO_PASSWORD
# post-receive cannot reject the push. The stamp is written only after health passes.
installed="$(ssh_pi "${PI_HOST}" "cat ${PI_WORK}/.deployed-rev" || true)"
if [[ "${installed}" != "${expected}" ]]; then
    echo "Hook hat ${expected} nicht fertig installiert (Stamp: ${installed:-fehlt})." >&2
    exit 1
fi
echo "Installiert: ${installed}"
