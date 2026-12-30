import tempfile
import unittest
from pathlib import Path
from unittest import mock

from src.heightmap import tpf3_paths


class LocalDrivesTest(unittest.TestCase):

    def test_nur_feste_und_wechsel_laufwerke(self):
        # C fest, D Netz, E CD, F Wechseldatentraeger, Z Netz (getrennt)
        mask = (1 << 2) | (1 << 3) | (1 << 4) | (1 << 5) | (1 << 25)
        types = {"C": 3, "D": 4, "E": 5, "F": 2, "Z": 4}
        letters = tpf3_paths._local_drive_letters(lambda: mask, lambda root: types[root[0]])
        self.assertEqual(letters, ["C", "F"])

    def test_fehler_ergibt_keine_laufwerke(self):
        def kaputt():
            raise OSError("weg")
        self.assertEqual(tpf3_paths._local_drive_letters(kaputt, lambda r: 3), [])

    def test_steam_roots_nur_fuer_gegebene_laufwerke(self):
        roots = tpf3_paths._steam_roots(drive_letters=["C"])
        texts = [str(r).replace("\\", "/") for r in roots]
        self.assertTrue(any(t.startswith("C:/") for t in texts))
        self.assertFalse(any(t.startswith("Z:/") for t in texts))


class FindFolderTest(unittest.TestCase):

    def setUp(self):
        tpf3_paths._found_cache.clear()

    def tearDown(self):
        tpf3_paths._found_cache.clear()

    def test_registry_treffer_ohne_laufwerkssuche(self):
        with tempfile.TemporaryDirectory() as d:
            hm = Path(d) / "userdata" / "123" / tpf3_paths.TPF3_STEAM_APP_ID / "local" / "heightmaps"
            hm.mkdir(parents=True)
            with mock.patch.object(tpf3_paths, "_registry_steam_root", return_value=[Path(d)]), \
                 mock.patch.object(tpf3_paths, "_steam_roots", side_effect=AssertionError("Laufwerke durchsucht")), \
                 mock.patch.object(tpf3_paths, "_other_store_folders", return_value=[]):
                self.assertEqual(tpf3_paths.find_tpf3_heightmaps_folder(), hm)
                # zweiter Aufruf aus dem Merker, Registry wird nicht mehr gefragt
                with mock.patch.object(tpf3_paths, "_registry_steam_root", side_effect=AssertionError("erneut gesucht")):
                    self.assertEqual(tpf3_paths.find_tpf3_heightmaps_folder(), hm)

    def test_nichts_gefunden(self):
        with mock.patch.object(tpf3_paths, "_registry_steam_root", return_value=[]), \
             mock.patch.object(tpf3_paths, "_steam_roots", return_value=[]), \
             mock.patch.object(tpf3_paths, "_other_store_folders", return_value=[]):
            self.assertIsNone(tpf3_paths.find_tpf3_heightmaps_folder())


if __name__ == "__main__":
    unittest.main()
