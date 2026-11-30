#!/usr/bin/env bash
# Push committed main to the Pi and let its post-receive hook install it.
# The Pi does not contact GitHub. Details: docs/deploy.md.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "${ROOT}"

PI_HOST="${MA2PI_HOST:-svt@192.168.178.21}"
PI_KEY="${MA2PI_SSH_KEY:-${HOME}/.ssh/ma2pi_pi_ed25519}"
PI_BARE="${MA2PI_BARE:-/home/svt/gMA2PiControl.git}"
PI_WORK="${MA2PI_WORKTREE:-/home/svt/gMA2PiControl}"

if [[ ! -f "${PI_KEY}" ]]; then
    echo "SSH-Schlüssel fehlt: ${PI_KEY}" >&2
    exit 1
fi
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

export GIT_SSH_COMMAND="ssh -i ${PI_KEY} -o BatchMode=yes -o IdentitiesOnly=yes -o ConnectTimeout=15 -o ServerAliveInterval=15"

if ! git remote get-url pi >/dev/null 2>&1; then
    git remote add pi "${PI_HOST}:${PI_BARE}"
fi

ssh_pi() {
    # shellcheck disable=SC2086
    ssh -i "${PI_KEY}" -o BatchMode=yes -o IdentitiesOnly=yes -o ConnectTimeout=15 "$@"
}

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
push_args=(pi HEAD:main)
if [[ -n "${MA2PI_SUDO_PASSWORD:-}" ]]; then
    quoted="$(printf '%q' "${MA2PI_SUDO_PASSWORD}")"
    push_args=(--receive-pack="env MA2PI_SUDO_PASSWORD=${quoted} git-receive-pack" pi HEAD:main)
fi
git push "${push_args[@]}"
unset MA2PI_SUDO_PASSWORD
# post-receive cannot reject the push. The stamp is written only after health passes.
installed="$(ssh_pi "${PI_HOST}" "cat ${PI_WORK}/.deployed-rev" || true)"
if [[ "${installed}" != "${expected}" ]]; then
    echo "Hook hat ${expected} nicht fertig installiert (Stamp: ${installed:-fehlt})." >&2
    exit 1
fi
echo "Installiert: ${installed}"
