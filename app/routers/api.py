from typing import Literal, Optional

from fastapi import APIRouter, HTTPException, Query

from app.data import assets as assets_data
from app.models import Asset, AssetPage, HistoryPoint

router = APIRouter(prefix="/api/assets")


def _parse_favorites(favorites: Optional[str]) -> list[str]:
    if not favorites:
        return []
    return [f for f in favorites.split(",") if f]


@router.get("", response_model=AssetPage)
async def list_assets(
    type: Literal["all", "stock", "crypto"] = "all",
    search: str = "",
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    favorites: str = "",
) -> AssetPage:
    return await assets_data.query_assets(
        type_filter=type,
        search=search,
        favorite_ids=_parse_favorites(favorites),
        page=page,
        page_size=page_size,
    )


@router.get("/{type}/{identifier}", response_model=Asset)
async def get_asset(type: Literal["stock", "crypto"], identifier: str) -> Asset:
    asset = await assets_data.get_asset(type, identifier)
    if asset is None:
        raise HTTPException(status_code=404, detail="Asset not found")
    return asset


@router.get("/{type}/{identifier}/history", response_model=list[HistoryPoint])
async def get_history(
    type: Literal["stock", "crypto"],
    identifier: str,
    range: Literal["1m", "1y", "5y", "all"] = "1y",
) -> list[HistoryPoint]:
    return await assets_data.get_history(type, identifier, range)
