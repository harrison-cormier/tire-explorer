"""
Calibration and sanity checks for tire_model. Each test names the published result or modelling
assumption it protects. SOURCES.md says which are supported by a published test and which are judgement values.

Copyright 2026 Harrison Cormier, Ashley Pacek and Varvara Blinova.
"""

import math
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import tire_model as tm

SUV = "Compact SUV (225/65R17)"


def run(compound="All-season", surface="dry", temp=20, speed=80, width=225, aspect=65, rim=17, tread=8.0,
        pressure=35, vehicle=SUV):
    cfg = dict(compound=compound, width=width, aspect=aspect, rim=rim, tread=tread, pressure=pressure)
    env = dict(vehicle=vehicle, surface=surface, temp=temp, speed=speed)
    return tm.evaluate(cfg, env)


def test_geometry_of_factory_size():
    geo = tm.geometry(225, 65, 17)
    assert geo["sidewall"] == pytest.approx(146.25)
    assert geo["diameter"] == pytest.approx(724.3)


def test_exact_aspect_holds_diameter():
    target = tm.geometry(225, 65, 17)["diameter"]
    aspect = tm.exact_aspect(245, 18, target)
    assert tm.geometry(245, aspect, 18)["diameter"] == pytest.approx(target)


def test_pressure_falls_about_one_psi_per_five_to_six_degrees():
    assert tm.pressure_at_temperature(35, -8) == pytest.approx(30.3, abs=0.3)
    assert tm.pressure_at_temperature(35, 20) == pytest.approx(35)


def test_dry_braking_from_100_is_in_the_tested_range():
    assert 34 < run(compound="Summer", speed=100)["distance"] < 40
    assert 38 < run(compound="All-season", speed=100)["distance"] < 44


def test_winter_tire_is_10_to_20_percent_longer_than_summer_on_cool_dry_road():
    ratio = run(compound="Winter", temp=5.5, speed=100)["distance"] / run(compound="Summer", temp=5.5, speed=100)["distance"]
    assert 1.10 < ratio < 1.20


def test_wet_crossover_between_all_season_and_summer_sits_between_10_and_15_degrees():
    assert run("All-season", "wet", 6)["distance"] < run("Summer", "wet", 6)["distance"]
    assert run("Summer", "wet", 15)["distance"] < run("All-season", "wet", 15)["distance"]


def test_summer_tire_needs_at_least_twice_the_distance_on_packed_snow():
    assert run("Summer", "snow", -10)["distance"] > 2 * run("Winter", "snow", -10)["distance"]


def test_tire_types_rank_in_order_on_snow_and_ice():
    for surface, temp in (("snow", -10), ("ice", -5)):
        distances = [run(c, surface, temp)["distance"] for c in ("Winter", "All-weather (3PMSF)", "All-season", "Summer")]
        assert distances == sorted(distances)


def test_width_barely_matters_on_packed_snow():
    narrow = run("Winter", "snow", -10, width=225)["distance"]
    wide = run("Winter", "snow", -10, width=255, aspect=tm.exact_aspect(255, 17, 724.3))["distance"]
    assert abs(wide / narrow - 1) < 0.01


def test_narrower_is_better_in_slush_and_wider_is_better_on_dry():
    aspect = lambda w: tm.exact_aspect(w, 17, 724.3)
    assert run("Winter", "slush", 0, width=205, aspect=aspect(205))["distance"] < run("Winter", "slush", 0, width=245, aspect=aspect(245))["distance"]
    assert run("Summer", "dry", 25, width=245, aspect=aspect(245))["distance"] < run("Summer", "dry", 25, width=205, aspect=aspect(205))["distance"]


def tread_ratio(tread, new=8.0, **kwargs):
    return run(tread=tread, **kwargs)["distance"] / run(tread=new, **kwargs)["distance"]


GOLF = dict(vehicle="Compact car (205/55R16)", pressure=33)


def test_snow_braking_with_worn_tread_matches_the_adac_worn_tire_test():
    """ADAC, braking from 30 km/h on snow: performance down 12.4% at 4 mm; distance 20.5% longer at 2 mm."""
    snow = dict(compound="Winter", surface="snow", temp=-10, speed=30)
    assert 1.11 < tread_ratio(4.0, **snow) < 1.15
    assert 1.19 < tread_ratio(2.0, **snow) < 1.26


def test_wet_braking_with_worn_tread_matches_the_adac_worn_tire_test():
    """ADAC, winter tires in 185/65 R15, about 80 km/h: 31.9 m new, 31.4 m at 4 mm, 37.3 m at 2 mm (+17%)."""
    wet = dict(compound="Winter", surface="wet", temp=10, speed=80, width=185, aspect=65, rim=15, **GOLF)
    assert 0.98 < tread_ratio(4.0, **wet) < 1.04
    assert 1.14 < tread_ratio(2.0, **wet) < 1.22


def test_wet_braking_with_worn_tread_at_highway_speed_matches_tire_rack():
    """
    Tire Rack, new (10/32 in) against 4/32 and 2/32 in. From 70 mph, 205/55R16 on a sedan: 195.2, 290.0 and
    378.8 ft; P255/65R17 on a pickup: 255.9, 377.8 and 499.5 ft. From 60 mph the 2/32 in tires needed 95%
    more on a sedan and 33% more on a light truck, so the model is held between the two.
    """
    car = dict(surface="wet", temp=21, width=205, aspect=55, rim=16, new=7.9, **GOLF)
    truck = dict(surface="wet", temp=21, width=255, rim=17, new=7.9, vehicle="Half-ton pickup (275/65R18)")
    for setup in (car, truck):
        assert tread_ratio(3.2, speed=112.7, **setup) == pytest.approx(1.48, abs=0.07)
        assert tread_ratio(1.6, speed=112.7, **setup) == pytest.approx(1.95, abs=0.10)
        assert 1.33 < tread_ratio(1.6, speed=96.6, **setup) < 1.95


def test_cold_wet_road_gaps_match_the_published_tests():
    """
    What Car?, 50 mph at 4 °C: winter 4.0 m shorter than summer. Tyre Reviews, 80 km/h: all-season almost
    6.5 m shorter than summer at 2 °C, comparable at 12 °C, and summer nearly 3 m shorter at 17 °C.
    """
    def gap(longer, shorter, temp, speed=80):
        return run(longer, "wet", temp, speed)["distance"] - run(shorter, "wet", temp, speed)["distance"]
    assert gap("Summer", "Winter", 4, 80.5) == pytest.approx(4.0, abs=0.5)
    assert gap("Summer", "All-season", 2) == pytest.approx(6.5, abs=0.5)
    assert gap("Summer", "All-season", 12) == pytest.approx(0, abs=0.7)
    assert gap("All-season", "Summer", 17) == pytest.approx(3.0, abs=0.7)


def test_ice_braking_ratios_sit_with_the_published_tests():
    """
    Tire Rack, 12 mph: all-season 53.6 ft, studless winter 35.1 ft (1.53 times). Tire Rack, 10 mph: summer 47 ft,
    all-season 39 ft 10 in, winter 21 ft 2 in (1.88 times; summer 1.18 times all-season). What Car?, 12 mph:
    summer 19.0 m, winter 12.5 m (1.52 times). Tests differ, so the model is held inside their range.
    """
    summer, all_season, winter = (run(c, "ice", -5, 19.3)["distance"] for c in ("Summer", "All-season", "Winter"))
    assert 1.53 < all_season / winter < 1.88
    assert summer / all_season == pytest.approx(1.18, abs=0.05)
    assert 1.52 < summer / winter < 2.22


def test_hydroplaning_onset_matches_the_adac_speeds_in_7_mm_of_water():
    """
    ADAC width test: 225 mm tires let go at about 70 km/h, 195 mm tires well above 80 km/h. Tyre Reviews found
    73 to 79 km/h for 225/45 R17. ADAC worn-tire test: reserves down 12% at 4 mm and 22% at 2 mm.
    """
    def onset(width, aspect, rim, tread=8.0):
        return run("Winter", "flood", 10, width=width, aspect=aspect, rim=rim, tread=tread, **GOLF)["v_hp"]
    assert tm.WATER_DEPTH_MM["flood"] == 7.0
    assert 68 < onset(225, 40, 18) < 76
    assert 82 < onset(195, 65, 15) < 90
    assert onset(185, 65, 15, 4.0) / onset(185, 65, 15) == pytest.approx(0.88, abs=0.02)
    assert onset(185, 65, 15, 2.0) / onset(185, 65, 15) == pytest.approx(0.78, abs=0.03)


def test_wider_tire_stops_no_later_on_a_wet_road_at_80():
    """ADAC, summer width comparison: wider tires are ahead on wet roads. No distance is published."""
    narrow = run("Summer", "wet", 20, width=195, aspect=65, rim=15, **GOLF)["distance"]
    wide = run("Summer", "wet", 20, width=225, aspect=40, rim=18, **GOLF)["distance"]
    assert wide < narrow - 0.3


def test_factory_sizes_share_one_hydroplaning_onset_at_equal_pressure():
    """Modelling assumption: each factory size suits its vehicle's weight, so width counts against that size."""
    onsets = []
    for vehicle, spec in tm.VEHICLES.items():
        width, aspect, rim = spec["oem"]
        onsets.append(run(surface="flood", width=width, aspect=aspect, rim=rim, vehicle=vehicle)["v_hp"])
    assert max(onsets) - min(onsets) < 0.1


def test_width_lowers_onset_in_slush_as_much_as_in_standing_water():
    """Modelling assumption: slush takes the width effect of the ADAC standing water test."""
    def loss(surface):
        wide = run("Winter", surface, 0, width=255, aspect=tm.exact_aspect(255, 17, 724.3))
        return wide["v_hp"] / run("Winter", surface, 0)["v_hp"]
    assert loss("slush") == pytest.approx(loss("flood"))
    assert loss("slush") < 0.90


def test_ice_grip_improves_as_it_gets_colder():
    assert run("Winter", "ice", -20)["distance"] < run("Winter", "ice", -1)["distance"]


def test_hydroplaning_speed_responds_to_width_wear_and_pressure():
    base = run(surface="flood")["v_hp"]
    assert run(surface="flood", width=255, aspect=tm.exact_aspect(255, 17, 724.3))["v_hp"] < base
    assert run(surface="flood", tread=2.0)["v_hp"] < base
    assert run(surface="flood", pressure=28)["v_hp"] < base
    assert 75 < base < 95


def test_no_hydroplaning_speed_without_a_water_film():
    assert run(surface="dry")["v_hp"] is None
    assert run("Winter", "snow", -10)["v_hp"] is None


@pytest.mark.parametrize("surface,tread,width", [("flood", 1.6, 255), ("slush", 4.0, 245), ("wet", 8.0, 205), ("dry", 8.0, 225)])
def test_cornering_speed_satisfies_the_grip_equation(surface, tread, width):
    result = run(surface=surface, temp=5, tread=tread, width=width)
    v = result["corner"]
    limit = 3.6 * math.sqrt(0.95 * result["mu"] * tm.film_factor(v, result["v_hp"]) * tm.G * tm.RAMP_RADIUS_M)
    assert v == pytest.approx(limit, abs=0.05)


def test_slip_peak_arrives_earlier_on_low_grip_surfaces():
    peaks = [run("Winter", s, -5)["peak_slip"] for s in ("dry", "snow", "ice")]
    assert peaks == sorted(peaks, reverse=True)
    assert run("Winter", "ice", -5)["locked_mu"] < run("Winter", "ice", -5)["mu"]


def test_speed_at_distance_is_zero_once_stopped():
    result = run()
    assert tm.speed_at_distance(result["profile"], result["distance"] + 1) == 0
    assert tm.speed_at_distance(result["profile"], 0) == pytest.approx(80)


def test_every_vehicle_surface_and_tire_type_evaluates():
    for vehicle, spec in tm.VEHICLES.items():
        width, aspect, rim = spec["oem"]
        for surface in ("dry", "wet", "flood", "slush", "snow", "ice"):
            for compound in tm.COMPOUNDS:
                result = run(compound, surface, -5, width=width, aspect=aspect, rim=rim, vehicle=vehicle, pressure=spec["placard"])
                assert result["distance"] > 0 and math.isfinite(result["distance"])
