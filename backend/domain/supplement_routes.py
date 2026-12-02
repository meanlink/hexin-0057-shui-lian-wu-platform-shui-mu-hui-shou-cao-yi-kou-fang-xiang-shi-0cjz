from fastapi import APIRouter, Depends

from core.access import allow
from core.db import transaction
from domain.field import GridReading
from domain.supplement import open_plan, record_reading

router = APIRouter(tags=["Supplementary single-cell resurvey"])


@router.post("/trials/{ref}/supplement", status_code=201)
def open_supplement(ref: str, user=Depends(allow("operator"))):
    with transaction() as conn:
        return open_plan(conn, ref, user["username"])


@router.post("/trials/{ref}/supplement/reading", status_code=201)
def submit_reading(ref: str, form: GridReading, user=Depends(allow("operator"))):
    with transaction() as conn:
        return record_reading(conn, ref, form, user["username"])
