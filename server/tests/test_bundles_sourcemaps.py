"""Tests for Step 2: Source map verification via sourceMappingURL."""

from __future__ import annotations

import json
import httpx

from tools.frontend.bundles import verify_source_maps


def test_source_map_404_gives_no_finding() -> None:
    transport = httpx.MockTransport(lambda req: httpx.Response(404, text="Not Found"))
    bodies = {"https://example.com/app.js": "console.log(1);\n//# sourceMappingURL=app.js.map\n"}
    findings = verify_source_maps(bodies, allowed_host="example.com", transport=transport)
    assert findings == []


def test_source_map_200_valid_json_gives_one_finding() -> None:
    map_body = json.dumps({"version": 3, "mappings": "AAAA", "sources": ["app.ts"]})
    transport = httpx.MockTransport(lambda req: httpx.Response(200, text=map_body))
    bodies = {"https://example.com/static/app.js": "console.log(1);\n//# sourceMappingURL=app.js.map\n"}
    findings = verify_source_maps(bodies, allowed_host="example.com", transport=transport)
    assert len(findings) == 1
    assert findings[0].id.startswith("FE-MAP-")
    assert findings[0].confidence == "confirmed"
    assert findings[0].location == "https://example.com/static/app.js.map"


def test_source_map_200_html_gives_no_finding() -> None:
    transport = httpx.MockTransport(lambda req: httpx.Response(200, text="<html><body>404</body></html>"))
    bodies = {"https://example.com/app.js": "console.log(1);\n//# sourceMappingURL=app.js.map\n"}
    findings = verify_source_maps(bodies, allowed_host="example.com", transport=transport)
    assert findings == []


def test_source_map_no_comment_gives_no_finding() -> None:
    transport = httpx.MockTransport(lambda req: httpx.Response(200, text='{"mappings":"AAAA"}'))
    bodies = {"https://example.com/app.js": "console.log(1);\n"}
    findings = verify_source_maps(bodies, allowed_host="example.com", transport=transport)
    assert findings == []


def test_source_map_data_uri_skipped() -> None:
    transport = httpx.MockTransport(lambda req: httpx.Response(200, text='{"mappings":"AAAA"}'))
    bodies = {"https://example.com/app.js": "console.log(1);\n//# sourceMappingURL=data:application/json;base64,eyJtYXBwaW5ncyI6IkFBQUEifQ==\n"}
    findings = verify_source_maps(bodies, allowed_host="example.com", transport=transport)
    assert findings == []


def test_source_map_other_host_blocked_by_scope() -> None:
    transport = httpx.MockTransport(lambda req: httpx.Response(200, text='{"mappings":"AAAA"}'))
    bodies = {"https://example.com/app.js": "console.log(1);\n//# sourceMappingURL=https://evil.com/app.js.map\n"}
    findings = verify_source_maps(bodies, allowed_host="example.com", transport=transport)
    assert findings == []
