import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from engine import core
from engine.component_manager import ComponentManager
from engine.components import Coordinates
from horderl.components.brains.peasant_actor import PeasantActor
from horderl.components.events.start_game_events import StartGame
from horderl.components.relationships.farmed_by import FarmedBy
from horderl.components.season_reset_listeners.move_peasants_out import (
    MovePeasantsOut,
)
from horderl.components.season_reset_listeners.move_player_to_town_center import (
    MovePlayerToTownCenter,
)
from horderl.components.tags.town_center_flag import TownCenterFlag
from horderl.components.world_building.world_parameters import WorldParameters
from horderl.components.worldbuilding_control import WorldbuildingControl
from horderl.config import Config
from horderl.content.allies.peasants import make_peasant
from horderl.content.terrain.roads import make_road
from horderl.scenes.defend_scene import DefendScene
from horderl.systems.build_world_system import build_world_system
from horderl.systems.build_world_system.place_roads import _add_town_center
from horderl.systems.start_game_system import run as run_start_game


class DummyScene:
    """Minimal scene stub exposing a component manager."""

    def __init__(self) -> None:
        """Initialize the scene with a component manager."""
        self.cm = ComponentManager()
        self.player = 1


def test_start_game_system_moves_player_to_town_center():
    scene = DummyScene()
    player_coords = Coordinates(entity=scene.player, x=0, y=0)
    town_center = 2
    flag = TownCenterFlag(entity=town_center)
    town_coords = Coordinates(entity=town_center, x=5, y=7)
    mover = MovePlayerToTownCenter(entity=scene.player)
    scene.cm.add(player_coords, flag, town_coords, mover, StartGame(entity=1))

    run_start_game(scene)

    assert (player_coords.x, player_coords.y) == (5, 7)


def test_new_world_positions_characters_once(monkeypatch):
    """Building a world should position the player and villagers once."""
    scene = DefendScene()
    scene.config = Config()
    scene.on_load()
    world = core.get_id("world")
    control = scene.cm.get_one(WorldbuildingControl, entity=world)
    control.world_parameters_selected = True
    params = WorldParameters(entity=world, world_seed=42)
    scene.cm.add(params)
    monkeypatch.setattr(build_world_system, "place_river", lambda scene: None)
    state = random.getstate()
    try:
        random.seed(params.world_seed)
        build_world_system.run(scene)
    finally:
        random.setstate(state)

    flag = scene.cm.get(TownCenterFlag)[0]
    player = scene.cm.get_one(Coordinates, entity=scene.player)
    assert player.is_at(scene.cm.get_one(Coordinates, entity=flag.entity))
    peasants = scene.cm.get(PeasantActor)
    assert peasants
    for peasant in peasants:
        coords = scene.cm.get_one(Coordinates, entity=peasant.entity)
        assert peasant.state == PeasantActor.State.FARMING
        assert any(
            coords.is_at(scene.cm.get_one(Coordinates, entity=plot.entity))
            for plot in scene.cm.get(FarmedBy)
            if plot.farmer == peasant.entity
        )

    player.x = 0
    build_world_system.run(scene)
    assert player.x == 0


def test_peasant_without_a_plot_leaves_home_for_the_nearest_road():
    """A house can be built even when there is no space for a field."""
    scene = DummyScene()
    peasant, components = make_peasant(core.get_id(), 5, 5)
    scene.cm.add(*components, *make_road(9, 5)[1], *make_road(5, 7)[1])
    scene.cm.add(MovePeasantsOut(entity=2), StartGame(entity=scene.player))

    run_start_game(scene)

    assert scene.cm.get_one(Coordinates, entity=peasant).position == (5, 7)
    actor = scene.cm.get_one(PeasantActor, entity=peasant)
    assert actor.state == PeasantActor.State.WANDERING


def test_town_center_stays_on_the_map(monkeypatch):
    """A blocked center near an edge must not push the player off the map."""
    scene = DummyScene()
    scene.config = Config(map_width=10, map_height=10)
    house = Coordinates(entity=2, x=2, y=2)
    scene.cm.add(house)
    monkeypatch.setattr(random, "randint", lambda low, high: -2)

    _add_town_center([house], scene)

    flag = scene.cm.get(TownCenterFlag)[0]
    x, y = scene.cm.get_one(Coordinates, entity=flag.entity).position

    assert 0 < x < scene.config.map_width - 1
    assert 0 < y < scene.config.map_height - 1
    assert house.distance_from_point(x, y) >= 2
