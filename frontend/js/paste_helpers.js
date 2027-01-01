/**
 * Smart paste & drop helpers for MarkDiff (100% offline).
 * - Converts spreadsheet TSV clipboard text into clean GFM Markdown tables.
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

/**
 * Format a Date into a compact UTC-ish timestamp safe for filenames.
 *
 * @param {Date} [now]
 * @returns {string}
 */
function timestampSuffix(now = new Date()) {
  const pad = (n) => String(n).padStart(2, "0");
  return (
    `${now.getFullYear()}${pad(now.getMonth() + 1)}${pad(now.getDate())}_` +
    `${pad(now.getHours())}${pad(now.getMinutes())}${pad(now.getSeconds())}`
  );
}

/**
 * Escape a cell value for safe use inside a GFM Markdown table.
 *
 * @param {string} raw
 * @returns {string}
 */
function escapeTableCell(raw) {
  return raw.replace(/\r?\n/g, " ").replace(/\|/g, "\\|").trim();
}

/**
 * Convert tab-separated spreadsheet clipboard text into a GFM Markdown table.
 * Returns null if the input does not look like a multi-row, multi-column table.
 *
 * @param {string} text
 * @returns {string | null}
 */
export function parseTsvToMarkdownTable(text) {
  if (!text || !text.includes("\t")) return null;
  const rawLines = text
    .replace(/\r\n/g, "\n")
    .replace(/\r/g, "\n")
    .split("\n");

  // Drop only leading/trailing completely empty lines.
  while (rawLines.length && rawLines[0].trim() === "") rawLines.shift();
  while (rawLines.length && rawLines[rawLines.length - 1].trim() === "") {
    rawLines.pop();
  }

  // Require at least 2 rows (header + 1 data row) and tabs on every non-empty row.
  if (rawLines.length < 2) return null;
  if (!rawLines.every((line) => line.includes("\t"))) return null;

  const rows = rawLines.map((line) => line.split("\t").map(escapeTableCell));
  const colCount = Math.max(...rows.map((r) => r.length));
  if (colCount < 2) return null;

  const padRow = (row) => {
    const padded = row.slice();
    while (padded.length < colCount) padded.push("");
    return `| ${padded.join(" | ")} |`;
  };

  const headerLine = padRow(rows[0]);
  const sepLine = `| ${Array(colCount).fill("---").join(" | ")} |`;
  const bodyLines = rows.slice(1).map(padRow);
  return [headerLine, sepLine, ...bodyLines].join("\n");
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

  // 1. Check DataTransferItemList first (handles pasted screenshots cleanly).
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

  // 2. Fallback to DataTransfer.files (handles drag-and-drop from OS file manager).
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
