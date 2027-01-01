/**
 * Pure helpers for slicing, splitting, and merging Markdown blocks
 * without losing content or breaking fenced code / display math blocks.
 */

const FENCE_RE = /^(\s*)(`{3,}|~{3,})/;
const HEADING_ONLY_RE = /^#{1,6}\s+\S.*$/;

/**
 * Split a block's Markdown content into top-level paragraph chunks.
 * Respects fenced code blocks (``` / ~~~) and display math blocks ($$...$$),
 * and keeps standalone heading lines attached to the paragraph that follows.
 *
 * @param {string} content
 * @returns {string[]}
 */
export function splitBlockIntoParagraphs(content) {
  const normalized = (content || "").replace(/\r\n/g, "\n");
  if (!normalized.trim()) return [];

  const lines = normalized.split("\n");
  const rawChunks = [];
  let current = [];
  let inFence = false;
  let fenceChar = "";
  let fenceLen = 0;
  let inDisplayMath = false;

  const flush = () => {
    const text = current.join("\n").trim();
    if (text) rawChunks.push(text);
    current = [];
  };

  for (const line of lines) {
    const trimmed = line.trim();

    // Track fenced code blocks (only when not inside display math).
    if (!inDisplayMath) {
      const fenceMatch = FENCE_RE.exec(line);
      if (fenceMatch) {
        const marker = fenceMatch[2];
        if (!inFence) {
          inFence = true;
          fenceChar = marker[0];
          fenceLen = marker.length;
        } else if (
          marker[0] === fenceChar &&
          marker.length >= fenceLen &&
          trimmed === marker
        ) {
          inFence = false;
          fenceChar = "";
          fenceLen = 0;
        }
        current.push(line);
        continue;
      }
    }

    // Track display math blocks ($$...$$) when not inside a code fence.
    if (!inFence) {
      const dollarMatches = line.match(/\$\$/g);
      if (dollarMatches && dollarMatches.length % 2 === 1) {
        inDisplayMath = !inDisplayMath;
        current.push(line);
        continue;
      }
    }

    // Split only on blank lines outside fences and display math.
    if (!inFence && !inDisplayMath && trimmed === "") {
      flush();
      continue;
    }

    current.push(line);
  }
  flush();

  // Attach standalone heading chunks to the chunk that immediately follows.
  const merged = [];
  let i = 0;
  while (i < rawChunks.length) {
    const chunk = rawChunks[i];
    if (
      HEADING_ONLY_RE.test(chunk) &&
      !chunk.includes("\n") &&
      i + 1 < rawChunks.length
    ) {
      merged.push(`${chunk}\n\n${rawChunks[i + 1]}`);
      i += 2;
    } else {
      merged.push(chunk);
      i += 1;
    }
  }

  return merged;
}

/**
 * Split block content at a textarea cursor position.
 * Returns [left, right] when both sides are non-empty, otherwise null.
 *
 * @param {string} content
 * @param {number} cursorPos
 * @returns {[string, string] | null}
 */
export function splitBlockAtCursor(content, cursorPos) {
  const text = content || "";
  const pos = Math.max(0, Math.min(text.length, Number(cursorPos) || 0));
  const left = text.slice(0, pos).trimEnd();
  const right = text.slice(pos).trimStart();
  if (!left || !right) return null;
  return [left, right];
}

/**
 * Build a readable sidecar title for a sliced block.
 *
 * @param {string} baseTitle
 * @param {number} index
 * @param {number} total
 * @returns {string}
 */
export function makeSlicedTitle(baseTitle, index, total) {
  const clean = (baseTitle || "").trim().replace(/\s*\[\d+\/\d+\]\s*$/, "");
  if (!clean) return `Slice ${index + 1}/${total}`;
  return `${clean} [${index + 1}/${total}]`;
}
