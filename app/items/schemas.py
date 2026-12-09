from datetime import datetime, timezone
from decimal import Decimal
from enum import Enum

from pydantic import BaseModel, Field, field_validator


class SortBy(str, Enum):
    endTime = "endTime"
    highestBid = "highestBid"


class CreateItemRequest(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    startingPrice: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    endTime: datetime

    @field_validator("endTime")
    @classmethod
    def end_time_must_be_in_future(cls, value: datetime) -> datetime:
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        if value <= datetime.now(timezone.utc):
            raise ValueError("endTime must be in the future")
        return value


class PlaceBidRequest(BaseModel):
    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)


class BidResponse(BaseModel):
    id: int
    itemId: int
    bidderId: str
    amount: Decimal
    createdAt: datetime


class ItemResponse(BaseModel):
    item_id: int
    title: str
    seller: str
    startingPrice: Decimal
    endTime: datetime
    highestBid: Decimal | None
    bidCount: int
    timeRemaining: int
