import httpx

from app.cache import cache
from app.models import Asset, HistoryPoint

COINGECKO_BASE = "https://api.coingecko.com/api/v3"

_RANGE_TO_DAYS = {
    "1m": "30",
    "1y": "365",
    "5y": "1825",
    "all": "max",
}

CRYPTO_LIST_TTL = 60
CRYPTO_HISTORY_TTL = 300


def _to_asset(coin: dict) -> Asset:
    sparkline = (coin.get("sparkline_in_7d") or {}).get("price") or []
    return Asset(
        id=f"crypto:{coin['id']}",
        type="crypto",
        symbol=(coin.get("symbol") or "").upper(),
        name=coin.get("name") or coin["id"],
        price=coin.get("current_price") or 0.0,
        change_1h=coin.get("price_change_percentage_1h_in_currency"),
        change_24h=coin.get("price_change_percentage_24h_in_currency"),
        change_7d=coin.get("price_change_percentage_7d_in_currency"),
        sparkline_7d=sparkline,
        market_cap=coin.get("market_cap"),
        last_updated=coin.get("last_updated") or "",
    )


async def _fetch_crypto_assets_uncached() -> list[Asset]:
    params = {
        "vs_currency": "usd",
        "order": "market_cap_desc",
        "per_page": "250",
        "page": "1",
        "sparkline": "true",
        "price_change_percentage": "1h,24h,7d",
    }
    async with httpx.AsyncClient(timeout=15) as client:
        resp = await client.get(f"{COINGECKO_BASE}/coins/markets", params=params)
        resp.raise_for_status()
        coins = resp.json()
    return [_to_asset(coin) for coin in coins]


async def fetch_crypto_assets() -> list[Asset]:
    return await cache.get_or_fetch(
        "crypto:assets", CRYPTO_LIST_TTL, _fetch_crypto_assets_uncached
    )


async def fetch_crypto_history(coin_id: str, range_key: str) -> list[HistoryPoint]:
    days = _RANGE_TO_DAYS.get(range_key, "365")

    async def _fetch() -> list[HistoryPoint]:
        params = {"vs_currency": "usd", "days": days}
        async with httpx.AsyncClient(timeout=15) as client:
            resp = await client.get(
                f"{COINGECKO_BASE}/coins/{coin_id}/market_chart", params=params
            )
            resp.raise_for_status()
            data = resp.json()
        prices = data.get("prices") or []
        return [HistoryPoint(t=int(p[0]), price=float(p[1])) for p in prices]

    return await cache.get_or_fetch(
        f"crypto:history:{coin_id}:{range_key}", CRYPTO_HISTORY_TTL, _fetch
    )
