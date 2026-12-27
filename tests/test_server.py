"""HTTP API tests against a real local ThreadingHTTPServer on an ephemeral port."""

from __future__ import annotations

import http.client
import io
import json
import sys
import threading
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from brandloom.server import DEFAULT_PORT, MAX_BODY, create_server

VALID_BRIEF = {
    "name": "测试工作室",
    "tagline": "把想法做成看得见的东西。",
    "family": "abstract",
    "style": "editorial",
    "mood": "iris",
    "seed": "28155",
}


class ServerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = create_server(0, quiet=True)
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, kwargs={"poll_interval": 0.05}, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=5)

    def request(self, method, path, body=None, headers=None):
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=20)
        request_headers = {"Connection": "close"}
        if headers:
            request_headers.update(headers)
        connection.request(method, path, body=body, headers=request_headers)
        response = connection.getresponse()
        data = response.read()
        result_headers = {key.lower(): value for key, value in response.getheaders()}
        status = response.status
        connection.close()
        return status, result_headers, data

    def post_json(self, path, payload, headers=None):
        merged = {"Content-Type": "application/json"}
        if headers:
            merged.update(headers)
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        return self.request("POST", path, body=body, headers=merged)

    def test_health(self):
        status, headers, data = self.request("GET", "/api/health")
        self.assertEqual(status, 200)
        payload = json.loads(data)
        self.assertEqual(payload["ok"], True)
        self.assertEqual(payload["name"], "BrandLoom")
        self.assertEqual(payload["localOnly"], True)
        self.assertIn("application/json", headers["content-type"])
        self.assertEqual(headers["cache-control"], "no-store")
        self.assertEqual(headers["x-content-type-options"], "nosniff")
        self.assertIn("default-src 'self'", headers["content-security-policy"])
        self.assertTrue(self.server.server_address[0] == "127.0.0.1")
        self.assertNotEqual(DEFAULT_PORT, 0)

    def test_meta(self):
        status, headers, data = self.request("GET", "/api/meta")
        self.assertEqual(status, 200)
        meta = json.loads(data)
        self.assertEqual(len(meta["families"]), 4)
        self.assertEqual(len(meta["styles"]), 4)
        self.assertEqual(len(meta["moods"]), 4)
        self.assertEqual(len(meta["variants"]), 4)
        self.assertEqual([item["id"] for item in meta["families"]], ["monogram", "abstract", "emblem", "wordmark"])
        self.assertGreaterEqual(len(meta["examples"]), 4)
        self.assertIn("application/json", headers["content-type"])

    def test_static_spa_assets_and_headers(self):
        status, headers, data = self.request("GET", "/")
        self.assertEqual(status, 200)
        self.assertIn("text/html", headers["content-type"])
        self.assertIn(b"BrandLoom", data)
        self.assertIn(b'id="brand-form"', data)
        self.assertIn("script-src 'self'", headers["content-security-policy"])
        self.assertNotIn(b"http://cdn", data)

        status, headers, js = self.request("GET", "/app.js")
        self.assertEqual(status, 200)
        self.assertIn("javascript", headers["content-type"])
        self.assertNotIn(b"innerHTML", js)

        status, headers, css = self.request("GET", "/styles.css")
        self.assertEqual(status, 200)
        self.assertIn("text/css", headers["content-type"])
        self.assertGreater(len(css), 5000)

        status, headers, icon = self.request("GET", "/favicon.svg")
        self.assertEqual(status, 200)
        self.assertIn("image/svg+xml", headers["content-type"])
        self.assertTrue(icon.startswith(b"<svg"))

        status, headers, empty = self.request("HEAD", "/")
        self.assertEqual(status, 200)
        self.assertEqual(empty, b"")
        self.assertEqual(int(headers["content-length"]), len(data))

    def test_unknown_paths_and_traversal_are_rejected(self):
        for path in (
            "/does-not-exist.js",
            "/../brandloom/server.py",
            "/%2e%2e/brandloom/server.py",
            "/..%5cbrandloom%5cserver.py",
            "/api/nope",
        ):
            with self.subTest(path=path):
                status, _headers, data = self.request("GET", path)
                self.assertEqual(status, 404)
                self.assertNotIn(b"class BrandLoomHandler", data)

    def test_generate_returns_full_kit_and_is_deterministic(self):
        status, headers, data = self.post_json("/api/generate", VALID_BRIEF)
        self.assertEqual(status, 200)
        self.assertIn("application/json", headers["content-type"])
        brand = json.loads(data)
        self.assertEqual(brand["brand"]["name"], "测试工作室")
        self.assertEqual(brand["config"]["seed"], "28155")
        self.assertEqual(len(brand["logos"]), 4)
        self.assertEqual(len(brand["mockups"]), 4)
        self.assertTrue(all(item["svg"].startswith("<svg") for item in brand["logos"] + brand["mockups"]))
        self.assertEqual(len(brand["palette"]["checks"]), 6)

        status2, _headers2, data2 = self.post_json("/api/generate", VALID_BRIEF)
        self.assertEqual(status2, 200)
        self.assertEqual(json.loads(data2), brand)

    def test_generate_derives_seed_when_empty(self):
        payload = dict(VALID_BRIEF, seed="")
        status, _headers, data = self.post_json("/api/generate", payload)
        self.assertEqual(status, 200)
        brand = json.loads(data)
        self.assertRegex(brand["config"]["seed"], r"^\d{5}$")
        status2, _headers2, data2 = self.post_json("/api/generate", payload)
        self.assertEqual(status2, 200)
        self.assertEqual(json.loads(data2)["config"]["seed"], brand["config"]["seed"])

    def test_bad_briefs_return_400_json_errors(self):
        cases = [
            {},
            {"name": "   "},
            {"name": "x" * 41},
            {"name": "ok", "family": "unknown"},
            {"name": "ok", "style": "unknown"},
            {"name": "ok", "mood": "unknown"},
            {"name": "ok", "seed": ["not", "a", "string"]},
        ]
        for payload in cases:
            with self.subTest(payload=payload):
                status, headers, data = self.post_json("/api/generate", payload)
                self.assertEqual(status, 400)
                self.assertIn("application/json", headers["content-type"])
                body = json.loads(data)
                self.assertEqual(body["error"]["code"], "validation_error")
                self.assertTrue(body["error"]["message"])

    def test_malformed_and_unsupported_requests(self):
        status, headers, data = self.request(
            "POST", "/api/generate", body=b"{not json", headers={"Content-Type": "application/json"}
        )
        self.assertEqual(status, 400)
        self.assertEqual(json.loads(data)["error"]["code"], "invalid_request")

        valid_body = json.dumps(VALID_BRIEF).encode("utf-8")
        status, _headers, data = self.request(
            "POST", "/api/generate", body=valid_body, headers={"Content-Type": "text/plain"}
        )
        self.assertEqual(status, 415)
        self.assertEqual(json.loads(data)["error"]["code"], "invalid_request")

        status, _headers, data = self.request("POST", "/api/generate", body=b"", headers={"Content-Type": "application/json"})
        self.assertEqual(status, 400)

        status, _headers, data = self.request(
            "POST", "/api/generate", body=b" " * (MAX_BODY + 1), headers={"Content-Type": "application/json"}
        )
        self.assertEqual(status, 413)
        self.assertEqual(json.loads(data)["error"]["code"], "invalid_request")

    def test_export_returns_a_real_zip_attachment(self):
        status, headers, data = self.post_json("/api/export", VALID_BRIEF)
        self.assertEqual(status, 200)
        self.assertEqual(headers["content-type"], "application/zip")
        self.assertIn("attachment;", headers["content-disposition"])
        self.assertRegex(headers["content-disposition"], r'filename="brandloom-[a-z0-9-]+\.zip"')
        self.assertEqual(headers["cache-control"], "no-store")
        self.assertEqual(int(headers["content-length"]), len(data))
        archive = zipfile.ZipFile(io.BytesIO(data))
        self.addCleanup(archive.close)
        self.assertIsNone(archive.testzip())
        names = set(archive.namelist())
        self.assertIn("logos/logo-primary.svg", names)
        self.assertIn("mockups/social-card.svg", names)
        self.assertIn("tokens/brand-tokens.css", names)
        self.assertIn("brand-guide.html", names)
        self.assertEqual(len(names), 13)
        html = archive.read("brand-guide.html").decode("utf-8")
        self.assertIn("测试工作室", html)
        self.assertNotIn("<script", html.lower())

    def test_export_validation_errors_are_json(self):
        status, headers, data = self.post_json("/api/export", {"name": ""})
        self.assertEqual(status, 400)
        self.assertIn("application/json", headers["content-type"])
        self.assertEqual(json.loads(data)["error"]["code"], "validation_error")

    def test_unknown_api_post_and_wrong_methods(self):
        status, headers, data = self.post_json("/api/unknown", VALID_BRIEF)
        self.assertEqual(status, 404)
        self.assertEqual(json.loads(data)["error"]["code"], "not_found")

        status, headers, data = self.request("PUT", "/api/generate", body=b"{}")
        self.assertEqual(status, 405)
        self.assertIn("application/json", headers["content-type"])
        self.assertEqual(json.loads(data)["error"]["code"], "method_not_allowed")


if __name__ == "__main__":
    unittest.main()
