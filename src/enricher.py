"""Core 6-in-1 B2B Domain Tech Stack, Contacts, DNS/SSL & Buying Signals Enricher.

Zero mandatory third-party dependencies:
  - Uses `httpx` automatically when installed (Apify Docker) for HTTP/2 speed.
  - Falls back cleanly to Python 3.10+ stdlib (`urllib.request`, `html.parser`, `ssl`, `socket`)
    for zero-dependency local CLI usage and deterministic offline unit testing.

Quick CLI test:
    python -m src.enricher https://hengfudev.xyz
"""

from __future__ import annotations

import dataclasses
import datetime
import gzip
import html as html_lib
import json
import re
import socket
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zlib
from html.parser import HTMLParser
from typing import Any, Callable, Dict, List, Optional, Tuple

try:
    import httpx  # type: ignore[import-not-found]
except Exception:  # noqa: BLE001
    httpx = None  # type: ignore[assignment]

DEFAULT_USER_AGENT = "SelfLoop-Domain-Enricher/1.0 (+https://apify.com)"
GEO_AUDITOR_ACTOR_SLUG = "outstanding_people_bgp/geo-ai-readiness-auditor"
GEO_AUDITOR_ACTOR_URL = "https://apify.com/outstanding_people_bgp/geo-ai-readiness-auditor"


@dataclasses.dataclass
class HttpResp:
    url: str
    final_url: str
    status: int
    headers: Dict[str, str]
    text: str
    ttfb_ms: int
    error: Optional[str] = None


HttpFetchFn = Callable[[str, int, str, Optional[Dict[str, str]]], HttpResp]
SslCheckFn = Callable[[str, int], Dict[str, Any]]

# ---------------------------------------------------------------------------
# 100+ Modern Tech Stack Signature Database (7 Categories)
# Tuple: (Tech Name, Category Key, Header Matchers [(hdr, regex)], HTML/Asset Regex)
# ---------------------------------------------------------------------------

TECH_SIGNATURES: List[Tuple[str, str, List[Tuple[str, str]], Optional[str]]] = [
    # --- Frontend & CMS (35) ---
    ("Next.js", "frontendCms", [("x-powered-by", r"next\.js")], r"/_next/static/|__NEXT_DATA__"),
    ("Nuxt.js", "frontendCms", [("x-powered-by", r"nuxt")], r"/_nuxt/|window\.__NUXT__"),
    ("Astro", "frontendCms", [], r"astro-island|name=[\"']generator[\"'][^>]*Astro"),
    ("React", "frontendCms", [], r"data-reactroot|react-dom(?:\.production)?\.js|__REACT_DEVTOOLS"),
    ("Vue.js", "frontendCms", [], r"data-v-[0-9a-f]{6,}|vue(?:\.runtime)?(?:\.min)?\.js"),
    ("SvelteKit", "frontendCms", [], r"/_app/immutable/|__sveltekit"),
    ("Angular", "frontendCms", [], r"ng-version=[\"']\d|angular(?:\.min)?\.js"),
    ("Remix", "frontendCms", [], r"window\.__remixContext"),
    ("Gatsby", "frontendCms", [], r"___gatsby|generator[\"'][^>]*Gatsby"),
    ("SolidJS", "frontendCms", [], r"_\$HY|solid-js"),
    ("Alpine.js", "frontendCms", [], r"x-data=|alpinejs"),
    ("HTMX", "frontendCms", [], r"hx-get=|hx-post=|htmx\.min\.js"),
    ("jQuery", "frontendCms", [], r"jquery(?:-\d[\d\.]*)?(?:\.min)?\.js"),
    ("Tailwind CSS", "frontendCms", [], r"tailwindcss|--tw-ring-|--tw-translate-"),
    ("Bootstrap", "frontendCms", [], r"bootstrap(?:\.bundle)?(?:\.min)?\.(?:css|js)"),
    ("Material UI", "frontendCms", [], r"MuiButton|MuiTypography|@mui/"),
    ("Chakra UI", "frontendCms", [], r"chakra-ui|css-chakra"),
    ("Radix UI", "frontendCms", [], r"data-radix-"),
    ("WordPress", "frontendCms", [("x-pingback", r"xmlrpc\.php")], r"/wp-content/|/wp-includes/|generator[\"'][^>]*WordPress"),
    ("WooCommerce", "frontendCms", [], r"woocommerce|wc-blocks"),
    ("Shopify", "frontendCms", [("x-shopify-stage", r".+"), ("x-sorting-hat-shopid", r".+")], r"cdn\.shopify\.com|Shopify\.theme"),
    ("Webflow", "frontendCms", [], r"assets(?:-global)?\.website-files\.com|data-wf-site|generator[\"'][^>]*Webflow"),
    ("Framer", "frontendCms", [("x-framer-ssr", r".+")], r"framerusercontent\.com|generator[\"'][^>]*Framer"),
    ("Wix", "frontendCms", [("x-wix-request-id", r".+")], r"static\.wixstatic\.com|X-Wix-"),
    ("Squarespace", "frontendCms", [], r"static1\.squarespace\.com|Squarespace\.Constants"),
    ("Ghost", "frontendCms", [("x-powered-by", r"ghost")], r"generator[\"'][^>]*Ghost|/ghost/api/"),
    ("Drupal", "frontendCms", [("x-generator", r"drupal")], r"Drupal\.settings|/sites/default/files/"),
    ("HubSpot CMS", "frontendCms", [("x-hs-content-group-id", r".+")], r"hs-sites\.com|hubspot\.net/hubfs"),
    ("Contentful", "frontendCms", [], r"images\.ctfassets\.net|cdn\.contentful\.com"),
    ("Sanity", "frontendCms", [], r"cdn\.sanity\.io"),
    ("Strapi", "frontendCms", [("x-powered-by", r"strapi")], r"/uploads/.*strapi"),
    ("Prismic", "frontendCms", [], r"images\.prismic\.io|static\.cdn\.prismic\.io"),
    ("Hugo", "frontendCms", [], r"generator[\"'][^>]*Hugo"),
    ("Jekyll", "frontendCms", [], r"generator[\"'][^>]*Jekyll"),
    ("Eleventy", "frontendCms", [], r"generator[\"'][^>]*Eleventy"),

    # --- Payments & 2026 MoR (14) ---
    ("Stripe", "paymentsMor", [], r"js\.stripe\.com|checkout\.stripe\.com|buy\.stripe\.com"),
    ("Polar.sh", "paymentsMor", [], r"buy\.polar\.sh|polar\.sh/checkout|@polar-sh"),
    ("Creem.io", "paymentsMor", [], r"creem\.io/product/|creem\.io/checkout"),
    ("Paddle", "paymentsMor", [], r"cdn\.paddle\.com|paddle\.js|checkout\.paddle\.com"),
    ("Lemon Squeezy", "paymentsMor", [], r"assets\.lemonsqueezy\.com|lemonsqueezy\.com/checkout"),
    ("Gumroad", "paymentsMor", [], r"gumroad\.com/js/gumroad|gumroad\.com/l/"),
    ("PayPal", "paymentsMor", [], r"paypal\.com/sdk/js|paypalobjects\.com"),
    ("Braintree", "paymentsMor", [], r"js\.braintreegateway\.com"),
    ("Chargebee", "paymentsMor", [], r"js\.chargebee\.com"),
    ("Recurly", "paymentsMor", [], r"js\.recurly\.com"),
    ("Adyen", "paymentsMor", [], r"checkoutshopper-(?:live|test)\.adyen\.com"),
    ("Square", "paymentsMor", [], r"web\.squarecdn\.com|squareup\.com/payments"),
    ("Razorpay", "paymentsMor", [], r"checkout\.razorpay\.com"),
    ("Klarna", "paymentsMor", [], r"x\.klarnacdn\.net"),

    # --- Analytics & Marketing (18) ---
    ("Google Analytics 4", "analyticsMarketing", [], r"googletagmanager\.com/gtag/js|gtag\(['\"]config['\"],\s*['\"]G-"),
    ("Google Tag Manager", "analyticsMarketing", [], r"googletagmanager\.com/gtm\.js|GTM-[A-Z0-9]+"),
    ("PostHog", "analyticsMarketing", [], r"app\.posthog\.com|us\.i\.posthog\.com|eu\.i\.posthog\.com|posthog\.init"),
    ("Plausible", "analyticsMarketing", [], r"plausible\.io/js/"),
    ("Fathom Analytics", "analyticsMarketing", [], r"cdn\.usefathom\.com"),
    ("Umami", "analyticsMarketing", [], r"umami\.is/script\.js|data-website-id=[\"'][0-9a-f\-]{36}"),
    ("Mixpanel", "analyticsMarketing", [], r"cdn\.mxpnl\.com|mixpanel\.init"),
    ("Segment", "analyticsMarketing", [], r"cdn\.segment\.com/analytics\.js"),
    ("Amplitude", "analyticsMarketing", [], r"cdn\.amplitude\.com|amplitude\.getInstance"),
    ("Heap", "analyticsMarketing", [], r"cdn\.heapanalytics\.com"),
    ("Hotjar", "analyticsMarketing", [], r"static\.hotjar\.com"),
    ("Microsoft Clarity", "analyticsMarketing", [], r"clarity\.ms/tag/"),
    ("FullStory", "analyticsMarketing", [], r"edge\.fullstory\.com"),
    ("Meta Pixel", "analyticsMarketing", [], r"connect\.facebook\.net/.*/fbevents\.js|fbq\(['\"]init['\"]"),
    ("LinkedIn Insight Tag", "analyticsMarketing", [], r"snap\.licdn\.com/li\.lms-analytics"),
    ("TikTok Pixel", "analyticsMarketing", [], r"analytics\.tiktok\.com/i18n/pixel"),
    ("Sentry", "analyticsMarketing", [], r"browser\.sentry-cdn\.com|sentry\.io/api/|Sentry\.init"),
    ("Datadog RUM", "analyticsMarketing", [], r"datadoghq-browser-agent\.com|DD_RUM"),

    # --- CRM, Support & Scheduling (14) ---
    ("HubSpot", "crmSupport", [], r"js\.hs-scripts\.com|js\.hsforms\.net|js\.usemessages\.com"),
    ("Intercom", "crmSupport", [], r"widget\.intercom\.io|intercomSettings"),
    ("Crisp", "crmSupport", [], r"client\.crisp\.chat|\$crisp"),
    ("Zendesk", "crmSupport", [], r"static\.zdassets\.com|zendesk\.com/embeddable"),
    ("Freshdesk", "crmSupport", [], r"widget\.freshworks\.com|freshdesk\.com"),
    ("Drift", "crmSupport", [], r"js\.driftt\.com"),
    ("Tawk.to", "crmSupport", [], r"embed\.tawk\.to"),
    ("LiveChat", "crmSupport", [], r"cdn\.livechatinc\.com"),
    ("Plain", "crmSupport", [], r"chat\.cdn-plain\.com"),
    ("Calendly", "crmSupport", [], r"assets\.calendly\.com|calendly\.com/"),
    ("Cal.com", "crmSupport", [], r"app\.cal\.com/embed|cal\.com/"),
    ("Typeform", "crmSupport", [], r"embed\.typeform\.com"),
    ("Tally", "crmSupport", [], r"tally\.so/widgets/embed\.js"),
    ("Salesforce", "crmSupport", [], r"force\.com/embeddedservice|pardot\.com"),

    # --- Hosting & CDN (17) ---
    ("Cloudflare", "hostingCdn", [("server", r"cloudflare"), ("cf-ray", r".+")], r"challenges\.cloudflare\.com|cloudflareinsights\.com"),
    ("Vercel", "hostingCdn", [("server", r"vercel"), ("x-vercel-id", r".+")], r"vercel-insights\.com|_vercel/insights"),
    ("Netlify", "hostingCdn", [("server", r"netlify"), ("x-nf-request-id", r".+")], None),
    ("GitHub Pages", "hostingCdn", [("server", r"github\.com"), ("x-github-request-id", r".+")], None),
    ("AWS CloudFront", "hostingCdn", [("via", r"cloudfront"), ("x-amz-cf-id", r".+")], r"cloudfront\.net"),
    ("AWS S3", "hostingCdn", [("server", r"amazons3")], r"s3(?:[\.-][a-z0-9-]+)?\.amazonaws\.com"),
    ("Fastly", "hostingCdn", [("x-served-by", r"cache-"), ("x-fastly-request-id", r".+")], None),
    ("Akamai", "hostingCdn", [("server", r"akamaighost"), ("x-akamai-transformed", r".+")], None),
    ("Render", "hostingCdn", [("x-render-origin-server", r".+")], None),
    ("Railway", "hostingCdn", [("server", r"railway")], None),
    ("Fly.io", "hostingCdn", [("server", r"fly/"), ("fly-request-id", r".+")], None),
    ("DigitalOcean", "hostingCdn", [("server", r"digitalocean")], r"digitaloceanspaces\.com"),
    ("Heroku", "hostingCdn", [("via", r"vegur")], None),
    ("Firebase Hosting", "hostingCdn", [], r"firebaseapp\.com|gstatic\.com/firebasejs"),
    ("BunnyCDN", "hostingCdn", [("server", r"bunnycdn")], r"\.b-cdn\.net"),
    ("Nginx", "hostingCdn", [("server", r"nginx")], None),
    ("Apache", "hostingCdn", [("server", r"apache")], None),

    # --- Docs & 2026 AI Stack (15) ---
    ("Mintlify", "docsAi", [], r"mintlify\.com|mintcdn\.com"),
    ("ReadMe", "docsAi", [], r"cdn\.readme\.io|readme\.com"),
    ("Docusaurus", "docsAi", [], r"generator[\"'][^>]*Docusaurus|docusaurus"),
    ("GitBook", "docsAi", [], r"gitbook\.io|gitbook-x"),
    ("Fumadocs", "docsAi", [], r"fumadocs"),
    ("VitePress", "docsAi", [], r"generator[\"'][^>]*VitePress"),
    ("MkDocs", "docsAi", [], r"mkdocs-material|generator[\"'][^>]*mkdocs"),
    ("Sphinx", "docsAi", [], r"generator[\"'][^>]*Sphinx|_static/sphinx"),
    ("Algolia DocSearch", "docsAi", [], r"algolianet\.com|docsearch\.js|algoliasearch"),
    ("OpenAI Integration", "docsAi", [], r"api\.openai\.com|platform\.openai\.com|openai-sdk"),
    ("Anthropic Claude", "docsAi", [], r"api\.anthropic\.com|claude\.ai/"),
    ("Vercel AI SDK", "docsAi", [], r"sdk\.vercel\.ai|@ai-sdk/"),
    ("LangChain", "docsAi", [], r"langchain\.com|smith\.langchain\.com"),
    ("Model Context Protocol (MCP)", "docsAi", [], r"modelcontextprotocol|mcpServers|mcp\.json"),
    ("Swagger / OpenAPI", "docsAi", [], r"swagger-ui|redoc\.standalone\.js|openapi\.json"),
]

# Hiring ATS signatures (URL or HTML match)
ATS_SIGNATURES: List[Tuple[str, str]] = [
    ("Greenhouse", r"boards\.greenhouse\.io|job-boards\.greenhouse\.io"),
    ("Lever", r"jobs\.lever\.co"),
    ("Ashby", r"jobs\.ashbyhq\.com"),
    ("Workable", r"apply\.workable\.com"),
    ("Breezy", r"\.breezy\.hr"),
    ("SmartRecruiters", r"jobs\.smartrecruiters\.com"),
    ("BambooHR", r"\.bamboohr\.com/careers"),
    ("Recruitee", r"\.recruitee\.com"),
    ("Rippling", r"ats\.rippling\.com"),
    ("Workday", r"myworkdayjobs\.com"),
]

# Email noise / false positive filters
IGNORED_EMAIL_DOMAINS = {
    "example.com",
    "example.org",
    "example.net",
    "domain.com",
    "yourdomain.com",
    "yoursite.com",
    "company.com",
    "test.com",
    "localhost",
    "sentry.io",
    "sentry-next.wixpress.com",
    "wixpress.com",
    "w3.org",
    "schema.org",
    "googleapis.com",
    "cloudfront.net",
}

IGNORED_EMAIL_EXTS = (".png", ".jpg", ".jpeg", ".gif", ".svg", ".webp", ".ico", ".css", ".js", ".woff", ".woff2")

ROLE_KEYWORDS: List[Tuple[str, Tuple[str, ...]]] = [
    ("sales", ("sales", "enterprise", "bizdev", "partners", "partnerships", "revenue", "demo")),
    ("support", ("support", "help", "care", "service", "cs", "success", "billing")),
    ("security", ("security", "sec", "abuse", "privacy", "dpo", "trust")),
    ("press", ("press", "media", "pr", "news", "marketing")),
    ("hiring", ("jobs", "careers", "hr", "talent", "recruiting", "people")),
    ("legal", ("legal", "compliance", "dmca", "terms")),
    ("general", ("hello", "hi", "info", "contact", "team", "hey", "office", "admin", "founders", "founder")),
]

SECURITY_HEADERS = (
    "strict-transport-security",
    "content-security-policy",
    "x-frame-options",
    "x-content-type-options",
    "referrer-policy",
    "permissions-policy",
)


def utc_now_iso() -> str:
    return datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def normalize_domain_and_url(raw: str) -> Tuple[str, str]:
    cleaned = (raw or "").strip()
    if not cleaned:
        return "", ""
    if not re.match(r"^https?://", cleaned, re.IGNORECASE):
        cleaned = "https://" + cleaned
    parsed = urllib.parse.urlsplit(cleaned)
    scheme = parsed.scheme.lower()
    netloc = parsed.netloc.lower()
    path = parsed.path or "/"
    url = urllib.parse.urlunsplit((scheme, netloc, path, parsed.query, ""))
    host = netloc.split(":")[0]
    domain = host[4:] if host.startswith("www.") else host
    return domain, url


def extract_origin(url: str) -> str:
    parsed = urllib.parse.urlsplit(url)
    return f"{parsed.scheme}://{parsed.netloc}"


def _decode_body(raw: bytes, headers: Dict[str, str]) -> str:
    enc = headers.get("content-encoding", "").lower()
    data = raw
    try:
        if "gzip" in enc:
            data = gzip.decompress(raw)
        elif "deflate" in enc:
            data = zlib.decompress(raw)
    except Exception:  # noqa: BLE001
        data = raw
    ct = headers.get("content-type", "")
    m = re.search(r"charset=([A-Za-z0-9_\-]+)", ct, re.IGNORECASE)
    charset = m.group(1) if m else "utf-8"
    try:
        return data.decode(charset, errors="replace")
    except LookupError:
        return data.decode("utf-8", errors="replace")


def default_http_fetch(
    url: str,
    timeout_secs: int = 12,
    user_agent: str = DEFAULT_USER_AGENT,
    extra_headers: Optional[Dict[str, str]] = None,
) -> HttpResp:
    req_headers = {
        "User-Agent": user_agent,
        "Accept": "text/html,application/xhtml+xml,application/json;q=0.9,text/plain;q=0.8,*/*;q=0.5",
        "Accept-Encoding": "gzip, deflate",
        "Accept-Language": "en-US,en;q=0.9",
    }
    if extra_headers:
        req_headers.update(extra_headers)
    t0 = time.perf_counter()

    if httpx is not None:
        try:
            with httpx.Client(follow_redirects=True, timeout=float(timeout_secs)) as client:
                r = client.get(url, headers=req_headers)
            ttfb_ms = int(round((time.perf_counter() - t0) * 1000))
            return HttpResp(
                url=url,
                final_url=str(r.url),
                status=int(r.status_code),
                headers={k.lower(): v for k, v in r.headers.items()},
                text=r.text,
                ttfb_ms=ttfb_ms,
                error=None,
            )
        except Exception as exc:  # noqa: BLE001
            ttfb_ms = int(round((time.perf_counter() - t0) * 1000))
            return HttpResp(url=url, final_url=url, status=0, headers={}, text="", ttfb_ms=ttfb_ms, error=f"{type(exc).__name__}: {exc}")

    req = urllib.request.Request(url, headers=req_headers, method="GET")
    ctx = ssl.create_default_context()
    try:
        with urllib.request.urlopen(req, timeout=float(timeout_secs), context=ctx) as resp:
            raw = resp.read(2_000_000)
            ttfb_ms = int(round((time.perf_counter() - t0) * 1000))
            hdrs = {k.lower(): v for k, v in resp.headers.items()}
            return HttpResp(
                url=url,
                final_url=resp.geturl(),
                status=int(getattr(resp, "status", 200)),
                headers=hdrs,
                text=_decode_body(raw, hdrs),
                ttfb_ms=ttfb_ms,
                error=None,
            )
    except urllib.error.HTTPError as exc:
        ttfb_ms = int(round((time.perf_counter() - t0) * 1000))
        hdrs = {k.lower(): v for k, v in (exc.headers.items() if exc.headers else [])}
        try:
            raw = exc.read(300_000)
        except Exception:  # noqa: BLE001
            raw = b""
        return HttpResp(
            url=url,
            final_url=exc.geturl() or url,
            status=int(exc.code),
            headers=hdrs,
            text=_decode_body(raw, hdrs),
            ttfb_ms=ttfb_ms,
            error=f"HTTP {exc.code}: {exc.reason}",
        )
    except Exception as exc:  # noqa: BLE001
        ttfb_ms = int(round((time.perf_counter() - t0) * 1000))
        return HttpResp(url=url, final_url=url, status=0, headers={}, text="", ttfb_ms=ttfb_ms, error=f"{type(exc).__name__}: {exc}")


# ---------------------------------------------------------------------------
# HTML Extractor (Metadata, Links, Mailto/Tel, JSON-LD, Visible Text)
# ---------------------------------------------------------------------------

class EnrichHtmlParser(HTMLParser):
    SKIP_TEXT_TAGS = {"script", "style", "noscript", "svg", "template"}

    def __init__(self, base_url: str) -> None:
        super().__init__(convert_charrefs=True)
        self.base_url = base_url
        self.title: str = ""
        self.meta_description: str = ""
        self.og_site_name: str = ""
        self.html_lang: str = ""
        self.favicon_url: str = ""
        self.links: List[Dict[str, str]] = []
        self.mailto_emails: List[str] = []
        self.tel_phones: List[str] = []
        self.json_ld_blocks: List[str] = []
        self.visible_chunks: List[str] = []

        self._in_title = False
        self._in_json_ld = False
        self._json_buf: List[str] = []
        self._in_anchor_href: Optional[str] = None
        self._anchor_buf: List[str] = []
        self._skip_depth = 0

    def handle_starttag(self, tag: str, attrs: List[Tuple[str, Optional[str]]]) -> None:
        t = tag.lower()
        amap = {k.lower(): (v or "") for k, v in attrs}

        if t == "html" and amap.get("lang"):
            self.html_lang = amap["lang"].strip()
        elif t == "title":
            self._in_title = True
        elif t == "meta":
            name = amap.get("name", "").lower().strip()
            prop = amap.get("property", "").lower().strip()
            content = amap.get("content", "").strip()
            if name == "description" and content and not self.meta_description:
                self.meta_description = content
            elif prop == "og:site_name" and content and not self.og_site_name:
                self.og_site_name = content
        elif t == "link":
            rel = amap.get("rel", "").lower()
            href = amap.get("href", "").strip()
            if "icon" in rel and href and not self.favicon_url:
                self.favicon_url = urllib.parse.urljoin(self.base_url, href)
        elif t == "script":
            if "ld+json" in amap.get("type", "").lower():
                self._in_json_ld = True
                self._json_buf = []
            self._skip_depth += 1
            return
        elif t in self.SKIP_TEXT_TAGS:
            self._skip_depth += 1
            return
        elif t == "a":
            href = amap.get("href", "").strip()
            low = href.lower()
            if low.startswith("mailto:"):
                addr = href[7:].split("?", 1)[0].strip()
                if addr:
                    self.mailto_emails.append(addr)
            elif low.startswith("tel:"):
                ph = href[4:].strip()
                if ph:
                    self.tel_phones.append(ph)
            elif href and not low.startswith(("#", "javascript:")):
                self._in_anchor_href = urllib.parse.urljoin(self.base_url, href)
                self._anchor_buf = []

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t == "title":
            self._in_title = False
        elif t == "script":
            if self._in_json_ld:
                raw = "".join(self._json_buf).strip()
                if raw:
                    self.json_ld_blocks.append(raw)
                self._in_json_ld = False
                self._json_buf = []
            self._skip_depth = max(0, self._skip_depth - 1)
        elif t in self.SKIP_TEXT_TAGS:
            self._skip_depth = max(0, self._skip_depth - 1)
        elif t == "a" and self._in_anchor_href is not None:
            txt = re.sub(r"\s+", " ", "".join(self._anchor_buf)).strip()
            self.links.append({"url": self._in_anchor_href, "text": txt})
            self._in_anchor_href = None
            self._anchor_buf = []

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self.title += data
        if self._in_json_ld:
            self._json_buf.append(data)
            return
        if self._skip_depth == 0:
            s = re.sub(r"\s+", " ", data).strip()
            if s:
                self.visible_chunks.append(s)
            if self._in_anchor_href is not None:
                self._anchor_buf.append(data)

    def get_visible_text(self) -> str:
        return re.sub(r"\s+", " ", " ".join(self.visible_chunks)).strip()


# ---------------------------------------------------------------------------
# Tech Stack Detection
# ---------------------------------------------------------------------------

def detect_tech_stack(
    headers: Dict[str, str],
    html_text: str,
    dns_saas: Optional[List[str]] = None,
) -> Dict[str, Any]:
    by_category: Dict[str, List[str]] = {
        "frontendCms": [],
        "paymentsMor": [],
        "analyticsMarketing": [],
        "crmSupport": [],
        "hostingCdn": [],
        "docsAi": [],
        "dnsVerifiedSaas": list(dict.fromkeys(dns_saas or [])),
    }

    norm_headers = {k.lower(): v for k, v in headers.items()}

    for name, cat, hdr_rules, html_pattern in TECH_SIGNATURES:
        matched = False
        for h_key, h_regex in hdr_rules:
            h_val = norm_headers.get(h_key, "")
            if h_val and re.search(h_regex, h_val, re.IGNORECASE):
                matched = True
                break
        if not matched and html_pattern and html_text:
            if re.search(html_pattern, html_text, re.IGNORECASE):
                matched = True
        if matched and name not in by_category[cat]:
            by_category[cat].append(name)

    all_tech: List[str] = []
    for cat_list in by_category.values():
        for item in cat_list:
            if item not in all_tech:
                all_tech.append(item)

    return {
        "totalDetected": len(all_tech),
        "all": all_tech,
        "byCategory": by_category,
    }


# ---------------------------------------------------------------------------
# Emails, Phones & Social Profiles Extraction
# ---------------------------------------------------------------------------

EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+\-]{1,64}@[A-Za-z0-9\-]+(?:\.[A-Za-z0-9\-]+)+\b")


def classify_email_role(email: str) -> str:
    local = email.split("@", 1)[0].lower()
    for role, hints in ROLE_KEYWORDS:
        if any(local == h or local.startswith(h + ".") or local.startswith(h + "-") or local.startswith(h + "_") for h in hints):
            return role
    return "other"


def is_valid_business_email(email: str) -> bool:
    e = email.strip().lower().rstrip(".,;:")
    if "@" not in e or len(e) > 120:
        return False
    local, dom = e.rsplit("@", 1)
    if not local or not dom or "." not in dom:
        return False
    if dom in IGNORED_EMAIL_DOMAINS:
        return False
    if any(e.endswith(ext) for ext in IGNORED_EMAIL_EXTS):
        return False
    if re.fullmatch(r"[0-9a-f]{24,}", local):
        return False
    tld = dom.rsplit(".", 1)[-1]
    if len(tld) < 2 or not tld.isalpha():
        return False
    return True


def extract_emails_from_page(
    mailto_list: List[str],
    visible_text: str,
    source_url: str,
    site_domain: str,
) -> List[Dict[str, Any]]:
    candidates: List[str] = []
    for raw in mailto_list:
        candidates.append(urllib.parse.unquote(raw).strip().lower())
    for m in EMAIL_RE.findall(visible_text or ""):
        candidates.append(m.strip().lower())

    results: List[Dict[str, Any]] = []
    seen = set()
    for addr in candidates:
        if not is_valid_business_email(addr) or addr in seen:
            continue
        seen.add(addr)
        edom = addr.rsplit("@", 1)[-1]
        matches_site = edom == site_domain or edom.endswith("." + site_domain)
        results.append(
            {
                "email": addr,
                "role": classify_email_role(addr),
                "sourceUrl": source_url,
                "domainMatchesSite": matches_site,
            }
        )
    return results


def pick_primary_email(emails: List[Dict[str, Any]]) -> Optional[str]:
    if not emails:
        return None
    role_priority = {"sales": 0, "general": 1, "support": 2, "press": 3, "hiring": 4, "security": 5, "legal": 6, "other": 7}
    ranked = sorted(
        emails,
        key=lambda e: (0 if e["domainMatchesSite"] else 1, role_priority.get(e["role"], 9), len(e["email"])),
    )
    return ranked[0]["email"]


def clean_phones(raw_phones: List[str]) -> List[str]:
    out: List[str] = []
    seen = set()
    for p in raw_phones:
        cleaned = re.sub(r"[^\d+]", "", p)
        digits = re.sub(r"\D", "", cleaned)
        if 8 <= len(digits) <= 15 and cleaned not in seen:
            seen.add(cleaned)
            out.append(cleaned)
    return out[:5]


def extract_socials(links: List[Dict[str, str]], json_ld_blocks: List[str]) -> Dict[str, Optional[str]]:
    socials: Dict[str, Optional[str]] = {
        "linkedin": None,
        "twitter": None,
        "github": None,
        "youtube": None,
        "discord": None,
        "instagram": None,
        "facebook": None,
        "tiktok": None,
    }
    candidate_urls: List[str] = [lnk["url"] for lnk in links if lnk.get("url")]

    for blk in json_ld_blocks:
        try:
            obj = json.loads(html_lib.unescape(blk))
        except Exception:  # noqa: BLE001
            continue
        stack = [obj]
        while stack:
            cur = stack.pop()
            if isinstance(cur, dict):
                same_as = cur.get("sameAs")
                if isinstance(same_as, str):
                    candidate_urls.append(same_as)
                elif isinstance(same_as, list):
                    candidate_urls.extend(str(x) for x in same_as if isinstance(x, str))
                for v in cur.values():
                    if isinstance(v, (dict, list)):
                        stack.append(v)
            elif isinstance(cur, list):
                stack.extend(cur)

    for raw_u in candidate_urls:
        u = raw_u.split("?", 1)[0].split("#", 1)[0].rstrip("/")
        low = u.lower()
        if any(bad in low for bad in ("/intent/", "/share", "/sharer", "status/", "/search?")):
            continue
        if not socials["linkedin"] and "linkedin.com/" in low and ("/company/" in low or "/in/" in low):
            socials["linkedin"] = u
        elif not socials["twitter"] and re.search(r"https?://(?:www\.)?(?:x\.com|twitter\.com)/[A-Za-z0-9_]{2,}$", u, re.I):
            socials["twitter"] = u
        elif not socials["github"] and re.search(r"https?://(?:www\.)?github\.com/[A-Za-z0-9_\-]+(?:/[A-Za-z0-9_\-\.]+)?$", u, re.I):
            socials["github"] = u
        elif not socials["youtube"] and ("youtube.com/@" in low or "youtube.com/c/" in low or "youtube.com/channel/" in low):
            socials["youtube"] = u
        elif not socials["discord"] and ("discord.gg/" in low or "discord.com/invite/" in low):
            socials["discord"] = u
        elif not socials["instagram"] and re.search(r"https?://(?:www\.)?instagram\.com/[A-Za-z0-9_\.]{2,}$", u, re.I):
            socials["instagram"] = u
        elif not socials["facebook"] and re.search(r"https?://(?:www\.)?facebook\.com/[A-Za-z0-9_\.\-]{2,}$", u, re.I):
            socials["facebook"] = u
        elif not socials["tiktok"] and "tiktok.com/@" in low:
            socials["tiktok"] = u

    return socials


# ---------------------------------------------------------------------------
# DNS-over-HTTPS (Cloudflare DoH -> Google DoH fallback) + TLS/SSL Checker
# ---------------------------------------------------------------------------

def _doh_query(domain: str, rtype: str, timeout_secs: int, fetcher: HttpFetchFn) -> List[str]:
    q = urllib.parse.urlencode({"name": domain, "type": rtype})
    endpoints = [
        f"https://cloudflare-dns.com/dns-query?{q}",
        f"https://dns.google/resolve?{q}",
    ]
    for ep in endpoints:
        resp = fetcher(ep, min(timeout_secs, 8), DEFAULT_USER_AGENT, {"Accept": "application/dns-json"})
        if resp.status == 200 and resp.text:
            try:
                data = json.loads(resp.text)
                answers = data.get("Answer") or []
                return [str(a.get("data", "")).strip() for a in answers if a.get("data")]
            except ValueError:
                continue
    return []


def classify_email_provider(mx_records: List[str]) -> Optional[str]:
    joined = " ".join(mx_records).lower()
    if not joined:
        return None
    if any(k in joined for k in ("aspmx.l.google.com", "googlemail.com", "smtp.google.com")):
        return "Google Workspace"
    if "mail.protection.outlook.com" in joined or "outlook.com" in joined:
        return "Microsoft 365"
    if "mx.cloudflare.net" in joined:
        return "Cloudflare Email Routing"
    if "zoho.com" in joined or "zoho.eu" in joined:
        return "Zoho Mail"
    if "protonmail.ch" in joined:
        return "Proton Mail"
    if "messagingengine.com" in joined:
        return "Fastmail"
    if "amazonses.com" in joined:
        return "Amazon SES"
    if "mailgun.org" in joined:
        return "Mailgun"
    if "mimecast.com" in joined:
        return "Mimecast"
    if "pphosted.com" in joined:
        return "Proofpoint"
    if "migadu.com" in joined:
        return "Migadu"
    if "qq.com" in joined:
        return "Tencent Exmail"
    if "larksuite.com" in joined or "feishu.cn" in joined:
        return "Feishu / Lark Mail"
    return "Custom / Self-Hosted"


def extract_dns_verified_saas(mx_provider: Optional[str], txt_records: List[str]) -> Tuple[bool, List[str]]:
    has_spf = False
    saas: List[str] = []
    if mx_provider and mx_provider not in ("Custom / Self-Hosted",):
        saas.append(mx_provider)

    txt_joined = "\n".join(txt_records).lower()
    if "v=spf1" in txt_joined:
        has_spf = True

    txt_rules = [
        ("Google Search Console", "google-site-verification="),
        ("Microsoft 365", "ms=ms"),
        ("Stripe", "stripe-verification="),
        ("Atlassian", "atlassian-domain-verification="),
        ("HubSpot", "hubspot-developer-verification="),
        ("OpenAI", "openai-domain-verification="),
        ("Anthropic", "anthropic-domain-verification="),
        ("Notion", "notion-domain-verification="),
        ("Slack", "slack-domain-verification="),
        ("Linear", "linear-domain-verification="),
        ("Figma", "figma-domain-verification="),
        ("Meta Business", "facebook-domain-verification="),
        ("Apple Business", "apple-domain-verification="),
        ("SendGrid", "include:sendgrid.net"),
        ("Amazon SES", "include:amazonses.com"),
        ("Mailgun", "include:mailgun.org"),
        ("Resend", "include:resend.com"),
        ("Postmark", "include:spf.mtasv.net"),
        ("Brevo", "include:spf.brevo.com"),
        ("Mailchimp", "include:servers.mcsv.net"),
    ]
    for label, marker in txt_rules:
        if marker in txt_joined and label not in saas:
            saas.append(label)

    return has_spf, saas


def default_ssl_check(hostname: str, timeout_secs: int = 8) -> Dict[str, Any]:
    ctx = ssl.create_default_context()
    try:
        with socket.create_connection((hostname, 443), timeout=float(min(timeout_secs, 8))) as sock:
            with ctx.wrap_socket(sock, server_hostname=hostname) as ssock:
                cert = ssock.getpeercert()
        issuer_parts = dict(x[0] for x in cert.get("issuer", ()) if x)
        issuer = issuer_parts.get("organizationName") or issuer_parts.get("commonName") or "Unknown"
        not_after_str = cert.get("notAfter", "")
        days_rem: Optional[int] = None
        expires_iso: Optional[str] = None
        if not_after_str:
            dt = datetime.datetime.strptime(not_after_str, "%b %d %H:%M:%S %Y %Z").replace(tzinfo=datetime.timezone.utc)
            expires_iso = dt.isoformat().replace("+00:00", "Z")
            days_rem = max(0, (dt - datetime.datetime.now(datetime.timezone.utc)).days)
        return {
            "sslValid": True,
            "sslIssuer": issuer,
            "sslExpiresAt": expires_iso,
            "sslDaysRemaining": days_rem,
        }
    except Exception:  # noqa: BLE001
        return {
            "sslValid": False,
            "sslIssuer": None,
            "sslExpiresAt": None,
            "sslDaysRemaining": None,
        }


def inspect_dns_and_ssl(
    domain: str,
    timeout_secs: int,
    fetcher: HttpFetchFn,
    ssl_checker: SslCheckFn,
) -> Tuple[Dict[str, Any], List[str]]:
    mx_raw = _doh_query(domain, "MX", timeout_secs, fetcher)
    # Strip MX priority numbers and trailing dots
    mx_clean: List[str] = []
    for rec in mx_raw:
        parts = rec.split()
        host = (parts[-1] if parts else rec).rstrip(".").lower()
        if host and host not in mx_clean:
            mx_clean.append(host)

    txt_raw = _doh_query(domain, "TXT", timeout_secs, fetcher)
    dmarc_raw = _doh_query(f"_dmarc.{domain}", "TXT", timeout_secs, fetcher)
    dmarc_policy: Optional[str] = None
    for rec in dmarc_raw:
        m = re.search(r"\bp=(none|quarantine|reject)\b", rec, re.IGNORECASE)
        if m:
            dmarc_policy = m.group(1).lower()
            break

    email_provider = classify_email_provider(mx_clean)
    has_spf, dns_saas = extract_dns_verified_saas(email_provider, txt_raw)
    ssl_info = ssl_checker(domain, timeout_secs)

    infra = {
        "emailProvider": email_provider,
        "mxRecords": mx_clean[:6],
        "hasSpf": has_spf,
        "dmarcPolicy": dmarc_policy,
        "sslValid": ssl_info.get("sslValid", False),
        "sslIssuer": ssl_info.get("sslIssuer"),
        "sslExpiresAt": ssl_info.get("sslExpiresAt"),
        "sslDaysRemaining": ssl_info.get("sslDaysRemaining"),
    }
    return infra, dns_saas


# ---------------------------------------------------------------------------
# Subpage Discovery & Buying Signals
# ---------------------------------------------------------------------------

def discover_key_pages(links: List[Dict[str, str]], origin: str) -> Dict[str, Optional[str]]:
    found: Dict[str, Optional[str]] = {
        "contact": None,
        "about": None,
        "pricing": None,
        "careers": None,
        "docs": None,
        "changelog": None,
        "privacy": None,
    }
    patterns = {
        "contact": (r"/contact(?:-us)?/?$", ("contact", "get in touch")),
        "about": (r"/about(?:-us)?/?$", ("about", "company")),
        "pricing": (r"/pricing/?$|/plans/?$", ("pricing", "plans")),
        "careers": (r"/careers/?$|/jobs/?$", ("careers", "jobs", "hiring")),
        "docs": (r"/docs(?:/|$)|^https?://docs\.", ("docs", "documentation", "api")),
        "changelog": (r"/changelog/?$|/releases/?$", ("changelog", "releases")),
        "privacy": (r"/privacy(?:-policy)?(?:\.html)?/?$|/legal/privacy", ("privacy",)),
    }

    for lnk in links:
        u = (lnk.get("url") or "").split("#", 1)[0].strip()
        txt = (lnk.get("text") or "").lower().strip()
        if not u:
            continue
        is_same_origin = u.startswith(origin)
        for key, (path_re, text_hints) in patterns.items():
            if found[key]:
                continue
            if key in ("docs", "careers") or is_same_origin:
                if re.search(path_re, u, re.IGNORECASE) or (is_same_origin and txt in text_hints):
                    found[key] = u
    return found


def detect_buying_signals(
    all_html: str,
    all_visible_text: str,
    key_pages: Dict[str, Optional[str]],
) -> Dict[str, Any]:
    price_matches = re.findall(r"(?:\$|€|£)\d+(?:,\d{3})*(?:\.\d{1,2})?(?:\s*/\s*(?:mo|month|yr|year|seat|user))?", all_visible_text, re.IGNORECASE)
    dedup_prices = list(dict.fromkeys(p.strip() for p in price_matches))[:6]

    low_text = all_visible_text.lower()
    has_self_serve = any(k in low_text for k in ("get started", "start free", "sign up", "free trial", "buy now", "buy pro"))
    has_book_demo = any(k in low_text for k in ("book a demo", "schedule a demo", "request demo", "talk to sales", "contact sales"))

    detected_ats: Optional[str] = None
    for ats_name, ats_re in ATS_SIGNATURES:
        if re.search(ats_re, all_html, re.IGNORECASE):
            detected_ats = ats_name
            break

    return {
        "pricingPageUrl": key_pages.get("pricing"),
        "detectedPricingHints": dedup_prices,
        "hasSelfServeSignup": has_self_serve,
        "hasBookDemoCta": has_book_demo,
        "careersPageUrl": key_pages.get("careers"),
        "detectedAts": detected_ats,
        "docsUrl": key_pages.get("docs"),
        "changelogUrl": key_pages.get("changelog"),
        "privacyPolicyUrl": key_pages.get("privacy"),
    }


# ---------------------------------------------------------------------------
# End-to-End Single Domain Enricher
# ---------------------------------------------------------------------------

def enrich_domain(
    raw_target: str,
    *,
    max_subpages_per_domain: int = 2,
    include_dns_and_ssl: bool = True,
    include_ai_readiness_teaser: bool = True,
    timeout_secs: int = 12,
    user_agent: str = DEFAULT_USER_AGENT,
    fetcher: Optional[HttpFetchFn] = None,
    ssl_checker: Optional[SslCheckFn] = None,
) -> Dict[str, Any]:
    """Enrich a single domain across all 6 B2B intelligence modules."""
    fetch = fetcher or default_http_fetch
    check_ssl = ssl_checker or default_ssl_check

    domain, url = normalize_domain_and_url(raw_target)
    enriched_at = utc_now_iso()
    if not domain or not url:
        return {
            "domain": domain,
            "url": url,
            "enrichedAt": enriched_at,
            "status": "unreachable",
            "httpStatus": 0,
            "responseTimeMs": 0,
            "billable": False,
            "dnsChecked": False,
            "subpagesCrawled": [],
            "error": "Empty or invalid domain input.",
        }

    home_resp = fetch(url, timeout_secs, user_agent, None)
    http_ok = 200 <= home_resp.status < 400 and bool(home_resp.text)

    # DNS & SSL (runs even if WAF blocks HTTP so we can gracefully degrade if DNS exists!)
    infra: Dict[str, Any] = {
        "emailProvider": None,
        "mxRecords": [],
        "hasSpf": False,
        "dmarcPolicy": None,
        "sslValid": False,
        "sslIssuer": None,
        "sslExpiresAt": None,
        "sslDaysRemaining": None,
        "securityHeadersCount": 0,
    }
    dns_saas: List[str] = []
    dns_checked = False
    if include_dns_and_ssl:
        dns_info, dns_saas = inspect_dns_and_ssl(domain, timeout_secs, fetch, check_ssl)
        infra.update(dns_info)
        dns_checked = bool(dns_info.get("mxRecords") or dns_info.get("sslValid") or dns_info.get("hasSpf"))

    if not http_ok and not dns_checked:
        return {
            "domain": domain,
            "url": url,
            "enrichedAt": enriched_at,
            "status": "unreachable",
            "httpStatus": home_resp.status,
            "responseTimeMs": home_resp.ttfb_ms,
            "billable": False,
            "dnsChecked": False,
            "subpagesCrawled": [],
            "error": home_resp.error or f"HTTP {home_resp.status}",
        }

    final_url = home_resp.final_url or url
    origin = extract_origin(final_url)

    sec_hdr_count = sum(1 for h in SECURITY_HEADERS if h in home_resp.headers)
    infra["securityHeadersCount"] = sec_hdr_count

    parser = EnrichHtmlParser(final_url)
    if http_ok:
        parser.feed(home_resp.text)
        parser.close()

    title = re.sub(r"\s+", " ", parser.title).strip()
    company_name = parser.og_site_name or (title.split("|")[0].split("—")[0].split(" - ")[0].strip() if title else domain)
    visible_text = parser.get_visible_text()
    key_pages = discover_key_pages(parser.links, origin)

    all_html = home_resp.text if http_ok else ""
    all_visible = visible_text
    all_links = list(parser.links)
    all_json_ld = list(parser.json_ld_blocks)
    all_emails = extract_emails_from_page(parser.mailto_emails, visible_text, final_url, domain) if http_ok else []
    all_phones = list(parser.tel_phones)

    # Crawl up to max_subpages_per_domain high-signal subpages
    subpages_crawled: List[str] = []
    if http_ok and max_subpages_per_domain > 0:
        priority_order = ("contact", "about", "pricing", "careers", "privacy")
        sub_candidates: List[str] = []
        seen_sub = {final_url.rstrip("/")}
        for k in priority_order:
            u = key_pages.get(k)
            if u and u.startswith(origin) and u.rstrip("/") not in seen_sub:
                seen_sub.add(u.rstrip("/"))
                sub_candidates.append(u)
            if len(sub_candidates) >= max_subpages_per_domain:
                break

        for sub_url in sub_candidates:
            sub_resp = fetch(sub_url, timeout_secs, user_agent, None)
            if 200 <= sub_resp.status < 400 and sub_resp.text:
                subpages_crawled.append(sub_resp.final_url or sub_url)
                sp = EnrichHtmlParser(sub_resp.final_url or sub_url)
                sp.feed(sub_resp.text)
                sp.close()
                sub_vis = sp.get_visible_text()
                all_html += "\n" + sub_resp.text
                all_visible += "\n" + sub_vis
                all_links.extend(sp.links)
                all_json_ld.extend(sp.json_ld_blocks)
                all_phones.extend(sp.tel_phones)
                for em in extract_emails_from_page(sp.mailto_emails, sub_vis, sub_resp.final_url or sub_url, domain):
                    if not any(existing["email"] == em["email"] for existing in all_emails):
                        all_emails.append(em)

    tech_stack = detect_tech_stack(home_resp.headers, all_html, dns_saas=dns_saas)
    socials = extract_socials(all_links, all_json_ld)
    buying_signals = detect_buying_signals(all_html, all_visible, key_pages)

    # Lightweight AI Search Readiness teaser (cross-sell hook to Actor #1)
    ai_teaser: Optional[Dict[str, Any]] = None
    if include_ai_readiness_teaser:
        llms_resp = fetch(f"{origin}/llms.txt", min(timeout_secs, 8), user_agent, None)
        ct = llms_resp.headers.get("content-type", "").lower()
        sample = llms_resp.text.lstrip()[:150].lower()
        has_llms = (
            llms_resp.status == 200
            and len(llms_resp.text.strip()) >= 20
            and "text/html" not in ct
            and not sample.startswith(("<!doctype html", "<html"))
        )
        json_ld_count = len(parser.json_ld_blocks)
        opportunity = (not has_llms) or (json_ld_count == 0)
        ai_teaser = {
            "hasLlmsTxt": has_llms,
            "jsonLdCount": json_ld_count,
            "geoOutreachOpportunity": opportunity,
            "deepAuditActor": GEO_AUDITOR_ACTOR_SLUG,
            "deepAuditUrl": GEO_AUDITOR_ACTOR_URL,
            "recommendedNextStep": (
                f"Run {GEO_AUDITOR_ACTOR_SLUG} for a full 6-dimension GEO audit & auto-generated llms.txt"
                if opportunity
                else "Site already exposes llms.txt & JSON-LD; run deep GEO audit to verify 12 AI crawlers."
            ),
        }

    status_label = "ok" if http_ok else "partial_dns_only"
    return {
        "domain": domain,
        "url": final_url,
        "enrichedAt": enriched_at,
        "status": status_label,
        "httpStatus": home_resp.status,
        "responseTimeMs": home_resp.ttfb_ms,
        "billable": True,
        "dnsChecked": dns_checked,
        "company": {
            "name": company_name,
            "tagline": parser.meta_description or None,
            "language": parser.html_lang or None,
            "faviconUrl": parser.favicon_url or f"{origin}/favicon.ico",
        },
        "techStack": tech_stack,
        "contacts": {
            "emails": all_emails,
            "primaryEmail": pick_primary_email(all_emails),
            "phones": clean_phones(all_phones),
            "contactPageUrl": key_pages.get("contact"),
        },
        "socials": socials,
        "infrastructure": infra,
        "buyingSignals": buying_signals,
        "aiReadinessTeaser": ai_teaser,
        "subpagesCrawled": subpages_crawled,
        "error": None if http_ok else (home_resp.error or f"HTTP {home_resp.status} (DNS/SSL only)"),
    }


def main_cli(argv: Optional[List[str]] = None) -> int:
    args = argv if argv is not None else sys.argv[1:]
    target = args[0] if args else "https://hengfudev.xyz"
    res = enrich_domain(target, max_subpages_per_domain=2, include_dns_and_ssl=True, include_ai_readiness_teaser=True)
    print(json.dumps(res, indent=2, ensure_ascii=False))
    return 0 if res.get("status") != "unreachable" else 1


if __name__ == "__main__":
    raise SystemExit(main_cli())
