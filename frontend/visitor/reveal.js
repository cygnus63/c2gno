// Reveal each card once, after its image and viewport position are ready.
const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');
const pending = new WeakMap();
let nextRevealAt = 0;

function reveal(card) {
  const state = pending.get(card);
  if (!state || !state.ready || !state.visible) return;
  observer?.unobserve(card);
  pending.delete(card);
  card.classList.remove('reveal-pending');
  if (reducedMotion.matches || !card.animate) return;

  const now = performance.now();
  const delay = Math.min(320, Math.max(0, nextRevealAt - now));
  nextRevealAt = now + delay + 85;
  const animation = card.animate([
    { opacity: 0, translate: '0 20px' },
    { opacity: 1, translate: '0 0' },
  ], { duration: 680, delay, easing: 'cubic-bezier(0.22, 1, 0.36, 1)', fill: 'backwards' });
  const stop = () => animation.cancel();
  const onMotionChange = () => { if (reducedMotion.matches) stop(); };
  card.addEventListener('focusin', stop, { once: true });
  reducedMotion.addEventListener('change', onMotionChange);
  animation.finished.catch(() => {}).finally(() => {
    card.removeEventListener('focusin', stop);
    reducedMotion.removeEventListener('change', onMotionChange);
  });
}

const observer = 'IntersectionObserver' in window ? new IntersectionObserver(entries => {
  for (const entry of entries) {
    const state = pending.get(entry.target);
    if (!state) continue;
    state.visible = entry.isIntersecting && entry.intersectionRatio >= 0.08;
    reveal(entry.target);
  }
}, { threshold: 0.08, rootMargin: '0px 0px -24px 0px' }) : null;

export function observeReveal(card) {
  if (pending.has(card)) return;
  const img = card.querySelector('img');
  pending.set(card, { ready: !img, visible: !observer });
  card.classList.add('reveal-managed', 'reveal-pending');
  if (!img) {
    observer?.observe(card);
    reveal(card);
    return;
  }

  let settled = false;
  const ready = async () => {
    if (settled) return;
    settled = true;
    if (img.naturalWidth && img.decode) {
      try { await img.decode(); } catch { /* A failed image must not hide the card. */ }
    }
    // Let queued masonry writes and their layout finish before revealing.
    await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
    const state = pending.get(card);
    if (!state) return;
    img.classList.add('loaded');
    state.ready = true;
    // Observe only the final layout. Early intersection results can describe
    // collapsed masonry rows and consume offscreen cards' one-time animation.
    observer?.observe(card);
    reveal(card);
  };
  img.addEventListener('load', ready, { once: true });
  img.addEventListener('error', ready, { once: true });
  if (img.complete) void ready();
}

export function clearReveals(container) {
  container.querySelectorAll('.reveal-pending').forEach(card => {
    observer?.unobserve(card);
    pending.delete(card);
  });
}
