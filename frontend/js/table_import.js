/**
 * Table Import Modal for MarkDiff (100% offline UI, backend parser for .csv/.tsv/.txt/.xlsx).
 * Opens when a spreadsheet/CSV file is dropped onto a block or selected via the `Tbl` button.
 */

const ALLOWED_TABLE_EXTS = new Set(["csv", "tsv", "txt", "xlsx", "xls"]);
const NUMERIC_RE = /^[+-]?(?:\d+\.?\d*|\.\d+)(?:[eE][+-]?\d+)?$/;

/**
 * Compute per-cell extreme marks ("max" | "min" | null) across numeric cells.
 * Constant rows/columns (where max === min) are left unmarked to avoid noise.
 *
 * @param {string[][]} rawRows
 * @param {{
 *   headerRow?: boolean,
 *   highlightMode?: "off" | "max" | "min" | "both",
 *   highlightScope?: "column" | "row",
 * }} opts
 * @returns {(null | "max" | "min")[][]}
 */
export function computeExtremeMasks(
  rawRows,
  { headerRow = true, highlightMode = "off", highlightScope = "column" } = {}
) {
  const rowCount = rawRows.length;
  const colCount = rowCount ? Math.max(...rawRows.map((r) => r.length)) : 0;
  const marks = Array.from({ length: rowCount }, () =>
    Array(colCount).fill(null)
  );
  if (highlightMode === "off" || !rowCount || !colCount) return marks;

  const startRow = headerRow ? 1 : 0;
  const markGroup = (coords) => {
    const nums = [];
    for (const [r, c] of coords) {
      const s = String(rawRows[r]?.[c] ?? "").trim();
      if (NUMERIC_RE.test(s)) {
        const val = Number(s);
        if (Number.isFinite(val)) nums.push({ r, c, val });
      }
    }
    if (nums.length < 2) return;
    let minVal = Infinity;
    let maxVal = -Infinity;
    for (const item of nums) {
      if (item.val < minVal) minVal = item.val;
      if (item.val > maxVal) maxVal = item.val;
    }
    if (minVal === maxVal) return;
    for (const item of nums) {
      if (
        (highlightMode === "max" || highlightMode === "both") &&
        item.val === maxVal
      ) {
        marks[item.r][item.c] = "max";
      } else if (
        (highlightMode === "min" || highlightMode === "both") &&
        item.val === minVal
      ) {
        marks[item.r][item.c] = "min";
      }
    }
  };

  if (highlightScope === "row") {
    for (let r = startRow; r < rowCount; r += 1) {
      const coords = [];
      for (let c = 0; c < colCount; c += 1) coords.push([r, c]);
      markGroup(coords);
    }
  } else {
    for (let c = 0; c < colCount; c += 1) {
      const coords = [];
      for (let r = startRow; r < rowCount; r += 1) coords.push([r, c]);
      markGroup(coords);
    }
  }

  return marks;
}

/**
 * Extract the first supported spreadsheet/CSV file from a DragEvent DataTransfer.
 *
 * @param {DataTransfer | null | undefined} dataTransfer
 * @returns {File | null}
 */
export function extractTableFileFromDataTransfer(dataTransfer) {
  if (!dataTransfer?.files) return null;
  for (const file of dataTransfer.files) {
    const match = /\.([a-z0-9]+)$/i.exec(file.name || "");
    if (match && ALLOWED_TABLE_EXTS.has(match[1].toLowerCase())) {
      return file;
    }
  }
  return null;
}

function escapeMdCell(text) {
  return text.replace(/\r?\n/g, " ").replace(/\|/g, "\\|").trim();
}

function escapeLatexCell(text) {
  return text
    .replace(/\\/g, "\\textbackslash{}")
    .replace(/&/g, "\\&")
    .replace(/%/g, "\\%")
    .replace(/\$/g, "\\$")
    .replace(/#/g, "\\#")
    .replace(/_/g, "\\_")
    .replace(/\{/g, "\\{")
    .replace(/\}/g, "\\}")
    .replace(/~/g, "\\textasciitilde{}")
    .replace(/\^/g, "\\textasciicircum{}");
}

function formatCellValue(raw, roundDecimals) {
  const s = String(raw ?? "").trim();
  if (roundDecimals !== null && roundDecimals >= 0 && NUMERIC_RE.test(s)) {
    const num = Number(s);
    if (Number.isFinite(num) && (s.includes(".") || s.includes("e") || s.includes("E"))) {
      return num.toFixed(roundDecimals);
    }
  }
  return s;
}

/**
 * Format parsed table rows into Markdown (GFM) or LaTeX `tabular` output.
 *
 * @param {string[][]} rawRows
 * @param {{
 *   outputFormat?: "markdown" | "latex",
 *   headerRow?: boolean,
 *   firstColBold?: boolean,
 *   alignment?: "left" | "center" | "right",
 *   roundDecimals?: number | null,
 *   caption?: string,
 *   booktabs?: boolean,
 * }} [options]
 * @returns {string}
 */
export function formatTableOutput(rawRows, options = {}) {
  if (!rawRows || !rawRows.length) return "";
  const {
    outputFormat = "markdown",
    headerRow = true,
    firstColBold = false,
    alignment = "left",
    roundDecimals = null,
    caption = "",
    booktabs = false,
    highlightMode = "off",
    highlightScope = "column",
    highlightStyle = "bold",
  } = options;

  const colCount = Math.max(...rawRows.map((r) => r.length));
  if (colCount === 0) return "";

  const marks = computeExtremeMasks(rawRows, {
    headerRow,
    highlightMode,
    highlightScope,
  });

  const rows = rawRows.map((r) => {
    const out = r.map((c) => formatCellValue(c, roundDecimals));
    while (out.length < colCount) out.push("");
    return out;
  });

  if (outputFormat === "latex") {
    const alignChar = alignment === "center" ? "c" : alignment === "right" ? "r" : "l";
    const colSpec = Array(colCount).fill(alignChar).join(booktabs ? "" : "|");
    const topRule = booktabs ? "\\toprule" : "\\hline";
    const midRule = booktabs ? "\\midrule" : "\\hline";
    const botRule = booktabs ? "\\bottomrule" : "\\hline";

    const fmtRow = (row, isHeader, rIdx) =>
      row
        .map((cell, cIdx) => {
          const esc = escapeLatexCell(cell);
          if (!esc) return "";
          const mark = isHeader ? null : marks[rIdx]?.[cIdx];
          if (mark && highlightStyle === "color") {
            const colName = mark === "max" ? "blue" : "red";
            return `\\textcolor{${colName}}{\\textbf{${esc}}}`;
          }
          if (isHeader || mark || (firstColBold && cIdx === 0)) {
            return `\\textbf{${esc}}`;
          }
          return esc;
        })
        .join(" & ") + " \\\\";

    const lines = [
      "\\begin{table}[htbp]",
      "  \\centering",
      `  \\begin{tabular}{${colSpec}}`,
      `    ${topRule}`,
    ];
    if (headerRow) {
      lines.push(`    ${fmtRow(rows[0], true, 0)}`);
      lines.push(`    ${midRule}`);
      rows.slice(1).forEach((row, idx) => {
        lines.push(`    ${fmtRow(row, false, idx + 1)}`);
      });
    } else {
      rows.forEach((row, idx) => {
        lines.push(`    ${fmtRow(row, false, idx)}`);
      });
    }
    lines.push(`    ${botRule}`);
    lines.push("  \\end{tabular}");
    if (caption.trim()) {
      lines.push(`  \\caption{${escapeLatexCell(caption.trim())}}`);
    }
    lines.push("\\end{table}");
    return lines.join("\n");
  }

  // Markdown (GFM) output.
  const sepToken =
    alignment === "center" ? ":---:" : alignment === "right" ? "---:" : "---";
  const fmtMdRow = (row, isHeader, rIdx) =>
    "| " +
    row
      .map((cell, cIdx) => {
        const esc = escapeMdCell(cell);
        if (!esc) return "";
        const mark = isHeader ? null : marks[rIdx]?.[cIdx];
        if (mark && highlightStyle === "color") {
          const hex = mark === "max" ? "#2563eb" : "#dc2626";
          return `<span style="color:${hex};font-weight:600">${esc}</span>`;
        }
        if (!isHeader && (mark || (firstColBold && cIdx === 0))) {
          return `**${esc}**`;
        }
        return esc;
      })
      .join(" | ") +
    " |";

  const mdLines = [];
  if (headerRow) {
    mdLines.push(fmtMdRow(rows[0], true, 0));
    mdLines.push(`| ${Array(colCount).fill(sepToken).join(" | ")} |`);
    rows.slice(1).forEach((row, idx) => {
      mdLines.push(fmtMdRow(row, false, idx + 1));
    });
  } else {
    mdLines.push(`| ${Array(colCount).fill(" ").join(" | ")} |`);
    mdLines.push(`| ${Array(colCount).fill(sepToken).join(" | ")} |`);
    rows.forEach((row, idx) => {
      mdLines.push(fmtMdRow(row, false, idx));
    });
  }
  if (caption.trim()) {
    mdLines.push("");
    mdLines.push(`*Table: ${caption.trim()}*`);
  }
  return mdLines.join("\n");
}

function makeLabeledField(labelText, controlEl) {
  const wrap = document.createElement("label");
  wrap.className = "table-opt-field";
  const span = document.createElement("span");
  span.className = "table-opt-label";
  span.textContent = labelText;
  wrap.append(span, controlEl);
  return wrap;
}

/**
 * Fetch parsed rows from the backend and open the interactive Table Import Modal.
 *
 * @param {{
 *   file: File,
 *   openModal: Function,
 *   closeModal: Function,
 *   onInsert: (snippet: string) => void,
 *   parseTableFn: (file: File, opts?: { delimiter?: string | null, sheet?: string | null }) => Promise<any>,
 *   showToast: (msg: string, isError?: boolean) => void,
 * }} ctx
 */
export async function openTableImportModal({
  file,
  openModal,
  closeModal,
  onInsert,
  parseTableFn,
  showToast,
}) {
  let parsed;
  try {
    parsed = await parseTableFn(file);
  } catch (err) {
    showToast(err.message || "Failed to parse table file", true);
    return;
  }

  const isXlsx = file.name.toLowerCase().endsWith(".xlsx");
  const container = document.createElement("div");
  container.className = "table-import-modal";

  const infoBar = document.createElement("div");
  infoBar.className = "table-import-info";

  const updateInfo = () => {
    const truncNote = parsed.truncated ? " (truncated to first 500 rows)" : "";
    infoBar.textContent = `${parsed.filename} — ${parsed.row_count} rows × ${parsed.col_count} cols${truncNote}`;
  };
  updateInfo();

  const grid = document.createElement("div");
  grid.className = "table-opt-grid";

  // Separator (delimited files only).
  const sepSelect = document.createElement("select");
  sepSelect.className = "baseline-select";
  for (const [val, label] of [
    ["", "Auto-detect"],
    [",", "Comma ( , )"],
    ["\t", "Tab ( \\t )"],
    [";", "Semicolon ( ; )"],
    ["|", "Pipe ( | )"],
  ]) {
    const opt = document.createElement("option");
    opt.value = val;
    opt.textContent = label;
    if (parsed.delimiter && parsed.delimiter === val) opt.selected = true;
    sepSelect.appendChild(opt);
  }

  // Sheet selector (.xlsx only).
  const sheetSelect = document.createElement("select");
  sheetSelect.className = "baseline-select";
  for (const s of parsed.sheets || []) {
    const opt = document.createElement("option");
    opt.value = s;
    opt.textContent = s;
    if (s === parsed.active_sheet) opt.selected = true;
    sheetSelect.appendChild(opt);
  }

  // Output format.
  const fmtSelect = document.createElement("select");
  fmtSelect.className = "baseline-select";
  for (const [val, label] of [
    ["markdown", "Markdown table (GFM)"],
    ["latex", "Raw LaTeX (\\begin{table})"],
  ]) {
    const opt = document.createElement("option");
    opt.value = val;
    opt.textContent = label;
    fmtSelect.appendChild(opt);
  }

  // Alignment.
  const alignSelect = document.createElement("select");
  alignSelect.className = "baseline-select";
  for (const [val, label] of [
    ["left", "Left (l)"],
    ["center", "Center (c)"],
    ["right", "Right (r)"],
  ]) {
    const opt = document.createElement("option");
    opt.value = val;
    opt.textContent = label;
    alignSelect.appendChild(opt);
  }

  // Decimal rounding.
  const roundSelect = document.createElement("select");
  roundSelect.className = "baseline-select";
  for (const [val, label] of [
    ["", "Off (keep raw)"],
    ["2", "2 decimals"],
    ["3", "3 decimals"],
    ["4", "4 decimals"],
  ]) {
    const opt = document.createElement("option");
    opt.value = val;
    opt.textContent = label;
    roundSelect.appendChild(opt);
  }

  // Caption.
  const captionInput = document.createElement("input");
  captionInput.type = "text";
  captionInput.className = "table-caption-input";
  captionInput.placeholder = "Optional table caption...";

  if (isXlsx && (parsed.sheets || []).length > 1) {
    grid.appendChild(makeLabeledField("Sheet", sheetSelect));
  } else if (!isXlsx) {
    grid.appendChild(makeLabeledField("Separator", sepSelect));
  }
  // Highlight max/min controls.
  const hiModeSelect = document.createElement("select");
  hiModeSelect.className = "baseline-select";
  for (const [val, label] of [
    ["off", "Off"],
    ["max", "Max (highest)"],
    ["min", "Min (lowest)"],
    ["both", "Both (max & min)"],
  ]) {
    const opt = document.createElement("option");
    opt.value = val;
    opt.textContent = label;
    hiModeSelect.appendChild(opt);
  }

  const hiScopeSelect = document.createElement("select");
  hiScopeSelect.className = "baseline-select";
  for (const [val, label] of [
    ["column", "By column"],
    ["row", "By row"],
  ]) {
    const opt = document.createElement("option");
    opt.value = val;
    opt.textContent = label;
    hiScopeSelect.appendChild(opt);
  }

  const hiStyleSelect = document.createElement("select");
  hiStyleSelect.className = "baseline-select";
  for (const [val, label] of [
    ["bold", "Bold"],
    ["color", "Blue (max) / Red (min)"],
  ]) {
    const opt = document.createElement("option");
    opt.value = val;
    opt.textContent = label;
    hiStyleSelect.appendChild(opt);
  }

  const hiModeField = makeLabeledField("Highlight Values", hiModeSelect);
  const hiScopeField = makeLabeledField("Scope", hiScopeSelect);
  const hiStyleField = makeLabeledField("Emphasis Style", hiStyleSelect);

  grid.append(
    makeLabeledField("Output Format", fmtSelect),
    makeLabeledField("Alignment", alignSelect),
    makeLabeledField("Round Decimals", roundSelect),
    hiModeField,
    hiScopeField,
    hiStyleField
  );

  // Checkboxes.
  const checksRow = document.createElement("div");
  checksRow.className = "table-opt-checks";

  const makeCheck = (labelText, checked) => {
    const lbl = document.createElement("label");
    lbl.className = "table-opt-check";
    const cb = document.createElement("input");
    cb.type = "checkbox";
    cb.checked = checked;
    const sp = document.createElement("span");
    sp.textContent = labelText;
    lbl.append(cb, sp);
    return { lbl, cb };
  };

  const { lbl: headerLbl, cb: headerCb } = makeCheck("First row as header", true);
  const { lbl: firstColLbl, cb: firstColCb } = makeCheck("Bold first column", false);
  const { lbl: booktabsLbl, cb: booktabsCb } = makeCheck(
    "Booktabs (\\toprule / \\midrule / \\bottomrule)",
    false
  );
  checksRow.append(headerLbl, firstColLbl, booktabsLbl);

  const previewLabel = document.createElement("div");
  previewLabel.className = "table-opt-label";
  previewLabel.textContent = "Preview";

  const previewBox = document.createElement("pre");
  previewBox.className = "table-preview-box";

  const currentOptions = () => ({
    outputFormat: fmtSelect.value,
    headerRow: headerCb.checked,
    firstColBold: firstColCb.checked,
    alignment: alignSelect.value,
    roundDecimals: roundSelect.value === "" ? null : Number(roundSelect.value),
    caption: captionInput.value,
    booktabs: booktabsCb.checked,
    highlightMode: hiModeSelect.value,
    highlightScope: hiScopeSelect.value,
    highlightStyle: hiStyleSelect.value,
  });

  const refreshPreview = () => {
    booktabsLbl.style.display = fmtSelect.value === "latex" ? "inline-flex" : "none";
    const showHi = hiModeSelect.value !== "off";
    hiScopeField.style.display = showHi ? "flex" : "none";
    hiStyleField.style.display = showHi ? "flex" : "none";
    previewBox.textContent = formatTableOutput(parsed.rows, currentOptions());
  };

  for (const el of [
    fmtSelect,
    alignSelect,
    roundSelect,
    hiModeSelect,
    hiScopeSelect,
    hiStyleSelect,
    headerCb,
    firstColCb,
    booktabsCb,
  ]) {
    el.addEventListener("change", refreshPreview);
  }
  captionInput.addEventListener("input", refreshPreview);

  sepSelect.addEventListener("change", async () => {
    try {
      parsed = await parseTableFn(file, {
        delimiter: sepSelect.value || null,
      });
      updateInfo();
      refreshPreview();
    } catch (err) {
      showToast(err.message || "Failed to re-parse CSV", true);
    }
  });

  sheetSelect.addEventListener("change", async () => {
    try {
      parsed = await parseTableFn(file, {
        sheet: sheetSelect.value || null,
      });
      updateInfo();
      refreshPreview();
    } catch (err) {
      showToast(err.message || "Failed to load sheet", true);
    }
  });

  container.append(
    infoBar,
    grid,
    checksRow,
    makeLabeledField("Caption", captionInput),
    previewLabel,
    previewBox
  );
  refreshPreview();

  const cancelBtn = document.createElement("button");
  cancelBtn.type = "button";
  cancelBtn.className = "mb-btn";
  cancelBtn.textContent = "Cancel";
  cancelBtn.addEventListener("click", closeModal);

  const insertBtn = document.createElement("button");
  insertBtn.type = "button";
  insertBtn.className = "mb-btn mb-primary";
  insertBtn.id = "btn-insert-table";
  insertBtn.textContent = "Insert Table";
  insertBtn.addEventListener("click", () => {
    const snippet = formatTableOutput(parsed.rows, currentOptions());
    closeModal();
    if (snippet) {
      onInsert(snippet);
      showToast(`Inserted table from ${parsed.filename}`);
    }
  });

  openModal("Import Table", [container], [cancelBtn, insertBtn]);
  document.getElementById("modal-box")?.classList.add("modal-wide");
}
