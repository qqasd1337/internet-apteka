"""HTML-страницы (шаблоны Jinja2). Изменение данных идёт через REST API из app.js."""

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload, selectinload

from .config import BASE_DIR, DELIVERY_PRICE, FREE_DELIVERY_FROM
from .database import get_db
from .models import CartItem, Category, Order, Product, Role, User
from .routers.cart import cart_to_schema, load_cart
from .routers.catalog import find_products, get_active_product
from .routers.orders import TRANSITIONS
from .security import get_optional_user

router = APIRouter(include_in_schema=False)
templates = Jinja2Templates(directory=BASE_DIR / "templates")

STATUS_NAMES = {
    "new": "Новый",
    "assembled": "Собран",
    "completed": "Выдан",
    "cancelled": "Отменён",
}
templates.env.filters["money"] = lambda value: (
    f"{value:,}".replace(",", "\u00a0") + "\u00a0₸"
)
templates.env.globals.update(STATUS_NAMES=STATUS_NAMES)


def render(request: Request, name: str, db: Session, user: User | None, **context):
    count = 0
    if user:
        count = db.scalar(
            select(func.coalesce(func.sum(CartItem.quantity), 0))
            .join(CartItem.product)
            .where(CartItem.user_id == user.id, Product.is_active)
        )
    return templates.TemplateResponse(
        request, name, {"user": user, "cart_count": count, **context}
    )


@router.get("/")
def catalog_page(
    request: Request,
    q: str = Query("", max_length=100),
    category: int | None = None,
    sort: Literal["name", "price_asc", "price_desc"] = "name",
    page: int = Query(1, ge=1),
    db: Session = Depends(get_db),
    user: User | None = Depends(get_optional_user),
):
    categories = db.scalars(select(Category).order_by(Category.name)).all()
    return render(
        request,
        "catalog.html",
        db,
        user,
        categories=categories,
        q=q,
        category=category,
        sort=sort,
        result=find_products(db, q, category, sort, page, size=8),
    )


@router.get("/product/{product_id}")
def product_page(
    product_id: int,
    request: Request,
    db: Session = Depends(get_db),
    user: User | None = Depends(get_optional_user),
):
    return render(
        request, "product.html", db, user, p=get_active_product(db, product_id)
    )


@router.get("/login")
def login_page(
    request: Request,
    db: Session = Depends(get_db),
    user: User | None = Depends(get_optional_user),
):
    return (
        RedirectResponse("/", 303)
        if user
        else render(request, "login.html", db, user)
    )


@router.get("/register")
def register_page(
    request: Request,
    db: Session = Depends(get_db),
    user: User | None = Depends(get_optional_user),
):
    return (
        RedirectResponse("/", 303)
        if user
        else render(request, "register.html", db, user)
    )


@router.get("/cart")
def cart_page(
    request: Request,
    db: Session = Depends(get_db),
    user: User | None = Depends(get_optional_user),
):
    if user is None:
        return RedirectResponse("/login", 303)
    return render(
        request,
        "cart.html",
        db,
        user,
        cart=cart_to_schema(load_cart(db, user)),
        delivery_price=DELIVERY_PRICE,
        free_from=FREE_DELIVERY_FROM,
    )


@router.get("/orders")
def orders_page(
    request: Request,
    db: Session = Depends(get_db),
    user: User | None = Depends(get_optional_user),
):
    if user is None:
        return RedirectResponse("/login", 303)
    orders = db.scalars(
        select(Order)
        .where(Order.user_id == user.id)
        .options(selectinload(Order.items))
        .order_by(Order.id.desc())
    ).all()
    return render(request, "orders.html", db, user, orders=orders)


@router.get("/admin")
def admin_page(
    request: Request,
    db: Session = Depends(get_db),
    user: User | None = Depends(get_optional_user),
):
    if user is None:
        return RedirectResponse("/login", 303)
    if user.role != Role.admin.value:
        raise HTTPException(403, "Доступ только для администратора")
    products = db.scalars(
        select(Product)
        .where(Product.is_active)
        .options(joinedload(Product.category))
        .order_by(Product.name)
    ).all()
    orders = db.scalars(
        select(Order)
        .options(selectinload(Order.items), joinedload(Order.user))
        .order_by(Order.id.desc())
    ).all()
    transitions = {
        old.value: [new.value for new in STATUS_ORDER if new in allowed]
        for old, allowed in TRANSITIONS.items()
    }
    categories = db.scalars(select(Category).order_by(Category.name)).all()
    return render(
        request,
        "admin.html",
        db,
        user,
        products=products,
        orders=orders,
        categories=categories,
        transitions=transitions,
    )


STATUS_ORDER = list(TRANSITIONS)
