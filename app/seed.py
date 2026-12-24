"""Демонстрационные данные: каталог, администратор и тестовый покупатель.

Цены, остатки и производители условные. Учётные записи предназначены
только для показа проекта на локальном компьютере.
"""

import os

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Category, Product, Role, User
from .security import hash_password

ADMIN_EMAIL = os.getenv("APTEKA_ADMIN_EMAIL", "admin@example.com")
ADMIN_PASSWORD = os.getenv("APTEKA_ADMIN_PASSWORD", "admin-demo-26")
DEMO_EMAIL = "user@example.com"
DEMO_PASSWORD = "user-demo-26"

# категория: (название, действующее вещество, форма, цена, остаток, по рецепту)
CATALOG = {
    "Обезболивающие и жаропонижающие": [
        ("Парацетамол 500 мг", "Парацетамол", "Таблетки, 20 шт.", 450, 120, False),
        ("Ибупрофен 200 мг", "Ибупрофен", "Таблетки, 20 шт.", 780, 80, False),
        (
            "Ибупрофен детский 100 мг/5 мл",
            "Ибупрофен",
            "Суспензия, 100 мл",
            2150,
            35,
            False,
        ),
    ],
    "Простуда и аллергия": [
        ("Амброксол 30 мг", "Амброксол", "Таблетки, 20 шт.", 890, 60, False),
        (
            "Ксилометазолин 0,1 %",
            "Ксилометазолин",
            "Спрей назальный, 10 мл",
            1200,
            45,
            False,
        ),
        ("Цетиризин 10 мг", "Цетиризин", "Таблетки, 10 шт.", 1350, 50, False),
    ],
    "Антибиотики": [
        ("Амоксициллин 500 мг", "Амоксициллин", "Капсулы, 16 шт.", 1650, 40, True),
        ("Азитромицин 500 мг", "Азитромицин", "Таблетки, 3 шт.", 2400, 25, True),
    ],
    "Желудок и пищеварение": [
        (
            "Уголь активированный 250 мг",
            "Активированный уголь",
            "Таблетки, 10 шт.",
            150,
            200,
            False,
        ),
        (
            "Смектит диоктаэдрический 3 г",
            "Смектит",
            "Порошок, 10 пак.",
            2900,
            30,
            False,
        ),
    ],
    "Витамины": [
        (
            "Аскорбиновая кислота 100 мг",
            "Аскорбиновая кислота",
            "Таблетки, 30 шт.",
            620,
            90,
            False,
        ),
        (
            "Витамин D3 2000 МЕ",
            "Колекальциферол",
            "Капсулы, 60 шт.",
            4300,
            28,
            False,
        ),
        ("Магний + B6", "Магний, пиридоксин", "Таблетки, 50 шт.", 5200, 22, False),
    ],
    "Медицинские изделия": [
        ("Термометр электронный", "", "Прибор, 1 шт.", 2700, 18, False),
        ("Тонометр автоматический", "", "Прибор, 1 шт.", 16900, 7, False),
        ("Бинт стерильный 7 м × 14 см", "", "Перевязка, 1 шт.", 390, 150, False),
    ],
}


def add_demo_customer(db: Session) -> None:
    """Добавляет тестового покупателя, в том числе в уже созданную базу."""
    if db.scalar(select(User.id).where(User.email == DEMO_EMAIL)):
        return
    db.add(
        User(
            email=DEMO_EMAIL,
            full_name="Тестовый покупатель",
            phone="+77001234567",
            password_hash=hash_password(DEMO_PASSWORD),
        )
    )
    db.commit()


def seed(db: Session) -> None:
    add_catalog_and_admin(db)
    add_demo_customer(db)


def add_catalog_and_admin(db: Session) -> None:
    if db.scalar(select(User.id).limit(1)):
        return
    db.add(
        User(
            email=ADMIN_EMAIL,
            full_name="Администратор",
            phone="+77000000000",
            password_hash=hash_password(ADMIN_PASSWORD),
            role=Role.admin.value,
        )
    )
    for category_name, rows in CATALOG.items():
        category = Category(name=category_name)
        for name, substance, form, price, stock, rx in rows:
            category.products.append(
                Product(
                    name=name,
                    substance=substance,
                    form=form,
                    price=price,
                    stock=stock,
                    rx_required=rx,
                    manufacturer="Демо-Фарм",
                    description="Перед применением ознакомьтесь с инструкцией "
                    "и проконсультируйтесь со специалистом.",
                )
            )
        db.add(category)
    db.commit()
