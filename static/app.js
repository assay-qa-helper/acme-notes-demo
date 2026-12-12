// Acme Notes: notebooks and notes, one page, hash routes: #/login, #/ (notebooks), #/nb/<id>, #/search?q=…
"use strict";

const state = { me: null, notebooks: null };
const main = document.getElementById("main");

async function api(method, path, body) {
  const res = await fetch(path, {
    method, headers: body ? { "Content-Type": "application/json" } : {},
    body: body ? JSON.stringify(body) : undefined, credentials: "same-origin",
  });
  const data = await res.json().catch(() => ({}));
  if (res.status === 401 && path !== "/api/login") { state.me = null; location.hash = "#/login"; }
  if (!res.ok) throw new Error(data.error || `Request failed (${res.status})`);
  return data;
}

function el(tag, attrs = {}, ...children) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k.startsWith("on")) n.addEventListener(k.slice(2), v);
    else if (v !== false && v != null) n.setAttribute(k, v === true ? "" : v);
  }
  for (const c of children.flat()) if (c != null && c !== false) n.append(c.nodeType ? c : String(c));
  return n;
}

function show(...nodes) { main.replaceChildren(...nodes); }
function flash(text, kind = "ok") {
  const box = el("div", { class: `flash ${kind}`, role: "status" }, text);
  document.body.append(box);
  setTimeout(() => box.remove(), 3000);
}
function when(iso) {
  return new Date(iso).toLocaleString(undefined, { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" });
}

// ---- login ----
function loginPage() {
  const email = el("input", { type: "email", name: "email", "aria-label": "Email", required: true, autocomplete: "username" });
  const pw = el("input", { type: "password", name: "password", "aria-label": "Password", required: true });
  const err = el("p", { class: "error", hidden: true });
  const form = el("form", { class: "card narrow", onsubmit: async (e) => {
    e.preventDefault();
    try {
      state.me = await api("POST", "/api/login", { email: email.value, password: pw.value });
      state.notebooks = null;
      location.hash = "#/";
    } catch (ex) { err.textContent = ex.message; err.hidden = false; }
  } }, el("h1", {}, "Log in"), el("label", {}, "Email", email), el("label", {}, "Password", pw), err,
  el("button", { class: "btn primary", type: "submit" }, "Log in"));
  show(form);
}

// ---- notebooks ----
async function loadNotebooks() {
  if (!state.notebooks) state.notebooks = (await api("GET", "/api/notebooks")).notebooks;
  return state.notebooks;
}

async function notebooksPage() {
  const list = await loadNotebooks();
  const name = el("input", { "aria-label": "New notebook name", placeholder: "New notebook name" });
  const create = el("form", { class: "row", onsubmit: async (e) => {
    e.preventDefault();
    const { notebook } = await api("POST", "/api/notebooks", { name: name.value });
    state.notebooks = null;
    flash(`Notebook created`);
    location.hash = `#/nb/${notebook.id}`;
  } }, name, el("button", { class: "btn primary", type: "submit" }, "Create notebook"));
  show(el("h1", {}, "Your notebooks"), create,
    list.length ? el("ul", { class: "cards" }, list.map((nb) => el("li", { class: "card" },
      el("a", { href: `#/nb/${nb.id}` }, el("b", {}, nb.name)),
      el("div", { class: "muted" }, `${nb.note_count} ${nb.note_count === 1 ? "note" : "notes"} · ${nb.owner_name}`,
        nb.role && nb.role !== "owner" ? " · " : null, nb.role && nb.role !== "owner" ? el("span", { class: "badge" }, "Shared with you") : null))))
      : el("p", { class: "muted" }, "No notebooks yet."));
}

async function notebookPage(id) {
  const { notebook, notes, members } = await api("GET", `/api/notebooks/${id}`);
  const owner = notebook.role === "owner";
  const canShare = owner && window.ACME_FEATURES.sharing;
  const title = el("input", { "aria-label": "Note title", placeholder: "Title" });
  const text = el("textarea", { "aria-label": "Note text", placeholder: "Text", rows: 3 });
  const add = el("form", { class: "card", onsubmit: async (e) => {
    e.preventDefault();
    try {
      await api("POST", `/api/notebooks/${id}/notes`, { title: title.value, text: text.value });
      const cached = (state.notebooks || []).find((n) => n.id === notebook.id);
      if (cached) cached.note_count += 1;
      flash("Note added");
      notebookPage(id);
    } catch (ex) { flash(ex.message, "error"); }
  } }, el("h2", {}, "Add a note"), title, text, el("button", { class: "btn primary", type: "submit" }, "Add note"));

  const del = async () => {
    if (!confirm(`Delete the notebook "${notebook.name}" and all its notes?`)) return;
    await api("DELETE", `/api/notebooks/${id}`);
    state.notebooks = null;
    flash("Notebook deleted");
    location.hash = "#/";
  };
  show(el("p", { class: "crumbs" }, el("a", { href: "#/" }, "Notebooks"), " › ", notebook.name),
    el("div", { class: "headline" }, el("h1", {}, notebook.name),
      el("span", { class: "muted" }, `by ${notebook.owner_name}`),
      el("span", { class: "spacer" }),
      canShare ? el("button", { class: "btn", type: "button", onclick: () => shareDialog(notebook) }, "Share") : null,
      el("button", { class: "btn danger", type: "button", onclick: del }, "Delete notebook")),
    notebook.shared_with ? el("p", { class: "muted" },
      `Shared with ${notebook.shared_with} ${notebook.shared_with === 1 ? "person" : "people"}: `,
      members.map((m) => m.name).join(", ")) : null,
    notes.length ? el("ul", { class: "notes" }, notes.map((n) => noteItem(n, id, owner)))
      : el("p", { class: "muted" }, "No notes yet."),
    owner ? add : null);
}

function shareDialog(notebook) {
  const email = el("input", { type: "email", "aria-label": "Email of the person", placeholder: "name@acme.test" });
  const role = el("select", { "aria-label": "Role" }, el("option", { value: "reader" }, "Reader"));
  const box = el("form", { class: "card", onsubmit: async (e) => {
    e.preventDefault();
    try {
      await api("POST", `/api/notebooks/${notebook.id}/share`, { email: email.value, role: role.value });
      flash(`Shared with ${email.value}`);
      notebookPage(notebook.id);
    } catch (ex) { flash(ex.message, "error"); }
  } }, el("h2", {}, `Share “${notebook.name}”`), email, role,
  el("div", { class: "row" }, el("button", { class: "btn primary", type: "submit" }, "Share"),
    el("button", { class: "btn", type: "button", onclick: () => notebookPage(notebook.id) }, "Cancel")));
  main.prepend(box);
  email.focus();
}

function noteItem(n, nbId, canEdit = true) {
  const li = el("li", { class: "card" });
  const view = () => li.replaceChildren(
    el("div", { class: "headline" }, el("h3", {}, n.title), el("span", { class: "spacer" }),
      canEdit ? el("button", { class: "btn", type: "button", onclick: edit }, "Edit") : null,
      canEdit ? el("button", { class: "btn", type: "button", onclick: remove }, "Delete") : null),
    el("p", { class: "text" }, n.text),
    el("p", { class: "muted small" }, `Last edited ${when(n.updated_at)}`));
  const edit = () => {
    const t = el("input", { "aria-label": "Edit title", value: n.title });
    const x = el("textarea", { "aria-label": "Edit text", rows: 3 }, n.text);
    li.replaceChildren(el("form", { onsubmit: async (e) => {
      e.preventDefault();
      try {
        Object.assign(n, (await api("PUT", `/api/notes/${n.id}`, { title: t.value, text: x.value })).note);
        flash("Note saved");
        view();
      } catch (ex) { flash(ex.message, "error"); }
    } }, t, x, el("div", { class: "row" }, el("button", { class: "btn primary", type: "submit" }, "Save"),
      el("button", { class: "btn", type: "button", onclick: view }, "Cancel"))));
  };
  const remove = async () => {
    if (!confirm(`Delete the note "${n.title}"?`)) return;
    await api("DELETE", `/api/notes/${n.id}`);
    flash("Note deleted");
    notebookPage(nbId);
  };
  view();
  return li;
}

// ---- search ----
async function searchPage(q) {
  const { results } = await api("GET", `/api/search?q=${encodeURIComponent(q)}`);
  show(el("h1", {}, `Search: ${q}`),
    results.length ? el("ul", { class: "cards" }, results.map((n) => el("li", { class: "card" },
      el("a", { href: `#/nb/${n.notebook_id}` }, el("b", {}, n.title)),
      el("div", { class: "muted" }, `in ${n.notebook}`), el("p", { class: "text" }, n.text))))
      : el("p", { class: "muted" }, "No notes match."));
}

// ---- shell ----
async function route() {
  const hash = location.hash || "#/";
  try {
    if (!state.me && hash !== "#/login") {
      try { state.me = await api("GET", "/api/me"); } catch (e) { return; }
    }
    document.getElementById("who").textContent = state.me ? state.me.name : "";
    document.getElementById("logout").hidden = !state.me;
    document.getElementById("search").hidden = !state.me;
    if (hash === "#/login") return loginPage();
    let m;
    if ((m = hash.match(/^#\/nb\/(\d+)$/))) return await notebookPage(Number(m[1]));
    if ((m = hash.match(/^#\/search\?q=(.*)$/))) return await searchPage(decodeURIComponent(m[1]));
    return await notebooksPage();
  } catch (ex) {
    show(el("p", { class: "error" }, ex.message));
  }
}

document.getElementById("search").addEventListener("submit", (e) => {
  e.preventDefault();
  const q = document.getElementById("q").value.trim();
  if (q) location.hash = `#/search?q=${encodeURIComponent(q)}`;
});
document.getElementById("logout").addEventListener("click", async () => {
  await api("POST", "/api/logout");
  state.me = null;
  state.notebooks = null;
  location.hash = "#/login";
  route();
});
window.addEventListener("hashchange", route);
route();
