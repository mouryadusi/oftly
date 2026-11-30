"""Client network identity, kept to the minimum the app needs.

* The peer address is trusted as the client only when no trusted proxy is configured. Behind a reverse proxy (Caddy in docker-compose) set
  OFTLY_TRUSTED_PROXIES to the proxy's address or network; then the client is the right-most X-Forwarded-For entry that is not itself a
  trusted proxy. From an untrusted peer the header is ignored, so a client cannot choose its own rate-limit identity.
* Raw IP addresses are used only in memory (rate limiting). Anything written to disk gets `ip_tag`: a keyed hash that lets an operator see
  that two events came from the same source without being able to read or reverse the address. It is never returned by any API.
"""
import hashlib
import hmac
import ipaddress
import os
import secrets

from . import config


def _nets():
    out = []
    for part in str(config.env("TRUSTED_PROXIES", "")).split(","):
        part = part.strip()
        if part:
            try:
                out.append(ipaddress.ip_network(part, strict=False))
            except ValueError:
                raise RuntimeError(f"OFTLY_TRUSTED_PROXIES: '{part}' is not an IP address or network")
    return out


def _trusted(addr, nets):
    try:
        a = ipaddress.ip_address(addr)
    except ValueError:
        return False
    return any(a in n for n in nets)


def client_ip(peer: str, forwarded_for: str = "") -> str:
    """The address rate limits are keyed on. See module docstring."""
    peer = peer or "unknown"
    nets = _nets()
    if not nets or not _trusted(peer, nets):
        return peer
    for hop in reversed([h.strip() for h in (forwarded_for or "").split(",") if h.strip()]):
        try:
            ipaddress.ip_address(hop)
        except ValueError:
            return peer                      # malformed header: do not guess
        if not _trusted(hop, nets):
            return hop
    return peer


def _salt() -> bytes:
    env = config.env("AUDIT_SALT")
    if env:
        return env.encode()
    p = config.data_dir() / ".audit_salt"
    if not p.exists():
        p.write_text(secrets.token_hex(32))
        os.chmod(p, 0o600)
    return p.read_text().strip().encode()


def ip_tag(ip: str) -> str:
    """Keyed, truncated hash of an address for the audit log. Empty in, empty out."""
    if not ip:
        return ""
    return hmac.new(_salt(), ip.encode(), hashlib.sha256).hexdigest()[:16]
