"""Unit & Mock-Actor PPE billing tests for domain-tech-contact-enricher (stdlib unittest only)."""

from __future__ import annotations

import asyncio
import json
import sys
import unittest
from pathlib import Path
from typing import Any, Dict, List, Optional
from unittest import mock

ACTOR_ROOT = Path(__file__).resolve().parent.parent
if str(ACTOR_ROOT) not in sys.path:
    sys.path.insert(0, str(ACTOR_ROOT))

import src.main as main_mod  # noqa: E402
from src.enricher import (  # noqa: E402
    TECH_SIGNATURES,
    HttpResp,
    classify_email_provider,
    detect_tech_stack,
    enrich_domain,
    extract_dns_verified_saas,
    extract_emails_from_page,
    extract_socials,
)


def _resp(
    url: str,
    status: int = 200,
    text: str = "",
    headers: Optional[Dict[str, str]] = None,
    error: Optional[str] = None,
) -> HttpResp:
    h = {"content-type": "text/html; charset=utf-8"}
    if headers:
        h.update({k.lower(): v for k, v in headers.items()})
    return HttpResp(url=url, final_url=url, status=status, headers=h, text=text, ttfb_ms=85, error=error)


class TestDomainEnricher(unittest.TestCase):
    def test_tech_stack_100_plus_signatures_and_detection(self) -> None:
        self.assertGreaterEqual(len(TECH_SIGNATURES), 100)
        headers = {
            "server": "cloudflare",
            "x-vercel-id": "iad1::abc",
            "x-powered-by": "Next.js",
        }
        html = """
        <html><head>
          <script src="https://js.stripe.com/v3/"></script>
          <script src="https://us.i.posthog.com/static/array.js"></script>
          <a href="https://www.creem.io/product/prod_123">Buy</a>
          <link rel="stylesheet" href="/_next/static/css/app.css" />
        </head><body class="--tw-ring-color">
          <a href="https://docs.example.com/mintlify.com">mcpServers</a>
        </body></html>
        """
        stack = detect_tech_stack(headers, html, dns_saas=["Google Workspace", "OpenAI"])
        self.assertIn("Next.js", stack["byCategory"]["frontendCms"])
        self.assertIn("Tailwind CSS", stack["byCategory"]["frontendCms"])
        self.assertIn("Stripe", stack["byCategory"]["paymentsMor"])
        self.assertIn("Creem.io", stack["byCategory"]["paymentsMor"])
        self.assertIn("PostHog", stack["byCategory"]["analyticsMarketing"])
        self.assertIn("Cloudflare", stack["byCategory"]["hostingCdn"])
        self.assertIn("Vercel", stack["byCategory"]["hostingCdn"])
        self.assertIn("Model Context Protocol (MCP)", stack["byCategory"]["docsAi"])
        self.assertIn("OpenAI", stack["byCategory"]["dnsVerifiedSaas"])
        self.assertGreaterEqual(stack["totalDetected"], 9)

    def test_email_extraction_role_classification_and_noise_filter(self) -> None:
        text = (
            "Reach us at sales@acme.io or support@acme.io! "
            "Ignore logo@2x.png, bot@sentry.io, fake@example.com, and 0123456789abcdef0123456789abcdef@acme.io."
        )
        emails = extract_emails_from_page(
            mailto_list=["hello@acme.io", "sales@acme.io"],
            visible_text=text,
            source_url="https://acme.io/contact",
            site_domain="acme.io",
        )
        addrs = {e["email"]: e for e in emails}
        self.assertEqual(set(addrs.keys()), {"hello@acme.io", "sales@acme.io", "support@acme.io"})
        self.assertEqual(addrs["sales@acme.io"]["role"], "sales")
        self.assertEqual(addrs["support@acme.io"]["role"], "support")
        self.assertEqual(addrs["hello@acme.io"]["role"], "general")
        self.assertTrue(addrs["sales@acme.io"]["domainMatchesSite"])

    def test_socials_extraction_and_share_filtering(self) -> None:
        links = [
            {"url": "https://twitter.com/intent/tweet?text=hi", "text": "Share"},
            {"url": "https://x.com/acme_dev", "text": "X"},
            {"url": "https://www.linkedin.com/company/acme-dev/", "text": "LinkedIn"},
            {"url": "https://github.com/acme-org", "text": "GitHub"},
            {"url": "https://discord.gg/acme123", "text": "Discord"},
        ]
        json_ld = [json.dumps({"@type": "Organization", "sameAs": ["https://youtube.com/@acmedev"]})]
        socials = extract_socials(links, json_ld)
        self.assertEqual(socials["twitter"], "https://x.com/acme_dev")
        self.assertEqual(socials["linkedin"], "https://www.linkedin.com/company/acme-dev")
        self.assertEqual(socials["github"], "https://github.com/acme-org")
        self.assertEqual(socials["discord"], "https://discord.gg/acme123")
        self.assertEqual(socials["youtube"], "https://youtube.com/@acmedev")

    def test_doh_mx_spf_dmarc_and_hidden_saas(self) -> None:
        provider = classify_email_provider(["aspmx.l.google.com", "alt1.aspmx.l.google.com"])
        self.assertEqual(provider, "Google Workspace")
        cf_provider = classify_email_provider(["route1.mx.cloudflare.net"])
        self.assertEqual(cf_provider, "Cloudflare Email Routing")

        has_spf, saas = extract_dns_verified_saas(
            provider,
            [
                '"v=spf1 include:_spf.google.com include:resend.com ~all"',
                '"stripe-verification=abc123"',
                '"openai-domain-verification=dv-xyz"',
                '"notion-domain-verification=999"',
            ],
        )
        self.assertTrue(has_spf)
        for expected in ("Google Workspace", "Resend", "Stripe", "OpenAI", "Notion"):
            self.assertIn(expected, saas)

    def test_full_domain_enrichment_subpages_ssl_and_geo_teaser(self) -> None:
        home_html = """<!DOCTYPE html><html lang="en"><head>
          <title>Acme Cloud — Automated Ops</title>
          <meta name="description" content="Fast B2B automation platform." />
          <script src="https://js.stripe.com/v3/"></script>
        </head><body>
          <a href="/contact">Contact</a>
          <a href="/pricing">Pricing</a>
          <a href="https://jobs.ashbyhq.com/acme">Careers</a>
          <a href="https://x.com/acmecloud">Twitter</a>
          <p>Get Started today or Book a Demo.</p>
        </body></html>"""
        contact_html = "<html><body><a href='mailto:sales@acme.dev'>Sales</a><a href='tel:+1-415-555-0199'>Call</a></body></html>"
        pricing_html = "<html><body><h1>Pricing</h1><p>Starter $29/mo, Pro $99/mo</p></body></html>"

        def fake_fetch(url: str, timeout: int, ua: str, extra: Optional[Dict[str, str]] = None) -> HttpResp:
            if "cloudflare-dns.com" in url:
                if "type=MX" in url:
                    return _resp(url, 200, json.dumps({"Answer": [{"data": "10 aspmx.l.google.com."}]}), {"content-type": "application/dns-json"})
                if "_dmarc." in url:
                    return _resp(url, 200, json.dumps({"Answer": [{"data": '"v=DMARC1; p=reject;"'}]}), {"content-type": "application/dns-json"})
                if "type=TXT" in url:
                    return _resp(url, 200, json.dumps({"Answer": [{"data": '"v=spf1 include:_spf.google.com ~all"'}, {"data": '"hubspot-developer-verification=123"'}]}), {"content-type": "application/dns-json"})
            if url == "https://acme.dev/":
                return _resp(url, 200, home_html, {"server": "cloudflare", "strict-transport-security": "max-age=31536000"})
            if url == "https://acme.dev/contact":
                return _resp(url, 200, contact_html)
            if url == "https://acme.dev/pricing":
                return _resp(url, 200, pricing_html)
            if url == "https://acme.dev/llms.txt":
                return _resp(url, 404, "Not Found", {"content-type": "text/plain"})
            return _resp(url, 404, "")

        def fake_ssl(host: str, timeout: int) -> Dict[str, Any]:
            return {"sslValid": True, "sslIssuer": "Let's Encrypt", "sslExpiresAt": "2027-02-01T00:00:00Z", "sslDaysRemaining": 62}

        res = enrich_domain(
            "acme.dev",
            max_subpages_per_domain=2,
            include_dns_and_ssl=True,
            include_ai_readiness_teaser=True,
            fetcher=fake_fetch,
            ssl_checker=fake_ssl,
        )
        self.assertEqual(res["status"], "ok")
        self.assertTrue(res["billable"])
        self.assertEqual(res["contacts"]["primaryEmail"], "sales@acme.dev")
        self.assertEqual(res["contacts"]["phones"], ["+14155550199"])
        self.assertEqual(len(res["subpagesCrawled"]), 2)
        self.assertEqual(res["infrastructure"]["emailProvider"], "Google Workspace")
        self.assertEqual(res["infrastructure"]["dmarcPolicy"], "reject")
        self.assertEqual(res["infrastructure"]["sslDaysRemaining"], 62)
        self.assertEqual(res["buyingSignals"]["detectedAts"], "Ashby")
        self.assertIn("$29/mo", res["buyingSignals"]["detectedPricingHints"])
        self.assertTrue(res["buyingSignals"]["hasSelfServeSignup"])
        self.assertTrue(res["buyingSignals"]["hasBookDemoCta"])
        self.assertFalse(res["aiReadinessTeaser"]["hasLlmsTxt"])
        self.assertTrue(res["aiReadinessTeaser"]["geoOutreachOpportunity"])
        self.assertIn("geo-ai-readiness-auditor", res["aiReadinessTeaser"]["deepAuditUrl"])

    def test_unreachable_domain_not_billable(self) -> None:
        def dead_fetch(url: str, timeout: int, ua: str, extra: Optional[Dict[str, str]] = None) -> HttpResp:
            return _resp(url, 0, "", error="URLError: Name or service not known")

        def dead_ssl(host: str, timeout: int) -> Dict[str, Any]:
            return {"sslValid": False, "sslIssuer": None, "sslExpiresAt": None, "sslDaysRemaining": None}

        res = enrich_domain("nonexistent-xyz.invalid", fetcher=dead_fetch, ssl_checker=dead_ssl)
        self.assertEqual(res["status"], "unreachable")
        self.assertFalse(res["billable"])
        self.assertFalse(res["dnsChecked"])

    def test_mock_apify_actor_ppe_billing_and_zero_charge_on_failure(self) -> None:
        charges: List[tuple[str, int]] = []
        pushed: List[Dict[str, Any]] = []

        class _ChargeRes:
            event_charge_limit_reached = False

        class _FakeLog:
            def info(self, msg: str) -> None:
                pass

            def warning(self, msg: str) -> None:
                pass

            def debug(self, msg: str) -> None:
                pass

        class _FakeActor:
            log = _FakeLog()

            async def __aenter__(self) -> "_FakeActor":
                return self

            async def __aexit__(self, *args: Any) -> None:
                pass

            async def get_input(self) -> Dict[str, Any]:
                return {
                    "domains": ["good.example", "dead.invalid"],
                    "maxSubpagesPerDomain": 2,
                    "includeDnsAndSsl": True,
                }

            async def charge(self, event_name: str, count: int = 1) -> _ChargeRes:
                charges.append((event_name, count))
                return _ChargeRes()

            async def push_data(self, item: Dict[str, Any]) -> None:
                pushed.append(item)

        def fake_enrich(target_url: str, **kwargs: Any) -> Dict[str, Any]:
            if "good.example" in target_url:
                return {
                    "domain": "good.example",
                    "url": target_url,
                    "status": "ok",
                    "billable": True,
                    "dnsChecked": True,
                    "subpagesCrawled": ["https://good.example/contact", "https://good.example/pricing"],
                    "error": None,
                }
            return {
                "domain": "dead.invalid",
                "url": target_url,
                "status": "unreachable",
                "billable": False,
                "dnsChecked": False,
                "subpagesCrawled": [],
                "error": "TimeoutError",
            }

        with mock.patch.object(main_mod, "Actor", _FakeActor()), mock.patch.object(main_mod, "enrich_domain", side_effect=fake_enrich):
            asyncio.run(main_mod.main())

        self.assertEqual(len(pushed), 2)
        self.assertEqual(charges, [("domain-enriched", 1), ("deep-contact-page", 2), ("dns-ssl-security-check", 1)])
        # Ensure internal billing flags are stripped from published dataset items
        for item in pushed:
            self.assertNotIn("billable", item)
            self.assertNotIn("dnsChecked", item)


if __name__ == "__main__":
    unittest.main()
