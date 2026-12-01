// Existing dialogs (including dynamically rendered editors) share keyboard behavior.
const selector = '.lightbox, .admin-modal, .admin-modal-overlay';
const focusable = 'button:not([disabled]), a[href], input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])';
let current = null;
let returnTo = null;
let inertNodes = [];
const visible = node => node && !node.classList.contains('hidden') && getComputedStyle(node).display !== 'none' && getComputedStyle(node).visibility !== 'hidden';
const controls = node => [...node.querySelectorAll(focusable)].filter(visible).filter(e => e.getClientRects().length);

function releaseBackground() {
  for (const [node, wasInert] of inertNodes) node.inert = wasInert;
  inertNodes = [];
}
function syncDialog() {
  const open = [...document.querySelectorAll(selector)].filter(visible).at(-1) || null;
  if (open === current) return;
  releaseBackground();
  if (current && returnTo?.isConnected) returnTo.focus();
  current = open;
  if (!open) { returnTo = null; return; }
  returnTo = document.activeElement;
  open.setAttribute('role', 'dialog');
  open.setAttribute('aria-modal', 'true');
  if (!open.hasAttribute('aria-label') && !open.hasAttribute('aria-labelledby')) {
    open.setAttribute('aria-label', open.querySelector('h1,h2,h3')?.textContent || (open.classList.contains('lightbox') ? '사진 보기' : '관리자 입력'));
  }
  open.tabIndex = -1;
  for (let branch = open; branch.parentElement; branch = branch.parentElement) {
    for (const sibling of branch.parentElement.children) {
      if (sibling === branch || !(sibling instanceof HTMLElement)) continue;
      inertNodes.push([sibling, sibling.inert]);
      sibling.inert = true;
    }
    if (branch.parentElement === document.body) break;
  }
  (controls(open)[0] || open).focus();
}
new MutationObserver(syncDialog).observe(document.body, {subtree:true, childList:true, attributes:true, attributeFilter:['class','style']});
document.addEventListener('keydown', event => {
  if (!current) return;
  if (event.key === 'Escape') {
    const close = current.querySelector('.admin-modal-close,[data-admin-close],#close-lightbox');
    if (close) { event.preventDefault(); event.stopImmediatePropagation(); close.click(); }
  }
  if (event.key === 'Tab') {
    const items = controls(current);
    const first = items[0] || current;
    const last = items.at(-1) || current;
    if (event.shiftKey && (document.activeElement === first || document.activeElement === current)) {
      event.preventDefault(); last.focus();
    } else if (!event.shiftKey && (document.activeElement === last || !current.contains(document.activeElement))) {
      event.preventDefault(); first.focus();
    }
  }
}, true);
syncDialog();
