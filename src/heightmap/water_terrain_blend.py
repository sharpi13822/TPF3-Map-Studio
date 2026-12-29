"""
Terrain-Anpassung ans Wasserniveau.

TPF2/TPF3 kennen kein Gefälle beim Wasser (Flüsse/Seen sind immer eine
flache Ebene) - bei echten Höhendaten führt das dazu, dass Flüsse und
Seen "trockenfallen", sobald das reale Gelände an einer Stelle über
dem gewählten Wasserniveau liegt. Bisher musste man das von Hand
nachbessern (Canyons graben oder Wasser manuell aufmalen).

Diese Funktion senkt das Gelände automatisch sanft auf Wasserniveau ab:
- Innerhalb einer Wasserfläche/eines Wasserwegs: feste Zieltiefe
- In einem Übergangsbereich darum herum: weiche Überblendung
- Weiter weg: Original-Gelände bleibt unangetastet

Das verfälscht die reale Geländehöhe in einem schmalen Streifen um
jedes Gewässer - bewusster Kompromiss zwischen "geografisch exakt" und
"ohne Nacharbeit im Spiel nutzbar" (Idee stammt von einem
Community-Mitglied).
"""

from __future__ import annotations

import math

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import distance_transform_edt, gaussian_filter, label

from src.osm.objects.osm_data import OSMData
from src.osm.osm_filter import OSMFilter
from src.tpf2.tpf2_geometry import TPF2Geometry


def _latlon_to_pixel(
    geometry: TPF2Geometry,
    lat: float,
    lon: float,
    width_m: float,
    height_m: float,
    w_px: int,
    h_px: int,
) -> tuple[float, float] | None:
    """
    Wandelt einen OSM-Punkt in eine Pixelkoordinate im Hoehenraster um -
    exakt dieselbe Gitterdefinition wie in heightmap_exporter._sample_grid,
    damit Wassermaske und Hoehenraster pixelgenau zueinander passen.
    """

    x, y = geometry.convert(lat, lon)

    col = (x + width_m / 2) / (width_m / w_px) - 0.5
    row = (height_m / 2 - y) / (height_m / h_px) - 0.5

    return (col, row)


def filter_small_water_bodies(
    water_mask: np.ndarray,
    min_area_px: float,
) -> np.ndarray:
    """
    Entfernt zusammenhängende Wasserflächen unter min_area_px Pixeln aus
    der Maske. Sehr kleine, isolierte Gewässer (1-2 Pixel - z.B.
    einzelne Toteislöcher/Tümpel in einem Filz/Moor) erzeugen bei der
    Terrain-Anpassung eher kraterartige Vertiefungen als saubere kleine
    Teiche, weil der Übergangsbereich meist größer ist als die Fläche
    selbst. Diese Flächen bleiben stattdessen unverändertes
    Original-Gelände - nur groß genuge, zusammenhängende Gewässer
    werden angepasst.

    Liefert eine NEUE Maske, verändert water_mask nicht.
    """

    labeled, num_features = label(water_mask, structure=np.ones((3, 3), dtype=int))

    if num_features == 0:
        return water_mask.copy()

    sizes = np.bincount(labeled.ravel())

    # sizes[0] ist der Hintergrund (Label 0), nie ein Gewaesser.
    keep_mask = sizes >= min_area_px
    keep_mask[0] = False

    return keep_mask[labeled]


def assemble_rings(node_lists: list[list[int]]) -> list[list[int]]:
    """
    Setzt die Teilstuecke (Wege) eines Multipolygons zu Ringen zusammen.

    Grosse Wasserflaechen wie der Rhein bestehen in OSM aus vielen
    einzelnen Uferwegen, die zusammen erst einen geschlossenen Ring ergeben.
    Wuerde jeder Weg fuer sich als Polygon gefuellt, entstuenden gerade
    Verbindungslinien quer ueber das Land (Keile und Streifen). Deshalb
    werden die Wege ueber gemeinsame Endpunkte zu Ketten verbunden. Das
    Ergebnis sind geschlossene Ringe (erster == letzter Knoten) oder, wenn
    Teilstuecke fehlen, offene Ketten.
    """

    chains = [list(nodes) for nodes in node_lists if len(nodes) >= 2]

    rings: list[list[int]] = []

    while chains:

        chain = chains.pop()

        while chain[0] != chain[-1]:

            joined = False

            for index, other in enumerate(chains):

                if other[0] == chain[-1]:
                    chain = chain + other[1:]
                elif other[-1] == chain[-1]:
                    chain = chain + other[-2::-1]
                elif other[-1] == chain[0]:
                    chain = other + chain[1:]
                elif other[0] == chain[0]:
                    chain = other[::-1] + chain[1:]
                else:
                    continue

                chains.pop(index)

                joined = True

                break

            if not joined:
                break

        rings.append(chain)

    return rings


def ring_is_usable(points: list[tuple[float, float]]) -> bool:
    """
    Ein geschlossener Ring ist immer brauchbar. Eine offene Kette (es
    fehlen Wege) darf nur gefuellt werden, wenn ihre Anfangs- und Endpunkte
    nahe beieinander liegen - sonst entsteht beim Schliessen eine lange
    gerade Linie quer durchs Gelaende.
    """

    if len(points) < 3:
        return False

    if points[0] == points[-1]:
        return True

    length = sum(
        math.dist(points[i], points[i + 1])
        for i in range(len(points) - 1)
    )

    chord = math.dist(points[0], points[-1])

    return length > 0 and chord < 0.3 * length


def ring_area_m2(latlons) -> float:
    """
    Flaeche eines geschlossenen Rings aus (lat, lon)-Punkten in m²
    (oertliche Plattkarte um die Ringmitte, fuer kleine Gewaesser genau
    genug). Weniger als drei Punkte = 0.
    """

    if len(latlons) < 3:
        return 0.0

    lat0 = sum(p[0] for p in latlons) / len(latlons)
    kx = 111320.0 * math.cos(math.radians(lat0))
    ky = 110540.0

    xs = [p[1] * kx for p in latlons]
    ys = [p[0] * ky for p in latlons]

    total = 0.0
    n = len(xs)
    for i in range(n):
        j = (i + 1) % n
        total += xs[i] * ys[j] - xs[j] * ys[i]

    return abs(total) / 2.0


NAME_TAG_KEYS = ("official_name", "alt_name", "short_name", "loc_name")
RIVER_AREA_WATER = frozenset({"river", "canal", "oxbow", "stream", "lock", "rapids"})


def normalize_name_filter(name_filter) -> tuple[str, ...]:
    """
    "Donau, Kamp; Traisen" oder ["Donau", " kamp "] -> ("donau", "kamp", ...).
    Leere Teile fallen weg, doppelte auch.
    """

    if not name_filter:
        return ()

    if isinstance(name_filter, str):
        parts = name_filter.replace(";", ",").split(",")
    else:
        parts = list(name_filter)

    result = []
    for part in parts:
        text = str(part).strip().lower()
        if text and text not in result:
            result.append(text)

    return tuple(result)


def name_matches(tags, names) -> bool:
    """Enthält einer der Namen (name, name:de, official_name ...) einen der Teile?"""

    if not names:
        return True

    for key, value in (tags or {}).items():
        if key == "name" or key.startswith("name:") or key in NAME_TAG_KEYS:
            text = str(value).lower()
            if any(part in text for part in names):
                return True

    return False


def is_river_area(tags) -> bool:
    """Fluss-/Kanalfläche (natural=water + water=river, alte waterway=riverbank)."""

    tags = tags or {}
    return tags.get("water") in RIVER_AREA_WATER or tags.get("waterway") == "riverbank"


def build_water_mask(
    osm: OSMData,
    selection,
    w_px: int,
    h_px: int,
    waterway_width_px: int = 3,
    waterway_types: frozenset[str] | None = None,
    min_area_m2: float = 0.0,
    name_filter=None,
) -> np.ndarray:
    """
    Baut eine binäre Maske (True=Wasser) in derselben Auflösung wie das
    Höhenraster, aus den geladenen OSM-Wasserflächen (inkl. Inseln bei
    Multipolygonen) und Wasserwegen (als Linien mit fester Pixelbreite).

    waterway_types: Beschränkt die Wasserwege auf bestimmte OSM-Werte des
    Tags "waterway" (z.B. {"river", "canal"} - ohne Bäche/Gräben). None =
    alle Wasserwege. Wasserflächen (Seen, Teiche, breite Flüsse als
    Fläche) sind davon nicht betroffen.

    min_area_m2: Wasserflächen (Seen, Teiche, Kiesgruben ...) mit weniger
    echter Fläche werden ausgelassen. Bei Multipolygonen zählt die Summe
    der äußeren Ringe minus Inseln. 0 = alle Flächen.

    name_filter: Liste von Namensteilen (z. B. ["Donau", "Kamp"]). Dann
    zählen nur Flüsse und Wasserflächen, deren OSM-Name einen davon enthält
    (Groß-/Kleinschreibung egal). Unbenannte Flussflächen (water=river,
    Uferflächen) bleiben, wenn sie einen ausgewählten Fluss berühren -
    viele Flussflächen tragen in OSM keinen Namen. Leer/None = alle.
    """

    center_lat, center_lon = selection.center
    geometry = TPF2Geometry(center_lat, center_lon, selection.rotation_deg, getattr(selection, "scale_factor", 1.0))
    width_m, height_m = selection.width_m, selection.height_m

    mask_img = Image.new("L", (w_px, h_px), 0)
    draw = ImageDraw.Draw(mask_img)

    def way_points(way):
        return node_points(way.nodes)

    def node_latlons(node_ids):
        result = []
        for node_id in node_ids:
            node = osm.nodes.get(node_id)
            if node is not None:
                result.append((node.lat, node.lon))
        return result

    def too_small(area_m2: float) -> bool:
        return min_area_m2 > 0 and area_m2 < min_area_m2

    names = normalize_name_filter(name_filter)

    def node_points(node_ids):
        points = []
        for node_id in node_ids:
            node = osm.nodes.get(node_id)
            if node is None:
                continue
            points.append(
                _latlon_to_pixel(
                    geometry, node.lat, node.lon, width_m, height_m, w_px, h_px
                )
            )
        return points

    # Bei Namensauswahl: Linien der ausgewählten Flüsse vorab, damit
    # unbenannte Flussflächen daran erkannt werden können.
    line_arr = None
    if names:
        line_img = Image.new("L", (w_px, h_px), 0)
        line_draw = ImageDraw.Draw(line_img)
        check_types = waterway_types if waterway_types else frozenset({"river", "canal"})
        for way in OSMFilter.waterways(osm):
            if way.tags.get("waterway") not in check_types or not name_matches(way.tags, names):
                continue
            points = way_points(way)
            if len(points) >= 2:
                line_draw.line(points, fill=255, width=max(3, waterway_width_px))
        line_arr = np.array(line_img, dtype=bool)

    def touches_line(rings) -> bool:
        pts = [p for ring in rings for p in ring]
        if line_arr is None or not pts:
            return False
        x0 = max(0, int(min(p[0] for p in pts)) - 1)
        y0 = max(0, int(min(p[1] for p in pts)) - 1)
        x1 = min(w_px, int(max(p[0] for p in pts)) + 2)
        y1 = min(h_px, int(max(p[1] for p in pts)) + 2)
        if x1 <= x0 or y1 <= y0:
            return False
        part = line_arr[y0:y1, x0:x1]
        if not part.any():
            return False
        small = Image.new("L", (x1 - x0, y1 - y0), 0)
        small_draw = ImageDraw.Draw(small)
        for ring in rings:
            if len(ring) >= 3:
                small_draw.polygon([(x - x0, y - y0) for x, y in ring], fill=255)
        return bool((np.array(small, dtype=bool) & part).any())

    def keep_area(tags, rings) -> bool:
        if not names or name_matches(tags, names):
            return True
        return is_river_area(tags) and touches_line(rings)

    # Eigenständige Wasserflächen (einfache geschlossene Polygone)
    for way in OSMFilter.water_ways(osm):
        if too_small(ring_area_m2(node_latlons(way.nodes))):
            continue
        points = way_points(way)
        if ring_is_usable(points) and keep_area(way.tags, [points]):
            draw.polygon(points, fill=255)

    # Multipolygone: äußere Ringe füllen, innere Ringe (Inseln) wieder
    # aushöhlen (Reihenfolge: erst alle äußeren, dann alle inneren, so
    # bleibt eine Insel auch dann ausgehöhlt, wenn ein äußerer Ring
    # zufällig danach nochmal darüber gezeichnet würde).
    for relation in OSMFilter.water_relations(osm):

        outer_ways, inner_ways = [], []

        for member in relation.members:
            if member.type != "way":
                continue
            way = osm.ways.get(member.ref)
            if way is None:
                continue
            (inner_ways if member.role == "inner" else outer_ways).append(way)

        outer_rings = assemble_rings([w.nodes for w in outer_ways])
        inner_rings = assemble_rings([w.nodes for w in inner_ways])

        if min_area_m2 > 0:
            area = sum(ring_area_m2(node_latlons(r)) for r in outer_rings)
            area -= sum(ring_area_m2(node_latlons(r)) for r in inner_rings)
            if too_small(area):
                continue

        if names and not keep_area(relation.tags, [node_points(r) for r in outer_rings]):
            continue

        for ring in outer_rings:
            points = node_points(ring)
            if ring_is_usable(points):
                draw.polygon(points, fill=255)

        for ring in inner_rings:
            points = node_points(ring)
            if ring_is_usable(points):
                draw.polygon(points, fill=0)

    # Wasserwege (Flüsse/Bäche) - als Linie mit fester Breite, da sie in
    # OSM nur als Mittellinie ohne Flächen-Geometrie vorliegen.
    for way in OSMFilter.waterways(osm):

        if (
            waterway_types is not None
            and way.tags.get("waterway") not in waterway_types
        ):
            continue

        if names and not name_matches(way.tags, names):
            continue

        points = way_points(way)
        if len(points) >= 2:
            draw.line(points, fill=255, width=waterway_width_px)

    return np.array(mask_img, dtype=bool)


def smooth_underwater(
    heightmap: np.ndarray,
    water_level_m: float,
    sigma_m: float,
    pixel_size_m: float,
    full_depth_m: float = 2.0,
) -> np.ndarray:
    """
    Zeichnet das Gelaende UNTERHALB des Wasserspiegels weich (Flussbett,
    Seegrund, tiefe Senken), damit dort keine Stufen, Rillen oder Krater
    bleiben.

    Es wird nur zwischen Pixeln gemittelt, die selbst unter Wasser liegen
    (normierte Faltung). Dadurch bleibt jeder Wert unter dem Wasserspiegel und
    die Uferlinie verschiebt sich nicht. Direkt am Ufer (Tiefe 0) ist die
    Glaettung aus und steigt bis full_depth_m Wassertiefe auf volle Staerke,
    so dass die Uferkante nicht steiler wird.

    Liefert eine NEUE Kopie, heightmap bleibt unveraendert.
    """

    heights = heightmap.astype(np.float32, copy=False)

    level = np.float32(water_level_m)

    below = heights < level

    if sigma_m <= 0 or not below.any():
        return heightmap.copy()

    sigma_px = max(0.5, sigma_m / pixel_size_m)

    mask = below.astype(np.float32)

    numerator = gaussian_filter(
        heights * mask, sigma=sigma_px, mode="nearest", truncate=3.0
    )

    denominator = gaussian_filter(
        mask, sigma=sigma_px, mode="nearest", truncate=3.0
    )

    smooth = np.where(
        denominator > 1e-4,
        numerator / np.maximum(denominator, 1e-4),
        heights,
    ).astype(np.float32)

    del numerator, denominator, mask

    depth = level - heights

    weight = np.clip(depth / np.float32(max(full_depth_m, 0.1)), 0.0, 1.0)

    result = np.where(below, heights * (1 - weight) + smooth * weight, heights)

    return result.astype(heightmap.dtype, copy=False)


def blend_terrain_to_water(
    heightmap: np.ndarray,
    water_mask: np.ndarray,
    water_level_m: float,
    transition_m: float,
    pixel_size_m: float,
    water_depth_m: float = 1.0,
    min_area_px: float | None = None,
    max_height_above_water_m: float | None = None,
    underwater_smoothing_m: float | None = None,
) -> np.ndarray:
    """
    Passt das Terrain sanft an das Wasserniveau an. Liefert eine NEUE
    Kopie - das übergebene heightmap-Array bleibt unverändert.

    - Innerhalb von water_mask: feste Zieltiefe (water_level_m - water_depth_m)
    - Im Übergangsbereich (transition_m Meter um das Wasser herum):
      weiche Überblendung (Smoothstep) zwischen Zieltiefe und Original
    - Weiter weg: Original-Höhe unverändert

    min_area_px: zusammenhängende Wasserflächen kleiner als dieser
    Pixelwert werden von der Anpassung ausgenommen (siehe
    filter_small_water_bodies - verhindert kraterartige Artefakte bei
    winzigen Gewässern). Ohne Angabe wird automatisch die Kreisfläche
    des Übergangsbereichs selbst verwendet - ein Gewässer sollte
    mindestens so groß wie sein eigener Übergangsbereich sein, damit
    ein sauberer "Kern" entsteht statt nur ein Trichter.

    max_height_above_water_m: Nur Wasserpixel, deren ORIGINALE Höhe höchstens
    so viel über water_level_m liegt, werden angepasst. Gewässer, die
    natürlich viel höher liegen (Bäche in den Bergen, Bergseen), bleiben
    unangetastet - sonst würden sie tief ins Gelände geschnitten und zu
    Schluchten. None = keine Begrenzung (altes Verhalten).

    underwater_smoothing_m: Wird ein Wert angegeben (Sigma in Metern, im
    Studio die halbe Uebergangsbreite), wird das Gelaende unterhalb von
    water_level_m zusaetzlich weichgezeichnet (siehe smooth_underwater) -
    auch dort, wo kein OSM-Wasser liegt.
    """

    if heightmap.shape != water_mask.shape:
        raise ValueError(
            "heightmap und water_mask müssen dieselbe Form haben "
            f"({heightmap.shape} != {water_mask.shape})"
        )

    transition_px = max(1.0, transition_m / pixel_size_m)

    if min_area_px is None:
        min_area_px = math.pi * transition_px ** 2

    active_mask = water_mask

    if max_height_above_water_m is not None:
        active_mask = water_mask & (
            heightmap <= water_level_m + max_height_above_water_m
        )

    filtered_mask = filter_small_water_bodies(active_mask, min_area_px)

    if not filtered_mask.any():
        # Kein (ausreichend grosses) Wasser im Ausschnitt: kein Uebergang
        # noetig, Original unveraendert (nur ggf. unter Wasser glaetten).
        blended = heightmap.copy()

    else:

        # Distanz (in Pixeln) jedes Punkts zum naechsten Wasserpixel;
        # innerhalb des Wassers selbst ist die Distanz 0.
        distance_px = distance_transform_edt(~filtered_mask)

        # Smoothstep: 1 direkt am/im Wasser, 0 ab transition_px Entfernung.
        t = np.clip(1.0 - distance_px / transition_px, 0.0, 1.0)
        weight = t * t * (3 - 2 * t)

        target_height = water_level_m - water_depth_m

        blended = (
            heightmap * (1 - weight) + target_height * weight
        ).astype(heightmap.dtype)

    if underwater_smoothing_m:

        blended = smooth_underwater(
            blended,
            water_level_m,
            underwater_smoothing_m,
            pixel_size_m,
        )

    return blended


def level_terrain_to_rivers(
    heights: np.ndarray,
    active: np.ndarray,
    water_level_m: float,
    pixel_size_m: float,
    reach_m: float = 400.0,
    smooth_m: float = 150.0,
) -> np.ndarray:
    """
    Hebt oder senkt das Gelaende rund um die Gewaesser so, dass der Fluss
    ueberall auf Wasserhoehe liegt - das Relief um ihn herum bleibt.

    Das Spiel kennt nur EINEN Wasserspiegel, ein echter Fluss faellt aber
    ueber die Karte (die Werra z. B. um rund 40 m). Ohne diese Anpassung
    wird der Fluss oberhalb tief in einen Graben mit steilen Waenden
    gegraben und das Tal darunter zu einer Ebene aufgefuellt.

    Je Pixel wird die (laengs des Flusses geglaettete) natuerliche Hoehe des
    naechsten Gewaessers bestimmt; um die Differenz zur Wasserhoehe wird das
    Gelaende verschoben. Der Versatz klingt ueber reach_m weich auf 0 ab,
    weiter weg bleibt das Gelaende unveraendert.
    """

    h = heights.astype(np.float32)

    if reach_m <= 0 or not active.any():
        return h

    sigma = max(1.0, smooth_m / pixel_size_m)

    m = active.astype(np.float32)
    num = gaussian_filter(h * m, sigma)
    den = gaussian_filter(m, sigma)

    river_h = np.where(active, num / np.maximum(den, np.float32(1e-6)), 0.0).astype(
        np.float32
    )

    del num, den, m

    dist_px, idx = distance_transform_edt(~active, return_indices=True)

    nearest_h = river_h[idx[0], idx[1]]

    del idx, river_h

    reach_px = max(1.0, reach_m / pixel_size_m)

    t = np.clip(1.0 - dist_px / reach_px, 0.0, 1.0)
    weight = (t * t * (3 - 2 * t)).astype(np.float32)

    del dist_px, t

    offset = (np.float32(water_level_m) - nearest_h) * weight

    # Nahtstellen zwischen verschiedenen Gewaessern glaetten
    offset = gaussian_filter(offset, max(1.0, reach_px / 6.0))

    return h + offset.astype(np.float32)


def enforce_osm_water(
    heightmap: np.ndarray,
    water_mask: np.ndarray,
    water_level_m: float,
    pixel_size_m: float,
    transition_m: float = 60.0,
    bed_depth_m: float = 8.0,
    bank_height_m: float = 2.0,
    max_height_above_water_m: float | None = 15.0,
    min_area_px: float = 4.0,
    edge_depth_m: float = 2.0,
    core_ramp_m: float = 40.0,
    level_reach_m: float = 400.0,
) -> np.ndarray:
    """
    Wasser nur dort, wo OpenStreetMap Wasser hat.

    Das Spiel kennt nur EINEN Wasserspiegel: alles Gelaende darunter steht
    unter Wasser. Ein Fluss wie der Rhein liegt aber nur wenige Meter unter
    seiner Aue - bei jedem einzelnen Pegel wird dadurch entweder das ganze
    Tal geflutet oder der Fluss faellt trocken. Diese Funktion dreht die
    Logik um:

    - Gelaende ausserhalb der Gewaesser wird mindestens auf
      water_level_m + bank_height_m angehoben: dort kann nie Wasser stehen.
    - Innerhalb der Gewaesser (aus OSM) liegt das Bett am Ufer auf
      water_level_m - edge_depth_m und wird zur Mitte hin bis
      water_level_m - bed_depth_m tiefer (Fahrrinne). core_ramp_m ist der
      Abstand vom Ufer, ab dem die volle Tiefe erreicht ist. Schmale Fluesse
      erreichen die volle Tiefe nur teilweise.
    - Dazwischen glaettet eine Boeschung der Breite transition_m (Smoothstep).

    max_height_above_water_m: Gewaesser, die von Natur aus hoeher als
    Wasserspiegel + Grenze liegen (Baeche und Bergseen), bleiben unangetastet.
    min_area_px: kleinere zusammenhaengende Wasserflaechen werden ignoriert.

    Liefert eine NEUE Kopie, heightmap bleibt unveraendert. Die Wasserlinie
    liegt etwas ausserhalb der OSM-Kante (Boeschung), typisch 0.3 x
    transition_m je Ufer.
    """

    if heightmap.shape != water_mask.shape:
        raise ValueError(
            "heightmap und water_mask müssen dieselbe Form haben "
            f"({heightmap.shape} != {water_mask.shape})"
        )

    heights = heightmap.astype(np.float32)

    active = water_mask

    if max_height_above_water_m is not None:
        active = active & (heights <= water_level_m + max_height_above_water_m)

    if min_area_px:
        active = filter_small_water_bodies(active, min_area_px)

    if not active.any():
        return heightmap.copy()

    # Fluss auf Wasserhoehe legen, Relief drumherum behalten (0 = aus)
    heights = level_terrain_to_rivers(
        heights, active, water_level_m, pixel_size_m, reach_m=level_reach_m
    )

    land = np.maximum(heights, np.float32(water_level_m + bank_height_m))

    # Tiefe des Betts: flach am Ufer, tiefer in der Mitte (Smoothstep ueber
    # den Abstand zum naechsten Ufer innerhalb des Wassers).
    inside_px = distance_transform_edt(active)

    ramp_px = max(1.0, core_ramp_m / pixel_size_m)

    ramp = np.clip(inside_px / ramp_px, 0.0, 1.0)
    ramp = ramp * ramp * (3 - 2 * ramp)

    depth = edge_depth_m + (bed_depth_m - edge_depth_m) * ramp

    bed = (water_level_m - depth).astype(np.float32)

    del inside_px, ramp, depth

    transition_px = max(1.0, transition_m / pixel_size_m)

    distance_px = distance_transform_edt(~active)

    t = np.clip(1.0 - distance_px / transition_px, 0.0, 1.0)
    weight = (t * t * (3 - 2 * t)).astype(np.float32)

    result = land * (1 - weight) + bed * weight

    return result.astype(heightmap.dtype, copy=False)
