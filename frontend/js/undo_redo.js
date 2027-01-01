/**
 * Pure snapshot-based Undo / Redo history stack for MarkDiff.
 * Stores deep clones of { blocks, metadata, referencesBib } so both
 * structural actions (Slice, Split, Merge, Move, Add, Delete) and
 * grouped text edits can be undone and redone losslessly.
 */

function cloneSnapshot(snapshot) {
  if (typeof structuredClone === "function") {
    return structuredClone(snapshot);
  }
  return JSON.parse(JSON.stringify(snapshot));
}

function serializeSnapshot(snapshot) {
  return JSON.stringify(snapshot);
}

/**
 * Create a bounded snapshot history stack.
 *
 * @param {{ maxDepth?: number }} [options]
 */
export function createHistoryStack({ maxDepth = 50 } = {}) {
  let undoStack = []; // entries: { snapshot, serialized, label }
  let redoStack = [];
  let current = null; // { snapshot, serialized, label }

  function reset(snapshot, label = "Initial") {
    const cloned = cloneSnapshot(snapshot);
    current = {
      snapshot: cloned,
      serialized: serializeSnapshot(cloned),
      label,
    };
    undoStack = [];
    redoStack = [];
  }

  /**
   * Record the *new* state after a mutation.
   * No-ops if the serialized snapshot matches the current head.
   *
   * @param {object} snapshot
   * @param {string} [label]
   * @returns {boolean} true if a new entry was pushed
   */
  function push(snapshot, label = "Edit") {
    const cloned = cloneSnapshot(snapshot);
    const serialized = serializeSnapshot(cloned);
    if (current && current.serialized === serialized) {
      return false;
    }
    if (current) {
      undoStack.push(current);
      if (undoStack.length > maxDepth) {
        undoStack.shift();
      }
    }
    current = { snapshot: cloned, serialized, label };
    redoStack = [];
    return true;
  }

  function undo() {
    if (!undoStack.length || !current) return null;
    const label = current.label;
    redoStack.push(current);
    current = undoStack.pop();
    return {
      snapshot: cloneSnapshot(current.snapshot),
      label,
    };
  }

  function redo() {
    if (!redoStack.length || !current) return null;
    undoStack.push(current);
    current = redoStack.pop();
    return {
      snapshot: cloneSnapshot(current.snapshot),
      label: current.label,
    };
  }

  return {
    reset,
    push,
    undo,
    redo,
    canUndo: () => undoStack.length > 0,
    canRedo: () => redoStack.length > 0,
    undoDepth: () => undoStack.length,
    redoDepth: () => redoStack.length,
    peekUndoLabel: () => (current && undoStack.length ? current.label : null),
    peekRedoLabel: () =>
      redoStack.length ? redoStack[redoStack.length - 1].label : null,
  };
}
