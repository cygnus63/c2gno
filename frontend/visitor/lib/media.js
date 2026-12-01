// Photo / masonry-grid helpers. No import-time side effects:
// observers are only created when the factory functions are called.

export function photoForExhibition(exhibition) {
  // 커버 사진(별표 지정)이 있으면 그것을 썸네일로 사용합니다.
  if (exhibition.cover_photo_id) {
    const cover = (exhibition.photos || []).find(p => p.id === exhibition.cover_photo_id);
    if (cover && (cover.thumb_url || cover.webp_url)) return cover;
  }
  // 커버 사진이 없으면 첫 번째 사용 가능한 사진을 보여줍니다.
  return (exhibition.photos || []).find((photo) => photo.thumb_url || photo.webp_url) || (exhibition.photos || [])[0] || null;
}

export function setMasonrySpan(card) {
  const grid = card.closest("#feed-grid");
  if (!grid) return;
  const rowHeight = 1; // grid-auto-rows: 1px
  const gapStr = window.getComputedStyle(grid).columnGap;
  const gap = gapStr === 'normal' ? 0 : (parseInt(gapStr, 10) || 16);
  
  // CRITICAL: Reset span to auto so the card expands to its natural height before measuring!
  card.style.gridRowEnd = 'auto';
  
  // Measure natural height
  const h = card.getBoundingClientRect().height;
  const mbStr = window.getComputedStyle(card).marginBottom;
  const mb = parseInt(mbStr, 10) || 0;
  
  // Calculate and apply required span
  const span = Math.ceil((h + mb + gap) / rowHeight);
  card.style.gridRowEnd = `span ${span}`;
}

// Re-computes the masonry span of the observed image's `.photo-item` whenever it resizes.
export function createMasonryObserver() {
  return new ResizeObserver((entries) => {
    for (const entry of entries) {
      const card = entry.target.closest('.photo-item');
      if (card) setMasonrySpan(card);
    }
  });
}

// Adds `.revealed` once a card scrolls into view, then stops observing it.
export function createRevealObserver() {
  return new IntersectionObserver((entries, observer) => {
    entries.forEach((entry) => {
      if (entry.isIntersecting) {
        entry.target.classList.add("revealed");
        observer.unobserve(entry.target);
      }
    });
  }, { threshold: 0.05, rootMargin: "0px 0px -20px 0px" });
}
