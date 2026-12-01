// Read all card sizes before writing grid spans to avoid repeated layout work.
const queued = new Set();
let frame = 0;

export function setMasonrySpan(card) {
  queued.add(card);
  if (frame) return;
  frame = requestAnimationFrame(() => {
    frame = 0;
    flushMasonry();
  });
}

export function flushMasonry() {
  if (frame) cancelAnimationFrame(frame);
  frame = 0;
  const grids = new Map();
  const updates = [];
  for (const item of queued) {
    const grid = item.closest('#feed-grid');
    if (!grid || !item.isConnected) continue;
    if (!grids.has(grid)) {
      const style = getComputedStyle(grid);
      grids.set(grid, { gap: parseFloat(style.columnGap) || 0, row: parseFloat(style.gridAutoRows) || 1 });
    }
    const { gap, row } = grids.get(grid);
    const img = item.querySelector('img');
    const width = img?.offsetWidth || item.offsetWidth;
    const imageWidth = img?.naturalWidth || Number(img?.getAttribute('width'));
    const imageHeight = img?.naturalHeight || Number(img?.getAttribute('height'));
    const height = imageWidth && imageHeight ? width * imageHeight / imageWidth : img?.offsetHeight;
    if (!height) continue;
    const margin = parseFloat(getComputedStyle(item).marginBottom) || 0;
    updates.push([item, `span ${Math.ceil((Math.round(height) + margin + gap) / row)}`]);
  }
  queued.clear();
  for (const [item, span] of updates) {
    if (item.style.gridRowEnd !== span) item.style.gridRowEnd = span;
  }
}

export function imageDimensions(photo) {
  const width = Number(photo.width);
  const height = Number(photo.height);
  return Number.isFinite(width) && Number.isFinite(height) && width > 0 && height > 0
    ? `width="${Math.round(width)}" height="${Math.round(height)}"`
    : '';
}
