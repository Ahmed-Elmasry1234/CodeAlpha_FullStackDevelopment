"use strict";
// Live updates, drag and drop, and small helpers.
// Forms also work when JavaScript is off.

document.documentElement.classList.add("js");

const columns = document.getElementById("columns");
const comments = document.getElementById("comments");
const state = document.getElementById("live-state");

/** Open a WebSocket and open it again if it drops. */
function listen(path, onMessage, onState = () => {}) {
  let wait = 1000;
  let stopped = false;
  const open = () => {
    const scheme = location.protocol === "https:" ? "wss" : "ws";
    const socket = new WebSocket(`${scheme}://${location.host}${path}`);
    socket.addEventListener("open", () => {
      wait = 1000;
      onState(true);
    });
    socket.addEventListener("message", (event) => onMessage(JSON.parse(event.data), () => (stopped = true)));
    socket.addEventListener("close", () => {
      onState(false);
      if (stopped) return;
      setTimeout(open, wait);
      wait = Math.min(wait * 2, 30000);
    });
  };
  open();
}

/** Replace part of the page with a fresh copy from the server. */
let latest = 0;
async function refresh(box) {
  const turn = ++latest;
  const response = await fetch(box.dataset.url, { headers: { Accept: "text/html" } });
  // A redirect means the login ended; an error means access ended.
  if (!response.ok || response.redirected || turn !== latest) return;
  const focused = box.contains(document.activeElement) ? document.activeElement.id : "";
  box.innerHTML = await response.text(); // HTML made and escaped by our own server
  if (focused) document.getElementById(focused)?.focus();
}

function showToast(text) {
  const toast = document.getElementById("toast");
  toast.textContent = text;
  toast.hidden = false;
  clearTimeout(showToast.timer);
  showToast.timer = setTimeout(() => (toast.hidden = true), 6000);
}

if (document.body.hasAttribute("data-live")) {
  listen("/ws/notifications/", (data) => {
    const badge = document.getElementById("unread");
    badge.textContent = data.unread;
    badge.hidden = data.unread === 0;
    showToast(data.text);
  });
}

if (state) {
  const box = columns || comments;
  let connectedBefore = false;
  listen(
    `/ws/projects/${state.dataset.project}/`,
    (data, stop) => {
      if (data.kind === "removed") {
        stop();
        location.assign("/");
        return;
      }
      if (columns) refresh(columns);
      if (comments && String(data.task) === state.dataset.task) {
        refresh(comments);
        checkVersion();
      }
    },
    (open) => {
      state.textContent = open ? "Live updates: on" : "Live updates: reconnecting";
      // Catch up on changes made while the connection was down.
      if (open && connectedBefore) refresh(box);
      connectedBefore ||= open;
    },
  );
}

/** Warn when the open task was edited by someone else. A comment alone is not an edit. */
async function checkVersion() {
  const form = document.getElementById("task-edit");
  const response = await fetch(location.pathname, { headers: { Accept: "text/html" } });
  if (!response.ok) {
    document.getElementById("stale").hidden = false;
    return;
  }
  const page = new DOMParser().parseFromString(await response.text(), "text/html");
  const version = page.getElementById("task-edit")?.dataset.version;
  document.getElementById("stale").hidden = version === form.dataset.version;
}

async function move(form) {
  try {
    const response = await fetch(form.getAttribute("action"), {
      method: "POST",
      body: new FormData(form),
      headers: { Accept: "application/json" },
    });
    if (!response.ok || response.redirected) throw new Error(String(response.status));
    await refresh(columns);
  } catch {
    showToast("The task was not moved. Reload the page and try again.");
  }
}

if (columns) {
  columns.addEventListener("change", (event) => {
    const form = event.target.closest("form[data-move]");
    if (form) move(form);
  });
  columns.addEventListener("submit", (event) => {
    event.preventDefault();
    move(event.target);
  });

  let dragged = null;
  columns.addEventListener("dragstart", (event) => {
    dragged = event.target.closest(".card");
    if (!dragged) return;
    dragged.classList.add("dragging");
    event.dataTransfer.effectAllowed = "move";
    event.dataTransfer.setData("text/plain", dragged.dataset.task);
  });
  columns.addEventListener("dragend", () => {
    dragged?.classList.remove("dragging");
    dragged = null;
  });
  columns.addEventListener("dragover", (event) => {
    const lane = event.target.closest(".lane");
    if (!lane || !dragged) return;
    event.preventDefault();
    lane.classList.add("over");
  });
  columns.addEventListener("dragleave", (event) => {
    const lane = event.target.closest(".lane");
    if (lane && !lane.contains(event.relatedTarget)) lane.classList.remove("over");
  });
  columns.addEventListener("drop", (event) => {
    const lane = event.target.closest(".lane");
    if (!lane || !dragged) return;
    event.preventDefault();
    lane.classList.remove("over");
    if (lane.dataset.status === dragged.dataset.status) return;
    const form = dragged.querySelector("form[data-move]");
    form.elements.status.value = lane.dataset.status;
    move(form);
  });
}

document.addEventListener("submit", (event) => {
  const question = event.target.dataset.confirm;
  if (question && !window.confirm(question)) event.preventDefault();
});
