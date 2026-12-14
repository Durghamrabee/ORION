"""Explicit, bounded local document indexing. No auto-scan or cloud fallback."""

from collections import Counter
from io import BytesIO
import math
from pathlib import Path
import re
import time
import unicodedata
from zipfile import ZipFile

from .gateway import http_json

EMBED_MODEL = "bge-m3"
MAX_CHUNKS = 160
CAPACITY = 4096


def sections(name, raw):
    suffix = Path(name).suffix.lower()
    if suffix in {".docx", ".xlsx"}:
        with ZipFile(BytesIO(raw)) as z:
            if len(z.infolist()) > 2000 or sum(f.file_size for f in z.infolist()) > 32 * 1024**2:
                raise ValueError("Office archive too large")
    if suffix == ".pdf":
        from pypdf import PdfReader

        pdf = PdfReader(BytesIO(raw))
        if pdf.is_encrypted or len(pdf.pages) > 200:
            raise ValueError("Unsupported PDF")
        for n, page in enumerate(pdf.pages, 1):
            yield f"p.{n}", page.extract_text() or ""
    elif suffix == ".docx":
        from docx import Document

        doc = Document(BytesIO(raw))
        for n, paragraph in enumerate(doc.paragraphs, 1):
            yield f"¶{n}", paragraph.text
        for t, table in enumerate(doc.tables, 1):
            for n, row in enumerate(table.rows, 1):
                yield f"T{t} R{n}", " | ".join(c.text for c in row.cells)
    elif suffix == ".xlsx":
        from openpyxl import load_workbook

        book = load_workbook(BytesIO(raw), read_only=True, data_only=True, keep_links=False)
        try:
            for sheet in book:
                if (sheet.max_row or 0) > 10000 or (sheet.max_column or 0) > 256:
                    raise ValueError("Sheet too large")
                for n, row in enumerate(sheet.values, 1):
                    yield f"{sheet.title} R{n}", " | ".join(str(v) for v in row if v is not None)
        finally:
            book.close()
    else:
        text = raw.decode("utf-8-sig")
        if "\x00" in text:
            raise ValueError("Binary input")
        for n, line in enumerate(text.splitlines(), 1):
            yield f"L{n}", line


def chunks(name, raw):
    parts = []
    buffer = ""
    start = end = ""
    for n, (location, text) in enumerate(sections(name, raw), 1):
        if n > 12000:
            raise ValueError("Too many rows")
        text = " ".join(text.split())
        for i in range(0, len(text), 700):
            part = text[i : i + 700]
            if buffer and len(buffer) + len(part) >= 700:
                parts.append((start if start == end else f"{start}–{end}", buffer))
                buffer = ""
                if len(parts) >= MAX_CHUNKS:
                    raise ValueError("Split this document into smaller files")
            if not buffer:
                start = location
            end = location
            buffer = (buffer + "\n" + part).strip()
    if buffer:
        parts.append((start if start == end else f"{start}–{end}", buffer))
    if not parts:
        raise ValueError("No extractable text")
    return parts


def embed(texts):
    import numpy as np

    vectors = []
    deadline = time.monotonic() + 65
    for pos in range(0, len(texts), 12):
        remaining = deadline - time.monotonic()
        if remaining < 1:
            raise TimeoutError("Embedding timeout")
        batch = texts[pos : pos + 12]
        result = http_json(
            "http://127.0.0.1:11434/api/embed",
            {"model": EMBED_MODEL, "input": batch, "truncate": False},
            {"Content-Type": "application/json"},
            remaining,
            limit=2**20,
        )
        matrix = np.asarray(result["embeddings"], dtype="<f4")
        if matrix.shape != (len(batch), 1024) or not np.isfinite(matrix).all():
            raise ValueError("Invalid embedding response")
        norms = np.linalg.norm(matrix, axis=1, keepdims=True)
        if not np.isfinite(norms).all() or (norms == 0).any():
            raise ValueError("Invalid vector norm")
        vectors.extend(row.tobytes() for row in matrix / norms)
    return vectors


def index(core, name, semantic):
    parts = chunks(name, core.workspace.read_bytes(name, document=True))
    vectors = embed([body for _, body in parts]) if semantic else [None] * len(parts)
    with core.memory.transaction() as store:
        db = store.db
        count = db.execute("SELECT count(*) FROM library WHERE name<>?", (name,)).fetchone()[0]
        if count + len(parts) > CAPACITY:
            raise ValueError("Library full")
        db.execute("DELETE FROM library WHERE name=?", (name,))
        db.executemany(
            "INSERT INTO library VALUES (?,?,?,?,?,?)",
            [
                (name, i, loc, text, EMBED_MODEL if semantic else "", vectors[i])
                for i, (loc, text) in enumerate(parts)
            ],
        )
        store.audit("library-index", "ok")
    return len(parts)


def terms(text):
    folded = (
        unicodedata.normalize("NFKC", text).casefold().translate(str.maketrans("أإآى", "اااي", "ـ"))
    )
    folded = "".join(c for c in folded if unicodedata.category(c) != "Mn")
    return {
        t
        for t in re.findall(r"\w+", folded)
        if t not in {"ما", "هو", "هي", "شنو", "عن", "من", "في", "the", "is", "what"}
    }


def search(core, query, semantic=False):
    with core.memory.read_transaction() as store:
        rows = store.db.execute(
            "SELECT name,location,body,model,vector FROM library ORDER BY name,seq"
        ).fetchall()
    if not rows:
        return []
    wanted = terms(query)
    hits = [terms(text) & wanted for _, _, text, _, _ in rows]
    freq = Counter(term for match in hits for term in match)
    scores = [sum(math.log1p(len(rows) / freq[t]) for t in match) for match in hits]
    scale = max(scores) or 1
    scores = [v / scale for v in scores]
    if semantic:
        import faiss
        import numpy as np

        ids = [i for i, row in enumerate(rows) if row[3] == EMBED_MODEL]
        if not ids:
            raise ValueError("Index a document with semantic mode first")
        matrix = np.stack([np.frombuffer(rows[i][4], dtype="<f4") for i in ids])
        vector = np.frombuffer(embed([query])[0], dtype="<f4")
        index = faiss.IndexFlatIP(len(vector))
        index.add(matrix)
        distances, indices = index.search(vector.reshape(1, -1), min(12, len(ids)))
        for score, idx in zip(distances[0], indices[0], strict=True):
            if score >= 0.4:
                scores[ids[idx]] += 2 * float(score)
    order = sorted(range(len(rows)), key=scores.__getitem__, reverse=True)
    return [
        dict(name=rows[i][0], location=rows[i][1], text=rows[i][2]) for i in order[:4] if scores[i] > 0
    ]


def citations(matches):
    return "\n\n".join(
        f"[{i}] {m['name']} · {m['location']}\n{m['text']}" for i, m in enumerate(matches, 1)
    )
