import tempfile
from pathlib import Path

from django.test import SimpleTestCase, override_settings


class SpaTests(SimpleTestCase):
    def setUp(self):
        self.dist = Path(tempfile.mkdtemp())
        (self.dist / "index.html").write_text("<div id='app'></div>", encoding="utf-8")

    def test_app_routes_return_index(self):
        with override_settings(FRONTEND_DIST=self.dist):
            for path in ("/", "/calendario", "/restablecer-contrasena"):
                response = self.client.get(path)
                self.assertEqual(response.status_code, 200, path)
                self.assertIn(b"id='app'", b"".join(response.streaming_content))

    def test_missing_files_and_unknown_api_are_404(self):
        with override_settings(FRONTEND_DIST=self.dist):
            for path in ("/assets/viejo.js", "/sw.js", "/api/no-existe/"):
                self.assertEqual(self.client.get(path).status_code, 404, path)

    def test_without_build_gives_hint(self):
        with override_settings(FRONTEND_DIST=self.dist / "no-existe"):
            self.assertEqual(self.client.get("/").status_code, 404)
