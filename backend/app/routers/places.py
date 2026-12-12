from fastapi import APIRouter

from app.models import Place
from app.places import PRESETS

router = APIRouter()


@router.get("/places/presets", response_model=list[Place])
async def presets():
    return PRESETS
