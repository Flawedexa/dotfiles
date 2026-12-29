# ExpressVPN API proxy

The ExpressVPN daemon resolves `www.expressapisv2.net` and binds its local API
socket to the active VPN device. With SNI-based DPI on some networks that
connection fails and the daemon loops on reconnect.

This workaround:

1. points `www.expressapisv2.net` at `127.0.0.1` in `/etc/hosts`,
2. runs a small local TLS proxy on port 443 that splits the ClientHello across
   TCP segments so the SNI is not recognized, and
3. keeps a `local 127.0.0.1` route on the current `tun*`/`wg*` device so the
   daemon's socket lands on the proxy instead of inside the tunnel.

`evapi-frag.service` waits for an actual NetworkManager connection
(`nm-online -q`) before starting the proxy, and the `expressvpn-service`
drop-in makes the daemon wait for the proxy at boot. The proxy also retries
upstream connects for 25 seconds, so a slow DHCP/iwd bring-up cannot reset the
daemon's first credential refresh (which otherwise leaves the SDK returning
`InvalidInputParameters` until its 5-minute retry).

## Install

```bash
sudo ./install.sh
```

The installer is idempotent and does not restart ExpressVPN. Restart
`expressvpn-service` (or reboot) when you're ready to drop the tunnel.

## Files

| file | installed to |
|---|---|
| `evapi-frag.py` | `/usr/local/bin/evapi-frag.py` |
| `evapi-frag.service` | `/etc/systemd/system/evapi-frag.service` |
| `ordering.conf` | `/etc/systemd/system/expressvpn-service.service.d/ordering.conf` |

`connect_upstream()` binds the proxy's outbound socket to `wlan0`. Change that
interface (or remove the bind) if the machine's uplink is different.

## Remove

```bash
sudo ./uninstall.sh
```
