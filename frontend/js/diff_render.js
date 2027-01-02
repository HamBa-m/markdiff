/**
 * Renders Markdown, KaTeX math, highlight.js code snippets, figures,
 * and MarkDiff's 4-color diff spans cleanly offline.
 */

import { applyCitationsToContainer, formatReferenceLine } from "./citations.js?v=2";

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

function rewriteFigureUrls(html, figuresBase = "/figures/") {
  return html.replace(/src="figures\//g, `src="${figuresBase}`);
}

function enhanceImagesWithCaptions(html) {
  // Wrap standalone <img alt="..."> elements into <figure> + <figcaption>
  // so figure captions (including inline $math$ and **bold**) render visibly,
  // matching LaTeX \begin{figure}...\caption{...}\end{figure}.
  const renderCaption = (rawAlt) => {
    const decoded = rawAlt
      .replace(/&quot;/g, '"')
      .replace(/&#39;/g, "'")
      .replace(/&lt;/g, "<")
      .replace(/&gt;/g, ">")
      .replace(/&amp;/g, "&");
    // Render **bold**, *italic*, and $math$ safely inside the caption.
    let out = decoded.replace(
      /\$(?!\s)((?:\\.|[^$\n])+?)(?<!\s)\$/g,
      (_, tex) => renderKatexSafe(tex, false)
    );
    out = out.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
    out = out.replace(/\*([^*]+)\*/g, "<em>$1</em>");
    return out;
  };

  return html.replace(
    /<p>\s*(<img\b[^>]*alt="([^"]+)"[^>]*>)\s*<\/p>/gi,
    (_, imgTag, altText) => {
      if (!altText.trim()) return `<p>${imgTag}</p>`;
      return `<figure class="preview-figure">${imgTag}<figcaption>${renderCaption(altText)}</figcaption></figure>`;
    }
  );
}

function renderMathAndCodeInHtml(rawMarkdown, figuresBase = "/figures/") {
  // Extract fenced code blocks and math BEFORE calling marked so math isn't mangled.
  const placeholders = [];
  const stash = (html, raw = "") => {
    const token = `@@MARKDIFF_PH_${placeholders.length}@@`;
    placeholders.push({ html, raw });
    return token;
  };

  let text = rawMarkdown.replace(/```([A-Za-z0-9_+-]*)\n?([\s\S]*?)```/g, (full, lang, code) => {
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
    return stash(
      `<pre><code class="hljs language-${escapeHtml(lang || "text")}">${highlighted}</code></pre>`,
      full
    );
  });

  text = text.replace(/\$\$([\s\S]*?)\$\$/g, (full, math) => {
    return stash(renderKatexSafe(math.trim(), true), full);
  });

  text = text.replace(/\$(?!\s)((?:\\.|[^$\n])+?)(?<!\s)\$/g, (full, math) => {
    return stash(renderKatexSafe(math, false), full);
  });

  let html = typeof window.marked !== "undefined" ? window.marked.parse(text) : `<p>${escapeHtml(text)}</p>`;

  // Ensure relative figures/... paths resolve to the active project or legacy /figures/.
  html = rewriteFigureUrls(html, figuresBase);

  // Never inject KaTeX HTML spans inside HTML attributes (e.g. <img alt="...">),
  // which breaks the closing quote and spills the rest of the caption into the DOM.
  html = html.replace(/<img\b[^>]*>/gi, (imgTag) =>
    imgTag.replace(/@@MARKDIFF_PH_(\d+)@@/g, (_, idxStr) => {
      const entry = placeholders[Number(idxStr)];
      return entry ? escapeHtml(entry.raw || "") : "";
    })
  );

  placeholders.forEach((entry, idx) => {
    html = html.replace(`@@MARKDIFF_PH_${idx}@@`, entry.html);
  });

  return enhanceImagesWithCaptions(html);
}

function wrapProseWithSpan(text, kind, titleAttr) {
  // Split by newlines so block-level Markdown markers (like "# Heading", "- item")
  // stay outside inline <span> wrappers and still get parsed by marked.
  return text
    .split(/(\n)/)
    .map((part) => {
      if (part === "\n" || part.length === 0) return part;
      // Preserve leading Markdown block prefixes outside the highlight span.
      const prefixMatch = part.match(/^([ \t]*(?:#{1,6}\s+|[-*+]\s+|\d+\.\s+|>\s?))/);
      if (prefixMatch) {
        const prefix = prefixMatch[1];
        const rest = part.slice(prefix.length);
        if (!rest.trim()) return part;
        return `${prefix}<span class="diff-${kind}"${titleAttr}>${rest}</span>`;
      }
      if (!part.trim()) return part;
      return `<span class="diff-${kind}"${titleAttr}>${part}</span>`;
    })
    .join("");
}

function renderCodeBlockHtml(rawFence, kind = "legacy", titleAttr = "") {
  const match = rawFence.match(/^```([A-Za-z0-9_+-]*)\n?([\s\S]*?)```$/);
  const lang = match ? match[1] : "";
  const code = match ? match[2] : rawFence;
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
  const pre = `<pre><code class="hljs language-${escapeHtml(lang || "text")}">${highlighted}</code></pre>`;
  if (kind === "legacy") return pre;
  return `<div class="diff-${kind}-block"${titleAttr}>${pre}</div>`;
}

function extractMathAndCode(rawText, stash, kind = "legacy", titleAttr = "") {
  const wrapHtml = (html, isBlock = false) => {
    if (kind === "legacy") return html;
    return isBlock
      ? `<div class="diff-${kind}-block"${titleAttr}>${html}</div>`
      : `<span class="diff-${kind}"${titleAttr}>${html}</span>`;
  };

  let text = rawText.replace(/```([A-Za-z0-9_+-]*)\n?([\s\S]*?)```/g, (full) => {
    return stash(renderCodeBlockHtml(full, kind, titleAttr), full);
  });

  text = text.replace(/\$\$([\s\S]*?)\$\$/g, (full, math) => {
    return stash(wrapHtml(renderKatexSafe(math.trim(), true), true), full);
  });

  text = text.replace(/\$(?!\s)((?:\\.|[^$\n])+?)(?<!\s)\$/g, (full, math) => {
    return stash(wrapHtml(renderKatexSafe(math, false), false), full);
  });

  return text;
}

function renderEditedSpansAsMarkdown(spans, figuresBase = "/figures/") {
  // If an edited block contains a GFM Markdown table (especially with colored
  // <span style="color:..."> extreme-value cells), injecting inline diff spans
  // across tokens breaks both pipe table syntax and HTML attributes.
  // Render the table region cleanly with marked while preserving normal prose diff.
  const currentText = spans
    .filter((s) => s.kind !== "delete")
    .map((s) => s.text)
    .join("");
  if (/(?:^|\n)\|[^\n]+\|\n\|(?:\s*:?-{3,}:?\s*\|)+\s*(?:\n|$)/.test(currentText)) {
    return renderMathAndCodeInHtml(currentText, figuresBase);
  }

  // Build Markdown with inline diff <span> tags and stashed math/code placeholders,
  // then run marked so headings, bold, lists, math, and code ALL stay rendered!
  const placeholders = [];
  const stash = (html, raw = "") => {
    const token = `MARKDIFFPH${placeholders.length}ENDPH`;
    placeholders.push({ html, raw });
    return token;
  };

  let md = "";
  for (const span of spans) {
    const titleAttr =
      span.kind === "edit" && span.old_text
        ? ` title="Previous: ${escapeHtml(span.old_text)}"`
        : "";

    if (span.is_code) {
      md += stash(renderCodeBlockHtml(span.text, span.kind, titleAttr));
      continue;
    }

    if (span.is_math) {
      const display = span.text.startsWith("$$");
      const inner = display ? span.text.slice(2, -2).trim() : span.text.slice(1, -1);
      const rendered = renderKatexSafe(inner, display);
      if (span.kind === "legacy") {
        md += stash(rendered);
      } else if (display) {
        md += stash(`<div class="diff-${span.kind}-block"${titleAttr}>${rendered}</div>`);
      } else {
        md += stash(`<span class="diff-${span.kind}"${titleAttr}>${rendered}</span>`);
      }
      continue;
    }

    if (span.kind === "legacy") {
      // Backend merges adjacent legacy tokens, so legacy prose spans may contain
      // inline/display math or fenced code blocks — extract them before marked.
      md += extractMathAndCode(span.text, stash, "legacy", "");
    } else {
      // Added/deleted/edited opcode chunks can also bundle leading whitespace + math/code.
      // Extract math/code first with their diff highlight wrapper, then wrap remaining prose.
      const withPlaceholders = extractMathAndCode(
        span.text,
        stash,
        span.kind,
        titleAttr
      );
      md += withPlaceholders
        .split(/(MARKDIFFPH\d+ENDPH)/)
        .map((chunk) => {
          if (/^MARKDIFFPH\d+ENDPH$/.test(chunk)) return chunk;
          return wrapProseWithSpan(chunk, span.kind, titleAttr);
        })
        .join("");
    }
  }

  let html =
    typeof window.marked !== "undefined"
      ? window.marked.parse(md)
      : `<p>${escapeHtml(md)}</p>`;

  html = rewriteFigureUrls(html, figuresBase);

  // Never inject KaTeX HTML spans inside HTML attributes (e.g. <img alt="...">),
  // which breaks the closing quote and spills the rest of the caption into the DOM.
  html = html.replace(/<img\b[^>]*>/gi, (imgTag) =>
    imgTag.replace(/MARKDIFFPH(\d+)ENDPH/g, (_, idxStr) => {
      const entry = placeholders[Number(idxStr)];
      return entry ? escapeHtml(entry.raw || "") : "";
    })
  );

  placeholders.forEach((entry, idx) => {
    html = html.replace(`MARKDIFFPH${idx}ENDPH`, entry.html);
  });

  return enhanceImagesWithCaptions(html);
}

function hasInlineEdits(blockDiff) {
  return blockDiff.status === "edit" && blockDiff.spans.some((s) => s.kind !== "legacy");
}

export function renderPreviewBlocks(
  container,
  blockDiffs,
  figuresBase = "/figures/",
  metadata = null,
  bibEntries = []
) {
  container.innerHTML = "";

  // Persistent pinned paper header (title, author, email, date) above block [1].
  if (metadata && (metadata.title || metadata.author || metadata.email || metadata.date)) {
    const hero = document.createElement("header");
    hero.className = "preview-metadata-card";
    hero.dataset.blockId = "__metadata__";

    const titleEl = document.createElement("h1");
    titleEl.className = "paper-hero-title";
    titleEl.textContent = metadata.title || "Untitled Paper";
    hero.appendChild(titleEl);

    const authorsArr = Array.isArray(metadata.authors)
      ? metadata.authors.filter(
          (a) =>
            (a?.name || "").trim() ||
            (a?.affiliations || []).some((x) => x.trim()) ||
            (a?.emails || []).some((x) => x.trim())
        )
      : [];

    if (authorsArr.length > 0) {
      const affIndex = new Map();
      const affList = [];
      for (const a of authorsArr) {
        for (const rawAff of a.affiliations || []) {
          const aff = rawAff.trim();
          if (aff && !affIndex.has(aff)) {
            affIndex.set(aff, affList.length + 1);
            affList.push(aff);
          }
        }
      }
      const showNums = affList.length > 1 || authorsArr.length > 1;
      const authorsRow = document.createElement("div");
      authorsRow.className = "paper-hero-authors";
      authorsArr.forEach((a, i) => {
        if (i > 0) authorsRow.appendChild(document.createTextNode(", "));
        const sp = document.createElement("span");
        sp.textContent = (a.name || "").trim() || "Author";
        const nums = (a.affiliations || [])
          .map((x) => affIndex.get(x.trim()))
          .filter(Boolean);
        if (showNums && nums.length) {
          const sup = document.createElement("sup");
          sup.textContent = nums.join(",");
          sp.appendChild(sup);
        }
        authorsRow.appendChild(sp);
      });
      hero.appendChild(authorsRow);

      if (affList.length) {
        const affBox = document.createElement("div");
        affBox.className = "paper-hero-affiliations";
        affList.forEach((aff, i) => {
          const line = document.createElement("div");
          if (showNums) {
            const sup = document.createElement("sup");
            sup.textContent = String(i + 1);
            line.appendChild(sup);
          }
          line.appendChild(document.createTextNode(aff));
          affBox.appendChild(line);
        });
        hero.appendChild(affBox);
      }

      const allEmails = [];
      for (const a of authorsArr) {
        for (const rawEm of a.emails || []) {
          const em = rawEm.trim();
          if (em && !allEmails.includes(em)) allEmails.push(em);
        }
      }
      if (allEmails.length) {
        const emRow = document.createElement("div");
        emRow.className = "paper-hero-emails";
        emRow.textContent = allEmails.join(", ");
        hero.appendChild(emRow);
      }
      if (metadata.date) {
        const dateRow = document.createElement("div");
        dateRow.className = "paper-hero-meta";
        dateRow.textContent = metadata.date;
        hero.appendChild(dateRow);
      }
    } else {
      const metaRow = document.createElement("div");
      metaRow.className = "paper-hero-meta";
      const parts = [];
      if (metadata.author) parts.push(metadata.author);
      if (metadata.email) parts.push(metadata.email);
      if (metadata.date) parts.push(metadata.date);
      metaRow.textContent = parts.join("  ·  ") || "Draft";
      hero.appendChild(metaRow);
    }

    container.appendChild(hero);
  }

  if (!blockDiffs || blockDiffs.length === 0) {
    const empty = document.createElement("div");
    empty.className = "empty-state";
    empty.textContent =
      "No blocks in this draft yet. Add a block on the left to start writing.";
    container.appendChild(empty);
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
      body.innerHTML = renderMathAndCodeInHtml(block.content, figuresBase);
    } else if (block.status === "add") {
      body.innerHTML = `<div class="diff-add-block">${renderMathAndCodeInHtml(block.content, figuresBase)}</div>`;
    } else if (block.status === "delete") {
      body.innerHTML = `<div class="diff-delete-block">${renderMathAndCodeInHtml(block.content, figuresBase)}</div>`;
    } else if (hasInlineEdits(block)) {
      body.innerHTML = renderEditedSpansAsMarkdown(block.spans, figuresBase);
    } else {
      // Only the title changed; render body cleanly as legacy Markdown.
      body.innerHTML = renderMathAndCodeInHtml(block.content, figuresBase);
    }

    card.appendChild(body);
    container.appendChild(card);
  }

  // Resolve WhatsApp-style `@key` citations across all rendered preview blocks.
  if (bibEntries && bibEntries.length > 0) {
    applyCitationsToContainer(container, bibEntries);
  } else {
    // Still flag `@key` tokens only if a user typed citations without entries.
    applyCitationsToContainer(container, []);
  }

  // Render formatted References section at bottom when BibTeX entries exist.
  if (bibEntries && bibEntries.length > 0) {
    const refCard = document.createElement("section");
    refCard.className = "preview-card references-card";
    refCard.dataset.blockId = "__references__";

    const header = document.createElement("div");
    header.className = "preview-block-title";
    header.innerHTML = `<span>References</span><span class="status-pill pill-legacy">${bibEntries.length}</span>`;
    refCard.appendChild(header);

    const list = document.createElement("ol");
    list.className = "references-list";
    for (const entry of bibEntries) {
      const li = document.createElement("li");
      li.id = `ref-${entry.key}`;
      li.innerHTML = `<code class="ref-key">@${escapeHtml(entry.key)}</code> ${formatReferenceLine(entry)}`;
      list.appendChild(li);
    }
    refCard.appendChild(list);
    container.appendChild(refCard);
  }
}
