/**
 * Client-side BibTeX parser, WhatsApp-style `@key` citation autocomplete,
 * and inline citation / References section rendering.
 */

function readBraced(text, start) {
  let depth = 0;
  let i = start;
  let out = "";
  while (i < text.length) {
    const ch = text[i];
    if (ch === "{") {
      depth += 1;
      if (depth > 1) out += ch;
    } else if (ch === "}") {
      depth -= 1;
      if (depth === 0) return [out.trim(), i + 1];
      out += ch;
    } else {
      out += ch;
    }
    i += 1;
  }
  return [out.trim(), i];
}

function readQuoted(text, start) {
  let i = start + 1;
  let out = "";
  while (i < text.length) {
    const ch = text[i];
    if (ch === "\\" && i + 1 < text.length) {
      out += text[i + 1];
      i += 2;
      continue;
    }
    if (ch === '"') return [out.trim(), i + 1];
    out += ch;
    i += 1;
  }
  return [out.trim(), i];
}

export function parseBibtexClient(bibText) {
  if (!bibText || !bibText.trim()) return [];
  const entries = [];
  const seen = new Set();
  const headerRe = /@([A-Za-z]+)\s*\{\s*([^,\s]+)\s*,/g;

  let match;
  while ((match = headerRe.exec(bibText)) !== null) {
    const entryType = match[1].toLowerCase();
    const key = match[2].trim();
    const braceStart = bibText.indexOf("{", match.index);
    const [body, endPos] = readBraced(bibText, braceStart);
    headerRe.lastIndex = endPos;

    if (["comment", "preamble", "string"].includes(entryType) || !key || seen.has(key)) {
      continue;
    }
    seen.add(key);

    const commaIdx = body.indexOf(",");
    const fieldsText = commaIdx !== -1 ? body.slice(commaIdx + 1) : "";
    const fields = {};
    const fieldRe = /([A-Za-z][A-Za-z0-9_-]*)\s*=\s*/g;
    let fmatch;
    while ((fmatch = fieldRe.exec(fieldsText)) !== null) {
      const fname = fmatch[1].toLowerCase();
      let vi = fmatch.index + fmatch[0].length;
      while (vi < fieldsText.length && /\s/.test(fieldsText[vi])) vi += 1;
      let val = "";
      let nextI = vi;
      if (fieldsText[vi] === "{") {
        [val, nextI] = readBraced(fieldsText, vi);
      } else if (fieldsText[vi] === '"') {
        [val, nextI] = readQuoted(fieldsText, vi);
      } else {
        const endTok = fieldsText.indexOf(",", vi);
        nextI = endTok === -1 ? fieldsText.length : endTok + 1;
        val = fieldsText.slice(vi, endTok === -1 ? fieldsText.length : endTok).trim();
      }
      fields[fname] = val.replace(/\s+/g, " ").trim();
      fieldRe.lastIndex = nextI;
    }

    entries.push({
      key,
      entryType,
      author: fields.author || "",
      title: fields.title || "",
      venue: fields.booktitle || fields.journal || fields.publisher || fields.school || "",
      year: fields.year || "",
    });
  }
  return entries;
}

function surnameOf(authorPart) {
  const cleaned = authorPart.trim();
  if (!cleaned) return "";
  if (cleaned.includes(",")) return cleaned.split(",")[0].trim();
  const tokens = cleaned.split(/\s+/);
  return tokens[tokens.length - 1];
}

export function formatCitationLabel(entry) {
  if (!entry) return "";
  const authors = entry.author
    ? entry.author.split(/\s+and\s+/i).map(surnameOf).filter(Boolean)
    : [];
  let authorLabel = entry.key;
  if (authors.length === 1) authorLabel = authors[0];
  else if (authors.length === 2) authorLabel = `${authors[0]} & ${authors[1]}`;
  else if (authors.length > 2) authorLabel = `${authors[0]} et al.`;
  return entry.year ? `(${authorLabel}, ${entry.year})` : `(${authorLabel})`;
}

export function formatReferenceLine(entry) {
  const parts = [];
  if (entry.author) parts.push(`${entry.author}.`);
  if (entry.title) parts.push(`<em>${escapeHtml(entry.title)}</em>.`);
  if (entry.venue) parts.push(`${escapeHtml(entry.venue)},`);
  if (entry.year) parts.push(`${escapeHtml(entry.year)}.`);
  return parts.join(" ") || escapeHtml(entry.key);
}

function escapeHtml(str) {
  return String(str)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

export function applyCitationsToContainer(rootEl, entries) {
  const byKey = new Map(entries.map((e) => [e.key, e]));
  const citeRe = /(?<![A-Za-z0-9._%+\-\\])@([A-Za-z][A-Za-z0-9_:\-]*)/g;

  const walker = document.createTreeWalker(rootEl, NodeFilter.SHOW_TEXT);
  const textNodes = [];
  let node;
  while ((node = walker.nextNode())) {
    const parent = node.parentElement;
    if (!parent) continue;
    if (parent.closest("code, pre, .katex, .katex-display, .references-card")) {
      continue;
    }
    if (node.nodeValue && node.nodeValue.includes("@")) {
      textNodes.push(node);
    }
  }

  for (const textNode of textNodes) {
    const val = textNode.nodeValue;
    if (!citeRe.test(val)) continue;
    citeRe.lastIndex = 0;

    const frag = document.createDocumentFragment();
    let cursor = 0;
    let m;
    while ((m = citeRe.exec(val)) !== null) {
      if (m.index > cursor) {
        frag.appendChild(document.createTextNode(val.slice(cursor, m.index)));
      }
      const rawKey = m[1];
      const key = rawKey.replace(/[:\-_]+$/, "");
      const trailing = rawKey.slice(key.length);
      const entry = byKey.get(key);
      const pill = document.createElement("span");
      if (entry) {
        pill.className = "cite-pill";
        pill.textContent = formatCitationLabel(entry);
        pill.title = `${entry.author} — ${entry.title}${entry.year ? ` (${entry.year})` : ""}`;
      } else {
        pill.className = "cite-missing";
        pill.textContent = `@${key}`;
        pill.title = `Citation key "@${key}" not found in [R] References`;
      }
      frag.appendChild(pill);
      if (trailing) {
        frag.appendChild(document.createTextNode(trailing));
      }
      cursor = m.index + m[0].length;
    }
    if (cursor < val.length) {
      frag.appendChild(document.createTextNode(val.slice(cursor)));
    }
    textNode.replaceWith(frag);
  }
}

export function attachCitationAutocomplete(editorContainer, getEntries) {
  const popup = document.createElement("div");
  popup.className = "latex-ac-popup hidden";
  popup.setAttribute("role", "listbox");
  document.body.appendChild(popup);

  let activeTextarea = null;
  let matchStart = 0;
  let matchEnd = 0;
  let matches = [];
  let selectedIndex = 0;

  function hide() {
    popup.classList.add("hidden");
    popup.innerHTML = "";
    matches = [];
    selectedIndex = 0;
  }

  function applySelection(idx) {
    if (!activeTextarea || !matches[idx]) return;
    const key = matches[idx].key;
    const insertText = `@${key}`;
    const before = activeTextarea.value.slice(0, matchStart);
    const after = activeTextarea.value.slice(matchEnd);
    activeTextarea.value = before + insertText + after;
    const nextPos = matchStart + insertText.length;
    activeTextarea.setSelectionRange(nextPos, nextPos);
    activeTextarea.dispatchEvent(new Event("input", { bubbles: true }));
    hide();
    activeTextarea.focus();
  }

  function getCaretPos(ta, pos) {
    const mirror = document.createElement("div");
    const st = window.getComputedStyle(ta);
    for (const prop of [
      "fontFamily",
      "fontSize",
      "lineHeight",
      "paddingTop",
      "paddingRight",
      "paddingBottom",
      "paddingLeft",
      "borderTopWidth",
      "borderLeftWidth",
      "boxSizing",
      "wordWrap",
      "whiteSpace",
    ]) {
      mirror.style[prop] = st[prop];
    }
    mirror.style.position = "absolute";
    mirror.style.visibility = "hidden";
    mirror.style.whiteSpace = "pre-wrap";
    mirror.style.wordWrap = "break-word";
    mirror.style.width = `${ta.offsetWidth}px`;
    mirror.textContent = ta.value.slice(0, pos);
    const marker = document.createElement("span");
    marker.textContent = ".";
    mirror.appendChild(marker);
    document.body.appendChild(mirror);
    const r = ta.getBoundingClientRect();
    const out = {
      left: r.left + marker.offsetLeft - ta.scrollLeft,
      top: r.top + marker.offsetTop - ta.scrollTop,
      lineHeight: parseFloat(st.lineHeight) || 20,
    };
    document.body.removeChild(mirror);
    return out;
  }

  function render() {
    if (!matches.length || !activeTextarea) {
      hide();
      return;
    }
    popup.innerHTML = "";
    matches.forEach((entry, idx) => {
      const row = document.createElement("button");
      row.type = "button";
      row.className = `cite-ac-item${idx === selectedIndex ? " active" : ""}`;
      const desc = `${entry.author ? entry.author.split(",")[0] : ""}${entry.year ? ` (${entry.year})` : ""} — ${entry.title || ""}`;
      row.innerHTML = `
        <span class="latex-ac-cmd">@${escapeHtml(entry.key)}</span>
        <span class="cite-ac-desc">${escapeHtml(desc)}</span>
      `;
      row.addEventListener("mousedown", (e) => {
        e.preventDefault();
        applySelection(idx);
      });
      popup.appendChild(row);
    });

    const coords = getCaretPos(activeTextarea, matchEnd);
    const left = Math.min(Math.max(8, window.innerWidth - 330), Math.max(8, coords.left));
    const top =
      coords.top + coords.lineHeight + 4 < window.innerHeight - 240
        ? coords.top + coords.lineHeight + 4
        : Math.max(8, coords.top - 180);
    popup.style.left = `${left}px`;
    popup.style.top = `${top}px`;
    popup.classList.remove("hidden");
  }

  editorContainer.addEventListener("input", (e) => {
    const ta = e.target;
    if (!ta?.classList?.contains("block-textarea") || ta.id === "references-bib-input") {
      return;
    }
    activeTextarea = ta;
    const pos = ta.selectionStart;
    if (pos !== ta.selectionEnd) {
      hide();
      return;
    }
    const before = ta.value.slice(0, pos);
    // Trigger on `@` not preceded by email/identifier chars.
    const m = before.match(/(?<![A-Za-z0-9._%+\-\\])@([A-Za-z0-9_:\-]*)$/);
    if (!m) {
      hide();
      return;
    }
    const query = m[1].toLowerCase();
    matchStart = pos - m[0].length;
    matchEnd = pos;
    const entries = getEntries();
    matches = entries
      .filter(
        (en) =>
          !query ||
          en.key.toLowerCase().includes(query) ||
          en.author.toLowerCase().includes(query) ||
          en.title.toLowerCase().includes(query)
      )
      .slice(0, 8);
    selectedIndex = 0;
    render();
  });

  editorContainer.addEventListener("keydown", (e) => {
    if (popup.classList.contains("hidden") || !matches.length) return;
    if (e.key === "ArrowDown") {
      e.preventDefault();
      selectedIndex = (selectedIndex + 1) % matches.length;
      render();
    } else if (e.key === "ArrowUp") {
      e.preventDefault();
      selectedIndex = (selectedIndex - 1 + matches.length) % matches.length;
      render();
    } else if (e.key === "Tab" || e.key === "Enter") {
      e.preventDefault();
      applySelection(selectedIndex);
    } else if (e.key === "Escape") {
      e.preventDefault();
      hide();
    }
  });

  document.addEventListener("click", (e) => {
    if (!popup.contains(e.target) && e.target !== activeTextarea) {
      hide();
    }
  });

  return { hide };
}
