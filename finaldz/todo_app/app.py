from sqlite3 import Connection

from fastapi import APIRouter, Depends, FastAPI, Response
from pydantic import BaseModel, Field

from . import storage


class ItemInput(BaseModel):
    title: str = Field(min_length=1, max_length=255, pattern=r"\S")
    description: str | None = None
    completed: bool = False


class Item(ItemInput):
    id: int


router = APIRouter()


@router.post("/items", response_model=Item, status_code=201)
def create_item(item: ItemInput, db: Connection = Depends(storage.get_db)) -> dict:
    return storage.create_item(db, item)


@router.get("/items", response_model=list[Item])
def list_items(db: Connection = Depends(storage.get_db)) -> list[dict]:
    return storage.list_items(db)


@router.get("/items/{item_id}", response_model=Item)
def read_item(item_id: int, db: Connection = Depends(storage.get_db)) -> dict:
    return storage.get_item(db, item_id)


@router.put("/items/{item_id}", response_model=Item)
def update_item(item_id: int, item: ItemInput, db: Connection = Depends(storage.get_db)) -> dict:
    return storage.update_item(db, item_id, item)


@router.delete("/items/{item_id}", status_code=204)
def delete_item(item_id: int, db: Connection = Depends(storage.get_db)) -> Response:
    storage.delete_item(db, item_id)
    return Response(status_code=204)


app = FastAPI(title="ToDo Service", lifespan=storage.lifespan)
app.include_router(router)
