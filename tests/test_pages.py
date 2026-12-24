from app.seed import ADMIN_EMAIL, ADMIN_PASSWORD


def test_public_pages(client):
    assert "Парацетамол" in client.get("/", params={"q": "парацетамол"}).text
    assert "Ничего не найдено" in client.get("/", params={"q": "нет такого"}).text
    for url in ("/product/1", "/login", "/register", "/?category=1&page=1"):
        assert client.get(url).status_code == 200
    missing = client.get("/product/999")
    assert missing.status_code == 404 and "Товар не найден" in missing.text


def test_private_pages_redirect_to_login(client):
    for url in ("/cart", "/orders", "/admin"):
        response = client.get(url, follow_redirects=False)
        assert (
            response.status_code == 303 and response.headers["location"] == "/login"
        )


def test_admin_page_access(client, user):
    assert client.get("/admin", headers=user).status_code == 403
    client.post(
        "/api/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD}
    )
    assert "Управление аптекой" in client.get("/admin").text


def test_html_is_escaped(client, user):
    page = client.get("/", params={"q": "<script>alert(1)</script>"}).text
    assert "<script>alert(1)" not in page
