"""Token-level visual diff engine implementing the 4-color MarkDiff semantics.

Color semantics (from design.md + decision 3A):
- `legacy` (black): unchanged text
- `add`    (green): standalone insertion
- `delete` (red):   standalone deletion
- `edit`   (blue):  adjacent delete+insert replacement at the same position

Atomic tokenization ensures display math (`$$...$$`), inline math (`$...$`),
and fenced code blocks are never torn in half by diff spans.
"""

from __future__ import annotations

import difflib
import re

from backend.models import Block, BlockDiff, DiffSpan

# Order matters: fenced code blocks -> display math -> inline math ->
# words/identifiers -> whitespace -> single punctuation characters.
TOKEN_RE = re.compile(
    r"```[\s\S]*?```"
    r"|\$\$[\s\S]*?\$\$"
    r"|\$(?!\s)(?:\\.|[^$\n])+?(?<!\s)\$"
    r"|\s+"
    r"|[A-Za-z0-9_]+"
    r"|[^\sA-Za-z0-9_]"
)


def _is_math_token(text: str) -> bool:
    return (text.startswith("$$") and text.endswith("$$") and len(text) >= 4) or (
        text.startswith("$") and text.endswith("$") and len(text) >= 2
    )


def _is_code_token(text: str) -> bool:
    return text.startswith("```") and text.endswith("```") and len(text) >= 6


def tokenize(text: str) -> list[str]:
    """Split Markdown text into atomic tokens keeping math and code intact."""
    if not text:
        return []
    return TOKEN_RE.findall(text)


def compute_text_spans(old_text: str, new_text: str) -> list[DiffSpan]:
    """Compute merged 4-state diff spans between `old_text` and `new_text`."""
    if old_text == new_text:
        return [DiffSpan(kind="legacy", text=new_text)] if new_text else []

    old_tokens = tokenize(old_text)
    new_tokens = tokenize(new_text)
    matcher = difflib.SequenceMatcher(a=old_tokens, b=new_tokens, autojunk=False)

    raw_spans: list[DiffSpan] = []
    for tag, i1, i2, j1, j2 in matcher.get_opcodes():
        old_chunk = "".join(old_tokens[i1:i2])
        new_chunk = "".join(new_tokens[j1:j2])

        if tag == "equal":
            if new_chunk:
                raw_spans.append(
                    DiffSpan(
                        kind="legacy",
                        text=new_chunk,
                        is_math=_is_math_token(new_chunk),
                        is_code=_is_code_token(new_chunk),
                    )
                )
        elif tag == "insert":
            if new_chunk:
                raw_spans.append(
                    DiffSpan(
                        kind="add",
                        text=new_chunk,
                        is_math=_is_math_token(new_chunk),
                        is_code=_is_code_token(new_chunk),
                    )
                )
        elif tag == "delete":
            if old_chunk:
                raw_spans.append(
                    DiffSpan(
                        kind="delete",
                        text=old_chunk,
                        is_math=_is_math_token(old_chunk),
                        is_code=_is_code_token(old_chunk),
                    )
                )
        elif tag == "replace":
            # Adjacent delete + insert heuristic (decision 3A): render as blue edit.
            raw_spans.append(
                DiffSpan(
                    kind="edit",
                    text=new_chunk,
                    old_text=old_chunk,
                    is_math=_is_math_token(new_chunk),
                    is_code=_is_code_token(new_chunk),
                )
            )

    return _merge_adjacent_spans(raw_spans)


def _merge_adjacent_spans(spans: list[DiffSpan]) -> list[DiffSpan]:
    """Merge consecutive plain spans of the same kind for cleaner HTML output."""
    merged: list[DiffSpan] = []
    for span in spans:
        if (
            merged
            and merged[-1].kind == span.kind
            and not merged[-1].is_math
            and not span.is_math
            and not merged[-1].is_code
            and not span.is_code
            and span.kind != "edit"
            and merged[-1].kind != "edit"
        ):
            merged[-1].text += span.text
        else:
            merged.append(span)
    return merged


def diff_documents(
    baseline_blocks: list[Block], working_blocks: list[Block]
) -> tuple[list[BlockDiff], dict[str, int]]:
    """Compare baseline and working block lists while preserving block order.

    Returns `(block_diffs, summary_counts)`.
    """
    baseline_map = {b.id: b for b in baseline_blocks}
    working_ids = {b.id for b in working_blocks}

    results: list[BlockDiff] = []
    summary = {"legacy": 0, "add": 0, "edit": 0, "delete": 0}

    # Walk working blocks in current order.
    for w_block in working_blocks:
        b_block = baseline_map.get(w_block.id)
        if b_block is None:
            summary["add"] += 1
            results.append(
                BlockDiff(
                    id=w_block.id,
                    status="add",
                    title=w_block.title,
                    content=w_block.content,
                    spans=(
                        [DiffSpan(kind="add", text=w_block.content)]
                        if w_block.content
                        else []
                    ),
                )
            )
            continue

        title_changed = b_block.title != w_block.title
        content_changed = b_block.content != w_block.content
        if not title_changed and not content_changed:
            summary["legacy"] += 1
            results.append(
                BlockDiff(
                    id=w_block.id,
                    status="legacy",
                    title=w_block.title,
                    content=w_block.content,
                    spans=(
                        [DiffSpan(kind="legacy", text=w_block.content)]
                        if w_block.content
                        else []
                    ),
                )
            )
        else:
            summary["edit"] += 1
            results.append(
                BlockDiff(
                    id=w_block.id,
                    status="edit",
                    title=w_block.title,
                    old_title=b_block.title if title_changed else None,
                    title_changed=title_changed,
                    content=w_block.content,
                    old_content=b_block.content if content_changed else None,
                    spans=compute_text_spans(b_block.content, w_block.content),
                )
            )

    # Append deleted blocks right after their predecessor in baseline order.
    for idx, b_block in enumerate(baseline_blocks):
        if b_block.id in working_ids:
            continue
        summary["delete"] += 1
        deleted_diff = BlockDiff(
            id=b_block.id,
            status="delete",
            title=b_block.title,
            content=b_block.content,
            spans=(
                [DiffSpan(kind="delete", text=b_block.content)]
                if b_block.content
                else []
            ),
        )
        # Insert after the closest preceding surviving block if possible.
        insert_pos = len(results)
        if idx > 0:
            prev_id = baseline_blocks[idx - 1].id
            for r_idx, existing in enumerate(results):
                if existing.id == prev_id:
                    insert_pos = r_idx + 1
                    break
        results.insert(insert_pos, deleted_diff)

    return results, summary
