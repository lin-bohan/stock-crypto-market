from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates

TEMPLATES_DIR = Path(__file__).resolve().parent.parent.parent / "templates"
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))

router = APIRouter()


@router.get("/", response_class=HTMLResponse)
async def home(request: Request):
    return templates.TemplateResponse("home.html", {"request": request})


@router.get("/asset/{type}/{identifier}", response_class=HTMLResponse)
async def detail(request: Request, type: str, identifier: str):
    return templates.TemplateResponse(
        "detail.html",
        {"request": request, "asset_type": type, "identifier": identifier},
    )
