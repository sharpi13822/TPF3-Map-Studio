import unittest
from types import SimpleNamespace

from src.core.export_settings import sanitize_export_settings
from src.heightmap.water_terrain_blend import build_water_mask, ring_area_m2
from src.osm.objects.node import Node
from src.osm.objects.osm_data import OSMData
from src.osm.objects.relation import Relation
from src.osm.objects.relation_member import RelationMember
from src.osm.objects.way import Way

LAT, LON = 50.0, 10.0
DLAT = 1 / 110_540.0
DLON = 1 / (111_320.0 * 0.6427876)  # cos(50 Grad)

SIZE_M = 1000.0
PX = 250  # 4 m je Pixel


def _square(cx, cy, half):
    return [(cx - half, cy - half), (cx + half, cy - half),
            (cx + half, cy + half), (cx - half, cy + half)]


def _add_way(osm, way_id, metres, tags, closed=True):
    ids = []
    for i, (east, north) in enumerate(metres):
        nid = way_id * 100 + i
        osm.nodes[nid] = Node(nid, LAT + north * DLAT, LON + east * DLON)
        ids.append(nid)
    if closed:
        ids.append(ids[0])
    osm.ways[way_id] = Way(way_id, ids, tags)


def _selection():
    return SimpleNamespace(center=(LAT, LON), width_m=SIZE_M, height_m=SIZE_M,
                           rotation_deg=0.0, scale_factor=1.0)


def _px_at(mask, east, north):
    col = int((east + SIZE_M / 2) / SIZE_M * mask.shape[1])
    row = int((SIZE_M / 2 - north) / SIZE_M * mask.shape[0])
    return bool(mask[row, col])


class RingAreaTest(unittest.TestCase):

    def test_quadrat_100_m(self):
        ring = [(LAT + n * DLAT, LON + e * DLON) for e, n in _square(0, 0, 50)]
        self.assertAlmostEqual(ring_area_m2(ring), 10_000.0, delta=60.0)

    def test_drehsinn_egal(self):
        ring = [(LAT + n * DLAT, LON + e * DLON) for e, n in _square(0, 0, 50)]
        self.assertAlmostEqual(ring_area_m2(ring), ring_area_m2(ring[::-1]))

    def test_zu_wenig_punkte(self):
        self.assertEqual(ring_area_m2([(LAT, LON), (LAT + 0.001, LON)]), 0.0)


class MinAreaMaskTest(unittest.TestCase):

    def setUp(self):
        self.osm = OSMData()
        # Teich 20 x 20 m = 400 m²
        _add_way(self.osm, 1, _square(-250, 250, 10), {"natural": "water", "water": "pond"})
        # See 200 x 200 m = 40 000 m²
        _add_way(self.osm, 2, _square(200, -200, 100), {"natural": "water", "water": "lake"})
        # Fluss als Linie
        _add_way(self.osm, 3, [(-450, 0), (450, 0)], {"waterway": "river"}, closed=False)
        self.sel = _selection()

    def _mask(self, min_area):
        return build_water_mask(self.osm, self.sel, PX, PX,
                                waterway_types=frozenset({"river"}),
                                min_area_m2=min_area)

    def test_ohne_filter_alles_da(self):
        mask = self._mask(0.0)
        self.assertTrue(_px_at(mask, -250, 250))
        self.assertTrue(_px_at(mask, 200, -200))
        self.assertTrue(_px_at(mask, 0, 0))

    def test_kleiner_teich_faellt_weg(self):
        mask = self._mask(5_000.0)
        self.assertFalse(_px_at(mask, -250, 250))
        self.assertTrue(_px_at(mask, 200, -200))

    def test_fluss_bleibt(self):
        mask = self._mask(1_000_000.0)
        self.assertTrue(_px_at(mask, 0, 0))
        self.assertFalse(_px_at(mask, 200, -200))

    def test_multipolygon_flaeche_minus_insel(self):
        osm = OSMData()
        # aussen 100 x 100 m, Insel 80 x 80 m -> Wasser nur 3 600 m²
        _add_way(osm, 10, _square(0, 250, 50), {})
        _add_way(osm, 11, _square(0, 250, 40), {})
        osm.relations[20] = Relation(
            20,
            [RelationMember("way", 10, "outer"), RelationMember("way", 11, "inner")],
            {"type": "multipolygon", "natural": "water"},
        )
        keep = build_water_mask(osm, self.sel, PX, PX, waterway_types=frozenset(),
                                min_area_m2=1_000.0)
        drop = build_water_mask(osm, self.sel, PX, PX, waterway_types=frozenset(),
                                min_area_m2=5_000.0)
        self.assertTrue(_px_at(keep, -45, 250))
        self.assertFalse(drop.any())


class MinAreaSettingsTest(unittest.TestCase):

    def test_wird_gespeichert(self):
        cleaned = sanitize_export_settings({"water_min_area": 5000})
        self.assertEqual(cleaned["water_min_area"], 5000.0)

    def test_ungueltig_verworfen(self):
        cleaned = sanitize_export_settings({"water_min_area": "viel"})
        self.assertNotIn("water_min_area", cleaned)


if __name__ == "__main__":
    unittest.main()
