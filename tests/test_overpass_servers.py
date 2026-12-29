import tempfile
import unittest
from pathlib import Path

from src.osm.overpass_client import OverpassClient
from src.osm.overpass_servers import (
    DEFAULT_WORKERS,
    MAX_SERVERS,
    clean_url,
    load_settings,
    parallel_requests,
    parse_server_lines,
    sanitize_settings,
    save_settings,
    server_list,
)

URL = "https://my.overpass.example/api/interpreter"


class ServerSettingsTest(unittest.TestCase):

    def test_clean_url(self):
        self.assertEqual(clean_url("  " + URL + " "), URL)
        self.assertEqual(clean_url("ftp://x.example/api"), "")
        self.assertEqual(clean_url("https://a b"), "")
        self.assertEqual(clean_url("https://"), "")
        self.assertEqual(clean_url(None), "")

    def test_parse_lines(self):
        good, bad = parse_server_lines(URL + "\n\nkaputt\n" + URL)
        self.assertEqual(good, [URL])
        self.assertEqual(bad, ["kaputt"])

    def test_sanitize(self):
        s = sanitize_settings({"servers": [URL] * 2 + ["x"], "only_custom": True, "workers": 99})
        self.assertEqual(s["servers"], [URL])
        self.assertTrue(s["only_custom"])
        self.assertEqual(s["workers"], 8)
        self.assertFalse(sanitize_settings({"servers": [], "only_custom": True})["only_custom"])
        many = ["https://s%d.example/api" % i for i in range(9)]
        self.assertEqual(len(sanitize_settings({"servers": many})["servers"]), MAX_SERVERS)
        self.assertEqual(sanitize_settings("quatsch")["servers"], [])

    def test_save_load(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "sub" / "overpass_servers.json"
            save_settings({"servers": [URL], "only_custom": True, "workers": 4}, p)
            self.assertEqual(load_settings(p), {"servers": [URL], "only_custom": True, "workers": 4})
            p.write_text("{kaputt", encoding="utf-8")
            self.assertEqual(load_settings(p)["servers"], [])
            self.assertEqual(load_settings(Path(d) / "fehlt.json")["servers"], [])

    def test_server_list_and_parallel(self):
        defaults = ["https://a.example/api", "https://b.example/api"]
        self.assertEqual(server_list({}, defaults), defaults)
        self.assertEqual(server_list({"servers": [URL]}, defaults), [URL] + defaults)
        self.assertEqual(server_list({"servers": [URL], "only_custom": True}, defaults), [URL])
        self.assertEqual(parallel_requests({}), DEFAULT_WORKERS)
        self.assertEqual(parallel_requests({"workers": 6}), DEFAULT_WORKERS)
        self.assertEqual(parallel_requests({"servers": [URL], "workers": 6}), 6)


class ClientApplyTest(unittest.TestCase):

    def test_ohne_eigene_server_unveraendert(self):
        c = OverpassClient()
        c.apply_server_settings({})
        self.assertEqual(c.SERVERS, OverpassClient.SERVERS)
        self.assertEqual(c.start_parallel, 2)

    def test_eigener_server_zuerst(self):
        c = OverpassClient()
        c._preferred_server = OverpassClient.SERVERS[1]
        c.apply_server_settings({"servers": [URL], "only_custom": True, "workers": 5})
        self.assertEqual(c.SERVERS, [URL])
        self.assertIsNone(c._preferred_server)
        self.assertEqual(c.start_parallel, 5)
        self.assertGreaterEqual(c.workers, 5)
        c.apply_server_settings({})
        self.assertEqual(c.SERVERS, OverpassClient.SERVERS)
        self.assertEqual(c.start_parallel, 2)


if __name__ == "__main__":
    unittest.main()
