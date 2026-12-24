"""
Checks that the judgement values quoted in SOURCES.md are the ones the model and the page use.

Copyright 2026 Harrison Cormier, Ashley Pacek and Varvara Blinova.
"""

import re
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import tire_model as tm

SOURCES = (ROOT / "SOURCES.md").read_text(encoding="utf-8")
APP = (ROOT / "app.py").read_text(encoding="utf-8")
SUV = "Compact SUV (225/65R17)"


def run(compound="Summer", surface="dry", tread=8.0, pressure=35, temp=20):
    cfg = dict(compound=compound, width=225, aspect=65, rim=17, tread=tread, pressure=pressure)
    return tm.evaluate(cfg, dict(vehicle=SUV, surface=surface, temp=temp, speed=80))


def page_constant(name):
    return re.search(rf"^{name} = (.+)$", APP, re.M).group(1)


@pytest.mark.parametrize("text", [
    f"wet road ({tm.WATER_DEPTH_MM['wet']:.0f} mm) and slush ({tm.WATER_DEPTH_MM['slush']:.0f} mm)",
    f"Standing water uses {tm.WATER_DEPTH_MM['flood']:.0f} mm",
    f"New tread is {tm.NEW_TREAD_MM:.0f} mm",
    f"curve of {tm.RAMP_RADIUS_M} m radius",
    f"{tm.LAND_RATIO['Summer']} for summer, {tm.LAND_RATIO['All-season']} for all-season, "
    f"{tm.LAND_RATIO['All-weather (3PMSF)']} for all-weather and {tm.LAND_RATIO['Winter']} for winter",
    f"height of {tm.CG_HEIGHT_RATIO} of the wheelbase",
    f"(c3 = {tm.BURCKHARDT['ice'][2]})",
])
def test_listed_model_constants_are_current(text):
    assert text in SOURCES


def test_listed_page_values_are_current():
    km = int(re.search(r"^\s+km = (\d+)$", APP, re.M).group(1))
    assert f"{page_constant('REACTION_S')} s driver reaction time" in SOURCES
    assert f"car length of {page_constant('CAR_LENGTH_M')} m" in SOURCES
    assert f"{km:,} km a year" in SOURCES


def test_listed_rules_match_what_the_model_does():
    assert run(pressure=28)["mu"] / run()["mu"] == pytest.approx(0.98)
    assert run()["patch_width"] / 225 == pytest.approx(0.78)
    assert run(tread=7.0)["mu"] / run()["mu"] == pytest.approx(1.005)
    assert run(surface="ice", temp=-5, tread=7.0)["mu"] / run(surface="ice", temp=-5)["mu"] == pytest.approx(0.99)
    assert tm.BURCKHARDT["slush"] == tm.BURCKHARDT["snow"] and tm.BURCKHARDT["flood"] == tm.BURCKHARDT["wet"]
    ice = run("Winter", "ice", temp=-5)
    assert 1 - ice["locked_mu"] / ice["mu"] == pytest.approx(0.20, abs=0.01)


def test_vehicle_class_does_not_change_stopping_distance_at_factory_size():
    distances = set()
    for name, spec in tm.VEHICLES.items():
        width, aspect, rim = spec["oem"]
        cfg = dict(compound="All-season", width=width, aspect=aspect, rim=rim, tread=8.0, pressure=spec["placard"])
        distances.add(round(tm.evaluate(cfg, dict(vehicle=name, surface="dry", temp=20, speed=80))["distance"], 6))
    assert len(distances) == 1
