"use strict";

// Единая функция обращения к REST API. Cookie с токеном браузер отправляет сам.
async function api(method, url, body) {
  const response = await fetch("/api" + url, {
    method,
    headers: body ? { "Content-Type": "application/json" } : {},
    body: body ? JSON.stringify(body) : undefined,
  });
  if (response.status === 401 && !url.startsWith("/auth")) {
    location.href = "/login";
    return new Promise(() => {});
  }
  const data = response.status === 204 ? null : await response.json();
  if (!response.ok) {
    const detail = data.detail;
    throw new Error(Array.isArray(detail) ? detail.map((e) => e.msg).join("; ") : detail);
  }
  return data;
}

function toast(text) {
  const box = document.getElementById("toast");
  box.textContent = text;
  box.classList.add("show");
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => box.classList.remove("show"), 3000);
}

function showCart(cart) {
  document.getElementById("cart-count").textContent =
    cart.items.reduce((sum, row) => sum + row.quantity, 0);
}

const productForm = () => document.querySelector('[data-form="product"]');
const dialog = () => document.getElementById("product-dialog");

const actions = {
  async logout() { await api("POST", "/auth/logout"); location.href = "/"; },
  async add({ id }) {
    showCart(await api("POST", "/cart", { product_id: Number(id) }));
    toast("Товар добавлен в корзину");
  },
  async remove({ id }) { await api("DELETE", `/cart/${id}`); location.reload(); },
  async cancel({ id }) {
    if (!confirm("Отменить заказ?")) return;
    await api("POST", `/orders/${id}/cancel`); location.reload();
  },
  async status({ id, status }) { await api("PATCH", `/orders/${id}/status`, { status }); location.reload(); },
  "new-product"() { productForm().reset(); productForm().elements.id.value = ""; dialog().showModal(); },
  async "edit-product"({ id }) {
    const product = await api("GET", `/products/${id}`);
    const fields = productForm().elements;
    for (const key of ["id", "name", "substance", "form", "manufacturer", "description", "price", "stock"]) {
      fields[key].value = product[key];
    }
    fields.category_id.value = product.category.id;
    fields.rx_required.checked = product.rx_required;
    dialog().showModal();
  },
  async "delete-product"({ id }) {
    if (!confirm("Убрать товар из каталога?")) return;
    await api("DELETE", `/products/${id}`); location.reload();
  },
  "close-dialog"() { dialog().close(); },
};

const forms = {
  async login(data) {
    await api("POST", "/auth/login", data); location.href = "/";
  },
  async register(data) {
    await api("POST", "/auth/register", data);
    await api("POST", "/auth/login", { email: data.email, password: data.password });
    location.href = "/";
  },
  async order(data) { await api("POST", "/orders", data); location.href = "/orders"; },
  async product(data) {
    const id = data.id;
    delete data.id;
    data.category_id = Number(data.category_id);
    data.price = Number(data.price);
    data.stock = Number(data.stock);
    data.rx_required = data.rx_required === "on";
    await api(id ? "PUT" : "POST", id ? `/products/${id}` : "/products", data);
    location.reload();
  },
};

document.addEventListener("click", async (event) => {
  const button = event.target.closest("[data-action]");
  if (!button) return;
  try { await actions[button.dataset.action](button.dataset); } catch (error) { toast(error.message); }
});

document.addEventListener("submit", async (event) => {
  const name = event.target.dataset.form;
  if (!name) return;
  event.preventDefault();
  try { await forms[name](Object.fromEntries(new FormData(event.target))); } catch (error) { toast(error.message); }
});

document.addEventListener("change", async (event) => {
  const input = event.target;
  if (input.name === "delivery_type") {
    const address = input.form.elements.address;
    address.disabled = input.value !== "courier";
    address.required = !address.disabled;
  }
  if (input.classList.contains("qty")) {
    try {
      await api("PATCH", `/cart/${input.dataset.id}`, { quantity: Number(input.value) });
      location.reload();
    } catch (error) { toast(error.message); input.value = input.defaultValue; }
  }
});
