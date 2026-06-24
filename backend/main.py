import os
import sys
from pathlib import Path
from fastapi import FastAPI
from fastapi.responses import HTMLResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv

load_dotenv()

sys.path.insert(0, str(Path(__file__).parent))

from routers import chat, prompts, refine, auth as auth_router

app = FastAPI(title="Агент по промптам", version="2.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router.router)
app.include_router(chat.router)
app.include_router(prompts.router)
app.include_router(refine.router)

FRONTEND = Path(__file__).parent.parent / "frontend"
app.mount("/static", StaticFiles(directory=str(FRONTEND / "static")), name="static")


@app.get("/", response_class=HTMLResponse)
async def landing():
    return (FRONTEND / "index.html").read_text()


@app.get("/app", response_class=HTMLResponse)
async def app_page():
    return (FRONTEND / "app.html").read_text()


@app.get("/library", response_class=HTMLResponse)
async def library_page():
    return (FRONTEND / "library.html").read_text()


@app.get("/health")
async def health():
    return {"status": "ok"}
