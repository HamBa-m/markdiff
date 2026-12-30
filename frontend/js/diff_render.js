/**
 * Renders Markdown, KaTeX math, highlight.js code snippets, figures,
 * and MarkDiff's 4-color diff spans cleanly offline.
 */

function escapeHtml(str) {
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function renderKatexSafe(tex, displayMode) {
  if (typeof window.katex === "undefined") {
    return `<code>${escapeHtml(tex)}</code>`;
  }
  try {
    return window.katex.renderToString(tex, {
      displayMode,
      throwOnError: false,
      strict: false,
    });
  } catch (_) {
    return `<code>${escapeHtml(tex)}</code>`;
  }
}

function renderMathAndCodeInHtml(rawMarkdown) {
  // Extract fenced code blocks and math BEFORE calling marked so math isn't mangled.
  const placeholders = [];
  const stash = (html) => {
    const token = `@@MARKDIFF_PH_${placeholders.length}@@`;
    placeholders.push(html);
    return token;
  };

  let text = rawMarkdown.replace(/```([A-Za-z0-9_+-]*)\n?([\s\S]*?)```/g, (_, lang, code) => {
    let highlighted = escapeHtml(code);
    if (typeof window.hljs !== "undefined") {
      try {
        if (lang && window.hljs.getLanguage(lang)) {
          highlighted = window.hljs.highlight(code, { language: lang }).value;
        } else {
          highlighted = window.hljs.highlightAuto(code).value;
        }
      } catch (_) {
        // Keep escaped plain code on highlighter error.
      }
    }
    return stash(`<pre><code class="hljs language-${escapeHtml(lang || "text")}">${highlighted}</code></pre>`);
  });

  text = text.replace(/\$\$([\s\S]*?)\$\$/g, (_, math) => {
    return stash(renderKatexSafe(math.trim(), true));
  });

  text = text.replace(/\$(?!\s)((?:\\.|[^$\n])+?)(?<!\s)\$/g, (_, math) => {
    return stash(renderKatexSafe(math, false));
  });

  let html = typeof window.marked !== "undefined" ? window.marked.parse(text) : `<p>${escapeHtml(text)}</p>`;

  // Ensure relative figures/... paths resolve to /figures/... served by FastAPI.
  html = html.replace(/src="figures\//g, 'src="/figures/');

  placeholders.forEach((value, idx) => {
    html = html.replace(`@@MARKDIFF_PH_${idx}@@`, value);
  });

  return html;
}

function renderSpanHtml(span) {
  const cls = `diff-${span.kind}`;
  const titleAttr =
    span.kind === "edit" && span.old_text
      ? ` title="Previous: ${escapeHtml(span.old_text)}"`
      : "";

  if (span.is_code) {
    const blockCls = span.kind === "legacy" ? "" : `${cls}-block`;
    return `<div class="${blockCls}"${titleAttr}>${renderMathAndCodeInHtml(span.text)}</div>`;
  }

  if (span.is_math) {
    const display = span.text.startsWith("$$");
    const inner = display ? span.text.slice(2, -2).trim() : span.text.slice(1, -1);
    const rendered = renderKatexSafe(inner, display);
    return display
      ? `<div class="${cls}-block"${titleAttr}>${rendered}</div>`
      : `<span class="${cls}"${titleAttr}>${rendered}</span>`;
  }

  // Plain prose diff span: convert newlines to <br> for readable inline diffs.
  const safe = escapeHtml(span.text).replace(/\n/g, "<br>");
  return `<span class="${cls}"${titleAttr}>${safe}</span>`;
}

function hasInlineEdits(blockDiff) {
  return blockDiff.status === "edit" && blockDiff.spans.some((s) => s.kind !== "legacy");
}

export function renderPreviewBlocks(container, blockDiffs) {
  container.innerHTML = "";
  if (!blockDiffs || blockDiffs.length === 0) {
    container.innerHTML = `<div class="empty-state">No blocks in this draft yet. Add a block on the left to start writing.</div>`;
    return;
  }

  const labelMap = {
    legacy: "LEGACY",
    add: "ADDED",
    edit: "EDITED",
    delete: "DELETED",
  };

  for (const block of blockDiffs) {
    const card = document.createElement("article");
    card.className = `preview-card status-${block.status}`;
    card.dataset.blockId = block.id;

    const header = document.createElement("div");
    header.className = `preview-block-title${block.title_changed ? " title-changed" : ""}`;

    const titleText = document.createElement("span");
    titleText.textContent = block.title;
    if (block.title_changed && block.old_title) {
      titleText.title = `Previous title: ${block.old_title}`;
    }

    const pill = document.createElement("span");
    pill.className = `status-pill pill-${block.status}`;
    pill.textContent = labelMap[block.status] || block.status.toUpperCase();

    header.appendChild(titleText);
    header.appendChild(pill);
    card.appendChild(header);

    const body = document.createElement("div");
    body.className = "preview-content";

    if (block.status === "legacy") {
      body.innerHTML = renderMathAndCodeInHtml(block.content);
    } else if (block.status === "add") {
      body.innerHTML = `<div class="diff-add-block">${renderMathAndCodeInHtml(block.content)}</div>`;
    } else if (block.status === "delete") {
      body.innerHTML = `<div class="diff-delete-block">${renderMathAndCodeInHtml(block.content)}</div>`;
    } else if (hasInlineEdits(block)) {
      body.innerHTML = block.spans.map(renderSpanHtml).join("");
    } else {
      // Only the title changed; render body cleanly as legacy Markdown.
      body.innerHTML = renderMathAndCodeInHtml(block.content);
    }

    card.appendChild(body);
    container.appendChild(card);
  }
}
