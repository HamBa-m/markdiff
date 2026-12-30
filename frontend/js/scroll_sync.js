/**
 * Block-anchor synchronized scrolling between Editor and Preview panels.
 * Uses getBoundingClientRect() relative to each scroll container (not offsetTop)
 * and guards against programmatic scroll feedback loops.
 */

export function createScrollSync(editorEl, previewEl) {
  let enabled = true;
  let activeSource = null;
  let releaseTimer = null;

  function findActiveBlock(container) {
    const containerTop = container.getBoundingClientRect().top;
    const blocks = container.querySelectorAll("[data-block-id]");
    if (!blocks.length) return null;

    let candidate = blocks[0];
    let candidateRelTop = candidate.getBoundingClientRect().top - containerTop;

    for (const el of blocks) {
      const relTop = el.getBoundingClientRect().top - containerTop;
      if (relTop <= 24) {
        candidate = el;
        candidateRelTop = relTop;
      } else {
        break;
      }
    }

    const height = Math.max(candidate.getBoundingClientRect().height, 1);
    const ratio = Math.min(1, Math.max(0, -candidateRelTop / height));
    return { id: candidate.dataset.blockId, ratio };
  }

  function syncFrom(source, target) {
    if (!enabled) return;
    if (activeSource && activeSource !== source) return;

    activeSource = source;
    clearTimeout(releaseTimer);
    releaseTimer = setTimeout(() => {
      activeSource = null;
    }, 120);

    const sourceMax = Math.max(source.scrollHeight - source.clientHeight, 0);
    const targetMax = Math.max(target.scrollHeight - target.clientHeight, 0);

    // Explicit top/bottom snap for reliable edge synchronization.
    if (source.scrollTop <= 1) {
      target.scrollTop = 0;
      return;
    }
    if (sourceMax > 0 && source.scrollTop >= sourceMax - 2) {
      target.scrollTop = targetMax;
      return;
    }

    const anchor = findActiveBlock(source);
    if (!anchor) return;

    const match = target.querySelector(`[data-block-id="${CSS.escape(anchor.id)}"]`);
    if (match) {
      const targetRect = target.getBoundingClientRect();
      const matchRect = match.getBoundingClientRect();
      const matchAbsScrollTop = target.scrollTop + (matchRect.top - targetRect.top);
      const desired = matchAbsScrollTop + anchor.ratio * matchRect.height;
      target.scrollTop = Math.min(targetMax, Math.max(0, desired));
    } else if (sourceMax > 0) {
      target.scrollTop = (source.scrollTop / sourceMax) * targetMax;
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
