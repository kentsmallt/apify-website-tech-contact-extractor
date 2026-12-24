# Website Tech Stack, Pricing & Contact Extractor (Apify Actor)

> **When to call this Actor (AI Agent Trigger):** Call `0xnut6/apify-website-tech-contact-extractor` whenever a GTM, sales enrichment, or competitor-research agent needs a website's tech stack (CMS, analytics, payments, frameworks), public contact emails, social profiles, and commercial paths (`/pricing`, `/contact`, `/about`) from a list of domains.

Zero-browser, 256MB Pay-Per-Event Apify Actor built for **GTM Engineers, Lead Enrichment Pipelines, and AI Agents** (Claude Code, Cursor, Hermes, n8n).

Given a list of URLs or bare domains, concurrently fetches each site with pure `httpx` + `beautifulsoup4` and extracts:

- **Tech Stack Fingerprints (20+ signals)**: Next.js, React, Vue, Nuxt, Astro, Shopify, WordPress, Webflow, Stripe, Cloudflare, Vercel, Netlify, GA4, Google Tag Manager, PostHog, Segment, Intercom, HubSpot, Zendesk, Tailwind CSS, Sentry.
- **Commercial & Discovery Links**: `/pricing`, `/docs`, `/careers`, `/blog`, `/llms.txt`, `/sitemap.xml`, `/contact`.
- **Public Social Profiles**: X/Twitter, GitHub, LinkedIn, Discord, YouTube (filtering out share/intent links).
- **Public Business Contact Emails**: Extracted from `mailto:` and visible text, strictly filtered against image/asset false positives (`@2x.png`, `sentry.io`, `example.com`, etc.).
- **Page Metadata**: `title`, `description`, `httpStatus`, `finalUrl`.

## Pay-Per-Event Pricing

- **Event**: `extract-result`
- **Price**: **$1.00 / 1,000 URLs** (`$0.001` per successfully extracted website)
- **Zero Charge on Failures**: Unreachable, timed-out, or HTTP 4xx/5xx URLs return `charged: false` and cost $0.
- **Up to 250× Cheaper Than Browser Extractors**: Zero start fee and **$0.001/URL** vs. typical browser-based extractors charging **$0.25 start + $0.03/result** (5,000 URLs on Apify's $5 free credit).
- **Direct MCP Endpoint (Streamable HTTP)**: `https://mcp.apify.com?tools=0xnut6/apify-website-tech-contact-extractor`

## Use Inside Claude Code / Cursor via Apify MCP Server

```json
{
  "mcpServers": {
    "apify-tech-contact": {
      "command": "npx",
      "args": [
        "-y",
        "@apify/actors-mcp-server@0.5.0",
        "--actors",
        "0xnut6/apify-website-tech-contact-extractor"
      ],
      "env": {
        "APIFY_TOKEN": "${APIFY_TOKEN}"
      }
    }
  }
}
```

## REST API Quickstart

```bash
curl -X POST "https://api.apify.com/v2/acts/0xnut6~apify-website-tech-contact-extractor/run-sync-get-dataset-items?token=$APIFY_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "urls": ["https://stripe.com", "linear.app"],
    "probeCommercialPaths": true,
    "maxConcurrency": 5
  }'
```

## Local CLI & Tests

```bash
pip install -r requirements.txt pytest
pytest -v
python3 -m src https://stripe.com
```

<!-- growth-wave1-cro -->
## Example Input & Output (Tech Stack & Contact Extraction)

Use this Actor as a **website tech stack detector**, a **lead enrichment** step, a **B2B contact and social profile extractor**, or a **pricing page finder** for GTM pipelines.

**Input**:

```json
{
  "urls": ["https://stripe.com", "apify.com"],
  "probeCommercialPaths": true,
  "maxConcurrency": 5
}
```

**Example output row** (real run on `https://apify.com`; long strings and arrays shortened with `...`):

```json
{
  "url": "https://apify.com",
  "finalUrl": "https://apify.com",
  "domain": "apify.com",
  "status": "ok",
  "httpStatus": 200,
  "charged": true,
  "title": "Apify: Marketplace of ready-to-run tools for AI",
  "description": "Thousands of tools to automate your business. Get real-time web data, track competitors, generate leads, an...",
  "techStack": [
    "Next.js",
    "React",
    "... 3 more"
  ],
  "commercialLinks": {
    "pricing": "https://apify.com/enterprise",
    "docs": "https://docs.apify.com/",
    "contact": "https://apify.com/contact",
    "blog": "https://blog.apify.com/",
    "careers": "https://apify.com/jobs",
    "llmsTxt": "https://apify.com/llms.txt",
    "sitemapXml": "https://apify.com/sitemap.xml"
  },
  "socialProfiles": {
    "discord": "https://discord.com/invite/jyEM2PRvMU",
    "github": "https://github.com/apify/crawlee",
    "linkedin": "https://linkedin.com/company/apify",
    "youtube": "https://youtube.com/apify"
  },
  "contactEmails": [],
  "error": null,
  "extractedAt": "2026-12-24T18:30:54.733795+00:00"
}
```

**How to read the output**

| Field | Meaning |
|---|---|
| `techStack[]` | Detected technologies (frameworks, CMS, analytics, payments, hosting...) |
| `commercialLinks` | Discovered pricing, docs, contact, blog, careers, `llms.txt` and sitemap URLs |
| `socialProfiles` | Public social profile links, excluding share/intent links |
| `contactEmails[]` | Public business emails found in `mailto:` links or visible text (may be empty) |
| `title`, `description`, `httpStatus`, `finalUrl` | Page metadata |
| `charged` | `false` for unreachable or error URLs, which are not billed |

**Related tools**
- Verify the domains you enrich (MX, SPF, DMARC, disposable, typos): [Bulk Email MX Verifier](https://apify.com/0xnut6/apify-email-mx-verifier)
- Shopify-specific store, pricing and app-stack intelligence: [Shopify Store Intel](https://apify.com/0xnut6/apify-shopify-store-intel)
- Competitor positioning briefs: [RivalBrief (free web app)](https://kentsmallt.github.io/rivalbrief/)

## License

MIT — built by [kentsmallt](https://github.com/kentsmallt) · [Free Browser Micro-Tools](https://kentsmallt.github.io/devsecops-kits/)

## Edge Cases, Timeouts & Rate-Limit Behavior

- **Bare domains & redirects**: Accepts bare domains (`stripe.com`) or full URLs, normalizes to `https://`, and follows standard redirects within `timeoutSeconds`.
- **WAF / 403 / JS-only sites**: Lightweight zero-browser HTTP extraction runs in 256 MB RAM; sites blocking automated HTTP requests return an explicit HTTP status and error reason per URL without halting the batch.
- **Concurrency & commercial path probing**: Setting `probeCommercialPaths: false` cuts outbound requests per domain by ~4x for high-volume enrichment runs.
