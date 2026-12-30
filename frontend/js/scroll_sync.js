/**
 * Block-anchor synchronized scrolling between Editor and Preview panels.
 * Uses a lock flag to prevent infinite scroll event feedback loops.
 */

export function createScrollSync(editorEl, previewEl) {
  let enabled = true;
  let activeSource = null;
  let resetTimer = null;

  function findActiveBlock(container) {
    const scrollTop = container.scrollTop;
    const blocks = container.querySelectorAll("[data-block-id]");
    if (!blocks.length) return null;

    let candidate = blocks[0];
    for (const el of blocks) {
      if (el.offsetTop <= scrollTop + 20) {
        candidate = el;
      } else {
        break;
      }
    }
    const height = Math.max(candidate.offsetHeight, 1);
    const ratio = Math.min(1, Math.max(0, (scrollTop - candidate.offsetTop) / height));
    return { id: candidate.dataset.blockId, ratio };
  }

  function syncFrom(source, target) {
    if (!enabled) return;
    if (activeSource && activeSource !== source) return;

    activeSource = source;
    clearTimeout(resetTimer);
    resetTimer = setTimeout(() => {
      activeSource = null;
    }, 60);

    const anchor = findActiveBlock(source);
    if (!anchor) return;

    const match = target.querySelector(`[data-block-id="${CSS.escape(anchor.id)}"]`);
    if (match) {
      target.scrollTop = match.offsetTop + anchor.ratio * match.offsetHeight;
    } else {
      const pct =
        source.scrollTop / Math.max(source.scrollHeight - source.clientHeight, 1);
      target.scrollTop = pct * Math.max(target.scrollHeight - target.clientHeight, 0);
    }
  }

  editorEl.addEventListener("scroll", () => syncFrom(editorEl, previewEl), {
    passive: true,
  });
  previewEl.addEventListener("scroll", () => syncFrom(previewEl, editorEl), {
    passive: true,
  });

  return {
    setEnabled(value) {
      enabled = Boolean(value);
    },
    isEnabled() {
      return enabled;
    },
    toggle() {
      enabled = !enabled;
      return enabled;
    },
  };
}
