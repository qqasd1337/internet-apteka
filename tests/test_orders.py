from concurrent.futures import ThreadPoolExecutor

import pytest

PICKUP = {"delivery_type": "pickup"}
COURIER = {"delivery_type": "courier", "address": "ул. Абая, 1"}


def add(client, headers, product, quantity=1):
    return client.post(
        "/api/cart",
        json={"product_id": product["id"], "quantity": quantity},
        headers=headers,
    )


def test_cart_add_change_remove(client, user, find):
    product = find("Парацетамол")
    add(client, user, product)
    cart = add(client, user, product, 2).json()
    assert len(cart["items"]) == 1 and cart["total"] == 3 * product["price"]
    url = f"/api/cart/{product['id']}"
    assert (
        client.patch(url, json={"quantity": 5}, headers=user).json()["total"]
        == 5 * product["price"]
    )
    assert client.delete(url, headers=user).json()["items"] == []


def test_cart_cannot_exceed_stock(client, user, find):
    assert add(client, user, find("Тонометр"), 8).status_code == 409


def test_order_reduces_stock_and_clears_cart(client, user, find):
    product = find("Парацетамол")
    add(client, user, product, 2)
    order = client.post("/api/orders", json=PICKUP, headers=user)
    assert order.status_code == 201 and order.json()["total"] == 900
    assert find("Парацетамол")["stock"] == product["stock"] - 2
    assert client.get("/api/cart", headers=user).json()["items"] == []


@pytest.mark.parametrize("name,delivery", [("Парацетамол", 1000), ("Тонометр", 0)])
def test_delivery_price(client, user, find, name, delivery):
    add(client, user, find(name))
    assert (
        client.post("/api/orders", json=COURIER, headers=user).json()[
            "delivery_price"
        ]
        == delivery
    )


def test_prescription_only_pickup(client, user, find):
    add(client, user, find("Амоксициллин"))
    assert client.post("/api/orders", json=COURIER, headers=user).status_code == 400
    assert client.post("/api/orders", json=PICKUP, headers=user).status_code == 201


def test_empty_cart_and_missing_address(client, user):
    assert client.post("/api/orders", json=PICKUP, headers=user).status_code == 400
    assert (
        client.post(
            "/api/orders", json={"delivery_type": "courier"}, headers=user
        ).status_code
        == 422
    )


def test_price_is_fixed_in_order(client, user, admin, find):
    product = find("Парацетамол")
    add(client, user, product)
    order = client.post("/api/orders", json=PICKUP, headers=user).json()
    new = {k: v for k, v in product.items() if k not in ("id", "category")}
    new |= {"category_id": product["category"]["id"], "price": 9999}
    assert (
        client.put(
            f"/api/products/{product['id']}", json=new, headers=admin
        ).status_code
        == 200
    )
    assert (
        client.get(f"/api/orders/{order['id']}", headers=user).json()["items"][0][
            "price"
        ]
        == 450
    )


def test_cancel_returns_stock_once(client, user, find):
    add(client, user, find("Тонометр"), 3)
    order = client.post("/api/orders", json=PICKUP, headers=user).json()
    url = f"/api/orders/{order['id']}/cancel"
    assert client.post(url, headers=user).status_code == 200
    assert client.post(url, headers=user).status_code == 409
    assert find("Тонометр")["stock"] == 7


def test_foreign_order_is_hidden(client, make_user, find):
    owner, stranger = make_user("a@example.com"), make_user("b@example.com")
    add(client, owner, find("Парацетамол"))
    url = f"/api/orders/{client.post('/api/orders', json=PICKUP, headers=owner).json()['id']}"
    assert client.get(url, headers=stranger).status_code == 404
    assert client.post(url + "/cancel", headers=stranger).status_code == 404


def test_status_transitions(client, user, admin, find):
    add(client, user, find("Парацетамол"))
    order = client.post("/api/orders", json=PICKUP, headers=user).json()
    url = f"/api/orders/{order['id']}/status"
    assert (
        client.patch(url, json={"status": "assembled"}, headers=user).status_code
        == 403
    )
    assert (
        client.patch(url, json={"status": "completed"}, headers=admin).status_code
        == 409
    )
    assert (
        client.patch(url, json={"status": "assembled"}, headers=admin).status_code
        == 200
    )
    assert (
        client.patch(url, json={"status": "completed"}, headers=admin).json()[
            "status"
        ]
        == "completed"
    )


def test_parallel_orders_do_not_oversell(client, make_user, find):
    """Семь тонометров на складе, пять покупателей одновременно заказывают по два."""
    product = find("Тонометр")
    users = [make_user(f"u{n}@example.com") for n in range(5)]
    for headers in users:
        add(client, headers, product, 2)
    with ThreadPoolExecutor(5) as pool:
        codes = list(
            pool.map(
                lambda h: (
                    client.post("/api/orders", json=PICKUP, headers=h).status_code
                ),
                users,
            )
        )
    assert sorted(codes) == [201, 201, 201, 409, 409]
    assert find("Тонометр")["stock"] == 1
