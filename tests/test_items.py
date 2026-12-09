from datetime import datetime, timedelta, timezone
from decimal import Decimal

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session


def future_iso(hours: int = 24) -> str:
    return (datetime.now(timezone.utc) + timedelta(hours=hours)).isoformat()


def past_iso(hours: int = 1) -> str:
    return (datetime.now(timezone.utc) - timedelta(hours=hours)).isoformat()


# --- POST /items ---


def test_create_item_success(client: TestClient):
    res = client.post(
        "/items",
        headers={"User-ID": "stephen_curry"},
        json={
            "title": "2009 Topps Chrome Rookie Card",
            "startingPrice": "100.00",
            "endTime": future_iso(24),
        },
    )
    assert res.status_code == 201
    body = res.json()
    assert body["item_id"] is not None
    assert body["title"] == "2009 Topps Chrome Rookie Card"
    assert body["seller"] == "stephen_curry"
    assert Decimal(str(body["startingPrice"])) == Decimal("100.00")
    assert body["highestBid"] is None
    assert body["bidCount"] == 0
    assert body["timeRemaining"] > 0


def test_create_item_missing_user_id_header(client: TestClient):
    res = client.post(
        "/items",
        json={
            "title": "Signed Basketball",
            "startingPrice": "50.00",
            "endTime": future_iso(12),
        },
    )
    assert res.status_code == 422


def test_create_item_blank_user_id_header(client: TestClient):
    res = client.post(
        "/items",
        headers={"User-ID": "   "},
        json={
            "title": "Signed Basketball",
            "startingPrice": "50.00",
            "endTime": future_iso(12),
        },
    )
    assert res.status_code == 400


def test_create_item_invalid_starting_price(client: TestClient):
    res = client.post(
        "/items",
        headers={"User-ID": "lebron_james"},
        json={
            "title": "Game Worn Jersey",
            "startingPrice": "0",
            "endTime": future_iso(12),
        },
    )
    assert res.status_code == 422


def test_create_item_past_end_time_rejected(client: TestClient):
    res = client.post(
        "/items",
        headers={"User-ID": "lebron_james"},
        json={
            "title": "Game Worn Jersey",
            "startingPrice": "100.00",
            "endTime": past_iso(1),
        },
    )
    assert res.status_code == 422


# --- POST /items/{itemId}/bids ---


def test_place_first_bid_equal_to_starting_price_succeeds(client: TestClient):
    item = client.post(
        "/items",
        headers={"User-ID": "stephen_curry"},
        json={
            "title": "Signed Jersey",
            "startingPrice": "100.00",
            "endTime": future_iso(24),
        },
    ).json()

    res = client.post(
        f"/items/{item['item_id']}/bids",
        headers={"User-ID": "lebron_james"},
        json={"amount": "100.00"},
    )
    assert res.status_code == 201
    bid = res.json()
    assert bid["itemId"] == item["item_id"]
    assert bid["bidderId"] == "lebron_james"
    assert Decimal(str(bid["amount"])) == Decimal("100.00")


def test_place_first_bid_below_starting_price_rejected(client: TestClient):
    item = client.post(
        "/items",
        headers={"User-ID": "stephen_curry"},
        json={
            "title": "Signed Jersey",
            "startingPrice": "100.00",
            "endTime": future_iso(24),
        },
    ).json()

    res = client.post(
        f"/items/{item['item_id']}/bids",
        headers={"User-ID": "lebron_james"},
        json={"amount": "99.99"},
    )
    assert res.status_code == 400


def test_subsequent_bids_must_be_strictly_higher_and_all_stored(
    client: TestClient, db_session: Session
):
    from app.items.models import Bid

    item = client.post(
        "/items",
        headers={"User-ID": "stephen_curry"},
        json={
            "title": "Rookie Card",
            "startingPrice": "100.00",
            "endTime": future_iso(24),
        },
    ).json()

    r1 = client.post(
        f"/items/{item['item_id']}/bids",
        headers={"User-ID": "lebron_james"},
        json={"amount": "100.00"},
    )
    assert r1.status_code == 201

    # Equal to current highest -> rejected
    r_eq = client.post(
        f"/items/{item['item_id']}/bids",
        headers={"User-ID": "kevin_durant"},
        json={"amount": "100.00"},
    )
    assert r_eq.status_code == 400

    # Lower than current highest -> rejected
    r_low = client.post(
        f"/items/{item['item_id']}/bids",
        headers={"User-ID": "kevin_durant"},
        json={"amount": "90.00"},
    )
    assert r_low.status_code == 400

    # Strictly higher -> accepted
    r2 = client.post(
        f"/items/{item['item_id']}/bids",
        headers={"User-ID": "kevin_durant"},
        json={"amount": "150.00"},
    )
    assert r2.status_code == 201

    # Verify both bids are stored in the database
    stored_count = db_session.scalar(
        select(func.count(Bid.id)).where(Bid.item_id == item["item_id"])
    )
    assert stored_count == 2


def test_seller_cannot_bid_on_own_item(client: TestClient):
    item = client.post(
        "/items",
        headers={"User-ID": "stephen_curry"},
        json={
            "title": "Game Shoes",
            "startingPrice": "200.00",
            "endTime": future_iso(24),
        },
    ).json()

    res = client.post(
        f"/items/{item['item_id']}/bids",
        headers={"User-ID": "stephen_curry"},
        json={"amount": "250.00"},
    )
    assert res.status_code == 403


def test_bid_on_nonexistent_item_returns_404(client: TestClient):
    res = client.post(
        "/items/999999/bids",
        headers={"User-ID": "lebron_james"},
        json={"amount": "100.00"},
    )
    assert res.status_code == 404


def test_bid_on_expired_item_rejected(client: TestClient, db_session: Session):
    from app.items.models import Item

    expired_item = Item(
        title="Expired Card",
        seller_id="stephen_curry",
        starting_price=Decimal("50.00"),
        end_time=datetime.now(timezone.utc) - timedelta(minutes=5),
    )
    db_session.add(expired_item)
    db_session.commit()

    res = client.post(
        f"/items/{expired_item.id}/bids",
        headers={"User-ID": "lebron_james"},
        json={"amount": "75.00"},
    )
    assert res.status_code == 400


def test_bid_missing_user_id_header(client: TestClient):
    item = client.post(
        "/items",
        headers={"User-ID": "stephen_curry"},
        json={
            "title": "Card",
            "startingPrice": "50.00",
            "endTime": future_iso(24),
        },
    ).json()

    res = client.post(
        f"/items/{item['item_id']}/bids",
        json={"amount": "60.00"},
    )
    assert res.status_code == 422


# --- GET /items ---


def test_list_items_without_user_id_header(client: TestClient):
    res = client.get("/items")
    assert res.status_code == 200
    assert isinstance(res.json(), list)


def test_list_items_default_sort_by_end_time(client: TestClient):
    client.post(
        "/items",
        headers={"User-ID": "seller_a"},
        json={
            "title": "Ends Later",
            "startingPrice": "100.00",
            "endTime": future_iso(48),
        },
    )
    client.post(
        "/items",
        headers={"User-ID": "seller_b"},
        json={
            "title": "Ends Soonest",
            "startingPrice": "100.00",
            "endTime": future_iso(6),
        },
    )
    client.post(
        "/items",
        headers={"User-ID": "seller_c"},
        json={
            "title": "Ends Middle",
            "startingPrice": "100.00",
            "endTime": future_iso(24),
        },
    )

    res = client.get("/items")
    assert res.status_code == 200
    titles = [item["title"] for item in res.json()]
    assert titles == ["Ends Soonest", "Ends Middle", "Ends Later"]


def test_list_items_sort_by_highest_bid_uses_starting_price_fallback(
    client: TestClient,
):
    low_bidded = client.post(
        "/items",
        headers={"User-ID": "seller_a"},
        json={
            "title": "Bidded 200",
            "startingPrice": "100.00",
            "endTime": future_iso(24),
        },
    ).json()
    client.post(
        f"/items/{low_bidded['item_id']}/bids",
        headers={"User-ID": "bidder_1"},
        json={"amount": "200.00"},
    )

    client.post(
        "/items",
        headers={"User-ID": "seller_b"},
        json={
            "title": "Unbidded 500",
            "startingPrice": "500.00",
            "endTime": future_iso(24),
        },
    )

    high_bidded = client.post(
        "/items",
        headers={"User-ID": "seller_c"},
        json={
            "title": "Bidded 800",
            "startingPrice": "100.00",
            "endTime": future_iso(24),
        },
    ).json()
    client.post(
        f"/items/{high_bidded['item_id']}/bids",
        headers={"User-ID": "bidder_1"},
        json={"amount": "800.00"},
    )

    res = client.get("/items", params={"sortBy": "highestBid"})
    assert res.status_code == 200
    items = res.json()
    assert [i["title"] for i in items] == ["Bidded 800", "Unbidded 500", "Bidded 200"]
    assert Decimal(str(items[0]["highestBid"])) == Decimal("800.00")
    assert items[0]["bidCount"] == 1
    assert items[1]["highestBid"] is None
    assert items[1]["bidCount"] == 0
    assert Decimal(str(items[2]["highestBid"])) == Decimal("200.00")
    assert items[2]["bidCount"] == 1


def test_list_items_filter_by_seller(client: TestClient):
    client.post(
        "/items",
        headers={"User-ID": "stephen_curry"},
        json={
            "title": "Curry Card",
            "startingPrice": "100.00",
            "endTime": future_iso(24),
        },
    )
    client.post(
        "/items",
        headers={"User-ID": "lebron_james"},
        json={
            "title": "LeBron Card",
            "startingPrice": "100.00",
            "endTime": future_iso(24),
        },
    )

    res = client.get("/items", params={"listedBy": "stephen_curry"})
    assert res.status_code == 200
    items = res.json()
    assert len(items) == 1
    assert items[0]["seller"] == "stephen_curry"
    assert items[0]["title"] == "Curry Card"

    empty_res = client.get("/items", params={"listedBy": "nobody"})
    assert empty_res.status_code == 200
    assert empty_res.json() == []


def test_expired_item_reports_zero_time_remaining(
    client: TestClient, db_session: Session
):
    from app.items.models import Item

    expired_item = Item(
        title="Ended Auction",
        seller_id="stephen_curry",
        starting_price=Decimal("50.00"),
        end_time=datetime.now(timezone.utc) - timedelta(hours=2),
    )
    db_session.add(expired_item)
    db_session.commit()

    res = client.get("/items")
    assert res.status_code == 200
    items = res.json()
    assert len(items) == 1
    assert items[0]["timeRemaining"] == 0
