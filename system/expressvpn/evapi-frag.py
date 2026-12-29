#!/usr/bin/env python3
"""Local TCP proxy for www.expressapisv2.net that splits the TLS ClientHello
into multiple TCP segments so SNI-based DPI does not recognise the hostname."""
import os, socket, threading, json, urllib.request, time, subprocess

HOST = "www.expressapisv2.net"
LISTEN = ("127.0.0.1", 443)
FALLBACK = ["3.220.254.12", "3.211.229.28", "3.221.81.186", "3.209.45.230"]
CONNECT_RETRY_SECONDS = 25
RETRY_DELAY = 0.5
_cache = {"ips": [], "ts": 0.0}


def _vpn_interfaces():
    """(name, ifindex) pairs for tunnel devices currently present. OpenVPN and
    Lightway use tun0, WireGuard uses wgexpressvpn0; match both so the loopback
    route follows whichever protocol the daemon picked this session. The
    ifindex is included because tun0 keeps the same name when it is torn down
    and recreated on reconnect."""
    out = []
    try:
        for name in os.listdir("/sys/class/net"):
            if not (name.startswith("tun") or name.startswith("wg")):
                continue
            try:
                with open("/sys/class/net/%s/ifindex" % name) as f:
                    idx = f.read().strip()
            except Exception:
                idx = "?"
            out.append((name, idx))
    except Exception:
        pass
    return sorted(out)


def ensure_route():
    """The daemon binds its API socket to the VPN device while the API hostname
    resolves to 127.0.0.1. A local /32 route on that device makes the
    connection land on this proxy instead of being sent into the tunnel, which
    stops the reconnect loop. Tunnel devices are recreated on every reconnect
    and change with the protocol, so keep re-adding the route."""
    last = None
    while True:
        ifaces = _vpn_interfaces()
        state = tuple(ifaces)
        if ifaces and state != last:
            ok = True
            for dev, _idx in ifaces:
                r = subprocess.run(
                    ["ip", "route", "replace", "local", "127.0.0.1",
                     "dev", dev, "table", "local"],
                    stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
                if r.returncode != 0:
                    ok = False
            if ok:
                print("local 127.0.0.1 route installed on %s" %
                      ", ".join("%s(%s)" % (d, i) for d, i in ifaces), flush=True)
                last = state
        time.sleep(2)


def resolve():
    now = time.time()
    if _cache["ips"] and now - _cache["ts"] < 300:
        return _cache["ips"]
    ips = []
    try:
        req = urllib.request.Request(
            "https://cloudflare-dns.com/dns-query?name=%s&type=A" % HOST,
            headers={"accept": "application/dns-json"},
        )
        with urllib.request.urlopen(req, timeout=6) as r:
            d = json.load(r)
        ips = [a["data"] for a in d.get("Answer", []) if a.get("type") == 1]
    except Exception as e:
        print("DoH resolve failed: %r" % (e,), flush=True)
    if not ips:
        ips = FALLBACK
    _cache.update(ips=ips, ts=now)
    print("resolved %s -> %s" % (HOST, ips), flush=True)
    return ips


def connect_upstream():
    """Connect to the API, retrying while the uplink is still coming up.

    At boot the proxy can start before wlan0 has an address. Closing the
    client immediately makes the ExpressVPN daemon see a connection reset
    during its first credential refresh, which leaves the SDK unable to
    initialise its location caches until its own 5-minute retry. Holding the
    connection briefly lets the first refresh succeed once DHCP settles.
    """
    deadline = time.monotonic() + CONNECT_RETRY_SECONDS
    last = None
    warned = False
    while True:
        for ip in resolve():
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            try:
                s.settimeout(8)
                # Keep API traffic on the physical link even when a tunnel owns
                # the default route, so reconnects never depend on the VPN
                # itself.
                try:
                    s.setsockopt(socket.SOL_SOCKET, socket.SO_BINDTODEVICE,
                                 b"wlan0")
                except Exception:
                    pass
                s.connect((ip, 443))
                return s
            except Exception as e:
                last = e
                try:
                    s.close()
                except Exception:
                    pass
        if time.monotonic() >= deadline:
            raise last or OSError("no upstream")
        if not warned:
            print("upstream connect failed: %r; retrying" % (last,),
                  flush=True)
            warned = True
        time.sleep(RETRY_DELAY)


def pipe(src, dst, fragment=False):
    try:
        while True:
            d = src.recv(65536)
            if not d:
                break
            if fragment and len(d) > 5:
                # split ClientHello so the SNI string never appears in one segment
                dst.sendall(d[:3])
                dst.sendall(d[3:])
            else:
                dst.sendall(d)
    except Exception:
        pass
    finally:
        try:
            dst.shutdown(socket.SHUT_WR)
        except Exception:
            pass


def handle(c):
    try:
        s = connect_upstream()
    except Exception as e:
        print("upstream connect failed: %r" % (e,), flush=True)
        try:
            c.close()
        except Exception:
            pass
        return
    t1 = threading.Thread(target=pipe, args=(c, s, True), daemon=True)
    t2 = threading.Thread(target=pipe, args=(s, c), daemon=True)
    t1.start(); t2.start(); t1.join(); t2.join()
    for x in (c, s):
        try:
            x.close()
        except Exception:
            pass


def main():
    threading.Thread(target=ensure_route, daemon=True).start()
    srv = socket.socket()
    srv.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    srv.bind(LISTEN)
    srv.listen(128)
    print("listening on %s:%d" % LISTEN, flush=True)
    while True:
        c, _ = srv.accept()
        threading.Thread(target=handle, args=(c,), daemon=True).start()


if __name__ == "__main__":
    main()
