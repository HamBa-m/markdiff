/**
 * Offline LaTeX math autocomplete (triggered strictly inside $...$ / $$...$$)
 * and searchable LaTeX cheat-sheet modal powered by locally vendored KaTeX.
 */

export const LATEX_COMMANDS = [
  // Greek
  { cmd: "\\alpha", insert: "\\alpha", preview: "\\alpha", cat: "Greek", label: "alpha" },
  { cmd: "\\beta", insert: "\\beta", preview: "\\beta", cat: "Greek", label: "beta" },
  { cmd: "\\gamma", insert: "\\gamma", preview: "\\gamma", cat: "Greek", label: "gamma" },
  { cmd: "\\delta", insert: "\\delta", preview: "\\delta", cat: "Greek", label: "delta" },
  { cmd: "\\epsilon", insert: "\\epsilon", preview: "\\epsilon", cat: "Greek", label: "epsilon" },
  { cmd: "\\varepsilon", insert: "\\varepsilon", preview: "\\varepsilon", cat: "Greek", label: "var epsilon" },
  { cmd: "\\zeta", insert: "\\zeta", preview: "\\zeta", cat: "Greek", label: "zeta" },
  { cmd: "\\eta", insert: "\\eta", preview: "\\eta", cat: "Greek", label: "eta" },
  { cmd: "\\theta", insert: "\\theta", preview: "\\theta", cat: "Greek", label: "theta" },
  { cmd: "\\lambda", insert: "\\lambda", preview: "\\lambda", cat: "Greek", label: "lambda" },
  { cmd: "\\mu", insert: "\\mu", preview: "\\mu", cat: "Greek", label: "mu" },
  { cmd: "\\nu", insert: "\\nu", preview: "\\nu", cat: "Greek", label: "nu" },
  { cmd: "\\xi", insert: "\\xi", preview: "\\xi", cat: "Greek", label: "xi" },
  { cmd: "\\pi", insert: "\\pi", preview: "\\pi", cat: "Greek", label: "pi" },
  { cmd: "\\rho", insert: "\\rho", preview: "\\rho", cat: "Greek", label: "rho" },
  { cmd: "\\sigma", insert: "\\sigma", preview: "\\sigma", cat: "Greek", label: "sigma" },
  { cmd: "\\tau", insert: "\\tau", preview: "\\tau", cat: "Greek", label: "tau" },
  { cmd: "\\phi", insert: "\\phi", preview: "\\phi", cat: "Greek", label: "phi" },
  { cmd: "\\varphi", insert: "\\varphi", preview: "\\varphi", cat: "Greek", label: "var phi" },
  { cmd: "\\psi", insert: "\\psi", preview: "\\psi", cat: "Greek", label: "psi" },
  { cmd: "\\omega", insert: "\\omega", preview: "\\omega", cat: "Greek", label: "omega" },
  { cmd: "\\Gamma", insert: "\\Gamma", preview: "\\Gamma", cat: "Greek", label: "Gamma" },
  { cmd: "\\Delta", insert: "\\Delta", preview: "\\Delta", cat: "Greek", label: "Delta" },
  { cmd: "\\Theta", insert: "\\Theta", preview: "\\Theta", cat: "Greek", label: "Theta" },
  { cmd: "\\Lambda", insert: "\\Lambda", preview: "\\Lambda", cat: "Greek", label: "Lambda" },
  { cmd: "\\Pi", insert: "\\Pi", preview: "\\Pi", cat: "Greek", label: "Pi" },
  { cmd: "\\Sigma", insert: "\\Sigma", preview: "\\Sigma", cat: "Greek", label: "Sigma" },
  { cmd: "\\Phi", insert: "\\Phi", preview: "\\Phi", cat: "Greek", label: "Phi" },
  { cmd: "\\Psi", insert: "\\Psi", preview: "\\Psi", cat: "Greek", label: "Psi" },
  { cmd: "\\Omega", insert: "\\Omega", preview: "\\Omega", cat: "Greek", label: "Omega" },

  // Operators & Big Ops
  { cmd: "\\frac", insert: "\\frac{}{}", cursorOffset: 6, preview: "\\frac{a}{b}", cat: "Operators", label: "fraction" },
  { cmd: "\\sqrt", insert: "\\sqrt{}", cursorOffset: 6, preview: "\\sqrt{x}", cat: "Operators", label: "square root" },
  { cmd: "\\sum", insert: "\\sum_{}^{}", cursorOffset: 6, preview: "\\sum_{i=1}^{n}", cat: "Operators", label: "summation" },
  { cmd: "\\prod", insert: "\\prod_{}^{}", cursorOffset: 7, preview: "\\prod_{i=1}^{n}", cat: "Operators", label: "product" },
  { cmd: "\\int", insert: "\\int_{}^{}", cursorOffset: 6, preview: "\\int_{a}^{b}", cat: "Operators", label: "integral" },
  { cmd: "\\lim", insert: "\\lim_{}", cursorOffset: 6, preview: "\\lim_{x \\to 0}", cat: "Operators", label: "limit" },
  { cmd: "\\max", insert: "\\max", preview: "\\max", cat: "Operators", label: "maximum" },
  { cmd: "\\min", insert: "\\min", preview: "\\min", cat: "Operators", label: "minimum" },
  { cmd: "\\argmax", insert: "\\arg\\max_{}", cursorOffset: 10, preview: "\\arg\\max_{a}", cat: "Operators", label: "arg max" },
  { cmd: "\\argmin", insert: "\\arg\\min_{}", cursorOffset: 10, preview: "\\arg\\min_{a}", cat: "Operators", label: "arg min" },
  { cmd: "\\log", insert: "\\log", preview: "\\log", cat: "Operators", label: "logarithm" },
  { cmd: "\\exp", insert: "\\exp", preview: "\\exp", cat: "Operators", label: "exponential" },
  { cmd: "\\nabla", insert: "\\nabla", preview: "\\nabla", cat: "Operators", label: "gradient / nabla" },
  { cmd: "\\partial", insert: "\\partial", preview: "\\partial", cat: "Operators", label: "partial derivative" },
  { cmd: "\\cdot", insert: "\\cdot", preview: "a \\cdot b", cat: "Operators", label: "dot product" },
  { cmd: "\\times", insert: "\\times", preview: "a \\times b", cat: "Operators", label: "times / cross" },
  { cmd: "\\otimes", insert: "\\otimes", preview: "\\otimes", cat: "Operators", label: "tensor product" },
  { cmd: "\\oplus", insert: "\\oplus", preview: "\\oplus", cat: "Operators", label: "direct sum" },
  { cmd: "\\pm", insert: "\\pm", preview: "\\pm", cat: "Operators", label: "plus-minus" },
  { cmd: "\\infty", insert: "\\infty", preview: "\\infty", cat: "Operators", label: "infinity" },

  // Relations & Logic
  { cmd: "\\le", insert: "\\le", preview: "\\le", cat: "Relations", label: "less or equal" },
  { cmd: "\\ge", insert: "\\ge", preview: "\\ge", cat: "Relations", label: "greater or equal" },
  { cmd: "\\neq", insert: "\\neq", preview: "\\neq", cat: "Relations", label: "not equal" },
  { cmd: "\\approx", insert: "\\approx", preview: "\\approx", cat: "Relations", label: "approximately" },
  { cmd: "\\equiv", insert: "\\equiv", preview: "\\equiv", cat: "Relations", label: "equivalent" },
  { cmd: "\\sim", insert: "\\sim", preview: "\\sim", cat: "Relations", label: "distributed as / sim" },
  { cmd: "\\propto", insert: "\\propto", preview: "\\propto", cat: "Relations", label: "proportional to" },
  { cmd: "\\in", insert: "\\in", preview: "\\in", cat: "Relations", label: "element of" },
  { cmd: "\\notin", insert: "\\notin", preview: "\\notin", cat: "Relations", label: "not in" },
  { cmd: "\\subset", insert: "\\subset", preview: "\\subset", cat: "Relations", label: "subset" },
  { cmd: "\\subseteq", insert: "\\subseteq", preview: "\\subseteq", cat: "Relations", label: "subset or equal" },
  { cmd: "\\cup", insert: "\\cup", preview: "\\cup", cat: "Relations", label: "union" },
  { cmd: "\\cap", insert: "\\cap", preview: "\\cap", cat: "Relations", label: "intersection" },
  { cmd: "\\emptyset", insert: "\\emptyset", preview: "\\emptyset", cat: "Relations", label: "empty set" },
  { cmd: "\\forall", insert: "\\forall", preview: "\\forall", cat: "Relations", label: "for all" },
  { cmd: "\\exists", insert: "\\exists", preview: "\\exists", cat: "Relations", label: "exists" },
  { cmd: "\\implies", insert: "\\implies", preview: "\\implies", cat: "Relations", label: "implies" },
  { cmd: "\\iff", insert: "\\iff", preview: "\\iff", cat: "Relations", label: "if and only if" },

  // Arrows
  { cmd: "\\to", insert: "\\to", preview: "\\to", cat: "Arrows", label: "to" },
  { cmd: "\\rightarrow", insert: "\\rightarrow", preview: "\\rightarrow", cat: "Arrows", label: "right arrow" },
  { cmd: "\\leftarrow", insert: "\\leftarrow", preview: "\\leftarrow", cat: "Arrows", label: "left arrow" },
  { cmd: "\\leftrightarrow", insert: "\\leftrightarrow", preview: "\\leftrightarrow", cat: "Arrows", label: "left-right arrow" },
  { cmd: "\\Rightarrow", insert: "\\Rightarrow", preview: "\\Rightarrow", cat: "Arrows", label: "double right" },
  { cmd: "\\Leftarrow", insert: "\\Leftarrow", preview: "\\Leftarrow", cat: "Arrows", label: "double left" },
  { cmd: "\\mapsto", insert: "\\mapsto", preview: "\\mapsto", cat: "Arrows", label: "maps to" },
  { cmd: "\\uparrow", insert: "\\uparrow", preview: "\\uparrow", cat: "Arrows", label: "up arrow" },
  { cmd: "\\downarrow", insert: "\\downarrow", preview: "\\downarrow", cat: "Arrows", label: "down arrow" },

  // Fonts & Accents
  { cmd: "\\mathbb", insert: "\\mathbb{}", cursorOffset: 8, preview: "\\mathbb{E}", cat: "Fonts", label: "blackboard bold" },
  { cmd: "\\mathcal", insert: "\\mathcal{}", cursorOffset: 9, preview: "\\mathcal{S}", cat: "Fonts", label: "calligraphic" },
  { cmd: "\\mathbf", insert: "\\mathbf{}", cursorOffset: 8, preview: "\\mathbf{x}", cat: "Fonts", label: "bold math" },
  { cmd: "\\mathrm", insert: "\\mathrm{}", cursorOffset: 8, preview: "\\mathrm{d}x", cat: "Fonts", label: "roman upright" },
  { cmd: "\\text", insert: "\\text{}", cursorOffset: 6, preview: "\\text{if}", cat: "Fonts", label: "text in math" },
  { cmd: "\\hat", insert: "\\hat{}", cursorOffset: 5, preview: "\\hat{\\theta}", cat: "Fonts", label: "hat accent" },
  { cmd: "\\bar", insert: "\\bar{}", cursorOffset: 5, preview: "\\bar{x}", cat: "Fonts", label: "bar accent" },
  { cmd: "\\tilde", insert: "\\tilde{}", cursorOffset: 7, preview: "\\tilde{r}", cat: "Fonts", label: "tilde accent" },
  { cmd: "\\vec", insert: "\\vec{}", cursorOffset: 5, preview: "\\vec{v}", cat: "Fonts", label: "vector arrow" },
  { cmd: "\\dot", insert: "\\dot{}", cursorOffset: 5, preview: "\\dot{x}", cat: "Fonts", label: "dot derivative" },
  { cmd: "\\overline", insert: "\\overline{}", cursorOffset: 10, preview: "\\overline{X}", cat: "Fonts", label: "overline" },
  { cmd: "\\underline", insert: "\\underline{}", cursorOffset: 11, preview: "\\underline{X}", cat: "Fonts", label: "underline" },

  // ML / Math Snippets
  { cmd: "\\mathbb{E}", insert: "\\mathbb{E}_{}", cursorOffset: 12, preview: "\\mathbb{E}_{x}", cat: "Snippets", label: "expectation" },
  { cmd: "\\mathbb{P}", insert: "\\mathbb{P}()", cursorOffset: 11, preview: "\\mathbb{P}(A)", cat: "Snippets", label: "probability" },
  { cmd: "\\mathbb{R}", insert: "\\mathbb{R}", preview: "\\mathbb{R}^d", cat: "Snippets", label: "reals" },
  { cmd: "\\norm", insert: "\\left\\|  \\right\\|", cursorOffset: 8, preview: "\\left\\| x \\right\\|", cat: "Snippets", label: "norm" },
  { cmd: "\\left(", insert: "\\left(  \\right)", cursorOffset: 7, preview: "\\left( x \\right)", cat: "Snippets", label: "scaled parens" },
  { cmd: "\\left[", insert: "\\left[  \\right]", cursorOffset: 7, preview: "\\left[ x \\right]", cat: "Snippets", label: "scaled brackets" },
  { cmd: "\\cases", insert: "\\begin{cases}\n  & \\text{if } \\\\\n  & \\text{otherwise}\n\\end{cases}", cursorOffset: 16, preview: "\\begin{cases} 1 & x>0 \\\\ 0 & x\\le 0 \\end{cases}", cat: "Snippets", label: "piecewise cases" },
  { cmd: "\\pmatrix", insert: "\\begin{pmatrix}\n  a & b \\\\\n  c & d\n\\end{pmatrix}", cursorOffset: 18, preview: "\\begin{pmatrix} a & b \\\\ c & d \\end{pmatrix}", cat: "Snippets", label: "matrix" },
  { cmd: "\\aligned", insert: "\\begin{aligned}\n  &= \n\\end{aligned}", cursorOffset: 18, preview: "\\begin{aligned} a &= b \\\\ &= c \\end{aligned}", cat: "Snippets", label: "aligned eqs" },
];

function renderSymbolPreview(tex) {
  if (typeof window.katex === "undefined") {
    return tex;
  }
  try {
    return window.katex.renderToString(tex, {
      displayMode: false,
      throwOnError: false,
      strict: false,
    });
  } catch (_) {
    return tex;
  }
}

/**
 * Returns true strictly when cursorPos lies inside an unclosed $...$ or $$...$$
 * math span (ignoring escaped \$ and fenced code blocks).
 */
export function isInsideMathMode(text, cursorPos) {
  let i = 0;
  let inCodeFence = false;
  let inInline = false;
  let inDisplay = false;

  while (i < cursorPos) {
    // Track fenced code blocks ```...```
    if (text.startsWith("```", i) && !inInline && !inDisplay) {
      inCodeFence = !inCodeFence;
      i += 3;
      continue;
    }
    if (inCodeFence) {
      i += 1;
      continue;
    }
    // Skip escaped characters like \$
    if (text[i] === "\\") {
      i += 2;
      continue;
    }
    // Display math delimiter $$
    if (text[i] === "$" && text[i + 1] === "$") {
      if (!inInline) {
        inDisplay = !inDisplay;
      }
      i += 2;
      continue;
    }
    // Inline math delimiter $
    if (text[i] === "$") {
      if (!inDisplay) {
        inInline = !inInline;
      }
      i += 1;
      continue;
    }
    i += 1;
  }
  return inInline || inDisplay;
}

function getCaretCoords(textarea, position) {
  const mirror = document.createElement("div");
  const style = window.getComputedStyle(textarea);
  const props = [
    "fontFamily",
    "fontSize",
    "fontWeight",
    "fontStyle",
    "letterSpacing",
    "lineHeight",
    "paddingTop",
    "paddingRight",
    "paddingBottom",
    "paddingLeft",
    "borderTopWidth",
    "borderRightWidth",
    "borderBottomWidth",
    "borderLeftWidth",
    "boxSizing",
    "wordWrap",
    "whiteSpace",
    "tabSize",
  ];
  for (const prop of props) {
    mirror.style[prop] = style[prop];
  }
  mirror.style.position = "absolute";
  mirror.style.visibility = "hidden";
  mirror.style.whiteSpace = "pre-wrap";
  mirror.style.wordWrap = "break-word";
  mirror.style.width = `${textarea.offsetWidth}px`;

  mirror.textContent = textarea.value.slice(0, position);
  const marker = document.createElement("span");
  marker.textContent = textarea.value.slice(position) || ".";
  mirror.appendChild(marker);

  document.body.appendChild(mirror);
  const taRect = textarea.getBoundingClientRect();
  const left = taRect.left + marker.offsetLeft - textarea.scrollLeft;
  const top = taRect.top + marker.offsetTop - textarea.scrollTop;
  const lineHeight = parseFloat(style.lineHeight) || 20;
  document.body.removeChild(mirror);

  return { left, top, lineHeight };
}

function insertAtCursor(textarea, replaceStart, replaceEnd, item) {
  const before = textarea.value.slice(0, replaceStart);
  const after = textarea.value.slice(replaceEnd);
  textarea.value = before + item.insert + after;
  const offset =
    typeof item.cursorOffset === "number" ? item.cursorOffset : item.insert.length;
  const nextPos = replaceStart + offset;
  textarea.setSelectionRange(nextPos, nextPos);
  textarea.dispatchEvent(new Event("input", { bubbles: true }));
}

export function attachLatexAutocomplete(editorContainer) {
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
    const item = matches[idx];
    insertAtCursor(activeTextarea, matchStart, matchEnd, item);
    hide();
    activeTextarea.focus();
  }

  function render() {
    if (!matches.length || !activeTextarea) {
      hide();
      return;
    }
    popup.innerHTML = "";
    matches.forEach((item, idx) => {
      const row = document.createElement("button");
      row.type = "button";
      row.className = `latex-ac-item${idx === selectedIndex ? " active" : ""}`;
      row.innerHTML = `
        <span class="latex-ac-preview">${renderSymbolPreview(item.preview)}</span>
        <span class="latex-ac-cmd">${item.cmd}</span>
        <span class="latex-ac-label">${item.label}</span>
      `;
      row.addEventListener("mousedown", (e) => {
        e.preventDefault();
        applySelection(idx);
      });
      popup.appendChild(row);
    });

    const coords = getCaretCoords(activeTextarea, matchEnd);
    const maxLeft = Math.max(8, window.innerWidth - 290);
    const maxTop = Math.max(8, window.innerHeight - 260);
    const left = Math.min(maxLeft, Math.max(8, coords.left));
    const top =
      coords.top + coords.lineHeight + 4 < maxTop
        ? coords.top + coords.lineHeight + 4
        : Math.max(8, coords.top - Math.min(240, popup.scrollHeight || 200) - 4);
    popup.style.left = `${left}px`;
    popup.style.top = `${top}px`;
    popup.classList.remove("hidden");
  }

  function updateFromTextarea(ta) {
    activeTextarea = ta;
    const pos = ta.selectionStart;
    if (pos !== ta.selectionEnd || !isInsideMathMode(ta.value, pos)) {
      hide();
      return;
    }
    const before = ta.value.slice(0, pos);
    const tokenMatch = before.match(/(\\[a-zA-Z]*)$/);
    if (!tokenMatch) {
      hide();
      return;
    }
    const query = tokenMatch[1].toLowerCase();
    matchStart = pos - tokenMatch[1].length;
    matchEnd = pos;

    const prefix = LATEX_COMMANDS.filter((c) =>
      c.cmd.toLowerCase().startsWith(query)
    );
    const substr = LATEX_COMMANDS.filter(
      (c) =>
        !c.cmd.toLowerCase().startsWith(query) &&
        (c.cmd.toLowerCase().includes(query.slice(1)) ||
          c.label.toLowerCase().includes(query.slice(1)))
    );
    matches = [...prefix, ...substr].slice(0, 10);
    selectedIndex = 0;
    render();
  }

  editorContainer.addEventListener("input", (e) => {
    if (e.target?.classList?.contains("block-textarea")) {
      updateFromTextarea(e.target);
    }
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

  editorContainer.addEventListener("click", (e) => {
    if (e.target?.classList?.contains("block-textarea")) {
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

export function openLatexCheatSheet({
  openModal,
  makeBtn,
  closeModal,
  getLastFocusedTextarea,
  showToast,
}) {
  const wrap = document.createElement("div");
  wrap.className = "latex-help-wrap";

  const search = document.createElement("input");
  search.type = "search";
  search.className = "latex-help-search";
  search.placeholder = "Search LaTeX command or description (e.g. sum, alpha, norm)...";

  const cats = ["All", ...new Set(LATEX_COMMANDS.map((c) => c.cat))];
  let activeCat = "All";

  const tabs = document.createElement("div");
  tabs.className = "latex-help-tabs";

  const grid = document.createElement("div");
  grid.className = "latex-help-grid";

  const hint = document.createElement("p");
  hint.className = "settings-hint";
  hint.textContent =
    "Click any symbol to insert at cursor (or copy if no editor block is focused). Autocomplete triggers automatically on \\ inside $...$ or $$...$$.";

  function renderGrid() {
    const q = search.value.trim().toLowerCase();
    const items = LATEX_COMMANDS.filter((item) => {
      if (activeCat !== "All" && item.cat !== activeCat) return false;
      if (!q) return true;
      return (
        item.cmd.toLowerCase().includes(q) ||
        item.label.toLowerCase().includes(q) ||
        item.cat.toLowerCase().includes(q)
      );
    });

    grid.innerHTML = "";
    if (!items.length) {
      grid.innerHTML = `<p class="settings-hint">No matching symbols.</p>`;
      return;
    }

    for (const item of items) {
      const card = document.createElement("button");
      card.type = "button";
      card.className = "latex-help-card";
      card.title = `Insert ${item.insert}`;
      card.innerHTML = `
        <span class="latex-help-sym">${renderSymbolPreview(item.preview)}</span>
        <code class="latex-help-code">${item.cmd}</code>
        <span class="latex-help-desc">${item.label}</span>
      `;
      card.addEventListener("click", async () => {
        const ta = getLastFocusedTextarea();
        if (ta && document.body.contains(ta)) {
          const start = ta.selectionStart ?? ta.value.length;
          const end = ta.selectionEnd ?? start;
          insertAtCursor(ta, start, end, item);
          closeModal();
          ta.focus();
          showToast(`Inserted ${item.cmd}`);
        } else if (navigator.clipboard) {
          try {
            await navigator.clipboard.writeText(item.insert);
            showToast(`Copied ${item.cmd}`);
          } catch (_) {
            showToast(`Command: ${item.insert}`);
          }
        }
      });
      grid.appendChild(card);
    }
  }

  for (const cat of cats) {
    const tab = makeBtn(
      cat,
      `small-btn${cat === activeCat ? " active-tab" : ""}`,
      () => {
        activeCat = cat;
        for (const el of tabs.querySelectorAll("button")) {
          el.classList.toggle("active-tab", el.textContent === cat);
        }
        renderGrid();
      }
    );
    tabs.appendChild(tab);
  }

  search.addEventListener("input", renderGrid);
  wrap.append(hint, search, tabs, grid);
  renderGrid();

  openModal(
    "LaTeX Math Cheat-Sheet",
    [wrap],
    [makeBtn("Close", "mb-btn", closeModal)]
  );
  setTimeout(() => search.focus(), 20);
}
