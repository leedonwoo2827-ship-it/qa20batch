"""FastAPI 앱 팩토리 — QA20Batch.

- /api/qa/* : 설정·업로드·일괄 답변·내보내기·DB·GPT 로그인
- /         : 단일 HTML SPA
"""
from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse, HTMLResponse

from . import db
from .routes import router as qa_router

WEB_DIR = Path(__file__).resolve().parent / "web"


def create_app() -> FastAPI:
    app = FastAPI(title="QA20Batch", version="0.1.0")
    app.include_router(qa_router, prefix="/api/qa")

    @app.on_event("startup")
    def _startup() -> None:
        db.init()

    @app.get("/", response_class=HTMLResponse)
    def index():
        return FileResponse(str(WEB_DIR / "templates" / "index.html"))

    return app


app = create_app()
