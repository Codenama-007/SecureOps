"""Selenium headless Chrome collector for Phase 1 frontend scanning."""

from __future__ import annotations
import base64
import hashlib
import json
import tempfile
import time
from typing import Any
from urllib.parse import urljoin, urlparse
from selenium import webdriver
from selenium.webdriver.chrome.options import Options

from core.http_client import ScopedHttpClient
from tools.frontend.models import CrawlData


def _fetch_headers(url: str, timeout: int = 10) -> tuple[int | None, dict[str, str]]:
    """Fetch HTTP status code and response headers for the target URL."""
    allowed_host = urlparse(url).netloc.lower()
    try:
        with ScopedHttpClient(allowed_host=allowed_host, timeout=float(timeout)) as client:
            resp = client.request("GET", url, headers={"User-Agent": "SecureOps-CLI/1.0"})
            return resp.status_code, {k.lower(): v for k, v in resp.headers.items()}
    except Exception:
        return None, {}


def _is_script_response(url: str, mime_type: str) -> bool:
    mime = (mime_type or "").lower()
    path = urlparse(url).path.lower()
    return "javascript" in mime or path.endswith(".js") or path.endswith(".mjs")


def collect_cdp_scripts(
    driver: Any,
    allowed_hosts: set[str],
    idle_timeout: float = 2.0,
    max_wait: float = 15.0,
    max_bundle_bytes: int = 5 * 1024 * 1024,
    max_bundles: int = 50,
) -> tuple[list[dict[str, Any]], dict[str, str]]:
    """Drain CDP performance logs, enforce Fetch scope, and collect JS/MJS bodies."""
    script_responses: list[dict[str, Any]] = []
    script_bodies: dict[str, str] = {}
    seen_urls: set[str] = set()
    start = time.monotonic()
    last_activity = start

    while True:
        entries = []
        try:
            entries = driver.get_log("performance") or []
        except Exception:
            entries = []

        for entry in entries:
            try:
                outer = json.loads(entry.get("message", "{}"))
                msg = outer.get("message", {})
                method = msg.get("method", "")
                params = msg.get("params", {})
            except Exception:
                continue

            if method == "Fetch.requestPaused":
                req_id = params.get("requestId")
                req_url = (params.get("request") or {}).get("url", "")
                host = (urlparse(req_url).hostname or "").lower()
                if req_id:
                    if not host or host in allowed_hosts:
                        driver.execute_cdp_cmd("Fetch.continueRequest", {"requestId": req_id})
                    else:
                        driver.execute_cdp_cmd(
                            "Fetch.failRequest",
                            {"requestId": req_id, "errorReason": "BlockedByClient"},
                        )
            elif method == "Network.responseReceived":
                resp = params.get("response") or {}
                resp_url = resp.get("url", "")
                mime_type = resp.get("mimeType", "")
                status = resp.get("status", 0)
                req_id = params.get("requestId")
                if not req_id or not resp_url or resp_url in seen_urls:
                    continue
                if not _is_script_response(resp_url, mime_type):
                    continue
                if len(script_responses) >= max_bundles:
                    continue
                try:
                    body_res = driver.execute_cdp_cmd("Network.getResponseBody", {"requestId": req_id})
                    raw_body = body_res.get("body", "")
                    if body_res.get("base64Encoded"):
                        body_bytes = base64.b64decode(raw_body)
                        body_text = body_bytes.decode("utf-8", errors="replace")
                    else:
                        body_text = raw_body
                        body_bytes = raw_body.encode("utf-8", errors="replace")
                except Exception:
                    continue

                if len(body_bytes) > max_bundle_bytes:
                    continue

                seen_urls.add(resp_url)
                script_responses.append(
                    {
                        "url": resp_url,
                        "status": status,
                        "size": len(body_bytes),
                        "body_sha256": hashlib.sha256(body_bytes).hexdigest(),
                    }
                )
                script_bodies[resp_url] = body_text
                last_activity = time.monotonic()

        now = time.monotonic()
        if (now - last_activity) >= idle_timeout or (now - start) >= max_wait:
            break
        time.sleep(0.05)

    return script_responses, script_bodies


def collect_frontend_data(url: str, timeout: int = 15) -> CrawlData:
    """Load `url` in a clean headless Chrome profile and collect frontend artifacts."""
    status_code, headers = _fetch_headers(url, timeout=timeout)

    with tempfile.TemporaryDirectory(prefix="secops_chrome_") as profile_dir:
        options = Options()
        options.add_argument("--headless=new")
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument(f"--user-data-dir={profile_dir}")
        options.page_load_strategy = "none"
        options.set_capability("goog:loggingPrefs", {"performance": "ALL"})

        driver = webdriver.Chrome(options=options)
        driver.set_page_load_timeout(timeout)
        allowed_hosts = {urlparse(url).hostname.lower()} if urlparse(url).hostname else set()
        script_responses: list[dict[str, Any]] = []
        try:
            driver.execute_cdp_cmd("Network.enable", {})
            driver.execute_cdp_cmd("Fetch.enable", {"patterns": [{"urlPattern": "*"}]})
            driver.get(url)
            script_responses, _ = collect_cdp_scripts(driver, allowed_hosts=allowed_hosts)
            final_url = driver.current_url
            html = driver.page_source or ""
            cookies = driver.get_cookies() or []

            dom_data = driver.execute_script(
                """
                const externalScripts = Array.from(document.querySelectorAll('script[src]')).map(s => ({
                    src: s.getAttribute('src') || '',
                    integrity: s.getAttribute('integrity') || '',
                    crossorigin: s.getAttribute('crossorigin') || ''
                }));
                const inlineScripts = Array.from(document.querySelectorAll('script:not([src])'))
                    .map(s => s.textContent || '')
                    .filter(t => t.trim().length > 0);
                const forms = Array.from(document.querySelectorAll('form')).map(f => ({
                    action: f.getAttribute('action') || '',
                    method: (f.getAttribute('method') || 'GET').toUpperCase(),
                    inputs: Array.from(f.querySelectorAll('input')).map(i => ({
                        name: i.getAttribute('name') || '',
                        type: (i.getAttribute('type') || 'text').toLowerCase()
                    }))
                }));
                const resourceUrls = [
                    ...Array.from(document.querySelectorAll('script[src]')).map(e => e.src),
                    ...Array.from(document.querySelectorAll('link[href]')).map(e => e.href),
                    ...Array.from(document.querySelectorAll('img[src]')).map(e => e.src),
                    ...Array.from(document.querySelectorAll('iframe[src]')).map(e => e.src)
                ].filter(Boolean);
                const localStorageData = {};
                for (let i = 0; i < localStorage.length; i++) {
                    const k = localStorage.key(i);
                    localStorageData[k] = localStorage.getItem(k);
                }
                const sessionStorageData = {};
                for (let i = 0; i < sessionStorage.length; i++) {
                    const k = sessionStorage.key(i);
                    sessionStorageData[k] = sessionStorage.getItem(k);
                }
                const metaTags = Array.from(document.querySelectorAll('meta')).map(m => ({
                    name: m.getAttribute('name') || '',
                    http_equiv: m.getAttribute('http-equiv') || '',
                    content: m.getAttribute('content') || ''
                }));
                return {
                    externalScripts,
                    inlineScripts,
                    forms,
                    resourceUrls,
                    localStorageData,
                    sessionStorageData,
                    metaTags
                };
                """
            )
        finally:
            driver.quit()

    return CrawlData(
        url=url,
        final_url=final_url,
        status_code=status_code,
        html=html,
        headers=headers,
        cookies=cookies,
        external_scripts=dom_data.get("externalScripts", []),
        inline_scripts=dom_data.get("inlineScripts", []),
        forms=dom_data.get("forms", []),
        local_storage=dom_data.get("localStorageData", {}),
        session_storage=dom_data.get("sessionStorageData", {}),
        resource_urls=dom_data.get("resourceUrls", []),
        script_responses=script_responses,
        meta_tags=dom_data.get("metaTags", []),
    )
