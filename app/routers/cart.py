from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from ..database import get_db
from ..models import CartItem, Product, User
from ..schemas import CartAdd, CartItemOut, CartOut, CartUpdate, ProductOut
from ..security import get_current_user
from .catalog import get_active_product

router = APIRouter(prefix="/api/cart", tags=["Корзина"])


def load_cart(db: Session, user: User) -> list[CartItem]:
    return list(
        db.scalars(
            select(CartItem)
            .join(CartItem.product)
            .where(CartItem.user_id == user.id, Product.is_active)
            .options(joinedload(CartItem.product).joinedload(Product.category))
            .order_by(CartItem.id)
        )
    )


def cart_to_schema(items: list[CartItem]) -> CartOut:
    rows = [
        CartItemOut(
            product=ProductOut.model_validate(item.product),
            quantity=item.quantity,
            subtotal=item.product.price * item.quantity,
        )
        for item in items
    ]
    return CartOut(
        items=rows,
        total=sum(row.subtotal for row in rows),
        has_rx=any(row.product.rx_required for row in rows),
    )


def find_item(db: Session, user: User, product_id: int) -> CartItem | None:
    return db.scalar(
        select(CartItem).where(
            CartItem.user_id == user.id, CartItem.product_id == product_id
        )
    )


def check_stock(product: Product, quantity: int) -> None:
    if quantity > product.stock:
        raise HTTPException(409, f"В наличии только {product.stock} шт.")


@router.get("", response_model=CartOut)
def get_cart(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return cart_to_schema(load_cart(db, user))


@router.post("", response_model=CartOut, status_code=201)
def add_to_cart(
    data: CartAdd,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    product = get_active_product(db, data.product_id)
    item = find_item(db, user, product.id)
    quantity = data.quantity + (item.quantity if item else 0)
    check_stock(product, quantity)
    if item:
        item.quantity = quantity
    else:
        db.add(CartItem(user_id=user.id, product_id=product.id, quantity=quantity))
    db.commit()
    return cart_to_schema(load_cart(db, user))


@router.patch("/{product_id}", response_model=CartOut)
def change_quantity(
    product_id: int,
    data: CartUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    item = find_item(db, user, product_id)
    if item is None:
        raise HTTPException(404, "Товара нет в корзине")
    check_stock(item.product, data.quantity)
    item.quantity = data.quantity
    db.commit()
    return cart_to_schema(load_cart(db, user))


@router.delete("/{product_id}", response_model=CartOut)
def remove_from_cart(
    product_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    item = find_item(db, user, product_id)
    if item is None:
        raise HTTPException(404, "Товара нет в корзине")
    db.delete(item)
    db.commit()
    return cart_to_schema(load_cart(db, user))
