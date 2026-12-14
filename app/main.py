"""
App entry point. Run with:

    uvicorn app.main:app --reload

Then open:
    http://127.0.0.1:8000        -> dashboard
    http://127.0.0.1:8000/docs   -> interactive API docs (try every endpoint here)
"""
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from .database import Base, engine
from .routers import catalog, inventory
from .services import InventoryError, NotFoundError

# Create tables if they don't exist. (For a real production rollout you'd use
# a migration tool like Alembic instead. See "Growing it" in the README.)
Base.metadata.create_all(bind=engine)

app = FastAPI(
    title="StockPilot: Inventory Management",
    description="Track products and stock across multiple dark stores / warehouses.",
    version="1.0.0",
)

# Versioned API: if we ever break the API, we ship /api/v2 and keep v1 alive.
app.include_router(catalog.router, prefix="/api/v1")
app.include_router(inventory.router, prefix="/api/v1")


# Turn our business errors into clean HTTP responses.
@app.exception_handler(InventoryError)
def inventory_error_handler(request: Request, exc: InventoryError):
    return JSONResponse(status_code=400, content={"detail": str(exc)})


@app.exception_handler(NotFoundError)
def not_found_handler(request: Request, exc: NotFoundError):
    return JSONResponse(status_code=404, content={"detail": str(exc)})


@app.get("/health", tags=["System"])
def health():
    """Load balancers / monitoring ping this to check the app is alive."""
    return {"status": "ok"}


# Serve the simple web dashboard.
STATIC_DIR = Path(__file__).resolve().parent.parent / "static"
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.get("/", include_in_schema=False)
def dashboard():
    return FileResponse(STATIC_DIR / "index.html")
