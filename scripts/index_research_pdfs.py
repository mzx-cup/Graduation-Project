"""Build a replaceable local PDF text index; never modify the sources."""
from pathlib import Path
import hashlib
import re
import sqlite3
import tempfile

import pypdfium2 as pdf

ROOT = Path(__file__).resolve().parents[1]


def build(root=ROOT):
    cache = root / ".runtime"
    cache.mkdir(exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=cache, suffix=".db", delete=False) as handle:
        target = Path(handle.name)
    db = sqlite3.connect(target)
    db.executescript("""
        CREATE TABLE documents (id TEXT PRIMARY KEY, path TEXT, title TEXT, pages INTEGER, indexed INTEGER);
        CREATE VIRTUAL TABLE passages USING fts5(doc UNINDEXED, page UNINDEXED, body, tokenize='trigram');
    """)
    seen = set()
    for path in sorted((root / "data").rglob("*.pdf")):
        if not path.resolve().is_relative_to((root / "data").resolve()):
            continue
        with path.open("rb") as source:
            key = hashlib.file_digest(source, "sha256").hexdigest()
        if key in seen:
            continue
        seen.add(key)
        with pdf.PdfDocument(path) as doc:
            title = doc.get_metadata_dict().get("Title", "").strip()
            indexed = 0
            for i in range(len(doc)):
                page = doc[i]
                textpage = page.get_textpage()
                body = re.sub(r"\s+", "", textpage.get_text_bounded()).replace("\x00", "")
                textpage.close()
                page.close()
                if not title and i < 5 and len(body) >= 6:
                    title = body[:40]
                if len(body) < 12:
                    continue
                for start in range(0, len(body), 540):
                    db.execute("INSERT INTO passages VALUES (?,?,?)", (key, i+1, body[start:start+640]))
                indexed += 1
            db.execute("INSERT INTO documents VALUES (?,?,?,?,?)",
                       (key, path.relative_to(root).as_posix(), (title or path.stem)[:70], len(doc), indexed))
            db.commit()
            print(key[:10], indexed, "/", len(doc), flush=True)
    print(db.execute("SELECT COUNT(*),SUM(pages),SUM(indexed) FROM documents").fetchone())
    db.close()
    target.replace(cache / "research-pages.db")


if __name__ == "__main__":
    build()
