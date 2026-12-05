// palette.js — a command palette (Ctrl+K / ⌘K or "/") for jumping to a
// module or running an action without hunting through the page.
//
// Built on <dialog>, so the browser traps focus, closes on Escape, and
// hands focus back to whatever was focused before it opened.

import { esc } from "./viz.js";

let dialog, input, list, items = [], shown = [], active = 0, getItems = () => [];

/** Rank an item against the query: prefix > word start > substring > in-order letters. */
function score(item, q) {
  if (!q) return 1;
  const hay = `${item.title} ${item.group ?? ""} ${item.keywords ?? ""}`.toLowerCase();
  const title = item.title.toLowerCase();
  if (title.startsWith(q)) return 100 - title.length / 100;
  if (new RegExp(`\\b${q.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}`).test(hay)) return 60;
  if (hay.includes(q)) return 40;
  // letters in order, but only within the title, so "spr" finds Springs
  // without dragging in every hint that happens to contain s, p and r
  let at = 0;
  for (const ch of q) { at = title.indexOf(ch, at); if (at < 0) return 0; at += 1; }
  return 10;
}

function paint() {
  const q = input.value.trim().toLowerCase();
  shown = items.map((it) => [it, score(it, q)]).filter(([, s]) => s > 0)
    .sort((a, b) => (q ? b[1] - a[1] : 0)).map(([it]) => it);
  active = Math.min(active, Math.max(0, shown.length - 1));
  if (!shown.length) {
    list.innerHTML = `<li class="pal-empty">Nothing matches “${esc(input.value)}”. Try a module name like <b>shafts</b>, or <b>theme</b>.</li>`;
    input.removeAttribute("aria-activedescendant");
    return;
  }
  let lastGroup = null;
  list.innerHTML = shown.map((it, k) => {
    const head = !q && it.group !== lastGroup ? `<li class="pal-group" role="presentation">${esc(it.group)}</li>` : "";
    lastGroup = it.group;
    return head + `<li id="pal-${k}" role="option" class="pal-item${k === active ? " on" : ""}" aria-selected="${k === active}" data-k="${k}">` +
      `<span class="pal-tag">${esc(it.tag ?? "")}</span>` +
      `<span class="pal-text"><span class="pal-title">${esc(it.title)}</span>${it.hint ? `<span class="pal-hint">${esc(it.hint)}</span>` : ""}</span>` +
      (it.key ? `<kbd>${esc(it.key)}</kbd>` : "") + `</li>`;
  }).join("");
  input.setAttribute("aria-activedescendant", `pal-${active}`);
}

function move(delta) {
  if (!shown.length) return;
  active = (active + delta + shown.length) % shown.length;
  list.querySelectorAll(".pal-item").forEach((el) => {
    const on = Number(el.dataset.k) === active;
    el.classList.toggle("on", on);
    el.setAttribute("aria-selected", on);
    if (on) el.scrollIntoView({ block: "nearest" });
  });
  input.setAttribute("aria-activedescendant", `pal-${active}`);
}

function run(k) {
  const it = shown[k];
  if (!it) return;
  close();
  // let the dialog give focus back first, then act (the action may move focus)
  requestAnimationFrame(() => it.run());
}

export function close() {
  if (dialog?.open) dialog.close();
}

export function open() {
  if (dialog.open) return;
  items = getItems();
  input.value = "";
  active = 0;
  paint();
  dialog.showModal();
  input.focus();
}

/** Create the palette once; `source` returns the current list of items. */
export function initPalette(source) {
  getItems = source;
  dialog = document.createElement("dialog");
  dialog.className = "palette";
  dialog.setAttribute("aria-label", "Command palette");
  dialog.innerHTML = `
    <div class="pal-box">
      <label class="pal-search">
        <svg viewBox="0 0 20 20" aria-hidden="true"><circle cx="8.5" cy="8.5" r="5.5"/><path d="m13 13 4 4"/></svg>
        <span class="sr">Search modules and actions</span>
        <input type="text" role="combobox" aria-expanded="true" aria-controls="pal-list" aria-autocomplete="list"
               placeholder="Search modules and actions" spellcheck="false" autocomplete="off">
        <kbd>Esc</kbd>
      </label>
      <ul id="pal-list" class="pal-list" role="listbox" aria-label="Results"></ul>
      <p class="pal-foot"><span><kbd>↑</kbd><kbd>↓</kbd> move</span><span><kbd>↵</kbd> open</span><span><kbd>Ctrl</kbd><kbd>K</kbd> toggle</span></p>
    </div>`;
  document.body.append(dialog);
  input = dialog.querySelector("input");
  list = dialog.querySelector(".pal-list");

  input.addEventListener("input", () => { active = 0; paint(); });
  input.addEventListener("keydown", (e) => {
    if (e.key === "ArrowDown") { e.preventDefault(); move(1); }
    else if (e.key === "ArrowUp") { e.preventDefault(); move(-1); }
    else if (e.key === "Home" && e.ctrlKey) { e.preventDefault(); move(-active); }
    else if (e.key === "Enter") { e.preventDefault(); run(active); }
  });
  list.addEventListener("click", (e) => { const li = e.target.closest(".pal-item"); if (li) run(Number(li.dataset.k)); });
  list.addEventListener("mousemove", (e) => {
    const li = e.target.closest(".pal-item");
    if (li && Number(li.dataset.k) !== active) move(Number(li.dataset.k) - active);
  });
  // a click on the backdrop (outside the box) closes it
  dialog.addEventListener("click", (e) => { if (e.target === dialog) close(); });

  window.addEventListener("keydown", (e) => {
    const k = e.key.toLowerCase();
    if ((e.ctrlKey || e.metaKey) && !e.altKey && k === "k") {
      e.preventDefault();
      dialog.open ? close() : open();
      return;
    }
    if (e.key === "/" && !dialog.open && !e.target.closest?.("input, select, textarea, [contenteditable]")) {
      e.preventDefault();
      open();
    }
  });
}
