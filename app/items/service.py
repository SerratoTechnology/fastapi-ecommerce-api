from datetime import datetime, timezone
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.items.models import Bid, Item
from app.items.schemas import (
    BidResponse,
    CreateItemRequest,
    ItemResponse,
    PlaceBidRequest,
    SortBy,
)


def _compute_time_remaining(end_time: datetime, now: datetime) -> int:
    if end_time.tzinfo is None:
        end_time = end_time.replace(tzinfo=timezone.utc)
    return max(0, int((end_time - now).total_seconds()))


def _to_item_response(
    item: Item,
    highest_bid: Decimal | None,
    bid_count: int,
    now: datetime,
) -> ItemResponse:
    return ItemResponse(
        item_id=item.id,
        title=item.title,
        seller=item.seller_id,
        startingPrice=item.starting_price,
        endTime=item.end_time,
        highestBid=highest_bid,
        bidCount=bid_count,
        timeRemaining=_compute_time_remaining(item.end_time, now),
    )


def create_item(db: Session, seller_id: str, data: CreateItemRequest) -> ItemResponse:
    item = Item(
        title=data.title,
        seller_id=seller_id,
        starting_price=data.startingPrice,
        end_time=data.endTime,
    )
    db.add(item)
    db.commit()
    db.refresh(item)

    now = datetime.now(timezone.utc)
    return _to_item_response(item, highest_bid=None, bid_count=0, now=now)


def place_bid(
    db: Session,
    item_id: int,
    bidder_id: str,
    data: PlaceBidRequest,
) -> BidResponse:
    item = db.scalar(
        select(Item).where(Item.id == item_id).with_for_update()
    )
    if item is None:
        raise HTTPException(status_code=404, detail="Item not found")

    now = datetime.now(timezone.utc)
    end_time = (
        item.end_time.replace(tzinfo=timezone.utc)
        if item.end_time.tzinfo is None
        else item.end_time
    )
    if end_time <= now:
        raise HTTPException(status_code=400, detail="Auction has ended")

    if item.seller_id == bidder_id:
        raise HTTPException(status_code=403, detail="Cannot bid on your own item")

    current_highest = db.scalar(
        select(func.max(Bid.amount)).where(Bid.item_id == item_id)
    )

    if current_highest is None:
        if data.amount < item.starting_price:
            raise HTTPException(
                status_code=400,
                detail=f"First bid must be at least {item.starting_price}",
            )
    else:
        if data.amount <= current_highest:
            raise HTTPException(
                status_code=400,
                detail=f"Bid must be higher than current highest bid ({current_highest})",
            )

    bid = Bid(
        item_id=item_id,
        bidder_id=bidder_id,
        amount=data.amount,
    )
    db.add(bid)
    db.commit()
    db.refresh(bid)

    return BidResponse(
        id=bid.id,
        itemId=bid.item_id,
        bidderId=bid.bidder_id,
        amount=bid.amount,
        createdAt=bid.created_at,
    )


def list_items(
    db: Session,
    listed_by: str | None = None,
    sort_by: SortBy = SortBy.endTime,
) -> list[ItemResponse]:
    highest_bid_expr = func.max(Bid.amount)
    bid_count_expr = func.count(Bid.id)

    stmt = (
        select(
            Item,
            highest_bid_expr.label("highest_bid"),
            bid_count_expr.label("bid_count"),
        )
        .outerjoin(Bid, Bid.item_id == Item.id)
        .group_by(Item.id)
    )

    if listed_by is not None:
        stmt = stmt.where(Item.seller_id == listed_by)

    if sort_by == SortBy.highestBid:
        stmt = stmt.order_by(
            func.coalesce(highest_bid_expr, Item.starting_price).desc(),
            Item.end_time.asc(),
        )
    else:
        stmt = stmt.order_by(Item.end_time.asc())

    rows = db.execute(stmt).all()
    now = datetime.now(timezone.utc)

    return [
        _to_item_response(
            item=row.Item,
            highest_bid=row.highest_bid,
            bid_count=row.bid_count,
            now=now,
        )
        for row in rows
    ]
