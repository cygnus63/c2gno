import { observeReveal } from './reveal.js?v=20260921c';
import { flushMasonry } from './masonry.js?v=20260921c';

export function waitForImage(img) {
  if (!img) return Promise.resolve();
  return new Promise(resolve => {
    let settled = false;
    const finish = async () => {
      if (settled) return;
      settled = true;
      img.removeEventListener('load', finish);
      img.removeEventListener('error', finish);
      if (img.naturalWidth && img.decode) {
        try { await img.decode(); } catch { /* Keep failed images from blocking entry. */ }
      }
      img.classList.add('loaded');
      resolve();
    };
    img.addEventListener('load', finish, { once: true });
    img.addEventListener('error', finish, { once: true });
    if (img.complete) void finish();
  });
}

export async function revealExhibition(root) {
  const cards = [...root.querySelectorAll('#feed-grid .photo-item')];
  if (root.dataset.entered) {
    cards.forEach(observeReveal);
    return;
  }
  root.classList.add('exhibition-entering');
  root.setAttribute('aria-busy', 'true');
  const firstScreen = cards.filter(card => {
    const rect = card.getBoundingClientRect();
    return rect.bottom > 0 && rect.top < window.innerHeight;
  });
  firstScreen.forEach(card => card.classList.add('reveal-managed'));
  const belowFold = cards.filter(card => !firstScreen.includes(card));
  belowFold.forEach(card => card.classList.add('reveal-pending'));
  const cover = root.querySelector('.exhibition-hero-bg img');
  const images = [cover, ...firstScreen.map(card => card.querySelector('img'))];
  // A stalled request should never leave the whole exhibition invisible.
  let timer;
  await Promise.race([
    Promise.all(images.map(waitForImage)),
    new Promise(resolve => { timer = setTimeout(resolve, 8000); }),
  ]);
  clearTimeout(timer);
  flushMasonry();
  await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
  root.dataset.entered = 'true';
  root.classList.remove('exhibition-entering');
  root.removeAttribute('aria-busy');
  const motion = window.matchMedia('(prefers-reduced-motion: reduce)');
  if (!motion.matches && root.animate) {
    const animation = root.animate([{ opacity: 0 }, { opacity: 1 }], {
      duration: 760, easing: 'cubic-bezier(0.25, 0.1, 0.25, 1)', fill: 'backwards',
    });
    const finish = () => animation.finish();
    const onMotionChange = () => { if (motion.matches) finish(); };
    root.addEventListener('focusin', finish, { once: true });
    motion.addEventListener('change', onMotionChange);
    await animation.finished.catch(() => {});
    root.removeEventListener('focusin', finish);
    motion.removeEventListener('change', onMotionChange);
  }
  // Preserve individual reveals for photos further down the exhibition.
  belowFold.forEach(observeReveal);
}
