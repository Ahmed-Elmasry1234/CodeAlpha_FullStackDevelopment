"use strict";
// Like and follow without reloading. Everything also works when JavaScript is off.

function notify(text) {
  const p = document.createElement("p");
  p.className = "notice";
  p.textContent = text;
  document.getElementById("notices").replaceChildren(p);
}

function sendWithoutReload(selector, show) {
  for (const form of document.querySelectorAll(selector)) {
    form.addEventListener("submit", async (event) => {
      event.preventDefault();
      const button = form.querySelector("button");
      button.disabled = true;
      try {
        // form.action would return the input named "action", so read the attribute.
        const response = await fetch(form.getAttribute("action"), {
          method: "POST",
          body: new FormData(form),
          headers: { Accept: "application/json" },
        });
        // A login page or an error page is not JSON.
        const data = await response.json();
        show(form, button, data);
      } catch {
        notify("That did not work. Reload the page and try again.");
      } finally {
        button.disabled = false;
      }
    });
  }
}

sendWithoutReload("form[data-like]", (form, button, data) => {
  form.elements.action.value = data.liked ? "unlike" : "like";
  button.setAttribute("aria-pressed", String(data.liked));
  button.querySelector(".count").textContent = data.likes;
});

sendWithoutReload("form[data-follow]", (form, button, data) => {
  form.elements.action.value = data.following ? "unfollow" : "follow";
  button.textContent = data.following ? "Unfollow" : "Follow";
  button.classList.toggle("quiet", data.following);
  document.getElementById("followers").textContent = data.followers;
});

for (const form of document.querySelectorAll("form[data-confirm]")) {
  form.addEventListener("submit", (event) => {
    if (!window.confirm(form.dataset.confirm)) event.preventDefault();
  });
}

// Show how many characters are left in a new post.
for (const box of document.querySelectorAll("textarea[data-count]")) {
  const output = document.getElementById(box.dataset.count);
  const update = () => {
    output.textContent = `${box.maxLength - box.value.length} characters left`;
  };
  box.addEventListener("input", update);
  update();
}
