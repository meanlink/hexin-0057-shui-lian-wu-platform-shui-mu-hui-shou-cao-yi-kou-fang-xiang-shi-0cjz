from domain.kriging import interpolate, interval_bounds
from domain.moves import isolates_outlet
from domain.supplement import choose_cell

GRID = [{"code": f"C{x}{y}", "x": x, "y": y} for x in range(3) for y in range(3)]
SAMPLES = [
    {"cell_code": "C00", "ml": 1.9, "x": 0, "y": 0},
    {"cell_code": "C01", "ml": 1.9, "x": 0, "y": 1},
    {"cell_code": "C02", "ml": 1.9, "x": 0, "y": 2},
    {"cell_code": "C10", "ml": 1.9, "x": 1, "y": 0},
    {"cell_code": "C20", "ml": 1.9, "x": 2, "y": 0},
]


def unmeasured_cells():
    measured = {s["cell_code"] for s in SAMPLES}
    return [
        {"cell_code": code, "predicted_ml": estimate, "kriging_variance": variance}
        for code, estimate, variance in interpolate(
            SAMPLES, [spot for spot in GRID if spot["code"] not in measured],
        )
    ]


def brute_force_choice(baseline, grid, unmeasured, limit):
    measured = {p["cell_code"] for p in baseline}
    spots = {spot["code"]: spot for spot in grid}
    scores = {}
    for candidate in unmeasured:
        code = candidate["cell_code"]
        low, high = interval_bounds(candidate["predicted_ml"], candidate["kriging_variance"])
        targets = [spot for spot in grid if spot["code"] not in measured and spot["code"] != code]
        scores[code] = max(
            sum(
                1 for _cell, estimate, _variance in interpolate(
                    baseline + [{
                        "cell_code": code, "ml": endpoint,
                        "x": spots[code]["x"], "y": spots[code]["y"],
                    }], targets,
                )
                if estimate > limit
            )
            for endpoint in (low, high)
        )
    top = max(scores.values())
    return min(code for code, score in scores.items() if score == top), top


def test_interval_bounds_floor_at_zero():
    assert interval_bounds(1.0, 0.0) == (1.0, 1.0)
    low, high = interval_bounds(0.1, 4.0)
    assert low == 0.0
    assert high > 0.1


def test_choose_cell_matches_brute_force():
    unmeasured = unmeasured_cells()
    designated, crossed = choose_cell(SAMPLES, GRID, unmeasured, 2.0)
    assert (designated, crossed) == brute_force_choice(SAMPLES, GRID, unmeasured, 2.0)
    assert designated == "C11"
    assert crossed == 3


def test_choose_cell_tie_picks_smallest_code():
    unmeasured = unmeasured_cells()
    designated, crossed = choose_cell(SAMPLES, GRID, unmeasured, 1000.0)
    assert crossed == 0
    assert designated == min(row["cell_code"] for row in unmeasured)


def test_isolates_outlet():
    dominant = [
        {"cell_code": "C22", "predicted_ml": 8.0, "kriging_variance": 0.01},
        {"cell_code": "C11", "predicted_ml": 1.0, "kriging_variance": 0.01},
        {"cell_code": "C12", "predicted_ml": 0.5, "kriging_variance": 0.01},
    ]
    assert isolates_outlet(dominant)
    overlapping = [
        {"cell_code": "C22", "predicted_ml": 8.0, "kriging_variance": 4.0},
        {"cell_code": "C11", "predicted_ml": 7.0, "kriging_variance": 0.01},
    ]
    assert not isolates_outlet(overlapping)
