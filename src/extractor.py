"""Fast zero-browser website tech stack, commercial links, social profiles & contact extractor."""

from __future__ import annotations

import asyncio
import re
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urljoin, urlparse

import httpx
from bs4 import BeautifulSoup

from src.ssrf_guard import ResolverFn, SSRFError, assert_safe_url, is_public_ip, safe_request

USER_AGENT = (
    "Mozilla/5.0 (compatible; TechContactExtractor/1.0; "
    "+https://github.com/kentsmallt/apify-website-tech-contact-extractor)"
)

EMAIL_RE = re.compile(
    r"(?<![A-Za-z0-9._%+-])([A-Za-z0-9._%+-]{1,64}@[A-Za-z0-9.-]{1,253}\.[A-Za-z]{2,24})(?![A-Za-z0-9._%+-])"
)

BLOCKED_EMAIL_EXTENSIONS = {
    ".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".ico", ".bmp",
    ".css", ".js", ".mjs", ".map", ".woff", ".woff2", ".ttf", ".eot",
    ".mp4", ".mp3", ".webm", ".pdf", ".zip", ".gz",
}

BLOCKED_EMAIL_DOMAINS = {
    "example.com", "example.org", "example.net", "test.com", "localhost",
    "sentry.io", "ingest.sentry.io", "wixpress.com", "schema.org",
    "w3.org", "yourdomain.com", "domain.com", "email.com", "company.com",
}

# Tech stack fingerprints: (name, header_patterns, html_patterns)
TECH_SIGNATURES: list[tuple[str, list[tuple[str, str]], list[str]]] = [
    ("Next.js", [("x-powered-by", r"next\.js")], [r"/_next/static/", r"__NEXT_DATA__", r"next/dist/"]),
    ("React", [], [r"data-reactroot", r"react-dom", r"__REACT_DEVTOOLS_GLOBAL_HOOK__", r"/_next/static/"]),
    ("Vue", [], [r"data-v-[0-9a-f]{6,}", r"__VUE__", r"vue\.runtime", r"/_nuxt/"]),
    ("Nuxt", [("x-powered-by", r"nuxt")], [r"/_nuxt/", r"__NUXT__"]),
    ("Astro", [], [r"astro-island", r'content="Astro\b']),
    ("Shopify", [("x-shopid", r".+"), ("x-shopify-stage", r".+")], [r"cdn\.shopify\.com", r"Shopify\.theme", r"myshopify\.com"]),
    ("WordPress", [("x-powered-by", r"wordpress")], [r"/wp-content/", r"/wp-includes/", r'content="WordPress']),
    ("Webflow", [], [r"website-files\.com", r'content="Webflow"', r"data-wf-site="]),
    ("Stripe", [], [r"js\.stripe\.com", r"checkout\.stripe\.com", r"stripe-js"]),
    ("Cloudflare", [("server", r"cloudflare"), ("cf-ray", r".+")], [r"challenges\.cloudflare\.com", r"cloudflareinsights\.com"]),
    ("Vercel", [("server", r"vercel"), ("x-vercel-id", r".+")], [r"vercel-insights", r"/_vercel/"]),
    ("Netlify", [("server", r"netlify"), ("x-nf-request-id", r".+")], []),
    ("GA4", [], [r"gtag\(['\"]config['\"],\s*['\"]G-[A-Z0-9]+", r"googletagmanager\.com/gtag/js\?id=G-"]),
    ("Google Tag Manager", [], [r"googletagmanager\.com/gtm\.js", r"GTM-[A-Z0-9]+"]),
    ("PostHog", [], [r"posthog\.com", r"posthog\.init\(", r"us\.i\.posthog\.com", r"eu\.i\.posthog\.com"]),
    ("Segment", [], [r"cdn\.segment\.com/analytics\.js", r"analytics\.load\("]),
    ("Intercom", [], [r"widget\.intercom\.io", r"window\.intercomSettings", r"intercomcdn\.com"]),
    ("HubSpot", [], [r"js\.hs-scripts\.com", r"hs-analytics\.net", r"hubspot\.com/hs/"]),
    ("Zendesk", [], [r"static\.zdassets\.com", r"zendesk\.com/embeddable"]),
    ("Tailwind CSS", [], [r"tailwindcss", r"\b(bg-slate-|text-slate-|sm:flex|lg:grid-cols-|dark:bg-)"]),
    ("Sentry", [], [r"browser\.sentry-cdn\.com", r"Sentry\.init\(", r"ingest\.sentry\.io"]),
]

COMMERCIAL_PATH_PATTERNS: dict[str, re.Pattern[str]] = {
    "pricing": re.compile(r"^/(pricing|plans|billing|enterprise)(/|$)", re.I),
    "docs": re.compile(r"^/(docs|documentation|developers?|api-reference|guides?)(/|$)", re.I),
    "careers": re.compile(r"^/(careers|jobs|hiring|join-us|join)(/|$)", re.I),
    "blog": re.compile(r"^/(blog|news|articles|changelog|updates)(/|$)", re.I),
    "llmsTxt": re.compile(r"^/llms\.txt$", re.I),
    "sitemapXml": re.compile(r"^/sitemap(_index)?\.xml$", re.I),
    "contact": re.compile(r"^/(contact|contact-us|support)(/|$)", re.I),
}


def normalize_url(raw: str) -> str | None:
    """Normalize a raw URL or bare domain into an https:// URL."""
    s = (raw or "").strip()
    if not s:
        return None
    if "://" in s and not re.match(r"^https?://", s, re.I):
        return None
    if not re.match(r"^https?://", s, re.I):
        s = "https://" + s
    parsed = urlparse(s)
    host = (parsed.hostname or "").strip("[]")
    if not parsed.netloc or (not host) or ("." not in host and ":" not in host):
        return None
    return s


def detect_tech_stack(headers: dict[str, str], html: str) -> list[str]:
    """Detect tech stack fingerprints from HTTP headers and HTML markup."""
    lower_headers = {k.lower(): v for k, v in headers.items()}
    detected: list[str] = []

    for name, hdr_rules, html_rules in TECH_SIGNATURES:
        matched = False
        for h_key, h_pat in hdr_rules:
            val = lower_headers.get(h_key, "")
            if val and re.search(h_pat, val, re.I):
                matched = True
                break
        if not matched:
            for pat in html_rules:
                if re.search(pat, html, re.I):
                    matched = True
                    break
        if matched:
            detected.append(name)

    return detected


def extract_contact_emails(soup: BeautifulSoup, raw_text: str) -> list[str]:
    """Extract public business contact emails while filtering out image/asset false positives."""
    candidates: set[str] = set()

    for a in soup.find_all("a", href=True):
        href = str(a["href"]).strip()
        if href.lower().startswith("mailto:"):
            addr = href[7:].split("?")[0].strip().lower()
            if EMAIL_RE.fullmatch(addr):
                candidates.add(addr)

    for match in EMAIL_RE.findall(raw_text):
        candidates.add(match.lower())

    cleaned: list[str] = []
    for email in sorted(candidates):
        if "@" not in email:
            continue
        local, domain = email.rsplit("@", 1)
        if not local or not domain or ".." in email:
            continue
        if any(email.endswith(ext) for ext in BLOCKED_EMAIL_EXTENSIONS):
            continue
        if re.search(r"@[0-9]+x\.", email):
            continue
        if domain in BLOCKED_EMAIL_DOMAINS or any(domain.endswith("." + b) for b in BLOCKED_EMAIL_DOMAINS):
            continue
        if len(local) > 64 or len(domain) > 120:
            continue
        cleaned.append(email)

    return cleaned


def extract_social_profiles(soup: BeautifulSoup, base_url: str) -> dict[str, str]:
    """Extract canonical public social profile URLs (X/Twitter, GitHub, LinkedIn, Discord, YouTube)."""
    profiles: dict[str, str] = {}

    for a in soup.find_all("a", href=True):
        href = urljoin(base_url, str(a["href"]).strip())
        parsed = urlparse(href)
        host = parsed.netloc.lower().lstrip("www.")
        path = parsed.path.rstrip("/")
        if not path or path in ("/", "/share", "/intent", "/sharer"):
            continue
        low_path = path.lower()
        if any(seg in low_path for seg in ("/intent/", "/share?", "/sharer", "/home")):
            continue

        clean_url = f"https://{host}{path}"
        if host in ("x.com", "twitter.com") and "x" not in profiles:
            profiles["x"] = clean_url
        elif host == "github.com" and "github" not in profiles:
            profiles["github"] = clean_url
        elif host == "linkedin.com" and ("/company/" in low_path or "/in/" in low_path) and "linkedin" not in profiles:
            profiles["linkedin"] = clean_url
        elif host in ("discord.gg", "discord.com") and "discord" not in profiles:
            profiles["discord"] = clean_url
        elif host in ("youtube.com", "youtu.be") and "youtube" not in profiles:
            profiles["youtube"] = clean_url

    return profiles


def extract_commercial_links(soup: BeautifulSoup, base_url: str) -> dict[str, str]:
    """Extract key commercial & discovery links from anchor tags on the same origin or subdomains."""
    base_host = urlparse(base_url).netloc.lower().lstrip("www.")
    found: dict[str, str] = {}

    for a in soup.find_all("a", href=True):
        href = urljoin(base_url, str(a["href"]).strip())
        parsed = urlparse(href)
        if parsed.scheme not in ("http", "https"):
            continue
        host = parsed.netloc.lower().lstrip("www.")
        if host != base_host and not host.endswith("." + base_host):
            continue
        path = parsed.path or "/"
        for key, pattern in COMMERCIAL_PATH_PATTERNS.items():
            if key not in found and pattern.search(path):
                found[key] = f"{parsed.scheme}://{parsed.netloc}{path}"
        if "docs" not in found and host.startswith("docs."):
            found["docs"] = f"{parsed.scheme}://{parsed.netloc}{path}"
        if "blog" not in found and host.startswith("blog."):
            found["blog"] = f"{parsed.scheme}://{parsed.netloc}{path}"

    return found


async def _probe_path(
    client: httpx.AsyncClient,
    origin: str,
    path: str,
    *,
    resolver: ResolverFn | None = None,
) -> str | None:
    target = f"{origin}{path}"
    try:
        resp = await safe_request(client, "HEAD", target, resolver=resolver)
        if 200 <= resp.status_code < 300:
            return target
        if resp.status_code == 405:
            resp2 = await safe_request(client, "GET", target, resolver=resolver)
            if 200 <= resp2.status_code < 300:
                return target
    except Exception:
        return None
    return None


async def extract_single(
    raw_url: str,
    client: httpx.AsyncClient,
    *,
    probe_commercial_paths: bool = True,
    resolver: ResolverFn | None = None,
) -> dict[str, Any]:
    """Fetch one website and extract tech stack, commercial links, socials, emails & metadata."""
    now_iso = datetime.now(timezone.utc).isoformat()
    norm = normalize_url(raw_url)
    if not norm:
        return {
            "url": raw_url,
            "finalUrl": None,
            "domain": "",
            "status": "error",
            "httpStatus": None,
            "charged": False,
            "title": None,
            "description": None,
            "techStack": [],
            "commercialLinks": {},
            "socialProfiles": {},
            "contactEmails": [],
            "error": "Invalid URL or domain",
            "extractedAt": now_iso,
        }

    domain = urlparse(norm).netloc.lower().lstrip("www.")
    try:
        resp = await safe_request(client, "GET", norm, resolver=resolver)
        http_status = resp.status_code
        final_url = str(resp.url)
        if http_status >= 400:
            return {
                "url": norm,
                "finalUrl": final_url,
                "domain": domain,
                "status": "error",
                "httpStatus": http_status,
                "charged": False,
                "title": None,
                "description": None,
                "techStack": [],
                "commercialLinks": {},
                "socialProfiles": {},
                "contactEmails": [],
                "error": f"HTTP {http_status}",
                "extractedAt": now_iso,
            }

        html = resp.text or ""
        headers = dict(resp.headers)
        soup = BeautifulSoup(html, "html.parser")

        title_tag = soup.find("title")
        title = title_tag.get_text(" ", strip=True) if title_tag else None

        desc_tag = soup.find("meta", attrs={"name": re.compile(r"^description$", re.I)})
        if not desc_tag:
            desc_tag = soup.find("meta", attrs={"property": re.compile(r"^og:description$", re.I)})
        description = str(desc_tag.get("content", "")).strip() if desc_tag and desc_tag.get("content") else None

        tech_stack = detect_tech_stack(headers, html)
        commercial_links = extract_commercial_links(soup, final_url)
        social_profiles = extract_social_profiles(soup, final_url)

        visible_text = soup.get_text(" ", strip=True)
        contact_emails = extract_contact_emails(soup, visible_text)

        if probe_commercial_paths:
            parsed_final = urlparse(final_url)
            origin = f"{parsed_final.scheme}://{parsed_final.netloc}"
            probe_tasks = []
            probe_keys = []
            if "llmsTxt" not in commercial_links:
                probe_keys.append("llmsTxt")
                probe_tasks.append(_probe_path(client, origin, "/llms.txt", resolver=resolver))
            if "sitemapXml" not in commercial_links:
                probe_keys.append("sitemapXml")
                probe_tasks.append(_probe_path(client, origin, "/sitemap.xml", resolver=resolver))
            if probe_tasks:
                probed = await asyncio.gather(*probe_tasks)
                for key, found_url in zip(probe_keys, probed):
                    if found_url:
                        commercial_links[key] = found_url

        return {
            "url": norm,
            "finalUrl": final_url,
            "domain": urlparse(final_url).netloc.lower().lstrip("www."),
            "status": "ok",
            "httpStatus": http_status,
            "charged": True,
            "title": title,
            "description": description,
            "techStack": tech_stack,
            "commercialLinks": commercial_links,
            "socialProfiles": social_profiles,
            "contactEmails": contact_emails,
            "error": None,
            "extractedAt": now_iso,
        }
    except Exception as exc:
        return {
            "url": norm,
            "finalUrl": None,
            "domain": domain,
            "status": "error",
            "httpStatus": None,
            "charged": False,
            "title": None,
            "description": None,
            "techStack": [],
            "commercialLinks": {},
            "socialProfiles": {},
            "contactEmails": [],
            "error": str(exc),
            "extractedAt": now_iso,
        }


async def extract_batch(
    urls: list[str],
    *,
    probe_commercial_paths: bool = True,
    max_concurrency: int = 5,
    timeout_seconds: float = 12.0,
    transport: httpx.AsyncBaseTransport | None = None,
    resolver: ResolverFn | None = None,
) -> list[dict[str, Any]]:
    """Concurrently extract tech stack, commercial links, socials, and emails for a batch of URLs."""
    sem = asyncio.Semaphore(max(1, min(max_concurrency, 20)))
    timeout = httpx.Timeout(timeout_seconds)

    client_kwargs: dict[str, Any] = {
        "headers": {"User-Agent": USER_AGENT, "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.8"},
        "follow_redirects": False,
        "timeout": timeout,
    }
    if transport is not None:
        client_kwargs["transport"] = transport

    async with httpx.AsyncClient(**client_kwargs) as client:
        async def _worker(u: str) -> dict[str, Any]:
            async with sem:
                return await extract_single(
                    u,
                    client,
                    probe_commercial_paths=probe_commercial_paths,
                    resolver=resolver,
                )

        return list(await asyncio.gather(*(_worker(u) for u in urls)))
