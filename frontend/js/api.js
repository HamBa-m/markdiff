/**
 * Thin Fetch API wrapper for the MarkDiff FastAPI backend.
 */

async function request(url, options = {}) {
  const res = await fetch(url, options);
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      if (body && body.detail) detail = body.detail;
    } catch (_) {
      // Ignore non-JSON error bodies.
    }
    throw new Error(detail);
  }
  return res;
}

export async function getHealth() {
  const res = await request("/api/health");
  return res.json();
}

export async function getSettings() {
  const res = await request("/api/settings");
  return res.json();
}

export async function updateSettings(settings) {
  const res = await request("/api/settings", {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(settings),
  });
  return res.json();
}

export async function listFiles() {
  const res = await request("/api/files");
  return res.json();
}

export async function createFile(filename, title = "Introduction", initialContent = "") {
  const res = await request("/api/files", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      filename,
      title,
      initial_content: initialContent,
    }),
  });
  return res.json();
}

export async function loadFile(filename) {
  const res = await request(`/api/files/${encodeURIComponent(filename)}`);
  return res.json();
}

export async function saveFile(filename, blocks, newFilename = null) {
  const res = await request(`/api/files/${encodeURIComponent(filename)}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ blocks, new_filename: newFilename }),
  });
  return res.json();
}

export async function deleteFile(filename) {
  const res = await request(`/api/files/${encodeURIComponent(filename)}`, {
    method: "DELETE",
  });
  return res.json();
}

export async function getHistory(filename) {
  const res = await request(`/api/files/${encodeURIComponent(filename)}/history`);
  return res.json();
}

export async function commitFile(filename, message, blocks) {
  const res = await request(`/api/files/${encodeURIComponent(filename)}/commit`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ message, blocks }),
  });
  return res.json();
}

export async function revertFile(filename, commitHash) {
  const res = await request(`/api/files/${encodeURIComponent(filename)}/revert`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ commit_hash: commitHash }),
  });
  return res.json();
}

export async function getDiff(filename, baseline = "") {
  const query = baseline ? `?baseline=${encodeURIComponent(baseline)}` : "";
  const res = await request(`/api/files/${encodeURIComponent(filename)}/diff${query}`);
  return res.json();
}

export async function uploadFigure(file) {
  const form = new FormData();
  form.append("file", file);
  const res = await request("/api/figures", {
    method: "POST",
    body: form,
  });
  return res.json();
}

export async function listTemplates() {
  const res = await request("/api/templates");
  return res.json();
}

export async function uploadTemplate(file) {
  const form = new FormData();
  form.append("file", file);
  const res = await request("/api/templates", {
    method: "POST",
    body: form,
  });
  return res.json();
}

export async function deleteTemplate(filename) {
  const res = await request(`/api/templates/${encodeURIComponent(filename)}`, {
    method: "DELETE",
  });
  return res.json();
}

export async function exportLatex(filename, blocks) {
  const res = await request(`/api/files/${encodeURIComponent(filename)}/export/latex`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ blocks }),
  });
  return res.json();
}

export async function exportPdf(filename, blocks) {
  const res = await request(`/api/files/${encodeURIComponent(filename)}/export/pdf`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ blocks }),
  });
  return res.blob();
}
