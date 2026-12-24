from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session, selectinload

from ..config import DELIVERY_PRICE, FREE_DELIVERY_FROM
from ..database import get_db
from ..models import (
    CartItem,
    DeliveryType,
    Order,
    OrderItem,
    OrderStatus,
    Product,
    Role,
    User,
)
from ..schemas import OrderCreate, OrderOut, OrderStatusUpdate
from ..security import get_current_user, require_admin
from .cart import load_cart

router = APIRouter(prefix="/api/orders", tags=["Заказы"])

# Разрешённые переходы между статусами заказа
TRANSITIONS = {
    OrderStatus.new: {OrderStatus.assembled, OrderStatus.cancelled},
    OrderStatus.assembled: {OrderStatus.completed, OrderStatus.cancelled},
    OrderStatus.completed: set(),
    OrderStatus.cancelled: set(),
}


def calc_delivery(delivery_type: DeliveryType, goods_total: int) -> int:
    if delivery_type == DeliveryType.pickup or goods_total >= FREE_DELIVERY_FROM:
        return 0
    return DELIVERY_PRICE


def change_status(db: Session, order: Order, new_status: OrderStatus) -> None:
    """Меняет статус; при отмене возвращает товары на склад."""
    old_status = OrderStatus(order.status)
    if new_status not in TRANSITIONS[old_status]:
        raise HTTPException(409, "Недопустимая смена статуса заказа")
    changed = db.execute(
        update(Order)
        .where(Order.id == order.id, Order.status == old_status.value)
        .values(status=new_status.value)
    ).rowcount
    if changed == 0:
        db.rollback()
        raise HTTPException(409, "Статус заказа уже изменён")
    if new_status == OrderStatus.cancelled:
        for item in order.items:
            db.execute(
                update(Product)
                .where(Product.id == item.product_id)
                .values(stock=Product.stock + item.quantity)
            )
    db.commit()
    db.refresh(order)


@router.post("", response_model=OrderOut, status_code=201)
def create_order(
    data: OrderCreate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cart = load_cart(db, user)
    if not cart:
        raise HTTPException(400, "Корзина пуста")
    if data.delivery_type == DeliveryType.courier and any(
        i.product.rx_required for i in cart
    ):
        raise HTTPException(
            400,
            "Рецептурные препараты выдаются только в аптеке при предъявлении рецепта",
        )

    goods_total = sum(i.product.price * i.quantity for i in cart)
    delivery_price = calc_delivery(data.delivery_type, goods_total)
    order = Order(
        user_id=user.id,
        delivery_type=data.delivery_type.value,
        address=data.address if data.delivery_type == DeliveryType.courier else "",
        delivery_price=delivery_price,
        total=goods_total + delivery_price,
    )
    for item in cart:
        # Остаток проверяется и списывается одним запросом, чтобы два
        # одновременных заказа не продали одну и ту же упаковку.
        reserved = db.execute(
            update(Product)
            .where(
                Product.id == item.product_id,
                Product.is_active,
                Product.stock >= item.quantity,
            )
            .values(stock=Product.stock - item.quantity)
            .execution_options(synchronize_session=False)
        ).rowcount
        if reserved == 0:
            name = item.product.name
            db.rollback()
            raise HTTPException(409, f"Недостаточно товара на складе: {name}")
        order.items.append(
            OrderItem(
                product_id=item.product_id,
                product_name=item.product.name,
                price=item.product.price,
                quantity=item.quantity,
            )
        )
    db.add(order)
    db.execute(delete(CartItem).where(CartItem.user_id == user.id))
    db.commit()
    return order


@router.get("", response_model=list[OrderOut])
def my_orders(
    user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    return db.scalars(
        select(Order)
        .where(Order.user_id == user.id)
        .options(selectinload(Order.items))
        .order_by(Order.id.desc())
    ).all()


@router.get(
    "/all", response_model=list[OrderOut], dependencies=[Depends(require_admin)]
)
def all_orders(status: OrderStatus | None = None, db: Session = Depends(get_db)):
    query = (
        select(Order).options(selectinload(Order.items)).order_by(Order.id.desc())
    )
    if status:
        query = query.where(Order.status == status.value)
    return db.scalars(query).all()


@router.get("/{order_id}", response_model=OrderOut)
def get_order(
    order_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    order = db.get(Order, order_id)
    if order is None or (
        order.user_id != user.id and user.role != Role.admin.value
    ):
        raise HTTPException(404, "Заказ не найден")
    return order


@router.post("/{order_id}/cancel", response_model=OrderOut)
def cancel_order(
    order_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    order = db.get(Order, order_id)
    if order is None or order.user_id != user.id:
        raise HTTPException(404, "Заказ не найден")
    if order.status != OrderStatus.new.value:
        raise HTTPException(409, "Отменить можно только новый заказ")
    change_status(db, order, OrderStatus.cancelled)
    return order


@router.patch(
    "/{order_id}/status",
    response_model=OrderOut,
    dependencies=[Depends(require_admin)],
)
def update_status(
    order_id: int, data: OrderStatusUpdate, db: Session = Depends(get_db)
):
    order = db.get(Order, order_id)
    if order is None:
        raise HTTPException(404, "Заказ не найден")
    change_status(db, order, data.status)
    return order
