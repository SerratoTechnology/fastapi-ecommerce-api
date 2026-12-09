from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.core.database import Base, engine
from app.items.router import router as items_router
from app.users.router import router as users_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    yield
    engine.dispose()


app = FastAPI(lifespan=lifespan)

app.include_router(users_router)
app.include_router(items_router)


@app.get("/")
def index():
    return {"message": "Hello World"}
