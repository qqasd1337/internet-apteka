"""Pydantic-схемы: проверка входных данных и формат ответов API."""

from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from .models import DeliveryType, OrderStatus


class OrmModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# --- Пользователи ---
class UserLogin(BaseModel):
    email: str = Field(max_length=120, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    password: str = Field(min_length=8, max_length=72)

    @field_validator("email")
    @classmethod
    def lower_email(cls, value: str) -> str:
        return value.lower()


class UserCreate(UserLogin):
    full_name: str = Field(min_length=2, max_length=120)
    phone: str = Field(pattern=r"^\+7\d{10}$", examples=["+77001234567"])


class UserOut(OrmModel):
    id: int
    email: str
    full_name: str
    phone: str
    role: str


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


# --- Каталог ---
class CategoryCreate(BaseModel):
    name: str = Field(min_length=2, max_length=80)


class CategoryOut(OrmModel):
    id: int
    name: str


class ProductIn(BaseModel):
    category_id: int
    name: str = Field(min_length=2, max_length=150)
    substance: str = Field(default="", max_length=150)
    form: str = Field(min_length=2, max_length=80)
    manufacturer: str = Field(min_length=2, max_length=120)
    description: str = Field(default="", max_length=2000)
    price: int = Field(gt=0, le=10_000_000)
    stock: int = Field(ge=0, le=100_000)
    rx_required: bool = False


class ProductOut(OrmModel):
    id: int
    name: str
    substance: str
    form: str
    manufacturer: str
    description: str
    price: int
    stock: int
    rx_required: bool
    category: CategoryOut


class ProductPage(BaseModel):
    items: list[ProductOut]
    total: int
    page: int
    pages: int


# --- Корзина ---
class CartAdd(BaseModel):
    product_id: int
    quantity: int = Field(default=1, ge=1, le=99)


class CartUpdate(BaseModel):
    quantity: int = Field(ge=1, le=99)


class CartItemOut(BaseModel):
    product: ProductOut
    quantity: int
    subtotal: int


class CartOut(BaseModel):
    items: list[CartItemOut]
    total: int
    has_rx: bool


# --- Заказы ---
class OrderCreate(BaseModel):
    delivery_type: DeliveryType
    address: str = Field(default="", max_length=250)

    @model_validator(mode="after")
    def courier_needs_address(self):
        self.address = self.address.strip()
        if self.delivery_type == DeliveryType.courier and len(self.address) < 5:
            raise ValueError("Для доставки курьером укажите адрес")
        return self


class OrderStatusUpdate(BaseModel):
    status: OrderStatus


class OrderItemOut(OrmModel):
    product_id: int
    product_name: str
    price: int
    quantity: int


class OrderOut(OrmModel):
    id: int
    created_at: datetime
    status: OrderStatus
    delivery_type: DeliveryType
    address: str
    delivery_price: int
    total: int
    items: list[OrderItemOut]
