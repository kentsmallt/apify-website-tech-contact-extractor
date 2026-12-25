# Website Email & Contact Extractor + Tech Stack Detector ($1 / 1K)

Enrich B2B lead lists and qualify SaaS prospects in sub-second batches at **$0.001 per website ($1.00 per 1,000 domains)** — extracting 21+ tech-stack fingerprints, commercial page URLs (`/pricing`, `/docs`, `/careers`, `/llms.txt`), social profiles, and public contact emails with **zero browser, zero proxies, and $0 charged on failed URLs**.

Replace $99–$250/month tech-lookup and contact-enrichment SaaS subscriptions with pure Pay-Per-Event pricing — up to **250× cheaper** for agencies, GTM engineers, and autonomous AI research agents.

---

## For AI Agents & MCP Clients

- **Hosted MCP Endpoint (Claude, Cursor, Windsurf, LangChain, n8n):**
  ```text
  https://mcp.apify.com?tools=0xnut6/apify-website-tech-contact-extractor
  ```
- **Apify Store Page:** [apify.com/0xnut6/apify-website-tech-contact-extractor](https://apify.com/0xnut6/apify-website-tech-contact-extractor)
- **Pay-Per-Event Pricing:** **$0.0010 / `extract-result` ($1.00 / 1,000 websites)** (Apify's $5/mo free tier covers 5,000–10,000 calls at $0 out of pocket; $0 charged on failed inputs).
- **1-Click Free n8n Workflow Template:** [kentsmallt.github.io/apify-n8n-templates](https://kentsmallt.github.io/apify-n8n-templates/) (`03-website-tech-contact-extractor-n8n.json`).
- **Quick JSON Input Example:**
  ```json
  {
  "urls": ["https://marginlumen.com"]
}
  ```

---


## Why GTM & Lead-Gen Teams Use This Actor

- **21+ Tech Stack Fingerprints:** Detects frameworks, hosting, analytics, and payment rails from HTTP headers and HTML signatures (Next.js, React, WordPress, Shopify, Webflow, Cloudflare, Stripe, GA4, Segment, Intercom, HubSpot, and more).
- **Commercial Path Discovery:** Automatically locates high-intent pages — `pricing`, `docs`, `careers`, `blog`, `contact`, `llmsTxt`, and `sitemapXml` — even when linked with non-standard anchor text.
- **Clean Public Contact Emails:** Parses `mailto:` links and visible page text while stripping false positives like `@2x.png` asset filenames and placeholder domains.
- **Built-In SSRF & Redirect Safety:** Validates every redirect hop against private, loopback, CGNAT, and cloud-metadata IP ranges (`169.254.169.254`), making it safe to expose directly to untrusted LLM agent inputs.
- **Zero-Failure Billing:** HTTP 4xx/5xx, DNS failures, timeouts, and SSRF-blocked inputs return structured JSON with `"charged": false` ($0 cost).

---

## Input Configuration

Pass `urls` (bare domains or full URLs), `probeCommercialPaths` (boolean, default `true`), `maxConcurrency` (default `10`), and `timeoutSeconds` (default `12`):

```json
{
  "urls": [
    "https://signoz.io",
    "linear.app",
    "https://stripe.com"
  ],
  "probeCommercialPaths": true,
  "maxConcurrency": 10,
  "timeoutSeconds": 12
}
```

---

## Real Output Examples (JSON & CSV)

### JSON Dataset Item (Exact Schema)

```json
{
  "url": "https://signoz.io",
  "finalUrl": "https://signoz.io/",
  "domain": "signoz.io",
  "status": "ok",
  "httpStatus": 200,
  "charged": true,
  "title": "SigNoz | Open Source Observability & APM",
  "description": "Monitor logs, metrics, and traces in one OpenTelemetry-native platform.",
  "techStack": ["Next.js", "Cloudflare", "Google Analytics 4"],
  "commercialLinks": {
    "pricing": "https://signoz.io/pricing/",
    "docs": "https://signoz.io/docs/introduction/",
    "careers": "https://signoz.io/careers/",
    "contact": "https://signoz.io/contact-us/",
    "llmsTxt": "https://signoz.io/llms.txt",
    "sitemapXml": "https://signoz.io/sitemap.xml"
  },
  "socialProfiles": {
    "github": "https://github.com/SigNoz/signoz",
    "twitter": "https://x.com/SigNozHQ",
    "linkedin": "https://linkedin.com/company/signozio",
    "youtube": "https://youtube.com/@signoz"
  },
  "contactEmails": ["hello@signoz.io"],
  "error": null,
  "extractedAt": "2026-12-25T03:30:00+00:00"
}
```

### CSV Export Preview

```csv
domain,status,httpStatus,charged,title,techStack/0,techStack/1,commercialLinks/pricing,socialProfiles/github,contactEmails/0
signoz.io,ok,200,true,"SigNoz | Open Source Observability & APM",Next.js,Cloudflare,https://signoz.io/pricing/,https://github.com/SigNoz/signoz,hello@signoz.io
```

---

## Cost Comparison: 1,000 Website Enrichments

| Solution | Pricing Model | Cost per 1,000 Domains | Monthly Minimum | Notes |
| :--- | :--- | ---: | ---: | :--- |
| **This Actor (Apify Free Tier)** | Pay-Per-Event (`extract-result`) | **$1.00** | **$0 / mo** | $5 free monthly credit covers **5,000 domains/mo** |
| **This Actor (Bronze / Silver / Gold)** | Tiered Pay-Per-Event | **$0.90 / $0.80 / $0.70** | **$0 / mo** | Automatic volume discount on paid Apify plans |
| BuiltWith / Wappalyzer / Clearbit SaaS | Monthly subscription | **$99.00 – $250.00** | **$99 – $250 / mo** | Up to **250× higher** entry floor for small teams |
| Headless Chrome Contact Scrapers | $0.25 start + $0.03/site | **$30.25** | Variable | Slow cold starts + high memory + proxy fees |

---

## Use With AI Agents (Apify MCP) & n8n

### Claude Desktop / Cursor / Windsurf (Apify Hosted MCP)

```json
{
  "mcpServers": {
    "apify-website-tech-contact-extractor": {
      "url": "https://mcp.apify.com?tools=0xnut6/apify-website-tech-contact-extractor",
      "headers": {
        "Authorization": "Bearer ${APIFY_TOKEN}"
      }
    }
  }
}
```

### n8n Inbound Lead Enrichment Pipeline

1. **Webhook / CRM Trigger:** Fires when a new company domain enters HubSpot, Pipedrive, or Airtable.
2. **HTTP Request Node:** `POST https://api.apify.com/v2/acts/0xnut6~apify-website-tech-contact-extractor/run-sync-get-dataset-items` with `Authorization: Bearer {{ $env.APIFY_TOKEN }}` and body `{ "urls": ["{{ $json.domain }}"], "probeCommercialPaths": true }`.
3. **Chain With Email Verifier:** Pass `contactEmails` directly to `0xnut6/apify-email-mx-verifier` ($0.0005/email) to verify deliverability before outreach.

---

## Buyer FAQ

1. **Does it render JavaScript-only SPAs?**
   No — it uses fast async HTTP/2 HTML + header parsing in 256 MB RAM. That keeps cost at $1/1,000 domains and latency under 1 second per site.
2. **What happens if a site blocks bots or returns 403/404?**
   The Actor logs `"status": "error"`, `"httpStatus": 403`, and `"charged": false`. You pay $0 for blocked or dead sites.
3. **Do I need Apify Proxies?**
   No proxy setup is required for standard public corporate websites.
4. **Is it safe to let an autonomous AI agent pass arbitrary URLs to this Actor?**
   Yes. Every initial URL and every HTTP redirect hop is verified against private, loopback, link-local, and cloud-metadata IP ranges to prevent SSRF.
5. **Can I export results to CSV or Excel for my sales team?**
   Yes — one-click export to **CSV, Excel (.xlsx), JSON, or XML** directly from Apify Datasets, or stream via REST API / MCP.

---

## Related Zero-Browser Actors by 0xnut6

Pair this Actor with the rest of our Pay-Per-Event data & security stack (all 256 MB RAM, zero proxies required, $0 on failures):

| Actor | Free-Tier Rate | Best For |
| :--- | ---: | :--- |
| [Bulk Email MX, SPF & DMARC Verifier](https://apify.com/0xnut6/apify-email-mx-verifier) | **$0.50 / 1,000** | DNS-layer syntax, MX, SPF/DMARC, disposable & typo verification |
| [Shopify Store Pricing & App Stack Intel](https://apify.com/0xnut6/apify-shopify-store-intel) | **$1.00 / 1,000** | Catalog pricing stats, discount depth, stockout ratio & installed apps |
| [AI Search & GEO Readiness Auditor](https://apify.com/0xnut6/apify-ai-readiness-geo-auditor) | **$0.50 / 1,000** | 0-100 AI-readiness score, llms.txt, AI bot rules & prompt-injection flags |
| [MCP Config Security Auditor](https://apify.com/0xnut6/apify-mcp-security-auditor) | **$1.00 / 1,000** | Static security & prompt-injection scanner for mcp.json and AI tool configs |

Building a full B2B outreach or agency audit workflow? Explore our offline calculators and DevSecOps/business toolkits at [nutty230.gumroad.com](https://nutty230.gumroad.com/).

---

## Need Done-For-You 24h Delivery?

Prefer a turnkey deliverable? Book **[MarginLumen Fixed-Price Services](https://marginlumen.com/services/)**: **[$79 n8n 2-App Automation Setup (24h)](https://marginlumen.com/services/#n8n)** · **[$99 1,000-Lead Email DNS/MX/SPF/DMARC Hygiene Audit (24h)](https://marginlumen.com/services/#lead-hygiene)** · **[$149 Shopify True Net Margin + 3-Competitor Snapshot (48h)](https://marginlumen.com/services/#shopify-margin)**. 100% money-back SLA if we miss the delivery window.

---

## Built by Kent (@0xnut6) — Official Links & Trust Verification

- **Flagship AI-Agent & Merchant Platform:** [marginlumen.com](https://marginlumen.com/) · [Fixed-Price Services ($79/$99/$149)](https://marginlumen.com/services/) ([llms.txt](https://marginlumen.com/llms.txt) · [agent.json](https://marginlumen.com/.well-known/agent.json) · [openapi.json](https://marginlumen.com/openapi.json))
- **All 5 Public Apify Actors:** [apify.com/0xnut6](https://apify.com/0xnut6) · **Free n8n Templates:** [kentsmallt.github.io/apify-n8n-templates](https://kentsmallt.github.io/apify-n8n-templates/)
- **Related One-Time Pro Kits on Gumroad:** [RivalBrief Pro ($9)](https://nutty230.gumroad.com/l/rivalbrief-pro) · [E-Commerce Profit & CRO Kit ($19)](https://nutty230.gumroad.com/l/ecommerce-profit-cro-kit) · [All kits at nutty230.gumroad.com](https://nutty230.gumroad.com/)
- **Verify Builder Identity:** [GitHub `kentsmallt`](https://github.com/kentsmallt) · [X `@0xnut6`](https://x.com/0xnut6) (Ex-Acer mobile firmware R&D engineer)
