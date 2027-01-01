/**
 * Notification Center: menubar Bell history drawer + bottom-right corner toast stack.
 * Supports four severities: "success" | "info" | "warning" | "error".
 */

const MAX_ENTRIES = 50;

function formatTime(date = new Date()) {
  return date.toTimeString().slice(0, 8);
}

export function createNotificationCenter({
  bellBtn,
  badgeEl,
  drawerEl,
  toastContainerEl,
  onShowDetails,
}) {
  const entries = [];
  let unread = 0;
  let filter = "all"; // "all" | "error"
  let isOpen = false;

  function updateBadge() {
    if (!badgeEl) return;
    if (unread > 0) {
      badgeEl.textContent = unread > 99 ? "99+" : String(unread);
      badgeEl.classList.remove("hidden");
    } else {
      badgeEl.classList.add("hidden");
    }
  }

  function buildDrawerHeader() {
    const header = document.createElement("div");
    header.className = "notif-drawer-header";

    const title = document.createElement("span");
    title.className = "notif-drawer-title";
    title.textContent = "Notifications";

    const controls = document.createElement("div");
    controls.className = "notif-drawer-controls";

    const allBtn = document.createElement("button");
    allBtn.type = "button";
    allBtn.className = `small-btn${filter === "all" ? " active-tab" : ""}`;
    allBtn.textContent = "All";
    allBtn.addEventListener("click", () => {
      filter = "all";
      renderDrawer();
    });

    const errBtn = document.createElement("button");
    errBtn.type = "button";
    errBtn.className = `small-btn${filter === "error" ? " active-tab" : ""}`;
    errBtn.textContent = "Errors";
    errBtn.addEventListener("click", () => {
      filter = "error";
      renderDrawer();
    });

    const clearBtn = document.createElement("button");
    clearBtn.type = "button";
    clearBtn.className = "icon-btn";
    clearBtn.textContent = "Clear";
    clearBtn.title = "Clear notification history";
    clearBtn.addEventListener("click", () => {
      entries.length = 0;
      unread = 0;
      updateBadge();
      renderDrawer();
    });

    controls.append(allBtn, errBtn, clearBtn);
    header.append(title, controls);
    return header;
  }

  function renderDrawer() {
    drawerEl.innerHTML = "";
    drawerEl.appendChild(buildDrawerHeader());

    const list = document.createElement("div");
    list.className = "notif-list";

    const visible =
      filter === "error"
        ? entries.filter((e) => e.severity === "error")
        : entries;

    if (!visible.length) {
      const empty = document.createElement("div");
      empty.className = "notif-empty";
      empty.textContent =
        filter === "error" ? "No errors recorded." : "No notifications yet.";
      list.appendChild(empty);
      drawerEl.appendChild(list);
      return;
    }

    for (const entry of visible) {
      const row = document.createElement("div");
      row.className = `notif-item notif-${entry.severity}`;

      const dot = document.createElement("span");
      dot.className = `notif-dot dot-${entry.severity}`;

      const body = document.createElement("div");
      body.className = "notif-body";

      const msg = document.createElement("div");
      msg.className = "notif-msg";
      msg.textContent = entry.summary;

      const meta = document.createElement("div");
      meta.className = "notif-meta";
      meta.textContent = `${entry.time} · ${entry.severity.toUpperCase()}`;

      body.append(msg, meta);

      if (entry.detail && typeof onShowDetails === "function") {
        const detBtn = document.createElement("button");
        detBtn.type = "button";
        detBtn.className = "small-btn notif-detail-btn";
        detBtn.textContent = "Details";
        detBtn.addEventListener("click", () => {
          closeDrawer();
          onShowDetails(entry.detail, entry.title || "Error Details");
        });
        body.appendChild(detBtn);
      }

      row.append(dot, body);
      list.appendChild(row);
    }

    drawerEl.appendChild(list);
  }

  function openDrawer() {
    isOpen = true;
    unread = 0;
    updateBadge();
    renderDrawer();
    drawerEl.classList.remove("hidden");
    bellBtn.classList.add("mb-active");
  }

  function closeDrawer() {
    isOpen = false;
    drawerEl.classList.add("hidden");
    bellBtn.classList.remove("mb-active");
  }

  function spawnToast(entry) {
    if (!toastContainerEl) return;
    const toast = document.createElement("div");
    toast.className = `toast-card toast-${entry.severity}`;

    const dot = document.createElement("span");
    dot.className = `notif-dot dot-${entry.severity}`;

    const text = document.createElement("span");
    text.className = "toast-text";
    text.textContent = entry.summary;

    const actions = document.createElement("div");
    actions.className = "toast-actions";

    if (entry.detail && typeof onShowDetails === "function") {
      const detBtn = document.createElement("button");
      detBtn.type = "button";
      detBtn.className = "small-btn";
      detBtn.textContent = "Details";
      detBtn.addEventListener("click", () => {
        toast.remove();
        onShowDetails(entry.detail, entry.title || "Error Details");
      });
      actions.appendChild(detBtn);
    }

    const closeBtn = document.createElement("button");
    closeBtn.type = "button";
    closeBtn.className = "icon-btn";
    closeBtn.textContent = "×";
    closeBtn.setAttribute("aria-label", "Dismiss notification");
    closeBtn.addEventListener("click", () => toast.remove());
    actions.appendChild(closeBtn);

    toast.append(dot, text, actions);
    toastContainerEl.appendChild(toast);

    // Keep errors sticky until dismissed; auto-dismiss others.
    if (entry.severity !== "error") {
      const timeoutMs = entry.severity === "warning" ? 5000 : 3800;
      setTimeout(() => toast.remove(), timeoutMs);
    }
  }

  function push(severity, message, { detail = null, title = null, toast = true } = {}) {
    const clean = String(message || "").trim();
    if (!clean) return;
    const firstLine = clean.split("\n")[0];
    const summary =
      firstLine.length > 100 ? `${firstLine.slice(0, 97)}...` : firstLine;
    const fullDetail =
      detail || (clean.includes("\n") || clean.length > 90 ? clean : null);

    const entry = {
      id: `${Date.now()}-${Math.random().toString(16).slice(2, 6)}`,
      severity: ["success", "info", "warning", "error"].includes(severity)
        ? severity
        : "info",
      summary,
      detail: fullDetail,
      title,
      time: formatTime(),
    };

    entries.unshift(entry);
    if (entries.length > MAX_ENTRIES) {
      entries.length = MAX_ENTRIES;
    }

    if (!isOpen) {
      unread += 1;
      updateBadge();
    } else {
      renderDrawer();
    }

    if (toast) {
      spawnToast(entry);
    }
  }

  drawerEl.addEventListener("click", (e) => {
    e.stopPropagation();
  });

  bellBtn.addEventListener("click", (e) => {
    e.stopPropagation();
    if (isOpen) {
      closeDrawer();
    } else {
      openDrawer();
    }
  });

  document.addEventListener("click", (e) => {
    if (isOpen && !drawerEl.contains(e.target) && !bellBtn.contains(e.target)) {
      closeDrawer();
    }
  });

  return {
    push,
    openDrawer,
    closeDrawer,
    getUnreadCount: () => unread,
  };
}
