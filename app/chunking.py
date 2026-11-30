import re
from pathlib import Path

from app.config import DOCS_EN_DIR

INCLUDE_RE = re.compile(r'^\s*\{\*\s*(?P<path>\S+).*?\*\}\s*$')
HEADING_ANCHOR_RE = re.compile(r'^(\s*#{1,6}\s+.*?)\s*\{\s*#[\w-]+\s*\}\s*$')
ADMONITION_OPEN_RE = re.compile(r'^\s*/{3,}\s*(?P<keyword>[a-zA-Z][a-zA-Z-]*)(?:\s*\|\s*(?P<title>.*?))?\s*$')
ADMONITION_CLOSE_RE = re.compile(r'^\s*/{3,}\s*$')
HEADING_RE = re.compile(r'^(#{1,6})\s+(.*\S)\s*$')

CHUNK_CHAR_LIMIT = 2000

# Bump whenever clean()/chunk()/title logic changes. Ingestion hashes it together with
# the document text; without it, a chunking change leaves every old chunk in place
# because the source markdown itself didn't change.
PIPELINE_VERSION = 2


def extract_title(cleaned: str, rel_path: str) -> str:
    """The page's H1 (what readers and citations should show); path-derived fallback."""
    in_fence = False
    for line in cleaned.splitlines():
        if line.strip().startswith("```"):
            in_fence = not in_fence
            continue
        m = None if in_fence else HEADING_RE.match(line)
        if m and len(m.group(1)) == 1:
            return m.group(2)
    return Path(rel_path).stem.replace("-", " ").replace("_", " ").title()


def clean(md_text: str, md_path: Path) -> str:
    out_lines = []
    for line in md_text.splitlines():
        include = INCLUDE_RE.match(line)
        if include:
            target = (DOCS_EN_DIR / include.group("path")).resolve()
            if not target.exists():
                print(f"WARNING: {md_path}: include not found: {include.group('path')}")
                continue
            code = target.read_text().rstrip("\n")
            out_lines.append("```python")
            out_lines.append(code)
            out_lines.append("```")
            continue

        heading = HEADING_ANCHOR_RE.match(line)
        if heading:
            out_lines.append(heading.group(1))
            continue

        if ADMONITION_CLOSE_RE.match(line):
            continue

        admonition = ADMONITION_OPEN_RE.match(line)
        if admonition:
            keyword = admonition.group("keyword").capitalize()
            title = admonition.group("title")
            out_lines.append(f"{keyword}: {title}" if title else f"{keyword}:")
            continue

        out_lines.append(line)
    return "\n".join(out_lines)


def _split_sections(cleaned: str):
    """Yield (level, heading_text, body_lines). Skips heading detection
    while inside a fenced code block, so a '#' comment in example code
    (e.g. a shell comment) is never mistaken for a markdown heading."""
    level, heading_text, body = 0, "", []
    in_fence = False
    for line in cleaned.splitlines():
        if line.strip().startswith("```"):
            in_fence = not in_fence
            body.append(line)
            continue
        m = None if in_fence else HEADING_RE.match(line)
        if m:
            yield level, heading_text, body
            level, heading_text, body = len(m.group(1)), m.group(2), []
        else:
            body.append(line)
    yield level, heading_text, body


def _blocks(text: str):
    """Split into paragraphs separated by blank lines OUTSIDE fenced code.
    A fenced block (even with blank lines inside it) stays one block."""
    blocks, buf, in_fence = [], [], False
    for line in text.splitlines():
        if line.strip().startswith("```"):
            in_fence = not in_fence
            buf.append(line)
            continue
        if not in_fence and line.strip() == "":
            if buf:
                blocks.append("\n".join(buf))
                buf = []
            continue
        buf.append(line)
    if buf:
        blocks.append("\n".join(buf))
    return blocks


def _pack_lines(lines: list[str], limit: int):
    """Greedily pack lines into pieces <= limit chars. Checks on every
    line, not just blank ones, so a long non-blank run can't sail past the
    limit unnoticed. Cuts at the last blank line seen if one exists;
    otherwise hard-cuts (even mid-line) as a last resort."""
    pieces, buf, buf_len, last_blank_in_buf = [], [], 0, None
    for line in lines:
        if len(line) > limit:
            if buf:
                pieces.append(buf)
                buf, buf_len, last_blank_in_buf = [], 0, None
            for i in range(0, len(line), limit):
                pieces.append([line[i:i + limit]])
            continue
        added = len(line) + 1
        if buf_len + added > limit:
            if last_blank_in_buf is not None:
                pieces.append(buf[:last_blank_in_buf])
                buf = buf[last_blank_in_buf + 1:]
            else:
                pieces.append(buf)
                buf = []
            buf_len = sum(len(l) + 1 for l in buf)
            last_blank_in_buf = None
        buf.append(line)
        buf_len += added
        if line.strip() == "":
            last_blank_in_buf = len(buf) - 1
    if buf:
        pieces.append(buf)
    return pieces


def _split_oversized_block(block: str, limit: int):
    """A single block (e.g. one large fenced code example) is itself over
    the limit. Split its interior, re-wrapping the original fence tag
    around each piece so every piece stays independently valid markdown."""
    lines = block.splitlines()
    fenced = len(lines) >= 2 and lines[0].strip().startswith("```") and lines[-1].strip() == "```"
    if fenced:
        open_tag = lines[0]
        body_lines = lines[1:-1]
        overhead = len(open_tag) + 1 + 1 + len("```")
        inner_limit = max(limit - overhead, 100)
        pieces = _pack_lines(body_lines, inner_limit)
        return ["\n".join([open_tag, *p, "```"]) for p in pieces]
    pieces = _pack_lines(lines, limit)
    return ["\n".join(p) for p in pieces]


def _pack(text: str, limit: int):
    pieces, current = [], []
    for block in _blocks(text):
        if len(block) > limit:
            if current:
                pieces.append("\n\n".join(current))
                current = []
            pieces.extend(_split_oversized_block(block, limit))
            continue
        candidate = current + [block]
        if current and len("\n\n".join(candidate)) > limit:
            pieces.append("\n\n".join(current))
            current = [block]
        else:
            current = candidate
    if current:
        pieces.append("\n\n".join(current))
    return [p for p in pieces if p.strip()]


def chunk(cleaned: str, title: str) -> list[str]:
    stack: list[tuple[int, str]] = []
    chunks = []
    for level, heading_text, body_lines in _split_sections(cleaned):
        if level:
            while stack and stack[-1][0] >= level:
                stack.pop()
            stack.append((level, heading_text))
        path = " > ".join(t for _, t in stack) if stack else title
        prefix = f"Title: {title} | Section: {path}\n\n"
        body = "\n".join(body_lines).strip("\n")
        if not body.strip():
            continue
        budget = CHUNK_CHAR_LIMIT - len(prefix)
        for piece in _pack(body, budget):
            chunks.append((path, prefix + piece))
    return chunks