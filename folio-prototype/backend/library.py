import hashlib
import json
import re
import secrets
import sqlite3
import subprocess
import tempfile
import threading
from collections import Counter
from contextlib import contextmanager
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
UPLOADS = DATA / "uploads"
UPLOADS.mkdir(parents=True, exist_ok=True)
SOURCE = ROOT.parent / "sources"
LAB = ROOT.parent / "question-lab/data"
EMB = ROOT.parent / "folio-rag/data/Qwen3-Embedding-4B-Q5_K_M.gguf"
LLM = LAB / "Qwen3.5-4B-Q4_K_M.gguf"
PROFILE = "poppler-layout-v3:Qwen3-Embedding-4B-Q5_K_M:last:768"
UNASSIGNED = "미분류"
write_lock = threading.Lock()


@contextmanager
def db():
    conn = sqlite3.connect(DATA / "folio.db", timeout=30)
    conn.row_factory = sqlite3.Row
    try:
        with conn:
            yield conn
    finally:
        conn.close()


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def encode(texts):
    pending = list(texts)
    result = []
    while pending:
        group = [pending.pop(0)]
        while (
            pending
            and len(group) < 20
            and sum(len(t.encode()) for t in group + [pending[0]]) < 7400
        ):
            group.append(pending.pop(0))
        sep = secrets.token_hex(18)
        with tempfile.NamedTemporaryFile("w", dir=DATA) as file:
            file.write(sep.join(group))
            file.flush()
            cmd = [
                "llama-embedding",
                "-m",
                EMB,
                "--pooling",
                "last",
                "--no-escape",
                "--embd-output-format",
                "array",
                "--embd-separator",
                sep,
                "-c",
                "8192",
                "-ub",
                "8192",
                "-b",
                "8192",
                "-f",
                file.name,
            ]
            raw = subprocess.run(cmd, capture_output=True, check=True, timeout=150)
            arr = np.array(json.loads(raw.stdout), dtype=np.float32)
            if arr.shape != (len(group), 2560):
                raise ValueError("Bad embedding shape")
            arr = arr[:, :768]
            arr /= np.linalg.norm(arr, axis=1, keepdims=True)
            if not np.isfinite(arr).all():
                raise ValueError("Bad vector")
            result.extend(arr)
    return result


def extract(path, rev):
    raw = (
        subprocess.check_output(
            ["pdftotext", "-layout", "-enc", "UTF-8", path, "-"], timeout=60
        )
        .decode()
        .split("\f")
    )
    if raw and not raw[-1].strip():
        raw.pop()
    if not 1 <= len(raw) <= 500:
        raise ValueError("지원하는 PDF 범위는 1~500쪽입니다.")

    # Only remove recurring page-numbered footers, not a particular course identifier.
    def footer(line):
        return re.sub(r"\s+\d+\s*$", "", " ".join(line.split()))

    endings = Counter(footer(p.strip().splitlines()[-1]) for p in raw if p.strip())
    texts = []
    for n, page in enumerate(raw, 1):
        lines = [" ".join(l.split()) for l in page.splitlines() if l.strip()]
        if lines and (
            lines[-1] == str(n)
            or (
                lines[-1].endswith(" " + str(n))
                and endings[footer(lines[-1])] >= max(3, len(raw) * 0.4)
            )
        ):
            lines.pop()
        s = "\n".join(lines)
        if len(s) < 20:
            img = subprocess.check_output(
                [
                    "pdftoppm",
                    "-scale-to",
                    "1800",
                    "-png",
                    "-singlefile",
                    "-f",
                    str(n),
                    path,
                ],
                timeout=30,
            )
            ocr = (
                subprocess.run(
                    ["tesseract", "stdin", "stdout", "-l", "kor+eng"],
                    input=img,
                    check=False,
                    capture_output=True,
                    timeout=45,
                )
                .stdout.decode()
                .strip()
            )
            if len(ocr) > max(len(s), 40):
                s = ocr
        texts.append(s)
    if not any(texts):
        raise ValueError("읽을 수 있는 본문이 없습니다.")
    return texts


def index_pdf(path, name):
    with write_lock:
        rev = digest(path)
        key = rev[:20]
        with db() as c:
            if c.execute(
                "SELECT 1 FROM docs WHERE id=? AND profile=?", (key, PROFILE)
            ).fetchone():
                # A content-identical file may have moved with the workspace.
                previous = c.execute(
                    "SELECT path FROM docs WHERE id=?", (key,)
                ).fetchone()[0]
                if not Path(previous).is_file():
                    c.execute(
                        "UPDATE docs SET path=?,name=? WHERE id=?",
                        (str(path), name, key),
                    )
                return key
        texts = extract(path, rev)
        vectors = encode([s[:2000] or "Blank page" for s in texts])
        with db() as c:
            c.execute("DELETE FROM pages WHERE doc=?", (key,))
            c.execute("DELETE FROM discovery WHERE doc=?", (key,))
            c.execute(
                "INSERT OR REPLACE INTO docs VALUES(?,?,?,?,?,?,?)",
                (
                    key,
                    name,
                    UNASSIGNED,
                    len(texts),
                    str(path),
                    rev,
                    PROFILE,
                ),
            )
            c.executemany(
                "INSERT INTO pages VALUES(?,?,?,?)",
                [
                    (key, n, s, v.tobytes())
                    for n, (s, v) in enumerate(zip(texts, vectors), 1)
                ],
            )
        return key


def setup():
    with db() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS docs(id TEXT PRIMARY KEY,name TEXT,course TEXT,count INT,path TEXT,rev TEXT,profile TEXT);
        CREATE TABLE IF NOT EXISTS pages(doc TEXT,n INT,body TEXT,vec BLOB,PRIMARY KEY(doc,n));
        CREATE TABLE IF NOT EXISTS discovery(doc TEXT PRIMARY KEY, version TEXT, payload TEXT);
        CREATE TRIGGER IF NOT EXISTS discard_discovery AFTER DELETE ON docs
          BEGIN DELETE FROM discovery WHERE doc=OLD.id; END;
        CREATE TABLE IF NOT EXISTS turns(id INTEGER PRIMARY KEY,thread TEXT,at TEXT DEFAULT CURRENT_TIMESTAMP,payload TEXT,rating INT DEFAULT 0);
        """)
    UPLOADS.mkdir(parents=True, exist_ok=True)
    for folder in [SOURCE, UPLOADS]:
        for path in sorted(folder.glob("*.pdf")):
            print("Indexing", path.name, flush=True)
            index_pdf(path, path.name)
    with db() as c:
        for d in c.execute("SELECT * FROM docs").fetchall():
            if not Path(d["path"]).is_file() or digest(Path(d["path"])) != d["rev"]:
                c.execute("DELETE FROM docs WHERE id=?", (d["id"],))
                c.execute("DELETE FROM pages WHERE doc=?", (d["id"],))
        c.execute("DELETE FROM discovery WHERE doc NOT IN (SELECT id FROM docs)")


def files():
    with db() as c:
        return [
            dict(d)
            for d in c.execute("SELECT id,name,course,count FROM docs ORDER BY rowid")
        ]


def checked(key):
    with db() as c:
        d = c.execute("SELECT * FROM docs WHERE id=?", (key,)).fetchone()
    if not d or not Path(d["path"]).is_file() or digest(Path(d["path"])) != d["rev"]:
        raise ValueError("자료가 바뀌었습니다. 서버를 다시 시작해 주세요.")
    return Path(d["path"])


def corpus(scope):
    with db() as c:
        rows = c.execute(
            "SELECT doc,n,body,vec FROM pages WHERE doc IN ("
            + ",".join("?" * len(scope))
            + ") ORDER BY doc,n",
            scope,
        )
        return {
            (r["doc"], r["n"]): (r["body"], np.frombuffer(r["vec"], dtype=np.float32))
            for r in rows
        }


def ref(k, body):
    return {
        "doc": k[0],
        "page": k[1],
        "title": body.split("\n")[0][:85],
        "excerpt": body[:550],
    }


if __name__ == "__main__":
    setup()
