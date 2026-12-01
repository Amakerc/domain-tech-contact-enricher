# Website Tech Stack, Emails & Contacts Enricher (BuiltWith Alt)

**6-in-1 B2B Domain Intelligence without proxies, without browser crashes, and 60% cheaper than legacy Wappalyzer / BuiltWith scrapers.**

Pass 1 to 1,000 company domains and enrich every target in ~2 seconds with **110+ modern tech stack signatures (including 2026 AI/MCP & MoR payment stacks)**, **verified public business emails & social profiles**, **Cloudflare DNS-over-HTTPS infrastructure signals (MX email provider, SPF, DMARC, hidden TXT SaaS verifications)**, **TLS/SSL expiry**, **B2B pricing & hiring ATS buying triggers**, and an **AI Search Readiness (`/llms.txt`) outreach teaser**.

Built for **B2B sales teams, Clay/n8n/Make lead enrichment workflows, SEO/GEO agencies, and AI agents via Apify MCP**.

---

## Why Teams Switch to This BuiltWith / Wappalyzer Alternative

| Capability | Typical Single-Purpose Scrapers (`$0.06–$0.10`/domain) | This 6-in-1 Enricher (**`$0.025–$0.040`/domain**) |
| :--- | :---: | :---: |
| **110+ Modern Tech Stack Signatures** (Next.js, Astro, Tailwind, Stripe, Polar.sh, Creem.io, PostHog, Mintlify, MCP/AI SDKs) | Usually outdated or HTML-only | ✅ Headers + HTML + Hidden DNS TXT SaaS |
| **Verified Public Business Emails + Role Classification** (`sales`, `support`, `general`, `hiring`, `security`) | Separate `$0.063`/email Actor | ✅ Homepage + `/contact` `/about` `/pricing` with zero-noise filtering |
| **Official Social & Developer Profiles** (LinkedIn, X/Twitter, GitHub, Discord, YouTube, Instagram, TikTok) | Often missing or picks share links | ✅ Normalized from `<a>` + Schema.org `sameAs` |
| **DNS / Email Provider & Security Health** (Google Workspace vs. Microsoft 365 vs. Cloudflare MX, SPF, DMARC, SSL days remaining) | Requires extra WHOIS/DNS Actor | ✅ Built-in via Cloudflare DoH + stdlib TLS |
| **B2B Buying Signals** (Pricing URL & price hints, Self-serve vs. Book-a-Demo, Hiring ATS: Ashby/Greenhouse/Lever) | Not included | ✅ Included |
| **AI Search Readiness Teaser** (`/llms.txt` + JSON-LD count for agency GEO outreach) | Not included | ✅ Included at $0 extra |

---

## Transparent Pay-Per-Event (PPE) Pricing

Zero proxy surcharges, zero browser memory overhead, and **honest billing**: completely unreachable domains with no HTTP or DNS data are **never charged**.

| Event (`event_name`) | Price (USD) | When Charged |
| :--- | :---: | :--- |
| `apify-actor-start` | **`$0.0001`** | Once per Actor startup |
| `domain-enriched` | **`$0.025`** | Per successfully enriched domain (Tech Stack + Homepage Contacts + Socials + Buying Signals + AI Teaser) |
| `deep-contact-page` | **`$0.005`** | Optional: per additional high-signal subpage crawled (`/contact`, `/about`, `/pricing`, `/careers`) |
| `dns-ssl-security-check` | **`$0.005`** | Optional: per domain when `includeDnsAndSsl: true` (MX provider, SPF/DMARC, TXT SaaS, TLS cert expiry) |

> **Cost Example:** Enriching **1,000 B2B domains** with homepage + 2 subpages + full DNS/SSL check costs **$40.00 total (`$0.040/domain`)** — **60% cheaper** than `$0.10/domain` Wappalyzer alternatives while delivering 6x more actionable fields!

---

## Input Example

```json
{
  "domains": [
    "polar.sh",
    "apify.com",
    "hengfudev.xyz"
  ],
  "maxSubpagesPerDomain": 2,
  "includeDnsAndSsl": true,
  "includeAiReadinessTeaser": true,
  "maxConcurrency": 8,
  "timeoutSecs": 12
}
```

---

## Output Example (Dataset JSON)

```json
{
  "domain": "hengfudev.xyz",
  "url": "https://hengfudev.xyz/",
  "enrichedAt": "2026-12-01T17:25:00Z",
  "status": "ok",
  "httpStatus": 200,
  "responseTimeMs": 284,
  "company": {
    "name": "AgentGuard CLI",
    "tagline": "Zero-dependency Python 3.10+ CLI that audits MCP configs, leaked AI API keys, runaway LLM loops, and prompt token bloat in under 1 second.",
    "language": "en",
    "faviconUrl": "https://hengfudev.xyz/favicon.ico"
  },
  "techStack": {
    "totalDetected": 5,
    "all": ["Creem.io", "GitHub Pages", "Cloudflare", "Model Context Protocol (MCP)", "Cloudflare Email Routing"],
    "byCategory": {
      "frontendCms": [],
      "paymentsMor": ["Creem.io"],
      "analyticsMarketing": [],
      "crmSupport": [],
      "hostingCdn": ["GitHub Pages", "Cloudflare"],
      "docsAi": ["Model Context Protocol (MCP)"],
      "dnsVerifiedSaas": ["Cloudflare Email Routing"]
    }
  },
  "contacts": {
    "emails": [
      {
        "email": "haruka7533@gmail.com",
        "role": "other",
        "sourceUrl": "https://hengfudev.xyz/",
        "domainMatchesSite": false
      }
    ],
    "primaryEmail": "haruka7533@gmail.com",
    "phones": [],
    "contactPageUrl": null
  },
  "socials": {
    "linkedin": null,
    "twitter": null,
    "github": null,
    "youtube": null,
    "discord": null,
    "instagram": null,
    "facebook": null,
    "tiktok": null
  },
  "infrastructure": {
    "emailProvider": "Cloudflare Email Routing",
    "mxRecords": ["route1.mx.cloudflare.net", "route2.mx.cloudflare.net"],
    "hasSpf": true,
    "dmarcPolicy": "none",
    "sslValid": true,
    "sslIssuer": "Google Trust Services",
    "sslDaysRemaining": 82,
    "securityHeadersCount": 2
  },
  "buyingSignals": {
    "pricingPageUrl": null,
    "detectedPricingHints": ["$49", "$19", "$99"],
    "hasSelfServeSignup": true,
    "hasBookDemoCta": false,
    "careersPageUrl": null,
    "detectedAts": null,
    "docsUrl": null,
    "changelogUrl": null,
    "privacyPolicyUrl": "https://hengfudev.xyz/privacy.html"
  },
  "aiReadinessTeaser": {
    "hasLlmsTxt": true,
    "jsonLdCount": 1,
    "geoOutreachOpportunity": false,
    "deepAuditActor": "outstanding_people_bgp/geo-ai-readiness-auditor",
    "deepAuditUrl": "https://apify.com/outstanding_people_bgp/geo-ai-readiness-auditor"
  },
  "subpagesCrawled": ["https://hengfudev.xyz/privacy.html"],
  "error": null
}
```

---

## Pro Agency Workflow: Automated B2B GEO Outreach Pipeline (n8n / Clay / MCP)

Pair this Actor with our companion **[GEO & AI Search Readiness Auditor](https://apify.com/outstanding_people_bgp/geo-ai-readiness-auditor)** to turn raw domain lists into high-reply B2B consulting leads:

1. **Step 1 (Enrich & Qualify)**: Run **Website Tech Stack, Emails & Contacts Enricher** on 500 target SaaS domains. Filter for companies using `Stripe`/`Next.js`, running `Google Workspace`, having a verified `primaryEmail`, and flagging `aiReadinessTeaser.geoOutreachOpportunity: true` (missing `/llms.txt` or JSON-LD).
2. **Step 2 (Generate Personalized Audit Hook)**: Pipe those qualified domains into **[outstanding_people_bgp/geo-ai-readiness-auditor](https://apify.com/outstanding_people_bgp/geo-ai-readiness-auditor)** to produce a 0–100 GEO score, 12-AI-crawler `robots.txt` check, and a ready-to-deploy `llms.txt` draft.
3. **Step 3 (Outreach)**: Send a hyper-relevant cold email attaching their exact GEO score and custom `llms.txt` draft.

### Use via Apify MCP (`mcp.apify.com`)

```json
{
  "mcpServers": {
    "apify-domain-enricher": {
      "url": "https://mcp.apify.com?actors=outstanding_people_bgp/domain-tech-contact-enricher",
      "headers": {
        "Authorization": "Bearer YOUR_APIFY_TOKEN"
      }
    }
  }
}
```

---

## Ecosystem & Support

- **Deep GEO & `llms.txt` Audits (Actor #1)**: [GEO & AI Search Readiness Auditor on Apify](https://apify.com/outstanding_people_bgp/geo-ai-readiness-auditor)
- **Auditing AI/MCP Repositories Locally**: [AgentGuard CLI](https://hengfudev.xyz) (open-source MIT core, zero dependencies)
- **Support, custom signatures, or volume inquiries**: [support@hengfudev.xyz](mailto:support@hengfudev.xyz)
