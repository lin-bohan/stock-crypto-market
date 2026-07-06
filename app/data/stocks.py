import asyncio
import json
from pathlib import Path
from typing import Optional

import httpx

from app.cache import cache
from app.models import Asset, HistoryPoint

QUOTE_URL = "https://query2.finance.yahoo.com/v7/finance/quote"
CHART_URL = "https://query1.finance.yahoo.com/v8/finance/chart/{symbol}"
CRUMB_URL = "https://query1.finance.yahoo.com/v1/test/getcrumb"
COOKIE_WARMUP_URL = "https://fc.yahoo.com"

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)

SP500_PATH = Path(__file__).resolve().parent.parent.parent / "data" / "sp500.json"

STOCK_LIST_TTL = 60
STOCK_ENRICHMENT_TTL = 300
STOCK_HISTORY_TTL = 300

CHUNK_SIZE = 50

_RANGE_TO_PARAMS = {
    "1m": {"range": "1mo", "interval": "1d"},
    "1y": {"range": "1y", "interval": "1d"},
    "5y": {"range": "5y", "interval": "1wk"},
    "all": {"range": "max", "interval": "1mo"},
}


class YahooSession:
    """Persistent cookie jar + crumb for Yahoo's unofficial endpoints.

    Yahoo intermittently requires a crumb obtained via a cookie-bearing
    session; the crumb is cached until a 401 forces a refresh.
    """

    def __init__(self) -> None:
        self._client = httpx.AsyncClient(
            headers={"User-Agent": USER_AGENT}, timeout=15, follow_redirects=True
        )
        self._crumb: Optional[str] = None
        self._lock = asyncio.Lock()

    async def _refresh_crumb_locked(self) -> None:
        try:
            await self._client.get(COOKIE_WARMUP_URL)
            resp = await self._client.get(CRUMB_URL)
            resp.raise_for_status()
            crumb = resp.text.strip()
            self._crumb = crumb or None
        except httpx.HTTPError:
            self._crumb = None

    async def get(self, url: str, params: dict) -> httpx.Response:
        async with self._lock:
            if self._crumb is None:
                await self._refresh_crumb_locked()

        full_params = dict(params)
        if self._crumb:
            full_params["crumb"] = self._crumb

        resp = await self._client.get(url, params=full_params)
        if resp.status_code == 401:
            async with self._lock:
                await self._refresh_crumb_locked()
            full_params = dict(params)
            if self._crumb:
                full_params["crumb"] = self._crumb
            resp = await self._client.get(url, params=full_params)
        return resp


_session = YahooSession()


def _load_sp500() -> list[dict]:
    if not SP500_PATH.exists():
        return []
    with SP500_PATH.open(encoding="utf-8") as f:
        return json.load(f)


def _chunk(items: list, size: int) -> list[list]:
    return [items[i : i + size] for i in range(0, len(items), size)]


def _to_asset(quote: dict, fallback_name: str) -> Asset:
    symbol = quote.get("symbol") or ""
    name = quote.get("longName") or quote.get("shortName") or fallback_name or symbol
    return Asset(
        id=f"stock:{symbol}",
        type="stock",
        symbol=symbol,
        name=name,
        price=quote.get("regularMarketPrice") or 0.0,
        change_1h=None,
        change_24h=quote.get("regularMarketChangePercent"),
        change_7d=None,
        sparkline_7d=[],
        market_cap=quote.get("marketCap"),
        last_updated=str(quote.get("regularMarketTime") or ""),
    )


async def _fetch_stock_assets_uncached() -> list[Asset]:
    universe = _load_sp500()
    if not universe:
        return []
    name_by_symbol = {row["symbol"]: row.get("name", "") for row in universe}
    symbols = [row["symbol"] for row in universe]

    fields = "symbol,longName,shortName,regularMarketPrice,regularMarketChangePercent,marketCap,regularMarketTime"
    assets: list[Asset] = []
    for batch in _chunk(symbols, CHUNK_SIZE):
        params = {"symbols": ",".join(batch), "fields": fields}
        try:
            resp = await _session.get(QUOTE_URL, params)
            resp.raise_for_status()
            results = (resp.json().get("quoteResponse") or {}).get("result") or []
        except httpx.HTTPError:
            continue
        for quote in results:
            assets.append(_to_asset(quote, name_by_symbol.get(quote.get("symbol", ""), "")))
        await asyncio.sleep(0.2)

    assets.sort(key=lambda a: a.market_cap or 0, reverse=True)
    return assets


async def fetch_stock_assets() -> list[Asset]:
    return await cache.get_or_fetch(
        "stock:assets", STOCK_LIST_TTL, _fetch_stock_assets_uncached
    )


async def fetch_stock_enrichment(symbol: str) -> dict:
    """Lazily derive 1h change, 7d change, and a sparkline for one symbol.

    Yahoo has no native weekly range; ~5 trading days (range=5d, hourly
    bars) approximates a 7-calendar-day window and is used as the basis for
    both the 7d change and the sparkline shown for stocks.
    """

    async def _fetch() -> dict:
        params = {"range": "5d", "interval": "1h", "includePrePost": "false"}
        try:
            resp = await _session.get(CHART_URL.format(symbol=symbol), params)
            resp.raise_for_status()
            results = (resp.json().get("chart") or {}).get("result") or []
        except httpx.HTTPError:
            return {"change_1h": None, "change_7d": None, "sparkline_7d": []}
        if not results:
            return {"change_1h": None, "change_7d": None, "sparkline_7d": []}

        r = results[0]
        timestamps = r.get("timestamp") or []
        quote_block = ((r.get("indicators") or {}).get("quote") or [{}])[0]
        closes = quote_block.get("close") or []
        points = [(t, c) for t, c in zip(timestamps, closes) if c is not None]
        if not points:
            return {"change_1h": None, "change_7d": None, "sparkline_7d": []}

        sparkline = [c for _, c in points]

        change_7d = None
        first_price = points[0][1]
        last_price = points[-1][1]
        if first_price:
            change_7d = (last_price - first_price) / first_price * 100

        change_1h = None
        target_time = points[-1][0] - 3600
        earlier = [p for p in points if p[0] <= target_time]
        if earlier and earlier[-1][1]:
            base_price = earlier[-1][1]
            change_1h = (last_price - base_price) / base_price * 100

        return {"change_1h": change_1h, "change_7d": change_7d, "sparkline_7d": sparkline}

    return await cache.get_or_fetch(
        f"stock:enrich:{symbol}", STOCK_ENRICHMENT_TTL, _fetch
    )


async def fetch_stock_history(symbol: str, range_key: str) -> list[HistoryPoint]:
    range_params = _RANGE_TO_PARAMS.get(range_key, _RANGE_TO_PARAMS["1y"])

    async def _fetch() -> list[HistoryPoint]:
        params = {
            "range": range_params["range"],
            "interval": range_params["interval"],
            "includePrePost": "false",
        }
        try:
            resp = await _session.get(CHART_URL.format(symbol=symbol), params)
            resp.raise_for_status()
            results = (resp.json().get("chart") or {}).get("result") or []
        except httpx.HTTPError:
            return []
        if not results:
            return []
        r = results[0]
        timestamps = r.get("timestamp") or []
        quote_block = ((r.get("indicators") or {}).get("quote") or [{}])[0]
        closes = quote_block.get("close") or []
        return [
            HistoryPoint(t=int(t) * 1000, price=float(c))
            for t, c in zip(timestamps, closes)
            if c is not None
        ]

    return await cache.get_or_fetch(
        f"stock:history:{symbol}:{range_key}", STOCK_HISTORY_TTL, _fetch
    )
