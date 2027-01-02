// Shared pieces of the menus: sections that fold away on small screens and
// open for detail, and the markup of buttons that take a hold.

const opened = new Set();
const CHEVRON = '<img class="c-fold-mark" src="/ui/v3/view/next.webp" alt="" draggable="false">';

// A section that small screens show folded. CSS decides where folding applies.
export function fold(key, cls, head, body) {
  const on = opened.has(key);
  return `<section class="c-fold ${cls}${on ? " open" : ""}" data-fold="${key}">
    <h3 class="c-fold-head">${head}</h3>
    <button type="button" class="c-fold-btn" data-act="fold" data-v="${key}" aria-expanded="${on}" aria-controls="fold-${key}"><span>${head}</span>${CHEVRON}</button>
    <div class="c-fold-body" id="fold-${key}">${body}</div></section>`;
}
export function toggleFold(btn) {
  const box = btn.closest(".c-fold"), key = box.dataset.fold, on = !opened.has(key);
  if (on) opened.add(key); else opened.delete(key);
  box.classList.toggle("open", on);
  btn.setAttribute("aria-expanded", on);
  if (on) box.scrollIntoView?.({ block: "nearest", behavior: "smooth" });
  return on;
}
export const resetFolds = () => opened.clear();

// Attributes for a button that commits after a hold. See hold3.js.
export const holdAttrs = (note, ms = 650) => `data-hold="${ms}" data-note="${note}" aria-description="Press and hold. ${note}"`;
