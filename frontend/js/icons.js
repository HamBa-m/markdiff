/**
 * Lightweight, 100% offline inline SVG icons (Lucide-style 24x24 stroke).
 * Zero external network dependencies or icon fonts required.
 */

const ICON_PATHS = {
  undo: '<path d="M9 14 4 9l5-5"/><path d="M4 9h10.5a5.5 5.5 0 0 1 5.5 5.5a5.5 5.5 0 0 1-5.5 5.5H11"/>',
  redo: '<path d="m15 14 5-5-5-5"/><path d="M20 9H9.5A5.5 5.5 0 0 0 4 14.5A5.5 5.5 0 0 0 9.5 20H13"/>',
  plus: '<path d="M12 5v14"/><path d="M5 12h14"/>',
  image:
    '<rect width="18" height="18" x="3" y="3" rx="2" ry="2"/><circle cx="9" cy="9" r="2"/><path d="m21 15-3.086-3.086a2 2 0 0 0-2.828 0L6 21"/>',
  scissors:
    '<circle cx="6" cy="6" r="3"/><path d="M8.12 8.12 12 12"/><path d="M20 4 8.12 15.88"/><circle cx="6" cy="18" r="3"/><path d="M14.8 14.8 20 20"/>',
  rows: '<rect width="18" height="6" x="3" y="4" rx="1.5"/><rect width="18" height="6" x="3" y="14" rx="1.5"/>',
  merge: '<path d="m8 9 4-4 4 4"/><path d="M12 5v9"/><path d="M5 19h14"/>',
  arrowUp: '<path d="m5 12 7-7 7 7"/><path d="M12 19V5"/>',
  arrowDown: '<path d="M12 5v14"/><path d="m19 12-7 7-7-7"/>',
  x: '<path d="M18 6 6 18"/><path d="m6 6 12 12"/>',
  bell: '<path d="M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9"/><path d="M10.3 21a1.94 1.94 0 0 0 3.4 0"/>',
  sigma: '<path d="M18 7V5a1 1 0 0 0-1-1H6.5a.5.5 0 0 0-.4.8l4.5 6a2 2 0 0 1 0 2.4l-4.5 6a.5.5 0 0 0 .4.8H17a1 1 0 0 0 1-1v-2"/>',
  table: '<rect width="18" height="18" x="3" y="3" rx="2"/><path d="M3 9h18"/><path d="M3 15h18"/><path d="M9 3v18"/>',
  chevronDown: '<path d="m6 9 6 6 6-6"/>',
};

/**
 * Create an inline SVG icon element.
 *
 * @param {keyof typeof ICON_PATHS} name
 * @param {number} [size=14]
 * @returns {SVGElement}
 */
export function createIcon(name, size = 14) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("class", "md-icon");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("width", String(size));
  svg.setAttribute("height", String(size));
  svg.setAttribute("fill", "none");
  svg.setAttribute("stroke", "currentColor");
  svg.setAttribute("stroke-width", "1.9");
  svg.setAttribute("stroke-linecap", "round");
  svg.setAttribute("stroke-linejoin", "round");
  svg.setAttribute("aria-hidden", "true");
  svg.innerHTML = ICON_PATHS[name] || "";
  return svg;
}

/**
 * Build a button containing a crisp SVG icon and optional text label.
 *
 * @param {keyof typeof ICON_PATHS} iconName
 * @param {string} label
 * @param {string} className
 * @param {() => void} onClick
 * @param {number} [iconSize=13]
 * @returns {HTMLButtonElement}
 */
export function makeIconBtn(iconName, label, className, onClick, iconSize = 13) {
  const btn = document.createElement("button");
  btn.type = "button";
  btn.className = className;
  btn.appendChild(createIcon(iconName, iconSize));
  if (label) {
    const span = document.createElement("span");
    span.textContent = label;
    btn.appendChild(span);
  }
  btn.addEventListener("click", onClick);
  return btn;
}
