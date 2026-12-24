import pytest

NEW = {
    "category_id": 1,
    "name": "Пластырь",
    "form": "Набор, 10 шт.",
    "manufacturer": "Демо",
    "price": 500,
    "stock": 5,
}


def test_pagination(client):
    page = client.get("/api/products", params={"size": 5, "page": 4}).json()
    assert (page["total"], page["pages"], len(page["items"])) == (16, 4, 1)


@pytest.mark.parametrize("query", ["ибупрофен", "ИБУПРОФЕН", " Ибупрофен "])
def test_search_ignores_case(client, query):
    assert client.get("/api/products", params={"q": query}).json()["total"] == 2


def test_percent_sign_is_not_a_wildcard(client):
    assert client.get("/api/products", params={"q": "%"}).json()["total"] == 1


def test_sort_and_filter(client):
    items = client.get(
        "/api/products", params={"sort": "price_desc", "category_id": 1}
    ).json()["items"]
    prices = [item["price"] for item in items]
    assert len(prices) == 3 and prices == sorted(prices, reverse=True)


def test_admin_crud(client, admin):
    product = client.post("/api/products", json=NEW, headers=admin)
    assert product.status_code == 201
    url = f"/api/products/{product.json()['id']}"
    changed = client.put(url, json=NEW | {"name": "Лейкопластырь"}, headers=admin)
    assert changed.json()["name"] == "Лейкопластырь"
    assert client.get("/api/products", params={"q": "лейкопл"}).json()["total"] == 1
    assert client.delete(url, headers=admin).status_code == 204
    assert client.get(url).status_code == 404


def test_customer_cannot_edit_catalog(client, user):
    assert client.post("/api/products", json=NEW).status_code == 401
    assert client.post("/api/products", json=NEW, headers=user).status_code == 403


@pytest.mark.parametrize("bad", [{"price": 0}, {"stock": -1}, {"name": ""}])
def test_product_validation(client, admin, bad):
    assert (
        client.post("/api/products", json=NEW | bad, headers=admin).status_code
        == 422
    )
