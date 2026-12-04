// Masonry-grid helpers. No import-time side effects:
// the observer is only created when the factory is called.
// ../masonry.js is imported with the exact same ?v= as the pages so the
// queued-span batching state is shared (one module instance).
import { setMasonrySpan } from "../masonry.js?v=20260921c";

// Re-computes the masonry span of the observed image's `.photo-item` whenever it resizes.
export function createMasonryObserver() {
  return new ResizeObserver((entries) => {
    for (const entry of entries) {
      const card = entry.target.closest('.photo-item');
      if (card) setMasonrySpan(card);
    }
  });
}
