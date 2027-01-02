import * as api from "./api.js?v=6";
import { renderPreviewBlocks } from "./diff_render.js?v=6";
import { createScrollSync } from "./scroll_sync.js?v=2";
import { attachLatexAutocomplete, openLatexCheatSheet } from "./latex_helper.js?v=1";
import { createNotificationCenter } from "./notifications.js?v=1";
import { attachCitationAutocomplete, parseBibtexClient } from "./citations.js?v=1";
import {
  splitBlockIntoParagraphs,
  splitBlockAtCursor,
  makeSlicedTitle,
} from "./block_slice.js?v=1";
import { createHistoryStack } from "./undo_redo.js?v=1";
import { makeIconBtn } from "./icons.js?v=2";
import {
  parseTsvToMarkdownTable,
  extractImageFileFromDataTransfer,
} from "./paste_helpers.js?v=2";
import {
  extractTableFileFromDataTransfer,
  openTableImportModal,
} from "./table_import.js?v=4";

const state = {
  projectId: null, // non-null for project-per-folder repos, null for legacy flat files
  branch: null,
  filename: null,
  metadata: { title: "", author: "", email: "", date: "" },
  referencesBib: "",
  bibEntries: [],
  blocks: [],
  dirty: false,
  savePending: false,
  saveFailed: false,
  history: [],
  baseline: "",
  layout: "horizontal", // "horizontal" (R/L) | "vertical" (U/D)
  theme: localStorage.getItem("markdiff_theme") || "light",
  editorFontSize: Number(localStorage.getItem("markdiff_editor_font_size")) || 13,
  previewFontSize: Number(localStorage.getItem("markdiff_preview_font_size")) || 15,
  autosaveDelayMs: 350,
  spellcheck: false,
  pendingFigureBlockId: null,
  saveTimer: null,
  toastTimer: null,
};

const els = {
  workspace: document.getElementById("workspace"),
  activeFilename: document.getElementById("active-filename"),
  dirtyIndicator: document.getElementById("dirty-indicator"),
  editorBody: document.getElementById("editor-body"),
  previewBody: document.getElementById("preview-body"),
  baselineSelect: document.getElementById("baseline-select"),
  baselineBadge: document.getElementById("baseline-badge"),
  wordCount: document.getElementById("word-count"),
  diffSummary: document.getElementById("diff-summary"),
  btnNotifications: document.getElementById("btn-notifications"),
  notifBadge: document.getElementById("notif-badge"),
  notifDrawer: document.getElementById("notif-drawer"),
  toastContainer: document.getElementById("toast-container"),
  btnNew: document.getElementById("btn-new"),
  btnOpen: document.getElementById("btn-open"),
  btnSaveAs: document.getElementById("btn-save-as"),
  btnDelete: document.getElementById("btn-delete"),
  btnCommit: document.getElementById("btn-commit"),
  btnRevert: document.getElementById("btn-revert"),
  btnLayout: document.getElementById("btn-layout"),
  btnSync: document.getElementById("btn-sync"),
  btnTheme: document.getElementById("btn-theme"),
  btnEditorFontDec: document.getElementById("btn-editor-font-dec"),
  btnEditorFontInc: document.getElementById("btn-editor-font-inc"),
  editorFontLabel: document.getElementById("editor-font-size-label"),
  btnPreviewFontDec: document.getElementById("btn-preview-font-dec"),
  btnPreviewFontInc: document.getElementById("btn-preview-font-inc"),
  previewFontLabel: document.getElementById("preview-font-size-label"),
  btnPdf: document.getElementById("btn-export-pdf"),
  btnTex: document.getElementById("btn-export-tex"),
  btnTemplates: document.getElementById("btn-templates"),
  btnLatexHelp: document.getElementById("btn-latex-help"),
  btnSettings: document.getElementById("btn-settings"),
  btnUndo: document.getElementById("btn-undo"),
  btnRedo: document.getElementById("btn-redo"),
  btnAddBlock: document.getElementById("btn-add-block"),
  btnStatusPill: document.getElementById("btn-status-pill"),
  statusPillLabel: document.getElementById("status-pill-label"),
  figureInput: document.getElementById("figure-file-input"),
  tableInput: document.getElementById("table-file-input"),
  modalBackdrop: document.getElementById("modal-backdrop"),
  modalTitle: document.getElementById("modal-title"),
  modalContent: document.getElementById("modal-content"),
  modalFooter: document.getElementById("modal-footer"),
  modalClose: document.getElementById("modal-close"),
};

const scrollSync = createScrollSync(els.editorBody, els.previewBody);
attachLatexAutocomplete(els.editorBody);
attachCitationAutocomplete(els.editorBody, () => state.bibEntries);

const editHistory = createHistoryStack({ maxDepth: 50 });
let historyTimer = null;

function captureSnapshot() {
  return {
    blocks: state.blocks,
    metadata: state.metadata,
    referencesBib: state.referencesBib,
  };
}

function updateUndoRedoButtons() {
  if (!els.btnUndo || !els.btnRedo) return;
  els.btnUndo.disabled = !editHistory.canUndo();
  els.btnRedo.disabled = !editHistory.canRedo();
  const undoLabel = editHistory.peekUndoLabel();
  const redoLabel = editHistory.peekRedoLabel();
  els.btnUndo.title = undoLabel ? `Undo: ${undoLabel} (Ctrl+Z)` : "Undo (Ctrl+Z)";
  els.btnRedo.title = redoLabel ? `Redo: ${redoLabel} (Ctrl+Y)` : "Redo (Ctrl+Y)";
}

function commitHistory(label = "Edit") {
  clearTimeout(historyTimer);
  historyTimer = null;
  editHistory.push(captureSnapshot(), label);
  updateUndoRedoButtons();
}

function scheduleHistory(label = "Edit", delayMs = 400) {
  clearTimeout(historyTimer);
  historyTimer = setTimeout(() => {
    historyTimer = null;
    editHistory.push(captureSnapshot(), label);
    updateUndoRedoButtons();
  }, delayMs);
}

function applySnapshot(snapshot) {
  state.blocks = snapshot.blocks;
  state.metadata = {
    title: snapshot.metadata?.title || "",
    author: snapshot.metadata?.author || "",
    email: snapshot.metadata?.email || "",
    date: snapshot.metadata?.date || "",
  };
  state.referencesBib = snapshot.referencesBib || "";
  state.bibEntries = parseBibtexClient(state.referencesBib);
  renderEditor();
  updateTotalWordCount();
  scheduleSaveAndDiff(0);
}

function performUndo() {
  // Flush any pending typed edit so the first Ctrl+Z undoes it cleanly.
  if (historyTimer) {
    clearTimeout(historyTimer);
    historyTimer = null;
    editHistory.push(captureSnapshot(), "Edit");
  }
  const result = editHistory.undo();
  if (!result) return;
  applySnapshot(result.snapshot);
  updateUndoRedoButtons();
  showToast(`Undid: ${result.label}`);
}

function performRedo() {
  if (historyTimer) {
    clearTimeout(historyTimer);
    historyTimer = null;
  }
  const result = editHistory.redo();
  if (!result) return;
  applySnapshot(result.snapshot);
  updateUndoRedoButtons();
  showToast(`Redid: ${result.label}`);
}

if (els.btnUndo) els.btnUndo.addEventListener("click", performUndo);
if (els.btnRedo) els.btnRedo.addEventListener("click", performRedo);

let lastFocusedTextarea = null;
els.editorBody.addEventListener("focusin", (e) => {
  if (e.target?.classList?.contains("block-textarea")) {
    lastFocusedTextarea = e.target;
  }
});

const notifications = createNotificationCenter({
  bellBtn: els.btnNotifications,
  badgeEl: els.notifBadge,
  drawerEl: els.notifDrawer,
  toastContainerEl: els.toastContainer,
  onShowDetails: (detail, title) => openErrorModal(detail, title),
});

function showToast(message, isError = false) {
  notifications.push(isError ? "error" : "success", message);
}

function openErrorModal(message, title = "Error") {
  const box = document.createElement("pre");
  box.className = "error-detail-box";
  box.textContent = message;
  const copyBtn = makeBtn("Copy Error", "mb-btn", async () => {
    if (navigator.clipboard) {
      await navigator.clipboard.writeText(message);
      notifications.push("success", "Error copied to clipboard");
    }
  });
  const logsBtn = makeBtn("View Logs", "mb-btn", openLogsModal);
  openModal(title, [box], [copyBtn, logsBtn, makeBtn("Close", "mb-btn mb-primary", closeModal)]);
}

async function openLogsModal() {
  try {
    const logData = await api.getLogs(200);
    const info = document.createElement("p");
    info.className = "settings-hint";
    info.textContent = `${logData.log_file} (level: ${logData.level}, last ${logData.lines.length} lines)`;
    const pre = document.createElement("pre");
    pre.className = "log-viewer";
    pre.textContent = logData.lines.length
      ? logData.lines.join("\n")
      : "No log entries yet.";
    const refreshBtn = makeBtn("Refresh", "small-btn", async () => {
      const fresh = await api.getLogs(200);
      info.textContent = `${fresh.log_file} (level: ${fresh.level}, last ${fresh.lines.length} lines)`;
      pre.textContent = fresh.lines.length
        ? fresh.lines.join("\n")
        : "No log entries yet.";
    });
    openModal(
      "Application Logs",
      [info, pre],
      [refreshBtn, makeBtn("Close", "mb-btn", closeModal)]
    );
  } catch (err) {
    notifications.push("error", err.message || String(err));
  }
}

function showError(errOrMessage, title = "Error") {
  const message =
    typeof errOrMessage === "string"
      ? errOrMessage
      : errOrMessage?.message || String(errOrMessage);
  const isDetailed = message.includes("\n") || message.length > 90;
  notifications.push("error", message, {
    detail: isDetailed ? message : null,
    title,
    toast: !isDetailed,
  });
  if (isDetailed) {
    openErrorModal(message, title);
  }
}

function newBlockId() {
  return Math.random().toString(16).slice(2, 10);
}

function setDirty(flag) {
  state.dirty = flag;
  els.dirtyIndicator.classList.toggle("hidden", !flag);
}

function closeModal() {
  els.modalBackdrop.classList.add("hidden");
  document.getElementById("modal-box")?.classList.remove("modal-wide");
  els.modalContent.innerHTML = "";
  els.modalFooter.innerHTML = "";
}

function openModal(title, contentNodes, footerButtons = []) {
  els.modalTitle.textContent = title;
  els.modalContent.innerHTML = "";
  els.modalFooter.innerHTML = "";
  for (const node of contentNodes) els.modalContent.appendChild(node);
  for (const btn of footerButtons) els.modalFooter.appendChild(btn);
  els.modalBackdrop.classList.remove("hidden");
}

function makeBtn(label, className, onClick) {
  const b = document.createElement("button");
  b.type = "button";
  b.className = className;
  b.textContent = label;
  b.addEventListener("click", onClick);
  return b;
}

function countWords(text) {
  if (!text) return 0;
  // Strip fenced code blocks and image markdown links before counting prose words.
  const cleaned = text
    .replace(/```[\s\S]*?```/g, " ")
    .replace(/!\[([^\]]*)\]\([^)]*\)/g, "$1")
    .replace(/[#>*_`~]+/g, " ")
    .trim();
  if (!cleaned) return 0;
  return cleaned.split(/\s+/).length;
}

function updateTotalWordCount() {
  const total = state.blocks.reduce((sum, b) => sum + countWords(b.content), 0);
  if (els.wordCount) {
    els.wordCount.textContent = `${total} ${total === 1 ? "word" : "words"}`;
  }
}

function renderEditor() {
  els.editorBody.innerHTML = "";
  if (!state.filename) {
    els.editorBody.innerHTML = `<div class="empty-state">Create or open a Markdown draft to begin.</div>`;
    updateTotalWordCount();
    return;
  }

  const collapsedKey = `markdiff_collapsed_${state.projectId || state.filename || "default"}`;
  const loadCollapsed = () => {
    try {
      return new Set(JSON.parse(localStorage.getItem(collapsedKey) || "[]"));
    } catch (_) {
      return new Set();
    }
  };
  const saveCollapsed = (set) => {
    try {
      localStorage.setItem(collapsedKey, JSON.stringify(Array.from(set)));
    } catch (_) {
      // ignore storage quota errors
    }
  };
  const collapsedSet = loadCollapsed();

  const makeCollapseBtn = (cardEl, blockId) => {
    const isCollapsed = collapsedSet.has(blockId);
    if (isCollapsed) cardEl.classList.add("collapsed");
    const btn = makeIconBtn("chevronDown", "", "icon-btn icon-only collapse-btn", () => {
      const nowCollapsed = cardEl.classList.toggle("collapsed");
      if (nowCollapsed) {
        collapsedSet.add(blockId);
      } else {
        collapsedSet.delete(blockId);
        // Re-measure textareas when expanding so auto-height is accurate.
        requestAnimationFrame(() => {
          for (const ta of cardEl.querySelectorAll(".block-textarea")) {
            autoSize(ta);
          }
          for (const mta of cardEl.querySelectorAll(".meta-small-ta")) {
            mta.style.height = "auto";
            mta.style.height = `${Math.max(32, mta.scrollHeight)}px`;
          }
        });
      }
      btn.title = nowCollapsed ? "Expand block" : "Collapse block";
      btn.setAttribute("aria-expanded", String(!nowCollapsed));
      saveCollapsed(collapsedSet);
    }, 14);
    btn.title = isCollapsed ? "Expand block" : "Collapse block";
    btn.setAttribute("aria-label", "Toggle block visibility");
    btn.setAttribute("aria-expanded", String(!isCollapsed));
    return btn;
  };

  // Persistent pinned [0] Paper Metadata block (undeletable, always first).
  const metaCard = document.createElement("div");
  metaCard.className = "block-card metadata-card";
  metaCard.dataset.blockId = "__metadata__";

  const metaHeader = document.createElement("div");
  metaHeader.className = "block-card-header";
  metaHeader.innerHTML = `
    <span class="block-index">[0]</span>
    <span style="flex:1;font-size:13px;font-weight:600;">Paper Title &amp; Metadata</span>
    <span class="status-pill pill-edit">PINNED</span>
  `;
  metaHeader.insertBefore(makeCollapseBtn(metaCard, "__metadata__"), metaHeader.firstChild);

  // Normalize legacy single-author metadata into the authors array cleanly.
  if (!Array.isArray(state.metadata.authors) || state.metadata.authors.length === 0) {
    state.metadata.authors = [
      {
        name: state.metadata.author || "",
        affiliations: [],
        emails: state.metadata.email ? [state.metadata.email] : [],
      },
    ];
  }

  const metaFields = document.createElement("div");
  metaFields.className = "metadata-fields";
  metaFields.innerHTML = `
    <div class="metadata-row metadata-title-row">
      <label class="metadata-field" style="flex:3">
        <span>Title</span>
        <input id="meta-title-input" type="text" placeholder="Enter paper title..." />
      </label>
      <label class="metadata-field" style="flex:1">
        <span>Date</span>
        <input id="meta-date-input" type="text" placeholder="blank = today" />
      </label>
    </div>
    <div class="authors-section-header">
      <span class="table-opt-label">Authors, Affiliations &amp; Emails</span>
      <button type="button" id="btn-add-author" class="small-btn">+ Add Author</button>
    </div>
    <div id="authors-list" class="authors-list"></div>
  `;

  const titleIn = metaFields.querySelector("#meta-title-input");
  const dateIn = metaFields.querySelector("#meta-date-input");
  const authorsListEl = metaFields.querySelector("#authors-list");
  const addAuthorBtn = metaFields.querySelector("#btn-add-author");
  titleIn.value = state.metadata.title || "";
  dateIn.value = state.metadata.date || "";

  const syncLegacyMetaFields = () => {
    const first = state.metadata.authors[0];
    state.metadata.author = first?.name || "";
    state.metadata.email = first?.emails?.[0] || "";
  };

  const onMetaInput = () => {
    state.metadata.title = titleIn.value;
    state.metadata.date = dateIn.value;
    syncLegacyMetaFields();
    scheduleHistory("Edit metadata");
    scheduleSaveAndDiff();
  };

  const renderAuthors = () => {
    authorsListEl.innerHTML = "";
    state.metadata.authors.forEach((entry, aIdx) => {
      const row = document.createElement("div");
      row.className = "author-card";

      const topRow = document.createElement("div");
      topRow.className = "author-card-top";
      const numTag = document.createElement("span");
      numTag.className = "block-index";
      numTag.textContent = `#${aIdx + 1}`;
      const nameIn = document.createElement("input");
      nameIn.type = "text";
      nameIn.placeholder = "Author full name";
      nameIn.value = entry.name || "";
      nameIn.addEventListener("input", () => {
        entry.name = nameIn.value;
        onMetaInput();
      });
      const rmBtn = makeBtn("×", "icon-btn danger", () => {
        if (state.metadata.authors.length <= 1) {
          entry.name = "";
          entry.affiliations = [];
          entry.emails = [];
        } else {
          state.metadata.authors.splice(aIdx, 1);
        }
        renderAuthors();
        onMetaInput();
      });
      rmBtn.title = "Remove author";
      topRow.append(numTag, nameIn, rmBtn);

      const detailsRow = document.createElement("div");
      detailsRow.className = "author-details-row";

      const autoSizeMeta = (el) => {
        el.style.height = "auto";
        el.style.height = `${Math.max(32, el.scrollHeight)}px`;
      };

      const affLbl = document.createElement("label");
      affLbl.className = "metadata-field";
      const affSp = document.createElement("span");
      affSp.textContent = "Affiliations (one per line)";
      const affTa = document.createElement("textarea");
      affTa.className = "meta-small-ta";
      affTa.rows = 1;
      affTa.placeholder = "University / Lab, City, Country";
      affTa.value = (entry.affiliations || []).join("\n");
      affTa.addEventListener("input", () => {
        entry.affiliations = affTa.value
          .split(/\r?\n/)
          .map((s) => s.trim())
          .filter(Boolean);
        autoSizeMeta(affTa);
        onMetaInput();
      });
      affLbl.append(affSp, affTa);

      const emLbl = document.createElement("label");
      emLbl.className = "metadata-field";
      const emSp = document.createElement("span");
      emSp.textContent = "Emails (one per line)";
      const emTa = document.createElement("textarea");
      emTa.className = "meta-small-ta";
      emTa.rows = 1;
      emTa.placeholder = "author@university.edu";
      emTa.value = (entry.emails || []).join("\n");
      emTa.addEventListener("input", () => {
        entry.emails = emTa.value
          .split(/\r?\n/)
          .map((s) => s.trim())
          .filter(Boolean);
        autoSizeMeta(emTa);
        onMetaInput();
      });
      emLbl.append(emSp, emTa);

      detailsRow.append(affLbl, emLbl);
      row.append(topRow, detailsRow);
      authorsListEl.appendChild(row);
      requestAnimationFrame(() => {
        autoSizeMeta(affTa);
        autoSizeMeta(emTa);
      });
    });
  };

  addAuthorBtn.addEventListener("click", () => {
    state.metadata.authors.push({ name: "", affiliations: [], emails: [] });
    renderAuthors();
    onMetaInput();
  });

  renderAuthors();
  titleIn.addEventListener("input", onMetaInput);
  dateIn.addEventListener("input", onMetaInput);

  metaCard.append(metaHeader, metaFields);
  els.editorBody.appendChild(metaCard);

  state.blocks.forEach((block, idx) => {
    const card = document.createElement("div");
    card.className = "block-card";
    card.dataset.blockId = block.id;

    const header = document.createElement("div");
    header.className = "block-card-header";

    const indexTag = document.createElement("span");
    indexTag.className = "block-index";
    indexTag.textContent = `[${idx + 1}]`;

    const titleInput = document.createElement("input");
    titleInput.type = "text";
    titleInput.className = "block-title-input";
    titleInput.value = block.title;
    titleInput.placeholder = "Block core idea...";
    titleInput.addEventListener("input", () => {
      block.title = titleInput.value;
      scheduleHistory("Edit block title");
      scheduleSaveAndDiff();
    });

    const controls = document.createElement("div");
    controls.className = "block-controls";

    const figBtn = makeIconBtn("image", "Fig", "icon-btn", () => {
      state.pendingFigureBlockId = block.id;
      els.figureInput.value = "";
      els.figureInput.click();
    });
    figBtn.title = "Import figure into this block";

    const tblBtn = makeIconBtn("table", "Tbl", "icon-btn", () => {
      state.pendingTableBlockId = block.id;
      if (els.tableInput) {
        els.tableInput.value = "";
        els.tableInput.click();
      }
    });
    tblBtn.title = "Import CSV / TSV / XLSX table into this block";

    const textarea = document.createElement("textarea");
    textarea.className = "block-textarea";
    textarea.spellcheck = state.spellcheck;
    textarea.value = block.content;
    textarea.placeholder = "Write Markdown, $LaTeX$ math, $$equations$$, or ```code```...";

    const doSplitAtCursor = () => {
      const parts = splitBlockAtCursor(textarea.value, textarea.selectionStart);
      if (!parts) {
        showToast("Place cursor between text to split block", false, "warning");
        return;
      }
      const [left, right] = parts;
      const baseTitle = block.title;
      const newBlock = {
        id: newBlockId(),
        title: makeSlicedTitle(baseTitle, 1, 2),
        content: right,
      };
      block.title = makeSlicedTitle(baseTitle, 0, 2);
      block.content = left;
      state.blocks.splice(idx + 1, 0, newBlock);
      renderEditor();
      updateTotalWordCount();
      commitHistory("Split block");
      scheduleSaveAndDiff(0);
      showToast("Split into 2 blocks");
      const nextCard = els.editorBody.querySelector(
        `.block-card[data-block-id="${newBlock.id}"] textarea`
      );
      if (nextCard) {
        nextCard.focus();
        nextCard.setSelectionRange(0, 0);
      }
    };

    const splitBtn = makeIconBtn("scissors", "Split", "icon-btn", doSplitAtCursor);
    splitBtn.title = "Split block at cursor (Ctrl+Shift+Enter)";

    const sliceBtn = makeIconBtn("rows", "Slice", "icon-btn", () => {
      const chunks = splitBlockIntoParagraphs(block.content);
      if (chunks.length < 2) {
        showToast("No blank-line paragraph breaks to slice", false, "warning");
        return;
      }
      const baseTitle = block.title;
      const newBlocks = chunks.map((chunk, i) => ({
        id: i === 0 ? block.id : newBlockId(),
        title: makeSlicedTitle(baseTitle, i, chunks.length),
        content: chunk,
      }));
      state.blocks.splice(idx, 1, ...newBlocks);
      renderEditor();
      updateTotalWordCount();
      commitHistory(`Slice into ${chunks.length}`);
      scheduleSaveAndDiff(0);
      showToast(`Sliced into ${chunks.length} blocks`);
    });
    sliceBtn.title = "Slice block into paragraph blocks on blank lines";
    sliceBtn.disabled = splitBlockIntoParagraphs(block.content).length < 2;

    const mergeUpBtn = makeIconBtn("merge", "Merge↑", "icon-btn", () => {
      if (idx === 0) return;
      const prev = state.blocks[idx - 1];
      const joined = [prev.content.trimEnd(), block.content.trimStart()]
        .filter((part) => part.length > 0)
        .join("\n\n");
      prev.content = joined;
      state.blocks.splice(idx, 1);
      renderEditor();
      updateTotalWordCount();
      commitHistory("Merge blocks");
      scheduleSaveAndDiff(0);
      showToast("Merged with previous block");
    });
    mergeUpBtn.title = "Merge this block into the block above";
    mergeUpBtn.disabled = idx === 0;

    const upBtn = makeIconBtn("arrowUp", "", "icon-btn icon-only", () => {
      if (idx === 0) return;
      const [moved] = state.blocks.splice(idx, 1);
      state.blocks.splice(idx - 1, 0, moved);
      renderEditor();
      commitHistory("Move block up");
      scheduleSaveAndDiff(0);
    });
    upBtn.title = "Move block up";
    upBtn.setAttribute("aria-label", "Move block up");
    upBtn.disabled = idx === 0;

    const downBtn = makeIconBtn("arrowDown", "", "icon-btn icon-only", () => {
      if (idx === state.blocks.length - 1) return;
      const [moved] = state.blocks.splice(idx, 1);
      state.blocks.splice(idx + 1, 0, moved);
      renderEditor();
      commitHistory("Move block down");
      scheduleSaveAndDiff(0);
    });
    downBtn.title = "Move block down";
    downBtn.setAttribute("aria-label", "Move block down");
    downBtn.disabled = idx === state.blocks.length - 1;

    const delBtn = makeIconBtn("x", "", "icon-btn icon-only danger", () => {
      state.blocks.splice(idx, 1);
      renderEditor();
      commitHistory("Delete block");
      scheduleSaveAndDiff(0);
    });
    delBtn.title = "Delete block";
    delBtn.setAttribute("aria-label", "Delete block");

    const wcTag = document.createElement("span");
    wcTag.className = "block-word-count";
    wcTag.textContent = `${countWords(block.content)}w`;
    wcTag.title = "Words in this block";

    controls.append(
      wcTag,
      figBtn,
      tblBtn,
      splitBtn,
      sliceBtn,
      mergeUpBtn,
      upBtn,
      downBtn,
      delBtn
    );
    header.append(makeCollapseBtn(card, block.id), indexTag, titleInput, controls);

    textarea.addEventListener("input", () => {
      block.content = textarea.value;
      wcTag.textContent = `${countWords(block.content)}w`;
      sliceBtn.disabled = splitBlockIntoParagraphs(block.content).length < 2;
      updateTotalWordCount();
      autoSize(textarea);
      scheduleHistory("Edit text");
      scheduleSaveAndDiff();
    });
    textarea.addEventListener("keydown", (e) => {
      if ((e.ctrlKey || e.metaKey) && e.shiftKey && e.key === "Enter") {
        e.preventDefault();
        doSplitAtCursor();
      }
    });

    const insertSnippetAtCursor = (snippet, label = "Insert", padBlocks = false) => {
      const start = textarea.selectionStart ?? textarea.value.length;
      const end = textarea.selectionEnd ?? start;
      const before = textarea.value.slice(0, start);
      const after = textarea.value.slice(end);
      let insertion = snippet;
      if (padBlocks) {
        const prefix = before.length && !before.endsWith("\n\n")
          ? (before.endsWith("\n") ? "\n" : "\n\n")
          : "";
        const suffix = after.length && !after.startsWith("\n\n")
          ? (after.startsWith("\n") ? "\n" : "\n\n")
          : "";
        insertion = `${prefix}${snippet}${suffix}`;
      }
      const nextValue = `${before}${insertion}${after}`;
      textarea.value = nextValue;
      block.content = nextValue;
      const nextCursor = before.length + insertion.length;
      textarea.setSelectionRange(nextCursor, nextCursor);
      wcTag.textContent = `${countWords(block.content)}w`;
      sliceBtn.disabled = splitBlockIntoParagraphs(block.content).length < 2;
      updateTotalWordCount();
      autoSize(textarea);
      commitHistory(label);
      scheduleSaveAndDiff(0);
    };

    const handleImageTransfer = async (file) => {
      try {
        const res = await api.uploadFigure(file, state.projectId);
        insertSnippetAtCursor(res.markdown_snippet, "Insert figure", true);
        showToast(`Imported ${res.relative_path}`);
      } catch (err) {
        showToast(err.message, true);
      }
    };

    textarea.addEventListener("paste", (e) => {
      // Check tabular text BEFORE image: Excel/Sheets copy both text/plain TSV
      // AND a bitmap screenshot (image/png) onto the clipboard.
      const plain = e.clipboardData?.getData("text/plain") || "";
      const mdTable = parseTsvToMarkdownTable(plain);
      if (mdTable) {
        e.preventDefault();
        insertSnippetAtCursor(mdTable, "Paste table", true);
        showToast("Converted spreadsheet cells to Markdown table");
        return;
      }
      const imgFile = extractImageFileFromDataTransfer(e.clipboardData);
      if (imgFile) {
        e.preventDefault();
        handleImageTransfer(imgFile);
      }
    });

    card.addEventListener("dragover", (e) => {
      if (!e.dataTransfer?.types?.includes("Files")) return;
      e.preventDefault();
      card.classList.add("drag-over");
    });

    card.addEventListener("dragleave", (e) => {
      if (e.relatedTarget && card.contains(e.relatedTarget)) return;
      card.classList.remove("drag-over");
    });

    card.addEventListener("drop", (e) => {
      card.classList.remove("drag-over");
      const tableFile = extractTableFileFromDataTransfer(e.dataTransfer);
      if (tableFile) {
        e.preventDefault();
        openTableImportModal({
          file: tableFile,
          openModal,
          closeModal,
          parseTableFn: api.parseTable,
          showToast,
          onInsert: (snippet) =>
            insertSnippetAtCursor(snippet, "Import table", true),
        });
        return;
      }
      const imgFile = extractImageFileFromDataTransfer(e.dataTransfer);
      if (!imgFile) return;
      e.preventDefault();
      handleImageTransfer(imgFile);
    });

    card.append(header, textarea);
    els.editorBody.appendChild(card);
    // Size AFTER attaching to DOM so scrollHeight reflects actual rendered width.
    autoSize(textarea);
  });

  // Persistent pinned [R] References (BibTeX) block at the bottom (undeletable).
  const refCard = document.createElement("div");
  refCard.className = "block-card references-editor-card";
  refCard.dataset.blockId = "__references__";

  const refHeader = document.createElement("div");
  refHeader.className = "block-card-header";
  const refCountBadge = document.createElement("span");
  refCountBadge.className = "block-word-count";
  refCountBadge.textContent = `${state.bibEntries.length} refs`;
  refHeader.innerHTML = `
    <span class="block-index">[R]</span>
    <span style="flex:1;font-size:13px;font-weight:600;">References (BibTeX) &mdash; cite with <code>@key</code></span>
    <span class="status-pill pill-legacy">PINNED</span>
  `;
  refHeader.insertBefore(makeCollapseBtn(refCard, "__references__"), refHeader.firstChild);
  refHeader.insertBefore(refCountBadge, refHeader.lastElementChild);

  const refTextarea = document.createElement("textarea");
  refTextarea.id = "references-bib-input";
  refTextarea.className = "block-textarea";
  refTextarea.spellcheck = false;
  refTextarea.value = state.referencesBib || "";
  refTextarea.placeholder =
    "@inproceedings{lin2020,\n  author = {Lin, Jieyu and others},\n  title = {On the Robustness of Cooperative Multi-Agent RL},\n  booktitle = {NeurIPS},\n  year = {2020}\n}";
  refTextarea.addEventListener("input", () => {
    state.referencesBib = refTextarea.value;
    state.bibEntries = parseBibtexClient(state.referencesBib);
    refCountBadge.textContent = `${state.bibEntries.length} ${state.bibEntries.length === 1 ? "ref" : "refs"}`;
    autoSize(refTextarea);
    scheduleHistory("Edit references");
    scheduleSaveAndDiff();
  });

  refCard.append(refHeader, refTextarea);
  els.editorBody.appendChild(refCard);
  autoSize(refTextarea);

  updateTotalWordCount();
}

function autoSize(textarea) {
  textarea.style.height = "auto";
  textarea.style.height = `${Math.max(76, textarea.scrollHeight)}px`;
}

function autoSizeAll() {
  for (const textarea of els.editorBody.querySelectorAll(".block-textarea")) {
    autoSize(textarea);
  }
}

function applyTheme(theme) {
  state.theme = theme === "dark" ? "dark" : "light";
  document.documentElement.setAttribute("data-theme", state.theme);
  localStorage.setItem("markdiff_theme", state.theme);
  els.btnTheme.textContent = state.theme === "dark" ? "Light" : "Dark";
  els.btnTheme.classList.toggle("mb-active", state.theme === "dark");
}

function clampFontSize(size) {
  return Math.min(28, Math.max(10, size));
}

function applyEditorFontSize(size) {
  state.editorFontSize = clampFontSize(size);
  document.documentElement.style.setProperty(
    "--editor-font-size",
    `${state.editorFontSize}px`
  );
  els.editorFontLabel.textContent = `${state.editorFontSize}px`;
  localStorage.setItem("markdiff_editor_font_size", String(state.editorFontSize));
  autoSizeAll();
}

function applyPreviewFontSize(size) {
  state.previewFontSize = clampFontSize(size);
  document.documentElement.style.setProperty(
    "--preview-font-size",
    `${state.previewFontSize}px`
  );
  els.previewFontLabel.textContent = `${state.previewFontSize}px`;
  localStorage.setItem("markdiff_preview_font_size", String(state.previewFontSize));
}

function scheduleSaveAndDiff(delayMs = state.autosaveDelayMs) {
  setDirty(true);
  state.savePending = true;
  clearTimeout(state.saveTimer);
  state.saveTimer = setTimeout(() => {
    persistAndRefreshDiff();
  }, delayMs);
}

async function persistAndRefreshDiff() {
  if (!state.filename) return;
  try {
    const saved = await api.saveFile(
      state.filename,
      state.blocks,
      null,
      state.projectId,
      state.metadata,
      state.referencesBib
    );
    state.savePending = false;
    state.saveFailed = false;
    setDirty(saved.dirty);
    await refreshDiff();
  } catch (err) {
    state.savePending = false;
    state.saveFailed = true;
    showError(err, "Auto-Save Failed");
  }
}

async function refreshHistory() {
  if (!state.filename) return;
  state.history = await api.getHistory(state.filename, state.projectId);
  els.baselineSelect.innerHTML = `<option value="">HEAD (latest commit)</option>`;
  for (const commit of state.history) {
    const opt = document.createElement("option");
    opt.value = commit.short_hash;
    opt.textContent = `${commit.short_hash} — ${commit.message}`;
    if (state.baseline === commit.short_hash) opt.selected = true;
    els.baselineSelect.appendChild(opt);
  }
}

async function refreshDiff() {
  if (!state.filename) return;
  const diff = await api.getDiff(state.filename, state.baseline, state.projectId);
  const figuresBase = state.projectId
    ? `/project-figures/${encodeURIComponent(state.projectId)}/`
    : "/figures/";
  renderPreviewBlocks(
    els.previewBody,
    diff.blocks,
    figuresBase,
    state.metadata,
    state.bibEntries
  );

  // Reflect block diff status color on editor left border.
  const statusById = new Map(diff.blocks.map((b) => [b.id, b.status]));
  for (const card of els.editorBody.querySelectorAll(".block-card")) {
    card.classList.remove("status-legacy", "status-add", "status-edit");
    const st = statusById.get(card.dataset.blockId);
    if (st && st !== "delete") card.classList.add(`status-${st}`);
  }

  const s = diff.summary || {};
  els.diffSummary.textContent = `L:${s.legacy || 0} +${s.add || 0} ~${s.edit || 0} -${s.delete || 0}`;
  const baselineText = diff.baseline_commit
    ? `vs ${diff.baseline_commit}: ${diff.baseline_message || ""}`
    : "Uncommitted draft (no commits)";
  els.baselineBadge.textContent = baselineText;
  els.baselineBadge.title = baselineText;
}

function updateActiveBadge() {
  if (!state.filename) {
    els.activeFilename.textContent = "—";
    return;
  }
  if (state.projectId) {
    const br = state.branch ? ` [${state.branch}]` : "";
    els.activeFilename.textContent = `${state.projectId}${br}`;
  } else {
    els.activeFilename.textContent = state.filename;
  }
}

async function openDocument(filename, projectId = null) {
  const doc = await api.loadFile(filename, projectId);
  state.projectId = doc.project_id || projectId || null;
  state.branch = doc.branch || null;
  state.filename = doc.filename;
  state.metadata = {
    title: doc.metadata?.title || "",
    author: doc.metadata?.author || "",
    email: doc.metadata?.email || "",
    date: doc.metadata?.date || "",
    authors: Array.isArray(doc.metadata?.authors) ? doc.metadata.authors : [],
  };
  state.referencesBib = doc.references_bib || "";
  state.bibEntries = parseBibtexClient(state.referencesBib);
  state.blocks = doc.blocks;
  state.baseline = "";
  clearTimeout(historyTimer);
  historyTimer = null;
  editHistory.reset(captureSnapshot(), "Initial");
  updateUndoRedoButtons();
  setDirty(doc.dirty);
  updateActiveBadge();
  renderEditor();
  await refreshHistory();
  await refreshDiff();
}

function downloadBlob(blob, filename) {
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

/* ---- Menubar Handlers ---- */

els.btnNew.addEventListener("click", () => {
  const wrap = document.createElement("div");
  wrap.className = "form-field";
  wrap.innerHTML = `
    <label for="new-fname">Draft Repository Name</label>
    <input id="new-fname" type="text" placeholder="neurips_2026" />
    <p class="settings-hint">Creates an isolated folder with its own <code>.git/</code>, <code>figures/</code>, <code>templates/</code>, and 1 <code>.md</code> draft.</p>
    <label for="new-title">First Block Title (Core Idea)</label>
    <input id="new-title" type="text" value="Abstract" />
  `;
  const cancel = makeBtn("Cancel", "mb-btn", closeModal);
  const create = makeBtn("Create Repo", "mb-btn mb-primary", async () => {
    const name = wrap.querySelector("#new-fname").value.trim();
    const title = wrap.querySelector("#new-title").value.trim() || "Abstract";
    if (!name) return showToast("Enter a draft name.", true);
    try {
      const doc = await api.createProject(name, title, "");
      closeModal();
      await openDocument(doc.filename, doc.project_id);
      showToast(`Created repo ${doc.project_id}/`);
    } catch (err) {
      showToast(err.message, true);
    }
  });
  openModal("Create New Draft Repo", [wrap], [cancel, create]);
});

els.btnOpen.addEventListener("click", async () => {
  try {
    const [projects, legacyFiles] = await Promise.all([
      api.listProjects(),
      api.listFiles(),
    ]);
    if (!projects.length && !legacyFiles.length) {
      return showToast("No drafts found yet. Click New to create one.");
    }
    const nodes = [];
    if (projects.length) {
      const h = document.createElement("p");
      h.className = "settings-hint";
      h.innerHTML = "<strong>Draft Repositories (isolated Git repos)</strong>";
      nodes.push(h);
      for (const proj of projects) {
        const row = document.createElement("div");
        row.className = "list-item";
        const left = document.createElement("div");
        const branchTag = proj.branch ? ` [${proj.branch}]` : "";
        const dirtyTag = proj.dirty ? " · uncommitted" : " · clean";
        const lastMsg = proj.last_commit_message
          ? `${proj.head_commit} — ${proj.last_commit_message}`
          : "no commits yet";
        left.innerHTML = `<div><strong style="font-family:var(--mono)">${proj.id}</strong><span class="commit-meta">${branchTag}${dirtyTag}</span></div><div class="commit-meta">${lastMsg}</div>`;
        const actions = document.createElement("div");
        actions.className = "list-item-actions";
        const openBtn = makeBtn("Open", "small-btn", async () => {
          closeModal();
          await openDocument(proj.filename, proj.id);
        });
        const renameBtn = makeBtn("Rename", "small-btn", () => {
          const rWrap = document.createElement("div");
          rWrap.className = "form-field";
          rWrap.innerHTML = `
            <label for="rename-proj-input">New Project Name</label>
            <input id="rename-proj-input" type="text" value="" />
          `;
          const rInput = rWrap.querySelector("#rename-proj-input");
          rInput.value = proj.id;
          const doRename = makeBtn("Rename", "mb-btn mb-primary", async () => {
            const newName = rInput.value.trim();
            if (!newName) return showToast("Enter a project name.", true);
            try {
              const updated = await api.renameProject(proj.id, newName);
              closeModal();
              if (state.projectId === proj.id) {
                await openDocument(updated.filename, updated.id);
              }
              showToast(`Renamed project to ${updated.id}`);
            } catch (err) {
              showToast(err.message, true);
            }
          });
          openModal("Rename Project", [rWrap], [makeBtn("Cancel", "mb-btn", closeModal), doRename]);
          setTimeout(() => rInput.focus(), 0);
        });
        const delBtn = makeBtn("Delete", "small-btn danger-text", () => {
          const p = document.createElement("p");
          p.textContent = `Delete the entire "${proj.id}/" draft repository (including its .git, figures, and references)?`;
          const doDel = makeBtn("Delete", "mb-btn mb-danger", async () => {
            try {
              await api.deleteFile(proj.filename, proj.id);
              closeModal();
              showToast(`Deleted project ${proj.id}`);
              if (state.projectId === proj.id) {
                const remaining = await api.listProjects();
                if (remaining.length) {
                  await openDocument(remaining[0].filename, remaining[0].id);
                } else {
                  const files = await api.listFiles();
                  if (files.length) await openDocument(files[0], null);
                }
              }
            } catch (err) {
              showToast(err.message, true);
            }
          });
          openModal("Delete Project", [p], [makeBtn("Cancel", "mb-btn", closeModal), doDel]);
        });
        actions.append(openBtn, renameBtn, delBtn);
        row.append(left, actions);
        nodes.push(row);
      }
    }
    if (legacyFiles.length) {
      const h = document.createElement("p");
      h.className = "settings-hint";
      h.innerHTML = "<strong>Legacy Flat Drafts (papers/)</strong>";
      nodes.push(h);
      for (const fname of legacyFiles) {
        const row = document.createElement("div");
        row.className = "list-item";
        const label = document.createElement("span");
        label.textContent = fname;
        label.style.fontFamily = "var(--mono)";
        const openBtn = makeBtn("Open", "small-btn", async () => {
          closeModal();
          await openDocument(fname, null);
        });
        row.append(label, openBtn);
        nodes.push(row);
      }
    }
    openModal("Open Draft", nodes, [makeBtn("Close", "mb-btn", closeModal)]);
  } catch (err) {
    showToast(err.message, true);
  }
});

els.btnSaveAs.addEventListener("click", () => {
  if (!state.filename) return;
  const labelText = state.projectId
    ? "Clone to New Draft Repo Name"
    : "Save Copy As (.md)";
  const defaultVal = state.projectId
    ? `${state.projectId}_copy`
    : state.filename.replace(/\.md$/i, "_copy.md");
  const wrap = document.createElement("div");
  wrap.className = "form-field";
  wrap.innerHTML = `
    <label for="save-as-name">${labelText}</label>
    <input id="save-as-name" type="text" value="${defaultVal}" />
  `;
  const save = makeBtn("Save As", "mb-btn mb-primary", async () => {
    const target = wrap.querySelector("#save-as-name").value.trim();
    if (!target) return showToast("Enter a name.", true);
    try {
      const doc = await api.saveFile(state.filename, state.blocks, target, state.projectId);
      closeModal();
      await openDocument(doc.filename, doc.project_id || null);
      showToast(`Saved as ${doc.project_id || doc.filename}`);
    } catch (err) {
      showToast(err.message, true);
    }
  });
  openModal("Save File As", [wrap], [makeBtn("Cancel", "mb-btn", closeModal), save]);
});

els.btnDelete.addEventListener("click", () => {
  if (!state.filename) return;
  const msg = document.createElement("p");
  msg.textContent = state.projectId
    ? `Delete the entire "${state.projectId}/" draft repository (including its .git, figures, and templates) from disk?`
    : `Delete "${state.filename}" and its sidecar block manifest from disk? Previously committed versions remain recoverable via Git.`;
  const confirmBtn = makeBtn("Delete", "mb-btn mb-danger", async () => {
    try {
      const deletedLabel = state.projectId || state.filename;
      await api.deleteFile(state.filename, state.projectId);
      closeModal();
      const [remainingProjects, remainingFiles] = await Promise.all([
        api.listProjects(),
        api.listFiles(),
      ]);
      if (remainingProjects.length) {
        await openDocument(remainingProjects[0].filename, remainingProjects[0].id);
      } else if (remainingFiles.length) {
        await openDocument(remainingFiles[0], null);
      } else {
        state.projectId = null;
        state.branch = null;
        state.filename = null;
        state.blocks = [];
        updateActiveBadge();
        renderEditor();
        els.previewBody.innerHTML = "";
      }
      showToast(`Deleted ${deletedLabel}`);
    } catch (err) {
      showToast(err.message, true);
    }
  });
  openModal("Confirm Delete", [msg], [makeBtn("Cancel", "mb-btn", closeModal), confirmBtn]);
});

els.btnCommit.addEventListener("click", () => {
  if (!state.filename) return;
  const wrap = document.createElement("div");
  wrap.className = "form-field";
  wrap.innerHTML = `
    <label for="commit-msg">Commit Message</label>
    <input id="commit-msg" type="text" placeholder="Refine problem formulation & notation" />
  `;
  const commit = makeBtn("Commit Version", "mb-btn mb-primary", async () => {
    const message = wrap.querySelector("#commit-msg").value.trim();
    if (!message) return showToast("Commit message is required.", true);
    try {
      const info = await api.commitFile(
        state.filename,
        message,
        state.blocks,
        state.projectId,
        state.metadata,
        state.referencesBib
      );
      state.baseline = "";
      setDirty(false);
      closeModal();
      await refreshHistory();
      await refreshDiff();
      showToast(`Committed ${info.short_hash}`);
    } catch (err) {
      showToast(err.message, true);
    }
  });
  openModal("Commit New Version", [wrap], [makeBtn("Cancel", "mb-btn", closeModal), commit]);
});

els.btnRevert.addEventListener("click", async () => {
  if (!state.filename) return;
  await refreshHistory();
  if (!state.history.length) {
    return showToast("No committed versions exist yet.");
  }
  const rows = state.history.map((c) => {
    const row = document.createElement("div");
    row.className = "list-item";
    const left = document.createElement("div");
    left.innerHTML = `<div><strong>${c.message}</strong></div><div class="commit-meta">${c.short_hash} · ${c.date} · ${c.author}</div>`;
    const actions = document.createElement("div");
    actions.style.display = "flex";
    actions.style.gap = "6px";

    const diffBtn = makeBtn("Diff", "small-btn", async () => {
      state.baseline = c.short_hash;
      els.baselineSelect.value = c.short_hash;
      closeModal();
      await refreshDiff();
    });
    const revBtn = makeBtn("Revert", "small-btn", async () => {
      try {
        const doc = await api.revertFile(state.filename, c.hash, state.projectId);
        state.metadata = {
          title: doc.metadata?.title || "",
          author: doc.metadata?.author || "",
          email: doc.metadata?.email || "",
          date: doc.metadata?.date || "",
        };
        state.blocks = doc.blocks;
        state.baseline = "";
        setDirty(doc.dirty);
        renderEditor();
        closeModal();
        await refreshHistory();
        await refreshDiff();
        showToast(`Reverted to ${c.short_hash}`);
      } catch (err) {
        showToast(err.message, true);
      }
    });
    actions.append(diffBtn, revBtn);
    row.append(left, actions);
    return row;
  });
  openModal("Version History & Revert", rows, [makeBtn("Close", "mb-btn", closeModal)]);
});

els.btnLayout.addEventListener("click", () => {
  state.layout = state.layout === "horizontal" ? "vertical" : "horizontal";
  els.workspace.classList.toggle("layout-horizontal", state.layout === "horizontal");
  els.workspace.classList.toggle("layout-vertical", state.layout === "vertical");
  els.btnLayout.textContent = state.layout === "horizontal" ? "View: R/L" : "View: U/D";
  requestAnimationFrame(autoSizeAll);
});

els.btnSync.addEventListener("click", () => {
  const on = scrollSync.toggle();
  els.btnSync.textContent = on ? "Sync: ON" : "Sync: OFF";
  els.btnSync.classList.toggle("mb-active", on);
});

els.btnTheme.addEventListener("click", () => {
  applyTheme(state.theme === "dark" ? "light" : "dark");
});

els.btnEditorFontDec.addEventListener("click", () => {
  applyEditorFontSize(state.editorFontSize - 1);
});

els.btnEditorFontInc.addEventListener("click", () => {
  applyEditorFontSize(state.editorFontSize + 1);
});

els.btnPreviewFontDec.addEventListener("click", () => {
  applyPreviewFontSize(state.previewFontSize - 1);
});

els.btnPreviewFontInc.addEventListener("click", () => {
  applyPreviewFontSize(state.previewFontSize + 1);
});

window.addEventListener("resize", () => {
  requestAnimationFrame(autoSizeAll);
});

els.btnTex.addEventListener("click", async () => {
  if (!state.filename) return;
  try {
    const res = await api.exportLatex(
      state.filename,
      state.blocks,
      state.projectId,
      state.metadata,
      state.referencesBib
    );
    downloadBlob(new Blob([res.tex_source], { type: "text/x-tex" }), res.filename);
    showToast(`Exported ${res.filename}`);
  } catch (err) {
    showToast(err.message, true);
  }
});

els.btnPdf.addEventListener("click", async () => {
  if (!state.filename) return;
  showToast("Compiling PDF via pdflatex...");
  try {
    const blob = await api.exportPdf(
      state.filename,
      state.blocks,
      state.projectId,
      state.metadata,
      state.referencesBib
    );
    const pdfName = state.filename.replace(/\.md$/i, ".pdf");
    downloadBlob(blob, pdfName);
    showToast(`Exported ${pdfName}`);
  } catch (err) {
    showError(err, "PDF Export Failed");
  }
});

els.btnLatexHelp.addEventListener("click", () => {
  openLatexCheatSheet({
    openModal,
    makeBtn,
    closeModal,
    getLastFocusedTextarea: () => lastFocusedTextarea,
    showToast,
  });
});

els.btnTemplates.addEventListener("click", async () => {
  try {
    const wrap = document.createElement("div");
    wrap.className = "form-field";
    wrap.innerHTML = `
      <p class="settings-hint">Global templates live in <code>templates/</code> and are shared across all drafts. Select your active <strong>Main Template</strong> and <strong>Bibliography Style</strong> in <strong>Settings</strong>.</p>
      <div class="template-dropzone" id="template-dropzone" tabindex="0">
        Drop <code>.sty</code>, <code>.cls</code>, <code>.bst</code> files here, or click to select
        <input type="file" id="template-file-input" accept=".sty,.cls,.bst,.def,.clo,.bbx,.cbx" hidden />
      </div>
      <div id="template-upload-form" class="template-meta-form hidden"></div>
      <div class="template-list" id="template-list"></div>
    `;

    const dropzone = wrap.querySelector("#template-dropzone");
    const tplInput = wrap.querySelector("#template-file-input");
    const uploadForm = wrap.querySelector("#template-upload-form");
    const tplList = wrap.querySelector("#template-list");

    const openUploadMetaForm = (file) => {
      const isBst = file.name.toLowerCase().endsWith(".bst");
      const stemDefault = file.name.replace(/\.[^.]+$/, "").replace(/[_-]+/g, " ");
      uploadForm.classList.remove("hidden");
      uploadForm.innerHTML = `
        <div class="settings-row">
          <div class="form-field">
            <label>Display Name</label>
            <input id="tpl-up-name" type="text" placeholder="e.g. IJCAI 2027" />
          </div>
          <div class="form-field">
            <label>Type</label>
            <select id="tpl-up-type">
              <option value="main">main (.cls / .sty)</option>
              <option value="bib">bib (.bst)</option>
            </select>
          </div>
        </div>
        <div class="form-field">
          <label>Class / Package Options (optional)</label>
          <input id="tpl-up-opts" type="text" placeholder="e.g. conference, sigconf (leave blank if none)" />
        </div>
        <div class="form-field">
          <label>Custom Preamble (optional — e.g. \\pdfpagewidth, \\usepackage{times}, \\linenumbers, \\pdfinfo)</label>
          <textarea id="tpl-up-preamble" rows="4" style="font-family:var(--mono);font-size:11.5px" placeholder="\\pdfpagewidth=8.5in&#10;\\pdfpageheight=11in&#10;\\usepackage{times}&#10;\\usepackage[switch]{lineno}\\linenumbers"></textarea>
        </div>
        <div class="template-form-actions"></div>
      `;
      const nameIn = uploadForm.querySelector("#tpl-up-name");
      const typeSel = uploadForm.querySelector("#tpl-up-type");
      const optsIn = uploadForm.querySelector("#tpl-up-opts");
      const preIn = uploadForm.querySelector("#tpl-up-preamble");
      nameIn.value = stemDefault;
      typeSel.value = isBst ? "bib" : "main";
      optsIn.parentElement.style.display = isBst ? "none" : "flex";
      preIn.parentElement.style.display = isBst ? "none" : "flex";
      typeSel.addEventListener("change", () => {
        const showMain = typeSel.value !== "bib";
        optsIn.parentElement.style.display = showMain ? "flex" : "none";
        preIn.parentElement.style.display = showMain ? "flex" : "none";
      });
      const actions = uploadForm.querySelector(".template-form-actions");
      const cancelUp = makeBtn("Cancel", "small-btn", () => {
        uploadForm.classList.add("hidden");
        uploadForm.innerHTML = "";
      });
      const saveUp = makeBtn(`Upload ${file.name}`, "mb-btn mb-primary", async () => {
        try {
          const uploaded = await api.uploadTemplate(file, {
            name: nameIn.value.trim(),
            type: typeSel.value,
            options: typeSel.value === "main" ? optsIn.value.trim() : "",
            preamble: typeSel.value === "main" ? preIn.value.trim() : "",
          });
          uploadForm.classList.add("hidden");
          uploadForm.innerHTML = "";
          showToast(`Added template "${uploaded.name}" (${uploaded.type})`);
          await renderTemplateList();
        } catch (err) {
          showToast(err.message, true);
        }
      });
      actions.append(cancelUp, saveUp);
    };

    const openEditTemplateForm = (tpl) => {
      uploadForm.classList.remove("hidden");
      uploadForm.innerHTML = `
        <div class="settings-row">
          <div class="form-field">
            <label>Edit Name (${tpl.filename})</label>
            <input id="tpl-ed-name" type="text" />
          </div>
          <div class="form-field">
            <label>Type</label>
            <select id="tpl-ed-type">
              <option value="main">main (.cls / .sty)</option>
              <option value="bib">bib (.bst)</option>
            </select>
          </div>
        </div>
        <div class="form-field">
          <label>Class / Package Options (optional)</label>
          <input id="tpl-ed-opts" type="text" placeholder="e.g. conference, sigconf" />
        </div>
        <div class="form-field">
          <label>Custom Preamble (optional — e.g. \\pdfpagewidth, \\usepackage{times}, \\linenumbers, \\pdfinfo)</label>
          <textarea id="tpl-ed-preamble" rows="4" style="font-family:var(--mono);font-size:11.5px" placeholder="\\pdfpagewidth=8.5in&#10;\\pdfpageheight=11in&#10;\\usepackage{times}&#10;\\usepackage[switch]{lineno}\\linenumbers"></textarea>
        </div>
        <div class="template-form-actions"></div>
      `;
      const nameIn = uploadForm.querySelector("#tpl-ed-name");
      const typeSel = uploadForm.querySelector("#tpl-ed-type");
      const optsIn = uploadForm.querySelector("#tpl-ed-opts");
      const preIn = uploadForm.querySelector("#tpl-ed-preamble");
      nameIn.value = tpl.name || "";
      typeSel.value = tpl.type || "main";
      optsIn.value = tpl.options || "";
      preIn.value = tpl.preamble || "";
      optsIn.parentElement.style.display = typeSel.value === "bib" ? "none" : "flex";
      preIn.parentElement.style.display = typeSel.value === "bib" ? "none" : "flex";
      typeSel.addEventListener("change", () => {
        const showMain = typeSel.value !== "bib";
        optsIn.parentElement.style.display = showMain ? "flex" : "none";
        preIn.parentElement.style.display = showMain ? "flex" : "none";
      });
      const actions = uploadForm.querySelector(".template-form-actions");
      const cancelEd = makeBtn("Cancel", "small-btn", () => {
        uploadForm.classList.add("hidden");
        uploadForm.innerHTML = "";
      });
      const saveEd = makeBtn("Save Changes", "mb-btn mb-primary", async () => {
        try {
          const updated = await api.updateTemplate(tpl.filename, {
            name: nameIn.value.trim(),
            type: typeSel.value,
            options: typeSel.value === "main" ? optsIn.value.trim() : "",
            preamble: typeSel.value === "main" ? preIn.value.trim() : "",
          });
          uploadForm.classList.add("hidden");
          uploadForm.innerHTML = "";
          showToast(`Updated template "${updated.name}"`);
          await renderTemplateList();
        } catch (err) {
          showToast(err.message, true);
        }
      });
      actions.append(cancelEd, saveEd);
    };

    const renderTemplateList = async () => {
      const items = await api.listTemplates();
      tplList.innerHTML = "";
      if (!items.length) {
        const empty = document.createElement("p");
        empty.className = "settings-hint";
        empty.textContent = "No custom templates uploaded yet.";
        tplList.appendChild(empty);
        return;
      }
      for (const tpl of items) {
        const row = document.createElement("div");
        row.className = "template-chip";
        const info = document.createElement("div");
        info.className = "template-chip-info";
        const badge = document.createElement("span");
        badge.className = `tpl-type-badge tpl-type-${tpl.type}`;
        badge.textContent = tpl.type.toUpperCase();
        const title = document.createElement("strong");
        title.textContent = tpl.name;
        const meta = document.createElement("span");
        meta.className = "commit-meta";
        const optText = tpl.options ? ` [${tpl.options}]` : "";
        meta.textContent = ` ${tpl.filename}${optText}`;
        info.append(badge, title, meta);

        const acts = document.createElement("div");
        acts.className = "list-item-actions";
        const edBtn = makeBtn("Edit", "small-btn", () => openEditTemplateForm(tpl));
        const rmBtn = makeBtn("×", "icon-btn danger", async () => {
          try {
            await api.deleteTemplate(tpl.filename);
            await renderTemplateList();
            showToast(`Removed template "${tpl.name}"`);
          } catch (err) {
            showToast(err.message, true);
          }
        });
        rmBtn.title = `Remove ${tpl.filename}`;
        acts.append(edBtn, rmBtn);
        row.append(info, acts);
        tplList.appendChild(row);
      }
    };

    dropzone.addEventListener("click", () => {
      tplInput.value = "";
      tplInput.click();
    });
    dropzone.addEventListener("keydown", (e) => {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        tplInput.click();
      }
    });
    dropzone.addEventListener("dragover", (e) => {
      e.preventDefault();
      dropzone.classList.add("drag-over");
    });
    dropzone.addEventListener("dragleave", () => {
      dropzone.classList.remove("drag-over");
    });
    dropzone.addEventListener("drop", (e) => {
      e.preventDefault();
      dropzone.classList.remove("drag-over");
      const file = e.dataTransfer?.files?.[0];
      if (file) openUploadMetaForm(file);
    });
    tplInput.addEventListener("change", () => {
      const file = tplInput.files?.[0];
      if (file) openUploadMetaForm(file);
    });

    await renderTemplateList();
    openModal("Global Templates", [wrap], [makeBtn("Close", "mb-btn", closeModal)]);
    document.getElementById("modal-box")?.classList.add("modal-wide");
  } catch (err) {
    showToast(err.message, true);
  }
});

els.btnSettings.addEventListener("click", async () => {
  try {
    const data = await api.getSettings();
    const s = data.settings;
    const form = document.createElement("div");
    form.className = "form-field";
    const pdflatexStatus = data.detected_pdflatex
      ? `Detected: ${data.detected_pdflatex}`
      : "Not found on PATH";

    form.innerHTML = `
      <label for="set-workspace">Workspace Folder</label>
      <input id="set-workspace" type="text" value="" />
      <p class="settings-hint">Active: <code></code> (changing takes effect after server restart)</p>

      <label for="set-author">Default LaTeX / PDF Author</label>
      <input id="set-author" type="text" value="" />

      <div class="settings-row">
        <div class="form-field">
          <label for="set-git-name">Git Author Name</label>
          <input id="set-git-name" type="text" placeholder="Leave blank for default" />
        </div>
        <div class="form-field">
          <label for="set-git-email">Git Author Email</label>
          <input id="set-git-email" type="email" placeholder="you@example.com" />
        </div>
      </div>

      <div class="settings-row">
        <div class="form-field">
          <label for="set-preset">Main LaTeX Template</label>
          <select id="set-preset"></select>
        </div>
        <div class="form-field">
          <label for="set-bib-style">Bibliography Style</label>
          <select id="set-bib-style"></select>
        </div>
      </div>

      <label for="set-pdflatex">pdflatex Path Override</label>
      <input id="set-pdflatex" type="text" placeholder="Auto-detect from PATH" />
      <p class="settings-hint" id="set-pdflatex-status"></p>

      <div class="settings-row">
        <div class="form-field">
          <label for="set-autosave">Auto-save Debounce (ms)</label>
          <input id="set-autosave" type="number" min="100" max="5000" step="50" />
        </div>
        <div class="form-field">
          <label for="set-log-level">Log Level</label>
          <select id="set-log-level">
            <option value="DEBUG">DEBUG</option>
            <option value="INFO">INFO</option>
            <option value="WARNING">WARNING</option>
            <option value="ERROR">ERROR</option>
          </select>
        </div>
      </div>

      <label class="checkbox-field">
        <input id="set-spellcheck" type="checkbox" />
        <span>Enable browser spellcheck in editor blocks</span>
      </label>
    `;

    form.querySelector("#set-workspace").value = s.workspace_dir || "";
    form.querySelector("code").textContent = data.effective_workspace || "";
    form.querySelector("#set-author").value = s.default_author || "Author";
    form.querySelector("#set-git-name").value = s.git_author_name || "";
    form.querySelector("#set-git-email").value = s.git_author_email || "";
    form.querySelector("#set-pdflatex").value = s.pdflatex_path || "";
    form.querySelector("#set-pdflatex-status").textContent = pdflatexStatus;
    const presetSelect = form.querySelector("#set-preset");
    const defaultOpt = document.createElement("option");
    defaultOpt.value = "article";
    defaultOpt.textContent = "Default (Standard Article)";
    if ((s.latex_preset || "article") === "article") defaultOpt.selected = true;
    presetSelect.appendChild(defaultOpt);
    for (const tpl of data.templates || []) {
      if (tpl.type !== "main") continue;
      const opt = document.createElement("option");
      opt.value = tpl.filename;
      opt.textContent = `${tpl.name} (${tpl.filename})`;
      if (tpl.filename === s.latex_preset) opt.selected = true;
      presetSelect.appendChild(opt);
    }

    const bibSelect = form.querySelector("#set-bib-style");
    const builtinBibOpt = document.createElement("option");
    builtinBibOpt.value = "builtin";
    builtinBibOpt.textContent = "Built-in (\\begin{thebibliography})";
    if ((s.bib_style || "builtin") === "builtin") builtinBibOpt.selected = true;
    bibSelect.appendChild(builtinBibOpt);
    for (const tpl of data.templates || []) {
      if (tpl.type !== "bib") continue;
      const opt = document.createElement("option");
      opt.value = tpl.filename;
      opt.textContent = `${tpl.name} (${tpl.filename})`;
      if (tpl.filename === s.bib_style) opt.selected = true;
      bibSelect.appendChild(opt);
    }
    form.querySelector("#set-autosave").value = String(s.autosave_delay_ms || 350);
    form.querySelector("#set-log-level").value = s.log_level || "INFO";
    form.querySelector("#set-spellcheck").checked = Boolean(s.spellcheck);

    if (data.restart_required) {
      const warn = document.createElement("div");
      warn.className = "settings-warning";
      warn.textContent = "Workspace path differs from the running server. Restart uvicorn to load the new folder.";
      form.appendChild(warn);
    }

    const logsBtn = makeBtn("View Logs", "mb-btn", openLogsModal);

    const resetBtn = makeBtn("Reset UI Defaults", "mb-btn", () => {
      localStorage.removeItem("markdiff_theme");
      localStorage.removeItem("markdiff_editor_font_size");
      localStorage.removeItem("markdiff_preview_font_size");
      applyTheme("light");
      applyEditorFontSize(13);
      applyPreviewFontSize(15);
      showToast("UI preferences reset to defaults");
    });

    const saveBtn = makeBtn("Save Settings", "mb-btn mb-primary", async () => {
      try {
        const payload = {
          workspace_dir: form.querySelector("#set-workspace").value.trim(),
          default_author: form.querySelector("#set-author").value.trim() || "Author",
          git_author_name: form.querySelector("#set-git-name").value.trim(),
          git_author_email: form.querySelector("#set-git-email").value.trim(),
          pdflatex_path: form.querySelector("#set-pdflatex").value.trim(),
          latex_preset: form.querySelector("#set-preset").value || "article",
          bib_style: form.querySelector("#set-bib-style").value || "builtin",
          log_level: form.querySelector("#set-log-level").value || "INFO",
          autosave_delay_ms: Number(form.querySelector("#set-autosave").value) || 350,
          spellcheck: form.querySelector("#set-spellcheck").checked,
        };
        const updated = await api.updateSettings(payload);
        state.autosaveDelayMs = updated.settings.autosave_delay_ms;
        state.spellcheck = updated.settings.spellcheck;
        for (const ta of els.editorBody.querySelectorAll(".block-textarea")) {
          ta.spellcheck = state.spellcheck;
        }
        closeModal();
        showToast(
          updated.restart_required
            ? "Settings saved. Restart server to switch workspace."
            : "Settings saved"
        );
      } catch (err) {
        showToast(err.message, true);
      }
    });

    openModal(
      "Settings",
      [form],
      [logsBtn, resetBtn, makeBtn("Cancel", "mb-btn", closeModal), saveBtn]
    );
  } catch (err) {
    showToast(err.message, true);
  }
});

els.btnAddBlock.addEventListener("click", () => {
  if (!state.filename) return;
  state.blocks.push({
    id: newBlockId(),
    title: `Section ${state.blocks.length + 1}`,
    content: "",
  });
  renderEditor();
  commitHistory("Add block");
  scheduleSaveAndDiff(0);
});

els.baselineSelect.addEventListener("change", async () => {
  state.baseline = els.baselineSelect.value;
  await refreshDiff();
});

els.figureInput.addEventListener("change", async () => {
  const file = els.figureInput.files?.[0];
  if (!file || !state.pendingFigureBlockId) return;
  try {
    const res = await api.uploadFigure(file, state.projectId);
    const block = state.blocks.find((b) => b.id === state.pendingFigureBlockId);
    if (block) {
      block.content = block.content
        ? `${block.content}\n\n${res.markdown_snippet}`
        : res.markdown_snippet;
      renderEditor();
      commitHistory("Insert figure");
      scheduleSaveAndDiff(0);
      showToast(`Imported ${res.relative_path}`);
    }
  } catch (err) {
    showToast(err.message, true);
  } finally {
    state.pendingFigureBlockId = null;
  }
});

if (els.tableInput) {
  els.tableInput.addEventListener("change", () => {
    const file = els.tableInput.files?.[0];
    const blockId = state.pendingTableBlockId;
    state.pendingTableBlockId = null;
    if (!file || !blockId) return;
    openTableImportModal({
      file,
      openModal,
      closeModal,
      parseTableFn: api.parseTable,
      showToast,
      onInsert: (snippet) => {
        const block = state.blocks.find((b) => b.id === blockId);
        if (!block) return;
        block.content = block.content
          ? `${block.content.trimEnd()}\n\n${snippet}`
          : snippet;
        renderEditor();
        updateTotalWordCount();
        commitHistory("Import table");
        scheduleSaveAndDiff(0);
      },
    });
  });
}

els.modalClose.addEventListener("click", closeModal);
els.modalBackdrop.addEventListener("click", (e) => {
  if (e.target === els.modalBackdrop) closeModal();
});

// Keyboard shortcuts: Ctrl+S saves immediately; Ctrl+Z / Ctrl+Y (or Ctrl+Shift+Z) undo/redo.
window.addEventListener("keydown", (e) => {
  if (!(e.ctrlKey || e.metaKey)) return;
  const key = e.key.toLowerCase();
  if (key === "s") {
    e.preventDefault();
    clearTimeout(state.saveTimer);
    persistAndRefreshDiff().then(() => {
      if (!state.saveFailed) showToast("Saved draft");
    });
    return;
  }
  if (key === "z" && !e.shiftKey) {
    if (editHistory.canUndo() || historyTimer) {
      e.preventDefault();
      performUndo();
    }
    return;
  }
  if (key === "y" || (key === "z" && e.shiftKey)) {
    if (editHistory.canRedo()) {
      e.preventDefault();
      performRedo();
    }
  }
});

// Guard against closing the tab while edits are unsaved or failed to save.
window.addEventListener("beforeunload", (e) => {
  if (state.savePending || state.saveFailed) {
    e.preventDefault();
    e.returnValue = "";
  }
});

// ── Live System Status Checker (App, pdflatex, bibtex, git) ────────────────
let lastHealthData = null;
let lastHealthLatencyMs = null;
let lastHealthError = null;

function formatUptime(sec) {
  const s = Math.max(0, Math.floor(Number(sec) || 0));
  const h = Math.floor(s / 3600);
  const m = Math.floor((s % 3600) / 60);
  if (h > 0) return `${h}h ${m}m`;
  if (m > 0) return `${m}m ${s % 60}s`;
  return `${s}s`;
}

function updateStatusPill() {
  if (!els.btnStatusPill || !els.statusPillLabel) return;
  els.btnStatusPill.classList.remove("status-ok", "status-warn", "status-err", "status-checking");
  if (lastHealthError || !lastHealthData) {
    els.btnStatusPill.classList.add("status-err");
    els.statusPillLabel.textContent = "Offline";
    els.btnStatusPill.title = lastHealthError || "App server unreachable";
    return;
  }
  const hasPdf = Boolean(lastHealthData.pdflatex?.available ?? lastHealthData.pdflatex_available);
  const hasGit = Boolean(lastHealthData.git?.available ?? true);
  if (hasPdf && hasGit) {
    els.btnStatusPill.classList.add("status-ok");
    els.statusPillLabel.textContent = "Online";
    els.btnStatusPill.title = `Server OK (${lastHealthLatencyMs}ms) · pdflatex & git ready`;
  } else {
    els.btnStatusPill.classList.add("status-warn");
    const missing = [];
    if (!hasPdf) missing.push("pdflatex");
    if (!hasGit) missing.push("git");
    els.statusPillLabel.textContent = missing.length ? `No ${missing[0]}` : "Limited";
    els.btnStatusPill.title = `Server OK · Missing: ${missing.join(", ")}`;
  }
}

async function checkServerStatus() {
  const t0 = performance.now();
  try {
    const data = await api.getHealth();
    lastHealthLatencyMs = Math.round(performance.now() - t0);
    lastHealthData = data;
    lastHealthError = null;
  } catch (err) {
    lastHealthLatencyMs = null;
    lastHealthData = null;
    lastHealthError = err?.message || "Server unreachable";
  }
  updateStatusPill();
  return lastHealthData;
}

function renderStatusRow(name, ok, detail, sub = "") {
  const row = document.createElement("div");
  row.className = "sys-status-row";
  const left = document.createElement("div");
  left.className = "sys-status-left";
  const dot = document.createElement("i");
  dot.className = `status-dot ${ok ? "dot-ok" : "dot-err"}`;
  const title = document.createElement("strong");
  title.textContent = name;
  left.append(dot, title);

  const right = document.createElement("div");
  right.className = "sys-status-right";
  const badge = document.createElement("span");
  badge.className = `sys-status-badge ${ok ? "badge-ok" : "badge-err"}`;
  badge.textContent = detail;
  right.appendChild(badge);
  if (sub) {
    const subEl = document.createElement("div");
    subEl.className = "sys-status-sub";
    subEl.textContent = sub;
    right.appendChild(subEl);
  }
  row.append(left, right);
  return row;
}

async function openServerStatusModal() {
  await checkServerStatus();
  const body = document.createElement("div");
  body.className = "sys-status-list";

  const populate = () => {
    body.innerHTML = "";
    if (lastHealthError || !lastHealthData) {
      body.appendChild(
        renderStatusRow("App Server", false, "Offline", lastHealthError || "Unreachable")
      );
      return;
    }
    const d = lastHealthData;
    body.appendChild(
      renderStatusRow(
        "App Server",
        true,
        `Online · ${lastHealthLatencyMs}ms`,
        `Uptime: ${formatUptime(d.uptime_seconds)} · Workspace: ${d.workspace}`
      )
    );
    body.appendChild(
      renderStatusRow(
        "pdflatex",
        Boolean(d.pdflatex?.available),
        d.pdflatex?.available ? "Available" : "Missing",
        d.pdflatex?.version || d.pdflatex?.path || "Install MiKTeX / TeX Live or set override in Settings"
      )
    );
    body.appendChild(
      renderStatusRow(
        "bibtex",
        Boolean(d.bibtex?.available),
        d.bibtex?.available ? "Available" : "Missing",
        d.bibtex?.version || d.bibtex?.path || "Needed only when a .bst Bibliography Style is selected"
      )
    );
    body.appendChild(
      renderStatusRow(
        "git",
        Boolean(d.git?.available),
        d.git?.available ? "Available" : "Missing",
        d.git?.version || d.git?.path || "Install Git to enable commits, diffs, and revert"
      )
    );
    body.appendChild(
      renderStatusRow(
        "Active Templates",
        true,
        d.active_template || "Default (Standard Article)",
        `Bibliography: ${d.active_bib_style || "Built-in (thebibliography)"}`
      )
    );
  };

  populate();

  const recheckBtn = makeBtn("Re-check", "mb-btn mb-primary", async () => {
    recheckBtn.disabled = true;
    await checkServerStatus();
    populate();
    recheckBtn.disabled = false;
  });

  openModal("System Status", [body], [recheckBtn, makeBtn("Close", "mb-btn", closeModal)]);
}

if (els.btnStatusPill) {
  els.btnStatusPill.addEventListener("click", openServerStatusModal);
  checkServerStatus();
  setInterval(() => {
    if (!document.hidden) checkServerStatus();
  }, 30000);
}

// Global error handlers so unexpected client errors are never silently swallowed.
window.addEventListener("error", (e) => {
  if (e.message) showError(e.message, "Unexpected Client Error");
});
window.addEventListener("unhandledrejection", (e) => {
  showError(e.reason || "Unhandled promise rejection", "Unexpected Client Error");
});

async function init() {
  applyTheme(state.theme);
  applyEditorFontSize(state.editorFontSize);
  applyPreviewFontSize(state.previewFontSize);
  try {
    const cfg = await api.getSettings();
    state.autosaveDelayMs = cfg.settings.autosave_delay_ms || 350;
    state.spellcheck = Boolean(cfg.settings.spellcheck);
  } catch (_) {
    // Keep sensible defaults if settings endpoint is unavailable.
  }
  try {
    const [projects, files] = await Promise.all([api.listProjects(), api.listFiles()]);
    if (projects.length) {
      await openDocument(projects[0].filename, projects[0].id);
    } else if (files.length) {
      await openDocument(files[0], null);
    } else {
      renderEditor();
    }
  } catch (err) {
    showToast(err.message, true);
  }
}

init();
