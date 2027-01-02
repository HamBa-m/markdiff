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

export async function getLogs(tail = 200) {
  const res = await request(`/api/logs?tail=${encodeURIComponent(tail)}`);
  return res.json();
}

export async function listFiles() {
  const res = await request("/api/files");
  return res.json();
}

export async function listProjects() {
  const res = await request("/api/projects");
  return res.json();
}

export async function createProject(name, title = "Abstract", initialContent = "") {
  const res = await request("/api/projects", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      name,
      title,
      initial_content: initialContent,
    }),
  });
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

function docBase(filename, projectId = null) {
  if (projectId) return `/api/projects/${encodeURIComponent(projectId)}`;
  return `/api/files/${encodeURIComponent(filename)}`;
}

export async function loadFile(filename, projectId = null) {
  const res = await request(docBase(filename, projectId));
  return res.json();
}

export async function saveFile(
  filename,
  blocks,
  newFilename = null,
  projectId = null,
  metadata = null,
  referencesBib = null
) {
  if (projectId && newFilename) {
    // Save As from a project creates a brand new isolated project repo.
    const created = await createProject(newFilename, blocks[0]?.title || "Abstract", "");
    return saveFile(
      created.filename,
      blocks,
      null,
      created.project_id,
      metadata,
      referencesBib
    );
  }
  const res = await request(docBase(filename, projectId), {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      blocks,
      metadata,
      references_bib: referencesBib,
      new_filename: newFilename,
    }),
  });
  return res.json();
}

export async function deleteFile(filename, projectId = null) {
  const res = await request(docBase(filename, projectId), {
    method: "DELETE",
  });
  return res.json();
}

export async function getHistory(filename, projectId = null) {
  const res = await request(`${docBase(filename, projectId)}/history`);
  return res.json();
}

export async function commitFile(
  filename,
  message,
  blocks,
  projectId = null,
  metadata = null,
  referencesBib = null
) {
  const res = await request(`${docBase(filename, projectId)}/commit`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      message,
      blocks,
      metadata,
      references_bib: referencesBib,
    }),
  });
  return res.json();
}

export async function revertFile(filename, commitHash, projectId = null) {
  const res = await request(`${docBase(filename, projectId)}/revert`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ commit_hash: commitHash }),
  });
  return res.json();
}

export async function getDiff(filename, baseline = "", projectId = null) {
  const query = baseline ? `?baseline=${encodeURIComponent(baseline)}` : "";
  const res = await request(`${docBase(filename, projectId)}/diff${query}`);
  return res.json();
}

export async function uploadFigure(file, projectId = null) {
  const url = projectId
    ? `/api/projects/${encodeURIComponent(projectId)}/figures`
    : "/api/figures";
  const form = new FormData();
  form.append("file", file);
  const res = await request(url, {
    method: "POST",
    body: form,
  });
  return res.json();
}

export async function renameProject(projectId, newName) {
  const res = await request(`/api/projects/${encodeURIComponent(projectId)}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name: newName }),
  });
  return res.json();
}

export async function listTemplates() {
  const res = await request("/api/templates");
  return res.json();
}

export async function uploadTemplate(
  file,
  { name = "", type = "", options = "", preamble = "" } = {}
) {
  const form = new FormData();
  form.append("file", file);
  if (name) form.append("name", name);
  if (type) form.append("type", type);
  if (options) form.append("options", options);
  if (preamble) form.append("preamble", preamble);
  const res = await request("/api/templates", {
    method: "POST",
    body: form,
  });
  return res.json();
}

export async function updateTemplate(filename, { name, type, options, preamble }) {
  const res = await request(`/api/templates/${encodeURIComponent(filename)}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ name, type, options, preamble }),
  });
  return res.json();
}

export async function deleteTemplate(filename) {
  const res = await request(`/api/templates/${encodeURIComponent(filename)}`, {
    method: "DELETE",
  });
  return res.json();
}

export async function exportLatex(
  filename,
  blocks,
  projectId = null,
  metadata = null,
  referencesBib = null
) {
  const body = { blocks };
  if (metadata) {
    if (metadata.title) body.title = metadata.title;
    if (metadata.author) body.author = metadata.author;
    if (metadata.email !== undefined) body.email = metadata.email;
    if (metadata.date !== undefined) body.date = metadata.date;
    if (Array.isArray(metadata.authors)) body.authors = metadata.authors;
  }
  if (referencesBib !== null) body.references_bib = referencesBib;
  const res = await request(`${docBase(filename, projectId)}/export/latex`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  return res.json();
}

export async function exportPdf(
  filename,
  blocks,
  projectId = null,
  metadata = null,
  referencesBib = null
) {
  const body = { blocks };
  if (metadata) {
    if (metadata.title) body.title = metadata.title;
    if (metadata.author) body.author = metadata.author;
    if (metadata.email !== undefined) body.email = metadata.email;
    if (metadata.date !== undefined) body.date = metadata.date;
    if (Array.isArray(metadata.authors)) body.authors = metadata.authors;
  }
  if (referencesBib !== null) body.references_bib = referencesBib;
  const res = await request(`${docBase(filename, projectId)}/export/pdf`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  return res.blob();
}

export async function parseTable(file, { delimiter = null, sheet = null } = {}) {
  const form = new FormData();
  form.append("file", file);
  const params = new URLSearchParams();
  if (delimiter) params.set("delimiter", delimiter);
  if (sheet) params.set("sheet", sheet);
  const qs = params.toString() ? `?${params.toString()}` : "";
  const res = await request(`/api/tables/parse${qs}`, {
    method: "POST",
    body: form,
  });
  return res.json();
}
