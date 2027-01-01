/**
 * Smart paste & drop helpers for MarkDiff (100% offline).
 * - Converts spreadsheet TSV or CSV clipboard text into clean GFM Markdown tables.
 * - Extracts pasted or dropped image files and assigns safe timestamped names
 *   to nameless clipboard blobs (e.g. screenshots).
 */

const MIME_TO_EXT = {
  "image/png": "png",
  "image/jpeg": "jpg",
  "image/jpg": "jpg",
  "image/gif": "gif",
  "image/svg+xml": "svg",
  "image/webp": "webp",
};

const ALLOWED_EXTS = new Set(["png", "jpg", "jpeg", "gif", "svg", "webp"]);

function timestampSuffix(now = new Date()) {
  const pad = (n) => String(n).padStart(2, "0");
  return (
    `${now.getFullYear()}${pad(now.getMonth() + 1)}${pad(now.getDate())}_` +
    `${pad(now.getHours())}${pad(now.getMinutes())}${pad(now.getSeconds())}`
  );
}

function escapeTableCell(raw) {
  return raw.replace(/\r?\n/g, " ").replace(/\|/g, "\\|").trim();
}

/**
 * Quote-aware single-line CSV/TSV splitter (handles RFC 4180 quoted commas/quotes).
 *
 * @param {string} line
 * @param {string} delimiter
 * @returns {string[]}
 */
function splitDelimitedLine(line, delimiter) {
  if (delimiter === "\t") {
    return line.split("\t");
  }
  const cells = [];
  let cur = "";
  let inQuotes = false;
  for (let i = 0; i < line.length; i += 1) {
    const ch = line[i];
    if (ch === '"') {
      if (inQuotes && line[i + 1] === '"') {
        cur += '"';
        i += 1;
      } else {
        inQuotes = !inQuotes;
      }
    } else if (ch === delimiter && !inQuotes) {
      cells.push(cur);
      cur = "";
    } else {
      cur += ch;
    }
  }
  cells.push(cur);
  return cells;
}

/**
 * Build a GFM Markdown table from parsed row arrays.
 *
 * @param {string[][]} rows
 * @returns {string | null}
 */
function rowsToMarkdownTable(rows) {
  if (rows.length < 2) return null;
  const colCount = Math.max(...rows.map((r) => r.length));
  if (colCount < 2) return null;

  const padRow = (row) => {
    const padded = row.map(escapeTableCell);
    while (padded.length < colCount) padded.push("");
    return `| ${padded.join(" | ")} |`;
  };

  const headerLine = padRow(rows[0]);
  const sepLine = `| ${Array(colCount).fill("---").join(" | ")} |`;
  const bodyLines = rows.slice(1).map(padRow);
  return [headerLine, sepLine, ...bodyLines].join("\n");
}

/**
 * Convert tab-separated (TSV) or comma-separated (CSV) clipboard text into a
 * GFM Markdown table. Returns null when the input does not look tabular so
 * ordinary prose paste is never hijacked.
 *
 * @param {string} text
 * @returns {string | null}
 */
export function parseTsvToMarkdownTable(text) {
  if (!text) return null;
  const rawLines = text
    .replace(/\r\n/g, "\n")
    .replace(/\r/g, "\n")
    .split("\n");

  while (rawLines.length && rawLines[0].trim() === "") rawLines.shift();
  while (rawLines.length && rawLines[rawLines.length - 1].trim() === "") {
    rawLines.pop();
  }
  if (rawLines.length < 2) return null;

  // Prefer TSV when every line has a tab (Excel / LibreOffice / Google Sheets).
  if (rawLines.every((line) => line.includes("\t"))) {
    const rows = rawLines.map((line) => splitDelimitedLine(line, "\t"));
    return rowsToMarkdownTable(rows);
  }

  // Fallback: detect strict CSV (consistent comma-separated column count >= 2).
  if (rawLines.every((line) => line.includes(","))) {
    const rows = rawLines.map((line) => splitDelimitedLine(line, ","));
    const headerCols = rows[0].length;
    if (
      headerCols >= 2 &&
      rows.every((r) => r.length === headerCols)
    ) {
      return rowsToMarkdownTable(rows);
    }
  }

  return null;
}

/**
 * Extract the first supported image File from a ClipboardEvent or DragEvent DataTransfer.
 * Nameless clipboard blobs (e.g. screenshots) are wrapped in a File with a safe name.
 *
 * @param {DataTransfer | null | undefined} dataTransfer
 * @returns {File | null}
 */
export function extractImageFileFromDataTransfer(dataTransfer) {
  if (!dataTransfer) return null;

  if (dataTransfer.items) {
    for (const item of dataTransfer.items) {
      if (item.kind !== "file") continue;
      const mime = (item.type || "").toLowerCase();
      if (!MIME_TO_EXT[mime]) continue;
      const blob = item.getAsFile();
      if (!blob) continue;
      if (blob.name && blob.name !== "image.png" && blob.name !== "blob") {
        return blob;
      }
      const ext = MIME_TO_EXT[mime];
      const name = `pasted_${timestampSuffix()}.${ext}`;
      return new File([blob], name, { type: mime });
    }
  }

  if (dataTransfer.files) {
    for (const file of dataTransfer.files) {
      const mime = (file.type || "").toLowerCase();
      if (MIME_TO_EXT[mime]) {
        return file;
      }
      const match = /\.([a-z0-9]+)$/i.exec(file.name || "");
      if (match && ALLOWED_EXTS.has(match[1].toLowerCase())) {
        return file;
      }
    }
  }

  return null;
}
