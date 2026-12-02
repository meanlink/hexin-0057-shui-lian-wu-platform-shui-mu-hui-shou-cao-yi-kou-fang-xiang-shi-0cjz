"""Single-cell supplementary measurement between the original map and relocation."""
from core.errors import DomainError
from core.jobs import enqueue
from domain.field import samples, trial
from domain.grid import basin, cells
from domain.kriging import interpolate, interval_bounds
from domain.surfaces import surface, surfaces

MIN_UNMEASURED_FOR_SUPPLEMENT = 3


def choose_cell(baseline, grid, unmeasured, limit_ml):
    """Pick the unmeasured cell whose single measurement would push the most
    other unmeasured cells across the spill line. Both ends of each cell's
    95% prediction interval are tried as the hypothetical measurement; ties
    are broken by the smallest cell code."""
    measured = {p["cell_code"] for p in baseline}
    spots = {spot["code"]: spot for spot in grid}
    best = None
    for candidate in sorted(unmeasured, key=lambda row: row["cell_code"]):
        code = candidate["cell_code"]
        low, high = interval_bounds(candidate["predicted_ml"], candidate["kriging_variance"])
        targets = [spot for spot in grid if spot["code"] not in measured and spot["code"] != code]
        for endpoint in (low, high):
            hypothetical = baseline + [{
                "cell_code": code, "ml": endpoint,
                "x": spots[code]["x"], "y": spots[code]["y"],
            }]
            crossed = sum(
                1 for _cell, estimate, _variance in interpolate(hypothetical, targets)
                if estimate > limit_ml
            )
            if best is None or crossed > best[0]:
                best = (crossed, code)
    crossed, designated = best
    return designated, crossed


def plan_of(conn, ref):
    return conn.execute(
        "SELECT * FROM supplement_plans WHERE trial_ref=%s", (ref,),
    ).fetchone()


def reading_of(conn, ref):
    return conn.execute(
        "SELECT * FROM supplement_readings WHERE trial_ref=%s", (ref,),
    ).fetchone()


def open_plan(conn, ref, actor):
    record = trial(conn, ref, lock=True)
    if plan_of(conn, ref) is not None:
        raise DomainError(409, "Supplement plan already exists for this trial")
    if conn.execute("SELECT 1 FROM baffle_moves WHERE trial_ref=%s", (ref,)).fetchone():
        raise DomainError(409, "Baffle has already been relocated on this trial")
    current = surface(conn, ref)
    unmeasured = current["unmeasured"]
    if len(unmeasured) < MIN_UNMEASURED_FOR_SUPPLEMENT:
        raise DomainError(409, "Supplement requires at least three unmeasured cells")
    code = record["basin_code"]
    limit = float(basin(conn, code)["target_limit_ml"])
    designated, crossed = choose_cell(samples(conn, ref), cells(conn, code), unmeasured, limit)
    conn.execute(
        "UPDATE spill_surfaces SET status='superseded' WHERE trial_ref=%s AND surface_seq=%s",
        (ref, current["surface_seq"]),
    )
    return conn.execute(
        """INSERT INTO supplement_plans (trial_ref,designated_cell,baseline_seq,crossed_count,created_by)
           VALUES (%s,%s,%s,%s,%s) RETURNING *""",
        (ref, designated, current["surface_seq"], crossed, actor),
    ).fetchone()


def record_reading(conn, ref, form, actor):
    trial(conn, ref, lock=True)
    plan = plan_of(conn, ref)
    if plan is None:
        raise DomainError(409, "Open a supplement plan before submitting its measurement")
    if form.cell_code != plan["designated_cell"]:
        raise DomainError(409, "Only the designated cell accepts the supplementary measurement")
    if reading_of(conn, ref) is not None:
        raise DomainError(409, "Designated cell already received its single measurement")
    reading = conn.execute(
        """INSERT INTO supplement_readings (trial_ref,cell_code,ml,measured_by)
           VALUES (%s,%s,%s,%s) RETURNING *""",
        (ref, form.cell_code, form.ml, actor),
    ).fetchone()
    job = enqueue(conn, "trace_water_outlet", {"ref": ref})
    return {**reading, "job_id": job["id"]}


def overview(conn, ref):
    record = trial(conn, ref)
    return {
        **record,
        "samples": samples(conn, ref),
        "supplement": {"plan": plan_of(conn, ref), "reading": reading_of(conn, ref)},
        "surfaces": surfaces(conn, ref),
    }
