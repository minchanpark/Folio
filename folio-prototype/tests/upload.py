"""Round-trip a newly created two-page excerpt without modifying source files."""

import tempfile, sqlite3, subprocess, uuid
from pathlib import Path
import httpx

ROOT = Path(__file__).resolve().parents[1]
URL = "http://127.0.0.1:5173/api"
with tempfile.TemporaryDirectory() as directory:
    prefix = "folio-upload-test-" + uuid.uuid4().hex
    target = Path(directory) / (prefix + ".pdf")
    subprocess.run(
        [
            "pdfseparate",
            "-f",
            "50",
            "-l",
            "51",
            ROOT.parent / "sources/09-caches.pdf",
            Path(directory) / "%d.pdf",
        ],
        check=True,
    )
    subprocess.run(
        ["pdfunite", Path(directory) / "50.pdf", Path(directory) / "51.pdf", target],
        check=True,
    )
    saved = ROOT / "data/uploads" / target.name
    try:
        with httpx.Client(timeout=90, trust_env=False) as client:
            assert (
                client.post(
                    URL + "/upload", files={"file": ("fake.pdf", b"hello")}
                ).status_code
                == 400
            )
            result = client.post(
                URL + "/upload", files={"file": (target.name, target.read_bytes())}
            )
            result.raise_for_status()
            key = result.json()["id"]
            assert any(
                d["id"] == key and d["count"] == 2
                for d in client.get(URL + "/library").json()
            )
            assert client.get(URL + "/pdf/" + key).content == target.read_bytes()
            assert (
                "LRU"
                in client.get(URL + "/related/" + key + "/1?scope=" + key).json()[
                    "body"
                ]
            )
            assert any(d["doc"] == key for d in client.get(URL + "/find?q=LRU").json())
            print("PDF ingestion, retrieval and search passed.")
    finally:
        with sqlite3.connect(ROOT / "data/folio.db") as c:
            c.execute(
                "DELETE FROM pages WHERE doc IN (SELECT id FROM docs WHERE path=?)",
                (str(saved),),
            )
            c.execute("DELETE FROM docs WHERE path=?", (str(saved),))
        saved.unlink(missing_ok=True)
