"""Check the three books with Folio's own page embeddings, retrieval and concept links."""

import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "folio-prototype"))

from backend import concepts, engine, library

QUESTIONS = {
    "b214af907f591b37878f": (
        "게티어의 반례는 왜 정당화된 참인 믿음이 지식의 충분조건이 아님을 보여 주는가?",
        "Gettier",
    ),
    "eac21ab05849a8d945a0": (
        "칸트의 정언명령은 무엇이며 보편화 원리는 어떻게 적용되는가?",
        "categorical imperative",
    ),
    "6160c11d7f12e829c3f4": (
        "데카르트의 실체 이원론은 정신과 신체를 어떻게 구분하는가?",
        "dualism",
    ),
}


def main():
    scope = list(QUESTIONS)
    with library.db() as conn:
        assert conn.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        profiles = {
            row["doc"]: json.loads(row["payload"])
            for row in conn.execute("SELECT * FROM discovery")
        }
    docs = {row["id"]: row for row in library.files() if row["id"] in scope}
    table = library.corpus(scope)
    assert len(table) == 412
    report = {"books": [], "links": {}, "search": []}
    for key in scope:
        path = library.checked(key)
        doc = docs[key]
        pages = [table[(key, page)] for page in range(1, doc["count"] + 1)]
        vectors = np.stack([v for _, v in pages])
        assert vectors.shape == (doc["count"], 768)
        assert np.isfinite(vectors).all() and np.allclose(
            np.linalg.norm(vectors, axis=1), 1
        )
        report["books"].append(
            {
                "name": doc["name"],
                "doc": key,
                "sha256": library.digest(path),
                "pages": doc["count"],
                "empty_pages": [
                    n for n, (s, _) in enumerate(pages, 1) if not s.strip()
                ],
                "over_2000_chars": sum(len(s) > 2000 for s, _ in pages),
                "terms": list(profiles[key]),
            }
        )
    # PDF page numbers, including chapter references and excluding shared front/back matter.
    chapters = {
        "b214af907f591b37878f": range(25, 166),
        "eac21ab05849a8d945a0": range(23, 105),
        "6160c11d7f12e829c3f4": range(21, 87),
    }
    report["chapter_links"] = {}
    chapter_ids = set()
    seen = set()
    linked_pages = set()
    directional = 0
    for doc, page in table:
        for concept in concepts.page_links(doc, page, scope):
            linked_pages.add((doc, page))
            seen.add(concept["id"])
            directional += len(concept["targets"])
            for target in concept["targets"]:
                assert target["doc"] in scope and target["doc"] != doc
                report["links"].setdefault(concept["label"], []).append(
                    [doc, page, target["doc"], target["page"]]
                )
                if page in chapters[doc] and target["page"] in chapters[target["doc"]]:
                    chapter_ids.add(concept["id"])
                    report["chapter_links"].setdefault(concept["label"], []).append(
                        [doc, page, target["doc"], target["page"]]
                    )
    report["summary"] = dict(
        linked_pages=len(linked_pages),
        shared_concepts=len(seen),
        directional=directional,
        shared_chapter_concepts=len(chapter_ids),
        chapter_directional=sum(map(len, report["chapter_links"].values())),
    )
    print(report["summary"], list(report["links"]))
    queries = library.encode(
        [engine.INSTR + question for question, _ in QUESTIONS.values()]
    )
    for (expected_doc, (text, term)), query in zip(
        QUESTIONS.items(), queries, strict=True
    ):
        hits = sorted(
            (
                (float(v @ query), doc, page)
                for (doc, page), (body, v) in table.items()
                if body.strip()
            ),
            reverse=True,
        )[:5]
        result = {
            "query": text,
            "hits": [
                {"doc": doc, "page": page, "score": round(score, 5)}
                for score, doc, page in hits
            ],
            "term_found_top5": any(
                doc == expected_doc and term.lower() in table[(doc, page)][0].lower()
                for _, doc, page in hits
            ),
        }
        report["search"].append(result)
        print(
            text, result["term_found_top5"], [(docs[d]["name"], p) for _, d, p in hits]
        )
    (HERE / "analysis.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    )


if __name__ == "__main__":
    main()
