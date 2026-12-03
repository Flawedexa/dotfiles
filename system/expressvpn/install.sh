#!/usr/bin/env bash
# Install the ExpressVPN API SNI-fragment proxy and boot ordering.
# Run as root: sudo ./install.sh
set -euo pipefail

if [ "$(id -u)" -ne 0 ]; then
    echo "run as root: sudo $0" >&2
    exit 1
fi

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
api_host="www.expressapisv2.net"

install -Dm755 "$here/evapi-frag.py" /usr/local/bin/evapi-frag.py
install -Dm644 "$here/evapi-frag.service" /etc/systemd/system/evapi-frag.service
install -Dm644 "$here/ordering.conf" \
    /etc/systemd/system/expressvpn-service.service.d/ordering.conf

# Keep the proxy in front of the daemon's API hostname. Idempotent.
if ! grep -qE "^[[:space:]]*127\.0\.0\.1[[:space:]]+${api_host}([[:space:]]|$)" /etc/hosts; then
    printf '\n127.0.0.1 %s\n' "$api_host" >> /etc/hosts
    echo "added /etc/hosts entry for $api_host"
fi

systemctl daemon-reload
systemctl enable --now evapi-frag.service

echo "ExpressVPN API proxy installed and running."
echo "Restart expressvpn-service (drops the tunnel) or reboot to apply the ordering."
