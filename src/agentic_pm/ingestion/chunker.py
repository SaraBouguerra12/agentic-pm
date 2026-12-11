import re

from agentic_pm.ingestion.models import Chunk

_ATX = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$")
_NUMBER = re.compile(r"^(\d+(?:\.\d+)*)[.)]?\s+")
_NUMBERED_HEADING = re.compile(r"^\d+(?:\.\d+)*[.)]?\s+[A-Z][^\n]{0,80}$")
_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")


def _clean_heading(text: str) -> str:
    return re.sub(r"[*_`]+", "", text).strip()


def _heading_of(line: str, use_numbered_fallback: bool) -> tuple[int, str] | None:
    """Return (level, title) if the line is a heading."""
    match = _ATX.match(line)
    if match:
        return len(match.group(1)), _clean_heading(match.group(2))
    if use_numbered_fallback and _NUMBERED_HEADING.match(line.strip()):
        title = line.strip()
        if not title.endswith((".", ":", ";", ",")) and len(title.split()) <= 12:
            number = _NUMBER.match(title)
            return (number.group(1).count(".") + 1 if number else 1), title
    return None


def _split_long(block: str, max_chars: int) -> list[str]:
    """Split one oversized block by lines (repeating table headers) or sentences."""
    lines = block.splitlines()
    if len(lines) > 1:
        is_table = lines[0].lstrip().startswith("|")
        header = lines[:2] if is_table else []
        parts: list[str] = []
        current = list(header)
        for line in lines[len(header) :]:
            candidate = "\n".join([*current, line])
            if len(candidate) > max_chars and len(current) > len(header):
                parts.append("\n".join(current))
                current = list(header)
            current.append(line)
        parts.append("\n".join(current))
        return parts

    parts, current = [], ""
    for sentence in _SENTENCE_END.split(block):
        while len(sentence) > max_chars:
            parts.append(sentence[:max_chars])
            sentence = sentence[max_chars:]
        if current and len(current) + 1 + len(sentence) > max_chars:
            parts.append(current)
            current = sentence
        else:
            current = f"{current} {sentence}".strip()
    if current:
        parts.append(current)
    return parts


def _pack(blocks: list[str], max_chars: int) -> list[str]:
    pieces: list[str] = []
    current = ""
    for block in blocks:
        for part in [block] if len(block) <= max_chars else _split_long(block, max_chars):
            if current and len(current) + 2 + len(part) > max_chars:
                pieces.append(current)
                current = part
            else:
                current = f"{current}\n\n{part}" if current else part
    if current:
        pieces.append(current)
    return pieces


def split_markdown(markdown: str, max_chars: int = 1500) -> list[Chunk]:
    """Split Markdown into section-aware chunks of at most ~max_chars characters."""
    lines = markdown.splitlines()
    use_fallback = not any(_ATX.match(line) for line in lines)

    sections: list[tuple[list[str], str | None, list[str]]] = []
    stack: list[tuple[int, str]] = []
    path: list[str] = []
    number: str | None = None
    body: list[str] = []
    in_fence = False

    def flush() -> None:
        if "\n".join(body).strip():
            sections.append((path or ["Preamble"], number, body))

    for line in lines:
        if line.strip().startswith("```"):
            in_fence = not in_fence
        heading = None if in_fence else _heading_of(line, use_fallback)
        if heading:
            flush()
            level, title = heading
            while stack and stack[-1][0] >= level:
                stack.pop()
            stack.append((level, title))
            path = [t for _, t in stack]
            found = _NUMBER.match(title)
            number = found.group(1) if found else None
            body = []
        else:
            body.append(line)
    flush()

    chunks: list[Chunk] = []
    for section_path, section_number, section_lines in sections:
        text = "\n".join(section_lines).strip()
        blocks = [b.strip() for b in re.split(r"\n\s*\n", text) if b.strip()]
        for piece in _pack(blocks, max_chars):
            chunks.append(
                Chunk(
                    order=len(chunks),
                    section_number=section_number,
                    section_path=section_path,
                    text=piece,
                    has_table=any(ln.lstrip().startswith("|") for ln in piece.splitlines()),
                )
            )
    return chunks
