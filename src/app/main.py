"""应用入口：装配路由、静态托管（前后端同源融合，架构 3.2）。"""
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.core.config import settings
from app.core.exceptions import AppError, err
from app.modules.datasource.router import router as ds_router
from app.modules.qa.router import router as qa_router
from app.modules.screen.router import router as screen_router
from app.modules.system.router import router as sys_router
from app.seed import init_db

app = FastAPI(title=settings.app_name, docs_url="/api/docs", openapi_url="/api/openapi.json")


@app.on_event("startup")
def _startup():
    init_db()


app.include_router(sys_router)
app.include_router(ds_router)
app.include_router(qa_router)
app.include_router(screen_router)


@app.get("/api/health")
def health():
    return {"ok": True, "app": settings.app_name}


@app.exception_handler(AppError)
async def app_error_handler(request: Request, exc: AppError):
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


# ---- 前后端同源融合：托管前端 dist（npm build 产物）----
_dist = Path(__file__).resolve().parents[2] / "frontend" / "dist"
_uploads = Path(__file__).resolve().parents[2] / "data" / "uploads"
if _uploads.exists():
    app.mount("/uploads", StaticFiles(directory=_uploads), name="uploads")
if (_dist / "index.html").exists():
    app.mount("/assets", StaticFiles(directory=_dist / "assets"), name="assets")

    @app.get("/{full_path:path}")
    def spa(full_path: str):
        target = _dist / full_path
        if full_path and target.is_file():
            return FileResponse(target)
        return FileResponse(_dist / "index.html")
else:  # API-only 提示页
    @app.get("/")
    def root():
        return {"app": settings.app_name, "hint": "frontend dist not built yet; see /api/docs"}
