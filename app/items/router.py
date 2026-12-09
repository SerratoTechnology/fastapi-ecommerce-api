from fastapi import APIRouter, Query

from app.core.database import DbSessionDep
from app.items import service
from app.items.dependencies import CurrentUserIdDep
from app.items.schemas import (
    BidResponse,
    CreateItemRequest,
    ItemResponse,
    PlaceBidRequest,
    SortBy,
)

router = APIRouter(tags=["Items & Bids"])


@router.get("/items", response_model=list[ItemResponse])
def list_items(
    db: DbSessionDep,
    listedBy: str | None = Query(default=None),
    sortBy: SortBy = Query(default=SortBy.endTime),
):
    return service.list_items(db, listed_by=listedBy, sort_by=sortBy)


@router.post("/items", status_code=201, response_model=ItemResponse)
def create_item(
    data: CreateItemRequest,
    db: DbSessionDep,
    user_id: CurrentUserIdDep,
):
    return service.create_item(db, seller_id=user_id, data=data)


@router.post("/items/{itemId}/bids", status_code=201, response_model=BidResponse)
def place_bid(
    itemId: int,
    data: PlaceBidRequest,
    db: DbSessionDep,
    user_id: CurrentUserIdDep,
):
    return service.place_bid(db, item_id=itemId, bidder_id=user_id, data=data)
