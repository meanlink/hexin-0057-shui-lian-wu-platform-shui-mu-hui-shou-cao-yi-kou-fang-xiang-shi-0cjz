from hashlib import sha256
import json

from core.errors import DomainError
from domain.field import samples, trial
from domain.grid import cells
from domain.kriging import interpolate


def _attach(conn, row):
    row["unmeasured"] = conn.execute(
        """SELECT * FROM spill_cells WHERE trial_ref=%s AND surface_seq=%s
           ORDER BY predicted_ml DESC,cell_code""",
        (row["trial_ref"], row["surface_seq"]),
    ).fetchall()
    row["primary_outlet"] = row["unmeasured"][0]["cell_code"] if row["unmeasured"] else None
    return row


def surface(conn, ref, seq=None):
    if seq is None:
        row = conn.execute(
            "SELECT * FROM spill_surfaces WHERE trial_ref=%s AND status='active'", (ref,),
        ).fetchone()
    else:
        row = conn.execute(
            "SELECT * FROM spill_surfaces WHERE trial_ref=%s AND surface_seq=%s", (ref, seq),
        ).fetchone()
    if row is None:
        raise DomainError(404, "Trial has no active interpolated spill surface")
    return _attach(conn, row)


def surfaces(conn, ref):
    rows = conn.execute(
        "SELECT * FROM spill_surfaces WHERE trial_ref=%s ORDER BY surface_seq", (ref,),
    ).fetchall()
    return [_attach(conn, row) for row in rows]


def _store(conn, ref, code, seq, baseline, grid, result):
    digest = sha256(json.dumps([baseline, grid], default=str, sort_keys=True).encode()).hexdigest()
    conn.execute(
        """INSERT INTO spill_surfaces (trial_ref,basin_code,surface_seq,sample_count,sample_digest)
           VALUES (%s,%s,%s,%s,%s)""", (ref, code, seq, len(baseline), digest),
    )
    with conn.cursor() as cursor:
        cursor.executemany(
            """INSERT INTO spill_cells
               (trial_ref,basin_code,surface_seq,cell_code,predicted_ml,kriging_variance)
               VALUES (%s,%s,%s,%s,%s,%s)""",
            [(ref, code, seq, *row) for row in result],
        )


def evaluate(conn, ref):
    record = trial(conn, ref, lock=True)
    code = record["basin_code"]
    plan = conn.execute(
        "SELECT * FROM supplement_plans WHERE trial_ref=%s", (ref,),
    ).fetchone()
    if plan is None:
        seq = 1
        baseline = samples(conn, ref)
    else:
        reading = conn.execute(
            """SELECT r.cell_code,r.ml,c.x,c.y FROM supplement_readings r
               JOIN absorbent_cells c ON c.basin_code=%s AND c.code=r.cell_code
               WHERE r.trial_ref=%s""", (code, ref),
        ).fetchone()
        if reading is None:
            raise DomainError(409, "Supplementary measurement is still pending")
        seq = plan["baseline_seq"] + 1
        baseline = samples(conn, ref) + [reading]
    if conn.execute(
        "SELECT 1 FROM spill_surfaces WHERE trial_ref=%s AND surface_seq=%s", (ref, seq),
    ).fetchone():
        return surface(conn, ref, seq)
    grid = cells(conn, code)
    measured = {p["cell_code"] for p in baseline}
    result = interpolate(baseline, [spot for spot in grid if spot["code"] not in measured])
    _store(conn, ref, code, seq, baseline, grid, result)
    return surface(conn, ref, seq)
