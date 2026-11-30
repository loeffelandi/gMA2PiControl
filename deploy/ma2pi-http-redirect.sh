#!/usr/bin/env bash
# Accept http://gma2pi.local/ on port 80 and hand it to the configured web port.
# The daemon stays unprivileged and keeps listening on that port (default 8080).
set -euo pipefail

NFT="/usr/sbin/nft"
TABLE="inet ma2pi-http"

if [[ ! -x "${NFT}" ]]; then
    echo "nft fehlt. http://gma2pi.local/ braucht nftables (Paket nftables)." >&2
    exit 1
fi

port=8080
config=""
for candidate in /var/lib/ma2pi/config.toml /etc/ma2pi/config.toml; do
    if [[ -f "${candidate}" ]]; then
        config="${candidate}"
        break
    fi
done
if [[ -n "${config}" ]]; then
    parsed="$(
        awk '
            BEGIN { section = "" }
            /^[[:space:]]*\[/ {
                section = $0
                gsub(/[\[\][:space:]]/, "", section)
                next
            }
            section == "web" && /^[[:space:]]*port[[:space:]]*=/ {
                value = $0
                sub(/^[[:space:]]*port[[:space:]]*=[[:space:]]*/, "", value)
                gsub(/[^0-9].*/, "", value)
                if (value != "") print value
            }
        ' "${config}" | tail -n 1
    )"
    if [[ "${parsed}" =~ ^[0-9]+$ ]] && (( parsed >= 1 && parsed <= 65535 )); then
        port="${parsed}"
    fi
fi

if [[ "${port}" -eq 80 ]]; then
    "${NFT}" delete table ${TABLE} 2>/dev/null || true
    echo "Web-Port ist 80. Keine Weiterleitung nötig."
    exit 0
fi

"${NFT}" -f - <<EOF
destroy table ${TABLE}
table ${TABLE} {
    chain prerouting {
        type nat hook prerouting priority dstnat; policy accept;
        tcp dport 80 fib daddr type local redirect to :${port}
    }
}
EOF
echo "TCP/80 wird auf Port ${port} weitergeleitet."
