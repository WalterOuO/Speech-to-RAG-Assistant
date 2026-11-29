"""Transcript chunking helpers: sentence splitting, sentence-aligned chunks, and the episode header.

ASR transcripts come as one long line, so the default character splitter cuts mid-sentence; with
CHUNK_STRATEGY="sentences" chunks end at sentence ends instead. The header ("Episode: <name>" and, with
a summary, "Summary: <text>") is prepended to each chunk so the episode is part of what gets embedded,
matched by BM25 and shown to the LLM. Uploads carry no metadata, so the name comes from the filename.
"""
import re
from pathlib import Path

_CUT = re.compile(r"[.?!][\"')\]]*\s+")
_ABBREVIATIONS = {"mr", "mrs", "ms", "dr", "st", "jr", "sr", "vs", "mt", "ft"}
_WORD = re.compile(r"\S+\s*|\s+")  # findall() pieces join back to the text, leading whitespace included


def _is_abbreviation(text: str, period: int) -> bool:
    word = re.search(r"([A-Za-z]+)$", text[:period])
    return text[period] == "." and word is not None and word.group(1).lower() in _ABBREVIATIONS


def split_sentences(text: str) -> list[str]:
    """Cut after each sentence end (.?! plus closing quotes) and the whitespace that follows it, except after
    a title abbreviation such as "St." or "Mr.". "".join() == text."""
    if not text:
        return []
    cuts = [0] + [m.end() for m in _CUT.finditer(text)
                  if m.end() < len(text) and not _is_abbreviation(text, m.start())] + [len(text)]
    return [text[a:b] for a, b in zip(cuts, cuts[1:])]


def _fit(piece: str, max_chars: int) -> list[str]:
    """`piece` cut at whitespace into parts of at most max_chars (a longer word is cut where it must)."""
    if len(piece) <= max_chars:
        return [piece]
    parts, cur = [], ""
    for w in _WORD.findall(piece):
        while len(w) > max_chars:  # a single word longer than a chunk
            if cur:
                parts.append(cur)
                cur = ""
            parts.append(w[:max_chars])
            w = w[max_chars:]
        if cur and len(cur) + len(w) > max_chars:
            parts.append(cur)
            cur = ""
        cur += w
    return parts + ([cur] if cur else [])


def sentence_chunks(text: str, max_chars: int, overlap_sentences: int = 0) -> list[str]:
    """Whole sentences packed into chunks of at most max_chars; each chunk after the first starts with the
    previous chunk's last `overlap_sentences` sentences. Without overlap, "".join() == text."""
    pieces = [p for s in split_sentences(text) for p in _fit(s, max_chars)]
    chunks, cur = [], []
    for p in pieces:
        if cur and len("".join(cur)) + len(p) > max_chars:
            chunks.append("".join(cur))
            cur = cur[-overlap_sentences:] if overlap_sentences else []
            if cur and len("".join(cur)) + len(p) > max_chars:
                cur = []
        cur.append(p)
    if cur:
        chunks.append("".join(cur))
    return chunks


def episode_name(filename: str) -> str:
    """The upload's filename without extension, with "_" and "-" read as spaces."""
    name = Path(filename).stem if Path(filename).suffix else filename
    return re.sub(r"\s+", " ", re.sub(r"[_-]", " ", name)).strip()


def build_header(filename: str, summary: str | None) -> str:
    header = f"Episode: {episode_name(filename)}\n"
    return header + (f"Summary: {summary.strip()}\n" if summary else "")
