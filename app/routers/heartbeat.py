from fastapi import APIRouter

from app.heartbeat import state

router = APIRouter(prefix="/api/heartbeat")


@router.post("/ping")
async def ping() -> dict:
    state.ping()
    return {"ok": True}


@router.post("/closing")
async def closing() -> dict:
    state.signal_closing()
    return {"ok": True}
