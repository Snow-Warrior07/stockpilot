"""Endpoints for the catalog: stores and products."""
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .. import models, schemas
from ..database import get_db

router = APIRouter(tags=["Catalog"])


# ---------- Stores ----------
@router.get("/stores", response_model=list[schemas.StoreOut])
def list_stores(db: Session = Depends(get_db)):
    return db.scalars(select(models.Store).order_by(models.Store.name)).all()


@router.post("/stores", response_model=schemas.StoreOut, status_code=201)
def create_store(data: schemas.StoreCreate, db: Session = Depends(get_db)):
    store = models.Store(**data.model_dump())
    db.add(store)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, f"Store '{data.name}' already exists")
    return store


# ---------- Products ----------
@router.get("/products", response_model=list[schemas.ProductOut])
def list_products(
    search: str | None = Query(None, description="Match on name or SKU"),
    category: str | None = None,
    # Pagination: never return 1 million rows at once.
    limit: int = Query(50, ge=1, le=500),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    stmt = select(models.Product).order_by(models.Product.name)
    if search:
        like = f"%{search}%"
        stmt = stmt.where(or_(models.Product.name.ilike(like), models.Product.sku.ilike(like)))
    if category:
        stmt = stmt.where(models.Product.category == category)
    return db.scalars(stmt.limit(limit).offset(offset)).all()


@router.post("/products", response_model=schemas.ProductOut, status_code=201)
def create_product(data: schemas.ProductCreate, db: Session = Depends(get_db)):
    product = models.Product(**data.model_dump())
    db.add(product)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, f"SKU '{data.sku}' already exists")
    return product


@router.get("/products/{product_id}", response_model=schemas.ProductOut)
def get_product(product_id: int, db: Session = Depends(get_db)):
    product = db.get(models.Product, product_id)
    if product is None:
        raise HTTPException(404, "Product not found")
    return product


@router.patch("/products/{product_id}", response_model=schemas.ProductOut)
def update_product(product_id: int, data: schemas.ProductUpdate, db: Session = Depends(get_db)):
    product = db.get(models.Product, product_id)
    if product is None:
        raise HTTPException(404, "Product not found")
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(product, field, value)
    db.commit()
    return product
