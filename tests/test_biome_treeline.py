import unittest

import numpy as np

from src.heightmap.biome_mask import (
    TREE_BIOMES,
    TREELESS_BIOME,
    thin_forest_by_height,
)


class TreeLineAllTreeBiomesTest(unittest.TestCase):
    def test_constants_match_import_generator(self):
        self.assertEqual(TREE_BIOMES, (1, 2, 3))
        self.assertEqual(TREELESS_BIOME, 4)

    def test_biomes_1_2_3_above_limit_become_biome_4(self):
        index = np.array([[0, 1, 2, 3, 4, 1, 2, 3]], dtype=np.uint8)
        heights = np.array([[500, 500, 500, 500, 500, 10, 10, 10]], dtype=np.float32)
        result = thin_forest_by_height(
            index, heights, 0.0, 340.0, TREELESS_BIOME, tree_biomes=TREE_BIOMES
        )
        self.assertEqual(result.tolist(), [[0, 4, 4, 4, 4, 1, 2, 3]])

    def test_soft_band_only_touches_tree_biomes(self):
        heights = np.tile(np.linspace(0.0, 400.0, 200, dtype=np.float32), (40, 1))
        index = np.zeros((40, 200), dtype=np.uint8)
        index[0:10] = 0
        index[10:20] = 2
        index[20:30] = 3
        index[30:40] = 4
        result = thin_forest_by_height(
            index, heights, 0.0, 300.0, TREELESS_BIOME,
            band_m=100.0, tree_biomes=TREE_BIOMES,
        )
        self.assertTrue(np.all(result[0:10] == 0))
        self.assertTrue(np.all(result[30:40] == 4))
        top = heights >= 300.0
        self.assertTrue(np.all(result[10:30][top[10:30]] == 4))
        low = heights < 200.0
        self.assertTrue(np.all(result[10:20][low[10:20]] == 2))
        self.assertTrue(np.all(result[20:30][low[20:30]] == 3))
        band = (heights >= 200.0) & (heights < 300.0)
        changed = (result[10:30] == 4) & band[10:30]
        self.assertTrue(changed.any())
        self.assertFalse(changed[band[10:30]].all())

    def test_default_still_only_biome_1(self):
        index = np.array([[1, 2, 3]], dtype=np.uint8)
        heights = np.array([[500, 500, 500]], dtype=np.float32)
        result = thin_forest_by_height(index, heights, 0.0, 340.0, 0)
        self.assertEqual(result.tolist(), [[0, 2, 3]])


if __name__ == "__main__":
    unittest.main()
