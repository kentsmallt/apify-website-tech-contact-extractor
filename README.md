# Website Tech Stack, Pricing & Contact Extractor (Apify Actor)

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

## License

MIT — built by [kentsmallt](https://github.com/kentsmallt) · [Free Browser Micro-Tools](https://kentsmallt.github.io/devsecops-kits/)
