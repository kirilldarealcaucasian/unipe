from sqlite3 import Connection

from fastapi import APIRouter, Depends, FastAPI, Request
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, HttpUrl

from . import storage


class URLInput(BaseModel):
    url: HttpUrl


class LinkInfo(BaseModel):
    short_id: str
    full_url: str


class ShortLink(LinkInfo):
    short_url: str


router = APIRouter()


@router.post("/shorten", response_model=ShortLink, status_code=201)
def shorten(payload: URLInput, request: Request, db: Connection = Depends(storage.get_db)) -> dict:
    link = storage.create_link(db, str(payload.url))
    return {**link, "short_url": str(request.url_for("redirect", short_id=link["short_id"]))}


@router.get("/stats/{short_id}", response_model=LinkInfo)
def stats(short_id: str, db: Connection = Depends(storage.get_db)) -> dict:
    return storage.get_link(db, short_id)


@router.get("/{short_id}", name="redirect", response_class=RedirectResponse, status_code=307)
def redirect(short_id: str, db: Connection = Depends(storage.get_db)) -> RedirectResponse:
    return RedirectResponse(storage.get_link(db, short_id)["full_url"], status_code=307)


app = FastAPI(title="Short URL Service", lifespan=storage.lifespan)
app.include_router(router)
