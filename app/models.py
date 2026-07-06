from typing import Literal, Optional

from pydantic import BaseModel


class Asset(BaseModel):
    id: str
    type: Literal["stock", "crypto"]
    symbol: str
    name: str
    price: float
    change_1h: Optional[float] = None
    change_24h: Optional[float] = None
    change_7d: Optional[float] = None
    sparkline_7d: list[float] = []
    market_cap: Optional[float] = None
    last_updated: str


class HistoryPoint(BaseModel):
    t: int
    price: float


class AssetPage(BaseModel):
    items: list[Asset]
    total: int
    page: int
    page_size: int
