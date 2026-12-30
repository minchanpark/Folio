"""Check live concept links and upload connections with one temporary slide."""

import re
import sqlite3
import subprocess
import tempfile
import uuid
from pathlib import Path

import httpx


ROOT = Path(__file__).resolve().parents[1]
URL = "http://127.0.0.1:5173/api"
LRU = re.compile(r"\b(?:LRU|least recently used)\b", re.I)


def concepts(client, doc, page, scope):
    response = client.get(
        f"{URL}/concepts/{doc}/{page}", params={"scope": ",".join(scope)}
    )
    response.raise_for_status()
    items = response.json()["concepts"]
    for item in items:
        assert (item["source"]["doc"], item["source"]["page"]) == (doc, page)
        targets = {hit["doc"] for hit in item["targets"]}
        assert targets <= set(scope) - {doc}, item
        assert item["count"] == len(targets), item
    return items


def check_lru(items, source, expected_targets):
    matches = [
        item for item in items if any(LRU.search(term) for term in item["terms"])
    ]
    assert len(matches) == 1, items
    item = matches[0]
    assert item["id"] and item["label"]
    assert (item["source"]["doc"], item["source"]["page"]) == source
    hits = {(hit["doc"], hit["page"]) for hit in item["targets"]}
    assert expected_targets <= hits, item
    assert item["count"] == len({doc for doc, _ in hits})
    for ref in [item["source"], *item["targets"]]:
        assert ref["title"] and LRU.search(ref["excerpt"]), ref
    return item


def test_upload(client, cache, replacement):
    with tempfile.TemporaryDirectory() as directory:
        name = f"folio-links-test-{uuid.uuid4().hex}.pdf"
        saved = ROOT / "data/uploads" / name
        subprocess.run(
            [
                "pdfseparate",
                "-f",
                "50",
                "-l",
                "50",
                ROOT.parent / "sources/09-caches.pdf",
                Path(directory) / "%d.pdf",
            ],
            check=True,
        )
        # A unique PDF comment keeps the upload distinct from earlier excerpts.
        data = (Path(directory) / "50.pdf").read_bytes() + f"\n% {name}\n".encode()
        try:
            response = client.post(URL + "/upload", files={"file": (name, data)})
            response.raise_for_status()
            result = response.json()
            key = result["id"]
            assert saved.is_file(), "Expected a newly indexed PDF"
            connections = result["connections"]
            items = connections["concepts"]
            linked = {hit["doc"] for item in items for hit in item["targets"]}
            assert key not in linked
            assert connections["documents"] >= 2 and connections["courses"] >= 2
            check_lru(items, (key, 1), {(cache, 50), (replacement, 12)})

            scoped = concepts(client, key, 1, [key, replacement])
            assert check_lru(scoped, (key, 1), {(replacement, 12)})["count"] == 1
            reverse = concepts(client, cache, 50, [cache, key])
            assert check_lru(reverse, (cache, 50), {(key, 1)})["count"] == 1
        finally:
            with sqlite3.connect(ROOT / "data/folio.db") as db:
                db.execute(
                    "DELETE FROM pages WHERE doc IN (SELECT id FROM docs WHERE path=?)",
                    (str(saved),),
                )
                db.execute("DELETE FROM docs WHERE path=?", (str(saved),))
            saved.unlink(missing_ok=True)


def main():
    with httpx.Client(timeout=90, trust_env=False) as client:
        docs = {doc["name"]: doc["id"] for doc in client.get(URL + "/library").json()}
        cache, replacement = docs["09-caches.pdf"], docs["replace.pdf"]
        scope = [cache, replacement]
        for source, target in [
            ((cache, 50), (replacement, 12)),
            ((replacement, 12), (cache, 50)),
        ]:
            items = concepts(client, *source, scope)
            assert check_lru(items, source, {target})["count"] == 1
        assert all(not item["targets"] for item in concepts(client, cache, 50, [cache]))
        print("LRU links and scope isolation passed.")
        test_upload(client, cache, replacement)
        print("Upload connections and reverse links passed.")


if __name__ == "__main__":
    main()
