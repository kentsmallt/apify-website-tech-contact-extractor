"""Comprehensive offline pytest suite for Website Tech Stack, Pricing & Contact Extractor."""

from __future__ import annotations

async def _mock_public_resolver(_host: str) -> list[str]:
    return ["93.184.216.34"]



import asyncio
import json
from pathlib import Path

import httpx
import pytest
from bs4 import BeautifulSoup

from src.extractor import (
    detect_tech_stack,
    extract_batch,
    extract_commercial_links,
    extract_contact_emails,
    extract_social_profiles,
    normalize_url,
)

ROOT = Path(__file__).resolve().parent.parent

SAMPLE_SAAS_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <title>Acme Cloud — AI Infrastructure</title>
  <meta name="description" content="Deploy AI agents in seconds with zero ops." />
  <script src="/_next/static/chunks/main.js"></script>
  <script src="https://js.stripe.com/v3/"></script>
  <script src="https://www.googletagmanager.com/gtag/js?id=G-ABC12345"></script>
  <script src="https://us.i.posthog.com/static/array.js"></script>
  <script src="https://widget.intercom.io/widget/abc"></script>
  <script src="https://js.hs-scripts.com/123456.js"></script>
</head>
<body class="bg-slate-950 text-slate-100">
  <nav>
    <a href="/pricing">Pricing</a>
    <a href="/docs">Docs</a>
    <a href="/careers">Careers</a>
    <a href="/blog">Blog</a>
    <a href="/contact">Contact</a>
  </nav>
  <main>
    <p>Sales inquiries: sales@acmecloud.io or press@acmecloud.io</p>
    <p>False positives to ignore: hero@2x.png icon@3x.webp test@example.com err@ingest.sentry.io</p>
    <a href="mailto:hello@acmecloud.io?subject=Hi">Email Us</a>
  </main>
  <footer>
    <a href="https://x.com/intent/tweet?text=hi">Share</a>
    <a href="https://x.com/acmecloud">X</a>
    <a href="https://github.com/acmecloud">GitHub</a>
    <a href="https://www.linkedin.com/company/acmecloud">LinkedIn</a>
    <a href="https://discord.gg/acmecloud">Discord</a>
    <a href="https://www.youtube.com/@acmecloud">YouTube</a>
  </footer>
</body>
</html>
"""

SAMPLE_ECOM_HTML = """<!DOCTYPE html>
<html>
<head>
  <title>Nordic Roast Coffee</title>
  <meta property="og:description" content="Specialty coffee beans roasted daily." />
  <script src="https://cdn.shopify.com/s/files/1/theme.js"></script>
  <script>window.Shopify = { theme: { name: "Dawn" } };</script>
</head>
<body>
  <a href="https://docs.nordicroast.shop/brewing">Brew Guide</a>
  <p>Support: support@nordicroast.shop</p>
</body>
</html>
"""


def test_normalize_url_variants():
    assert normalize_url("stripe.com") == "https://stripe.com"
    assert normalize_url("  https://apify.com/store  ") == "https://apify.com/store"
    assert normalize_url("http://example.org") == "http://example.org"
    assert normalize_url("") is None
    assert normalize_url("not-a-domain") is None


def test_detect_tech_stack_saas_and_headers():
    headers = {"server": "cloudflare", "x-powered-by": "Next.js", "cf-ray": "999-TPE"}
    stack = detect_tech_stack(headers, SAMPLE_SAAS_HTML)
    for expected in ["Next.js", "React", "Stripe", "Cloudflare", "GA4", "PostHog", "Intercom", "HubSpot", "Tailwind CSS"]:
        assert expected in stack, f"Expected {expected} in {stack}"


def test_detect_tech_stack_wordpress_webflow_vue():
    wp_html = '<meta name="generator" content="WordPress 6.7" /><link href="/wp-content/themes/a.css" />'
    assert "WordPress" in detect_tech_stack({}, wp_html)

    wf_html = '<html data-wf-site="123"><meta content="Webflow" name="generator"/></html>'
    assert "Webflow" in detect_tech_stack({}, wf_html)

    vue_html = '<div data-v-abcdef12></div><script src="/_nuxt/app.js"></script>'
    stack = detect_tech_stack({}, vue_html)
    assert "Vue" in stack and "Nuxt" in stack


def test_extract_contact_emails_filters_false_positives():
    soup = BeautifulSoup(SAMPLE_SAAS_HTML, "html.parser")
    emails = extract_contact_emails(soup, soup.get_text(" ", strip=True))
    assert emails == ["hello@acmecloud.io", "press@acmecloud.io", "sales@acmecloud.io"]


def test_extract_social_profiles_skips_share_intents():
    soup = BeautifulSoup(SAMPLE_SAAS_HTML, "html.parser")
    socials = extract_social_profiles(soup, "https://acmecloud.io")
    assert socials["x"] == "https://x.com/acmecloud"
    assert socials["github"] == "https://github.com/acmecloud"
    assert socials["linkedin"] == "https://linkedin.com/company/acmecloud"
    assert socials["discord"] == "https://discord.gg/acmecloud"
    assert socials["youtube"] == "https://youtube.com/@acmecloud"


def test_extract_commercial_links():
    soup = BeautifulSoup(SAMPLE_SAAS_HTML, "html.parser")
    links = extract_commercial_links(soup, "https://acmecloud.io")
    assert links["pricing"] == "https://acmecloud.io/pricing"
    assert links["docs"] == "https://acmecloud.io/docs"
    assert links["careers"] == "https://acmecloud.io/careers"
    assert links["blog"] == "https://acmecloud.io/blog"
    assert links["contact"] == "https://acmecloud.io/contact"


def test_extract_batch_mock_transport_success_and_probes():
    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if url == "https://acmecloud.io":
            return httpx.Response(
                200,
                text=SAMPLE_SAAS_HTML,
                headers={"server": "cloudflare", "x-powered-by": "Next.js"},
            )
        if url == "https://acmecloud.io/llms.txt":
            return httpx.Response(200, text="# Acme Cloud")
        if url == "https://acmecloud.io/sitemap.xml":
            return httpx.Response(200, text="<urlset></urlset>")
        if url == "https://nordicroast.shop":
            return httpx.Response(200, text=SAMPLE_ECOM_HTML, headers={"x-shopid": "42"})
        if url.startswith("https://nordicroast.shop/"):
            return httpx.Response(404)
        if url == "https://broken.example":
            return httpx.Response(503, text="Service Unavailable")
        return httpx.Response(404)

    transport = httpx.MockTransport(handler)
    results = asyncio.run(
        extract_batch(
            ["acmecloud.io", "https://nordicroast.shop", "https://broken.example", "bad-url"],
            probe_commercial_paths=True,
            max_concurrency=4,
            transport=transport,
            resolver=_mock_public_resolver,
        )
    )
    assert len(results) == 4

    r0 = results[0]
    assert r0["status"] == "ok"
    assert r0["charged"] is True
    assert r0["title"] == "Acme Cloud — AI Infrastructure"
    assert r0["description"] == "Deploy AI agents in seconds with zero ops."
    assert "Next.js" in r0["techStack"] and "Stripe" in r0["techStack"]
    assert r0["commercialLinks"]["llmsTxt"] == "https://acmecloud.io/llms.txt"
    assert r0["commercialLinks"]["sitemapXml"] == "https://acmecloud.io/sitemap.xml"
    assert "hello@acmecloud.io" in r0["contactEmails"]

    r1 = results[1]
    assert r1["status"] == "ok"
    assert r1["charged"] is True
    assert "Shopify" in r1["techStack"]
    assert r1["commercialLinks"]["docs"] == "https://docs.nordicroast.shop/brewing"
    assert r1["contactEmails"] == ["support@nordicroast.shop"]

    r2 = results[2]
    assert r2["status"] == "error"
    assert r2["charged"] is False
    assert r2["httpStatus"] == 503

    r3 = results[3]
    assert r3["status"] == "error"
    assert r3["charged"] is False
    assert r3["error"] == "Invalid URL or domain"


def test_actor_metadata_schemas_valid():
    actor = json.loads((ROOT / ".actor" / "actor.json").read_text())
    inp = json.loads((ROOT / ".actor" / "input_schema.json").read_text())
    out = json.loads((ROOT / ".actor" / "output_schema.json").read_text())
    ds = json.loads((ROOT / ".actor" / "dataset_schema.json").read_text())
    ppe = json.loads((ROOT / ".actor" / "pay_per_event.json").read_text())

    assert actor["actorSpecification"] == 1
    assert actor["output"] == "./output_schema.json"
    assert inp["schemaVersion"] == 1
    assert "urls" in inp["properties"]
    assert out["actorOutputSchemaVersion"] == 1
    assert "{{links.apiDefaultDatasetUrl}}/items" in out["properties"]["results"]["template"]
    assert ds["actorSpecification"] == 1
    assert ppe["extract-result"]["eventPriceUsd"] == 0.001


def test_extract_batch_handles_timeout_and_exception_uncharged():
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("Simulated timeout")

    transport = httpx.MockTransport(handler)
    results = asyncio.run(extract_batch(["https://slow.example"], transport=transport, resolver=_mock_public_resolver))
    assert len(results) == 1
    assert results[0]["status"] == "error"
    assert results[0]["charged"] is False
    assert "timeout" in results[0]["error"].lower()


def test_extract_batch_without_commercial_probes():
    requested_urls: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requested_urls.append(str(request.url))
        return httpx.Response(200, text="<html><head><title>Plain Site</title></head><body>Hi</body></html>")

    transport = httpx.MockTransport(handler)
    results = asyncio.run(
        extract_batch(["https://plain.example"], probe_commercial_paths=False, transport=transport, resolver=_mock_public_resolver)
    )
    assert results[0]["status"] == "ok"
    assert results[0]["title"] == "Plain Site"
    assert requested_urls == ["https://plain.example"]


def test_extract_handles_head_405_fallback_to_get():
    def handler(request: httpx.Request) -> httpx.Response:
        url = str(request.url)
        if url == "https://strict.example":
            return httpx.Response(200, text="<html><head><title>Strict</title></head></html>")
        if url == "https://strict.example/llms.txt":
            if request.method == "HEAD":
                return httpx.Response(405)
            return httpx.Response(200, text="# Strict")
        return httpx.Response(404)

    transport = httpx.MockTransport(handler)
    results = asyncio.run(extract_batch(["https://strict.example"], probe_commercial_paths=True, transport=transport, resolver=_mock_public_resolver))
    assert results[0]["status"] == "ok"
    assert results[0]["commercialLinks"]["llmsTxt"] == "https://strict.example/llms.txt"


def test_ssrf_guard_blocks_private_metadata_cgnat_ipv6_and_schemes():
    from src.ssrf_guard import is_public_ip

    assert is_public_ip("93.184.216.34") is True
    assert is_public_ip("127.0.0.1") is False
    assert is_public_ip("10.0.0.1") is False
    assert is_public_ip("169.254.169.254") is False
    assert is_public_ip("100.64.0.1") is False
    assert is_public_ip("::ffff:127.0.0.1") is False
    assert is_public_ip("::ffff:169.254.169.254") is False

    blocked_urls = [
        "http://127.0.0.1",
        "http://localhost",
        "http://169.254.169.254/latest/meta-data/",
        "http://10.0.0.1",
        "http://100.64.0.1",
        "http://[::ffff:127.0.0.1]/",
        "file:///etc/passwd",
        "http://user:pass@acmecloud.io/",
    ]
    called: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        called.append(str(request.url))
        if request.url.host == "redir.example":
            return httpx.Response(302, headers={"location": "http://169.254.169.254/latest/meta-data/"})
        return httpx.Response(200, text="<html><head><title>Safe Public</title></head><body>Hi</body></html>")

    async def _priv(_host: str) -> list[str]:
        return ["::ffff:127.0.0.1"]

    res_blocked = asyncio.run(
        extract_batch(
            blocked_urls,
            probe_commercial_paths=False,
            transport=httpx.MockTransport(handler),
        )
    )
    assert len(res_blocked) == len(blocked_urls)
    for item in res_blocked:
        assert item["status"] == "error", f"expected error: {item}"
        assert item["charged"] is False
    assert called == [], f"blocked URLs hit transport: {called}"

    res_priv = asyncio.run(
        extract_batch(
            ["https://rebind.example"],
            probe_commercial_paths=False,
            transport=httpx.MockTransport(handler),
            resolver=_priv,
        )
    )
    assert res_priv[0]["status"] == "error" and res_priv[0]["charged"] is False
    assert called == []

    res_redir = asyncio.run(
        extract_batch(
            ["https://redir.example"],
            probe_commercial_paths=False,
            transport=httpx.MockTransport(handler),
            resolver=_mock_public_resolver,
        )
    )
    assert res_redir[0]["status"] == "error" and res_redir[0]["charged"] is False
    assert "169.254.169.254" not in " ".join(called)

    res_ok = asyncio.run(
        extract_batch(
            ["https://safe.example"],
            probe_commercial_paths=False,
            transport=httpx.MockTransport(handler),
            resolver=_mock_public_resolver,
        )
    )
    assert res_ok[0]["status"] == "ok" and res_ok[0]["charged"] is True
