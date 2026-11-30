"use strict";
// Small improvements. Every page also works when JavaScript is off.

const notices = document.getElementById("notices");

function notify(text, ok) {
  const p = document.createElement("p");
  p.className = ok ? "notice" : "notice warning";
  p.textContent = text;
  notices.replaceChildren(p);
}

// Add to cart without reloading the page.
for (const form of document.querySelectorAll("form[data-cart-add]")) {
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const button = form.querySelector("button");
    button.disabled = true;
    try {
      const response = await fetch(form.action, {
        method: "POST",
        body: new FormData(form),
        headers: { Accept: "application/json" },
      });
      if (!response.ok) throw new Error(String(response.status));
      const data = await response.json();
      document.getElementById("cart-count").textContent = data.count;
      notify(data.message, data.ok);
    } catch {
      notify("Could not reach the shop. Reload the page and try again.", false);
    } finally {
      button.disabled = false;
    }
  });
}

for (const form of document.querySelectorAll("form[data-confirm]")) {
  form.addEventListener("submit", (event) => {
    if (!window.confirm(form.dataset.confirm)) event.preventDefault();
  });
}

for (const form of document.querySelectorAll("form[data-once]")) {
  form.addEventListener("submit", () => {
    form.querySelector("button").disabled = true;
  });
}
// A page restored with the Back button must have working buttons.
window.addEventListener("pageshow", () => {
  for (const button of document.querySelectorAll("button:disabled")) button.disabled = false;
});
