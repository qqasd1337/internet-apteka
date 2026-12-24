from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from ..database import get_db
from ..models import Category, Product
from ..schemas import (
    CategoryCreate,
    CategoryOut,
    ProductIn,
    ProductOut,
    ProductPage,
)
from ..security import require_admin

router = APIRouter(prefix="/api", tags=["Каталог"])

SORTING = {
    "name": Product.name.asc(),
    "price_asc": Product.price.asc(),
    "price_desc": Product.price.desc(),
}


def find_products(
    db: Session,
    q: str = "",
    category_id: int | None = None,
    sort: str = "name",
    page: int = 1,
    size: int = 12,
) -> ProductPage:
    query = select(Product).where(Product.is_active)
    if q.strip():
        query = query.where(
            Product.search_text.contains(q.strip().lower(), autoescape=True)
        )
    if category_id:
        query = query.where(Product.category_id == category_id)
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    items = db.scalars(
        query.options(joinedload(Product.category))
        .order_by(SORTING[sort], Product.id)
        .offset((page - 1) * size)
        .limit(size)
    ).all()
    return ProductPage(
        items=[ProductOut.model_validate(item) for item in items],
        total=total,
        page=page,
        pages=max(1, -(-total // size)),
    )


def get_active_product(db: Session, product_id: int) -> Product:
    product = db.get(Product, product_id)
    if product is None or not product.is_active:
        raise HTTPException(404, "Товар не найден")
    return product


@router.get("/categories", response_model=list[CategoryOut])
def list_categories(db: Session = Depends(get_db)):
    return db.scalars(select(Category).order_by(Category.name)).all()


@router.post(
    "/categories",
    response_model=CategoryOut,
    status_code=201,
    dependencies=[Depends(require_admin)],
)
def create_category(data: CategoryCreate, db: Session = Depends(get_db)):
    category = Category(name=data.name)
    db.add(category)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Такая категория уже существует")
    return category


@router.get("/products", response_model=ProductPage)
def list_products(
    q: str = Query("", max_length=100),
    category_id: int | None = None,
    sort: Literal["name", "price_asc", "price_desc"] = "name",
    page: int = Query(1, ge=1),
    size: int = Query(12, ge=1, le=50),
    db: Session = Depends(get_db),
):
    return find_products(db, q, category_id, sort, page, size)


@router.get("/products/{product_id}", response_model=ProductOut)
def get_product(product_id: int, db: Session = Depends(get_db)):
    return get_active_product(db, product_id)


def check_category(db: Session, category_id: int) -> None:
    if db.get(Category, category_id) is None:
        raise HTTPException(404, "Категория не найдена")


@router.post(
    "/products",
    response_model=ProductOut,
    status_code=201,
    dependencies=[Depends(require_admin)],
)
def create_product(data: ProductIn, db: Session = Depends(get_db)):
    check_category(db, data.category_id)
    product = Product(**data.model_dump())
    db.add(product)
    db.commit()
    return product


@router.put(
    "/products/{product_id}",
    response_model=ProductOut,
    dependencies=[Depends(require_admin)],
)
def update_product(product_id: int, data: ProductIn, db: Session = Depends(get_db)):
    product = get_active_product(db, product_id)
    check_category(db, data.category_id)
    for field, value in data.model_dump().items():
        setattr(product, field, value)
    db.commit()
    return product


@router.delete(
    "/products/{product_id}", status_code=204, dependencies=[Depends(require_admin)]
)
def delete_product(product_id: int, db: Session = Depends(get_db)):
    """Мягкое удаление: товар скрывается, но остаётся в истории заказов."""
    get_active_product(db, product_id).is_active = False
    db.commit()
