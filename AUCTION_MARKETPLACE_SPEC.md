# Scenario: 
Build a REST API backend for a marketplace where users list collectible items for auction and bid against each other.

# Endpoints (suggested; name and structure the routes however you like):
GET /items lists all items with the current highest bid, bid count, and time remaining
POST /items lists a new item for auction
POST /items/{itemId}/bids places a bid

# Rules:
No login. Identify the current user from a User-ID header (for example User-ID: lebron_james).

## Items

ITEM: A new item takes title, startingPrice, and endTime, and belongs to the user in the header.

GET /items The list returns the seller, highest bid, bid count, and time remaining. Sort by endTime (default) or highestBid. Filter by seller with ?listedBy=michael_serrato.

sortBy=endTime|highestBid

# Bids

A bid must be higher than the current highest bid for that item, or it's rejected.
Users can't bid on their own items.
Store every bid, not just the current highest.

Tech: Use a real database, SQL or NoSQL; SQLite or embedded MongoDB keep setup quick. No in-memory arrays or lists. Any language; standard web frameworks are encouraged.

My selected tech stack: FastAPI, PostgreSQL, SQLAlchemy, Pydantic



10 M requests

100 active items
1000,000 bids