"""SSRF protection utilities for outbound HTTP(S) fetching.

Ported from the benchmark guard in apify-mcp-security-auditor:
- Enforces http/https-only schemes and forbids credentials in URLs
- Blocks localhost, cloud metadata hostnames, and .localhost/.local/.internal suffixes
- Blocks private, loopback, link-local (169.254.169.254), multicast, reserved, unspecified,
  CGNAT (100.64.0.0/10), and IPv4-mapped IPv6 addresses (e.g. ::ffff:127.0.0.1)
- Resolves DNS and validates every returned IP (with RFC 2544 fake-IP DoH fallback)
- Validates every redirect hop manually with follow_redirects=False
"""

from __future__ import annotations

import asyncio
import ipaddress
import socket
from collections.abc import Awaitable, Callable
from typing import Any
from urllib.parse import urljoin, urlparse

import httpx

MAX_REDIRECTS = 5
CGNAT_NET = ipaddress.ip_network("100.64.0.0/10")
BENCHMARK_NET = ipaddress.ip_network("198.18.0.0/15")  # RFC 2544 fake-IP egress proxy range
DOH_ENDPOINTS = ("https://cloudflare-dns.com/dns-query", "https://dns.google/resolve")
BLOCKED_HOSTS = {"localhost", "metadata", "metadata.google.internal", "instance-data"}

ResolverFn = Callable[[str], Awaitable[list[str]]]


class SSRFError(ValueError):
    """Raised when an outbound URL violates SSRF safety rules."""


def is_public_ip(ip: str) -> bool:
    """Return True only if ip is a globally routable public IPv4/IPv6 address."""
    try:
        addr = ipaddress.ip_address(ip.split("%", 1)[0])
    except ValueError:
        return False
    if isinstance(addr, ipaddress.IPv6Address) and addr.ipv4_mapped:
        addr = addr.ipv4_mapped
    if (
        addr.is_private
        or addr.is_loopback
        or addr.is_link_local
        or addr.is_multicast
        or addr.is_reserved
        or addr.is_unspecified
    ):
        return False
    if isinstance(addr, ipaddress.IPv4Address) and addr in CGNAT_NET:
        return False
    return True


def _is_benchmark_ip(ip: str) -> bool:
    try:
        addr = ipaddress.ip_address(ip.split("%", 1)[0])
    except ValueError:
        return False
    return isinstance(addr, ipaddress.IPv4Address) and addr in BENCHMARK_NET


async def _doh_addresses(host: str) -> list[str]:
    """Resolve A/AAAA through public DNS-over-HTTPS (used only to double-check fake-IP proxy answers)."""
    ips: list[str] = []
    async with httpx.AsyncClient(timeout=httpx.Timeout(6.0), follow_redirects=False) as c:
        for rtype in ("A", "AAAA"):
            for endpoint in DOH_ENDPOINTS:
                try:
                    resp = await c.get(
                        endpoint,
                        params={"name": host, "type": rtype},
                        headers={"accept": "application/dns-json"},
                    )
                    if resp.status_code != 200:
                        continue
                    data = resp.json()
                    want = 1 if rtype == "A" else 28
                    ips.extend(
                        str(a.get("data"))
                        for a in data.get("Answer") or []
                        if int(a.get("type", -1)) == want
                    )
                    break
                except (httpx.HTTPError, ValueError):
                    continue
    return ips


async def assert_safe_url(url: str, resolver: ResolverFn | None = None) -> None:
    """Validate URL scheme, host, and resolved IP addresses against SSRF rules."""
    parsed = urlparse(url)
    if parsed.scheme.lower() not in ("http", "https"):
        raise SSRFError(f"Blocked URL scheme: {parsed.scheme or '(none)'}")
    host = (parsed.hostname or "").lower().rstrip(".")
    if not host:
        raise SSRFError("Missing host in URL")
    if parsed.username or parsed.password:
        raise SSRFError("Credentials in URL are not allowed")
    if host in BLOCKED_HOSTS or host.endswith((".localhost", ".local", ".internal")):
        raise SSRFError(f"Blocked internal host: {host}")

    literal = host.strip("[]")
    try:
        ipaddress.ip_address(literal)
        ips = [literal]
    except ValueError:
        if resolver is not None:
            ips = await resolver(host)
        else:
            loop = asyncio.get_running_loop()
            try:
                infos = await asyncio.wait_for(
                    loop.getaddrinfo(
                        host,
                        parsed.port or (443 if parsed.scheme.lower() == "https" else 80),
                        type=socket.SOCK_STREAM,
                    ),
                    timeout=8,
                )
            except (socket.gaierror, asyncio.TimeoutError, UnicodeError, OSError) as exc:
                raise SSRFError(f"DNS resolution failed: {type(exc).__name__}") from exc
            ips = sorted({i[4][0] for i in infos})

    if not ips:
        raise SSRFError("Host did not resolve")
    if all(_is_benchmark_ip(ip) for ip in ips) and resolver is None:
        real = await _doh_addresses(host)
        if not real or not all(is_public_ip(ip) for ip in real):
            raise SSRFError("Blocked private/loopback/link-local/metadata address (SSRF protection)")
        return
    for ip in ips:
        if not is_public_ip(ip):
            raise SSRFError("Blocked private/loopback/link-local/metadata address (SSRF protection)")


async def safe_request(
    client: httpx.AsyncClient,
    method: str,
    url: str,
    *,
    resolver: ResolverFn | None = None,
    max_redirects: int = MAX_REDIRECTS,
    **kwargs: Any,
) -> httpx.Response:
    """Perform an HTTP request while enforcing SSRF checks on the initial URL and every redirect hop."""
    current = url
    kwargs.pop("follow_redirects", None)
    for _ in range(max_redirects + 1):
        await assert_safe_url(current, resolver=resolver)
        resp = await client.request(method, current, follow_redirects=False, **kwargs)
        if resp.status_code in (301, 302, 303, 307, 308) and "location" in resp.headers:
            current = urljoin(current, resp.headers["location"])
            continue
        return resp
    raise SSRFError("Too many redirects")
