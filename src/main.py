"""Apify Actor async entrypoint with Pay-Per-Event (PPE) honest billing."""

from __future__ import annotations

import asyncio
import json
import os
import sys
from typing import Any, Dict, List

from .enricher import enrich_domain, normalize_domain_and_url

try:
    from apify import Actor  # type: ignore[import-not-found]
except Exception:  # noqa: BLE001
    Actor = None  # type: ignore[assignment]


def _extract_input_domains(actor_input: Dict[str, Any]) -> List[str]:
    targets: List[str] = []
    seen = set()

    def _add(raw: str) -> None:
        dom, url = normalize_domain_and_url(raw)
        if dom and dom not in seen:
            seen.add(dom)
            targets.append(url)

    for key in ("domains", "urls", "startUrls"):
        for item in actor_input.get(key) or []:
            if isinstance(item, str):
                _add(item)
            elif isinstance(item, dict) and item.get("url"):
                _add(str(item["url"]))

    if not targets:
        for demo in ("polar.sh", "apify.com", "hengfudev.xyz"):
            _add(demo)
    return targets[:1000]


async def _safe_charge(event_name: str, count: int = 1) -> bool:
    """Charge PPE event; returns False only if user reached max charge limit."""
    if Actor is None or count <= 0:
        return True
    try:
        res = await Actor.charge(event_name=event_name, count=count)
        if getattr(res, "event_charge_limit_reached", False):
            Actor.log.warning(f"Charge limit reached on '{event_name}'. Stopping remaining domains gracefully.")
            return False
    except Exception as exc:  # noqa: BLE001
        Actor.log.debug(f"PPE charge skipped for '{event_name}' in local/non-PPE mode: {exc}")
    return True


async def main() -> None:
    # Standalone local CLI fallback when `apify` SDK is not installed
    if Actor is None:
        target = sys.argv[1] if len(sys.argv) > 1 else os.environ.get("ENRICH_DOMAIN", "https://hengfudev.xyz")
        res = enrich_domain(target, max_subpages_per_domain=2, include_dns_and_ssl=True, include_ai_readiness_teaser=True)
        res.pop("billable", None)
        res.pop("dnsChecked", None)
        print(json.dumps(res, indent=2, ensure_ascii=False))
        return

    async with Actor:
        actor_input = await Actor.get_input() or {}
        targets = _extract_input_domains(actor_input)
        max_subpages = max(0, min(5, int(actor_input.get("maxSubpagesPerDomain", 2))))
        include_dns_ssl = bool(actor_input.get("includeDnsAndSsl", True))
        include_ai_teaser = bool(actor_input.get("includeAiReadinessTeaser", True))
        max_concurrency = max(1, min(25, int(actor_input.get("maxConcurrency", 8))))
        timeout_secs = max(5, min(40, int(actor_input.get("timeoutSecs", 12))))

        Actor.log.info(
            f"Starting B2B Domain Enrichment for {len(targets)} domain(s) "
            f"(maxSubpages={max_subpages}, dnsSsl={include_dns_ssl}, aiTeaser={include_ai_teaser})"
        )

        sem = asyncio.Semaphore(max_concurrency)
        limit_reached = False

        async def _process_one(target_url: str) -> None:
            nonlocal limit_reached
            if limit_reached:
                return
            async with sem:
                if limit_reached:
                    return
                Actor.log.info(f"Enriching {target_url} ...")
                result = await asyncio.to_thread(
                    enrich_domain,
                    target_url,
                    max_subpages_per_domain=max_subpages,
                    include_dns_and_ssl=include_dns_ssl,
                    include_ai_readiness_teaser=include_ai_teaser,
                    timeout_secs=timeout_secs,
                )

                billable = bool(result.pop("billable", False))
                dns_checked = bool(result.pop("dnsChecked", False))
                subpages_count = len(result.get("subpagesCrawled") or [])

                # Honest PPE billing: zero charge when domain is completely unreachable
                if billable:
                    if not await _safe_charge("domain-enriched", 1):
                        limit_reached = True

                    if subpages_count > 0 and not limit_reached:
                        if not await _safe_charge("deep-contact-page", subpages_count):
                            limit_reached = True

                    if include_dns_ssl and dns_checked and not limit_reached:
                        if not await _safe_charge("dns-ssl-security-check", 1):
                            limit_reached = True
                else:
                    Actor.log.warning(
                        f"Skipped billing for unreachable target {target_url}: {result.get('error')}"
                    )

                await Actor.push_data(result)

        await asyncio.gather(*(_process_one(u) for u in targets))
        Actor.log.info("B2B Domain Enrichment run completed.")
