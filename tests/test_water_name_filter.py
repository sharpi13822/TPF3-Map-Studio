import unittest

from src.core.export_settings import sanitize_export_settings
from src.heightmap.water_terrain_blend import (
    build_water_mask,
    is_river_area,
    name_matches,
    normalize_name_filter,
)
from src.osm.objects.osm_data import OSMData
from tests.test_water_min_area import PX, SIZE_M, _add_way, _selection, _square


def _px_at(mask, east, north, r=3):
    col = int((east + SIZE_M / 2) / SIZE_M * mask.shape[1])
    row = int((SIZE_M / 2 - north) / SIZE_M * mask.shape[0])
    return bool(mask[max(0, row - r):row + r + 1, max(0, col - r):col + r + 1].any())


class NameHelpersTest(unittest.TestCase):

    def test_normalize(self):
        self.assertEqual(normalize_name_filter(" Donau, kamp;Traisen,, donau "), ("donau", "kamp", "traisen"))
        self.assertEqual(normalize_name_filter(["Kamp", " "]), ("kamp",))
        self.assertEqual(normalize_name_filter(""), ())
        self.assertEqual(normalize_name_filter(None), ())

    def test_matches_name_and_variants(self):
        names = ("donau", "stausee")
        self.assertTrue(name_matches({"name": "Donau"}, names))
        self.assertTrue(name_matches({"name": "Duna", "name:de": "Donau"}, names))
        self.assertTrue(name_matches({"name": "Stausee Ottenstein"}, names))
        self.assertFalse(name_matches({"name": "Krems"}, names))
        self.assertFalse(name_matches({"water": "pond"}, names))
        self.assertTrue(name_matches({}, ()))

    def test_river_area(self):
        self.assertTrue(is_river_area({"natural": "water", "water": "river"}))
        self.assertTrue(is_river_area({"waterway": "riverbank"}))
        self.assertFalse(is_river_area({"natural": "water", "water": "pond"}))


class NameFilterMaskTest(unittest.TestCase):

    def setUp(self):
        self.osm = OSMData()
        _add_way(self.osm, 1, [(-450, 0), (450, 0)], {"waterway": "river", "name": "Donau"}, closed=False)
        _add_way(self.osm, 2, [(0, -450), (0, -100)], {"waterway": "stream", "name": "Mühlbach"}, closed=False)
        _add_way(self.osm, 3, [(-300, 300), (300, 300)], {"waterway": "river", "name": "Krems"}, closed=False)
        # unbenannte Flussflaeche an der Donau
        _add_way(self.osm, 4, _square(-300, 0, 20), {"natural": "water", "water": "river"})
        # unbenannte Flussflaeche abseits
        _add_way(self.osm, 5, _square(300, -300, 20), {"natural": "water", "water": "river"})
        # benannter Stausee, unbenannter Teich
        _add_way(self.osm, 6, _square(-300, -300, 40), {"natural": "water", "water": "reservoir", "name": "Stausee Dobra"})
        _add_way(self.osm, 7, _square(300, 150, 30), {"natural": "water", "water": "pond"})
        self.sel = _selection()

    def _mask(self, names, types=frozenset({"river", "canal", "stream"})):
        return build_water_mask(self.osm, self.sel, PX, PX, waterway_types=types, name_filter=names)

    def test_ohne_filter_alles(self):
        m = self._mask(None)
        for e, n in ((100, 0), (0, -300), (100, 300), (-300, 0), (300, -300), (-300, -300), (300, 150)):
            self.assertTrue(_px_at(m, e, n), (e, n))

    def test_nur_donau_und_stausee(self):
        m = self._mask("Donau, Stausee")
        self.assertTrue(_px_at(m, 100, 0))          # Donau
        self.assertTrue(_px_at(m, -300, 12))        # unbenannte Flussflaeche an der Donau
        self.assertTrue(_px_at(m, -300, -300))      # Stausee
        self.assertFalse(_px_at(m, 0, -300))        # Muehlbach
        self.assertFalse(_px_at(m, 100, 300))       # Krems
        self.assertFalse(_px_at(m, 300, -300))      # Flussflaeche abseits
        self.assertFalse(_px_at(m, 300, 150))       # Teich

    def test_ohne_baeche(self):
        m = self._mask(None, types=frozenset({"river", "canal"}))
        self.assertFalse(_px_at(m, 0, -300))
        self.assertTrue(_px_at(m, 100, 300))

    def test_seemaske_mit_filter(self):
        m = self._mask("donau", types=frozenset())
        self.assertFalse(_px_at(m, 100, 0))         # Linien gehoeren nicht in die Seemaske
        self.assertTrue(_px_at(m, -300, 12))        # Flussflaeche an der Donau bleibt
        self.assertFalse(_px_at(m, -300, -300))


class NameFilterSettingsTest(unittest.TestCase):

    def test_speichern(self):
        c = sanitize_export_settings({"water_names": " Donau, Kamp ", "water_streams": False})
        self.assertEqual(c["water_names"], "Donau, Kamp")
        self.assertFalse(c["water_streams"])

    def test_ungueltig(self):
        c = sanitize_export_settings({"water_names": 5, "water_streams": "nein"})
        self.assertNotIn("water_names", c)
        self.assertNotIn("water_streams", c)


if __name__ == "__main__":
    unittest.main()
