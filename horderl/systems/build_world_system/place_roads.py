import random
from typing import List

from engine import core
from engine.components import Coordinates
from engine.utilities import (
    distance_squared,
    get_3_by_3_box,
    get_3_by_3_square,
)
from horderl.components.house_structure import HouseStructure
from horderl.components.tags.town_center_flag import TownCenterFlag

from ...content.terrain.roads import connect_point_to_road_network, make_road


def place_roads(scene):
    """Place roads in the world according to WorldParameters."""
    logger = core.get_logger(__name__)
    logger.info("placing roads in town")
    houses: List[HouseStructure] = scene.cm.get(
        HouseStructure, project=lambda hs: hs.house_id
    )
    house_coords: List[Coordinates] = [
        scene.cm.get_one(Coordinates, entity=house) for house in houses
    ]

    _add_town_center(house_coords, scene)
    _connect_houses_to_road(house_coords, scene)
    _draw_road_across_map(scene)
    logger.info("roads placed.")


def _add_town_center(house_coords, scene):
    occupied = {c.position for c in scene.cm.get(Coordinates)}
    x, y = _get_town_center(house_coords, scene.config, occupied)
    for point in get_3_by_3_box(x, y):
        if point not in occupied:
            scene.cm.add(*make_road(*point)[1])
    town_center = make_road(x, y)
    town_center[1].append(TownCenterFlag(entity=town_center[0]))
    scene.cm.add(*town_center[1])


def _get_town_center(house_coords, config, occupied):
    avg_x = int(sum(c.x for c in house_coords) / len(house_coords))
    avg_y = int(sum(c.y for c in house_coords) / len(house_coords))
    x, y = avg_x, avg_y
    for _ in range(100):
        if not (
            0 < x < config.map_width - 1 and 0 < y < config.map_height - 1
        ):
            break
        if get_3_by_3_square(x, y).isdisjoint(occupied):
            return x, y
        x += random.randint(-2, 2)
        y += random.randint(-2, 2)

    # If the search leaves the map, prefer a clear square near the houses.
    candidates = (
        (x, y)
        for x in range(1, config.map_width - 1)
        for y in range(1, config.map_height - 1)
        if (x, y) not in occupied
    )
    return min(
        candidates,
        key=lambda p: (
            len(get_3_by_3_box(*p) & occupied),
            distance_squared(*p, avg_x, avg_y),
        ),
    )


def _connect_houses_to_road(house_coords, scene):
    for coord in house_coords:
        connect_point_to_road_network(scene, coord.position, trim_start=2)


def _draw_road_across_map(scene):
    start = (0, random.randint(2, scene.config.map_width - 3))
    connect_point_to_road_network(scene, start)
    end = (
        scene.config.map_width - 1,
        random.randint(2, scene.config.map_height - 3),
    )
    connect_point_to_road_network(scene, end)
