#!/usr/bin/env bash
# Remove the ExpressVPN API proxy, boot ordering, and /etc/hosts entry.
# Run as root: sudo ./uninstall.sh
set -euo pipefail

if [ "$(id -u)" -ne 0 ]; then
    echo "run as root: sudo $0" >&2
    exit 1
fi

api_host="www.expressapisv2.net"

systemctl disable --now evapi-frag.service 2>/dev/null || true

rm -f /etc/systemd/system/evapi-frag.service
rm -f /etc/systemd/system/expressvpn-service.service.d/ordering.conf
rmdir --ignore-fail-on-non-empty /etc/systemd/system/expressvpn-service.service.d 2>/dev/null || true
rm -f /usr/local/bin/evapi-frag.py

if grep -qE "^[[:space:]]*127\.0\.0\.1[[:space:]]+${api_host}([[:space:]]|$)" /etc/hosts; then
    sed -i -E "/^[[:space:]]*127\.0\.0\.1[[:space:]]+${api_host}([[:space:]]|$)/d" /etc/hosts
    echo "removed /etc/hosts entry for $api_host"
fi

systemctl daemon-reload
echo "ExpressVPN API proxy removed. Restart expressvpn-service or reboot to revert."
