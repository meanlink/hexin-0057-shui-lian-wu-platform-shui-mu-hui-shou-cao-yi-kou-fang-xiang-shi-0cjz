from fastapi import APIRouter
from domain import field_routes, move_routes, supplement_routes

router = APIRouter()
router.include_router(field_routes.router)
router.include_router(move_routes.router)
router.include_router(supplement_routes.router)
