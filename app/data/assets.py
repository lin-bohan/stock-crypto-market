import asyncio

from app.data.crypto import fetch_crypto_assets, fetch_crypto_history
from app.data.stocks import fetch_stock_assets, fetch_stock_enrichment, fetch_stock_history
from app.models import Asset, AssetPage, HistoryPoint


async def get_all_assets() -> list[Asset]:
    crypto_assets, stock_assets = await asyncio.gather(
        fetch_crypto_assets(), fetch_stock_assets()
    )
    combined = list(crypto_assets) + list(stock_assets)
    combined.sort(key=lambda a: a.market_cap or 0, reverse=True)
    return combined


async def _enrich_stock_page(items: list[Asset]) -> list[Asset]:
    """Fill in 1h change, 7d change, and sparkline for stock rows only.

    Bounded to whatever page of ≤page_size items is being rendered, so cost
    never scales with the full stock universe size.
    """
    stock_indices = [i for i, a in enumerate(items) if a.type == "stock"]
    if not stock_indices:
        return items
    enrichments = await asyncio.gather(
        *(fetch_stock_enrichment(items[i].symbol) for i in stock_indices)
    )
    for i, enrichment in zip(stock_indices, enrichments):
        items[i] = items[i].model_copy(update=enrichment)
    return items


async def query_assets(
    type_filter: str,
    search: str,
    favorite_ids: list[str],
    page: int,
    page_size: int,
) -> AssetPage:
    all_assets = await get_all_assets()

    filtered = all_assets
    if type_filter in ("stock", "crypto"):
        filtered = [a for a in filtered if a.type == type_filter]

    search_term = (search or "").strip().lower()
    if search_term:
        filtered = [
            a
            for a in filtered
            if search_term in a.name.lower() or search_term in a.symbol.lower()
        ]

    favorite_set = set(favorite_ids)
    if favorite_set:
        # Stable-partition favorites to the front, preserving each group's
        # existing relative (market-cap) order, BEFORE pagination — this is
        # what lets a favorite from page 7 correctly appear pinned on page 1.
        favorites = [a for a in filtered if a.id in favorite_set]
        rest = [a for a in filtered if a.id not in favorite_set]
        filtered = favorites + rest

    total = len(filtered)
    start = (page - 1) * page_size
    end = start + page_size
    page_items = list(filtered[start:end])

    page_items = await _enrich_stock_page(page_items)

    return AssetPage(items=page_items, total=total, page=page, page_size=page_size)


async def get_asset(type_: str, identifier: str) -> Asset | None:
    asset_id = f"{type_}:{identifier}"
    all_assets = await get_all_assets()
    for asset in all_assets:
        if asset.id == asset_id:
            return asset
    return None


async def get_history(type_: str, identifier: str, range_key: str) -> list[HistoryPoint]:
    if type_ == "crypto":
        return await fetch_crypto_history(identifier, range_key)
    return await fetch_stock_history(identifier, range_key)
