"""Run from the project root with .venv/bin/python -m tests.generalization.

The benchmark uses synthetic pages, a disposable library, and the real local
embedding and chat models. Only the JSON report persists.
"""

import json
import re
import tempfile
import time
from pathlib import Path
from unittest.mock import patch

from .generalization_fixtures import CONCEPT_TERMS, LINKS, NOTES, QUESTIONS
from backend import library


def index_notes():
    """Seed the same page format used after PDF extraction, with real vectors."""
    library.setup()
    vectors = iter(
        library.encode([text for _, pages in NOTES.values() for text in pages])
    )
    ids = {}
    with library.db() as db:
        for name, (_, pages) in NOTES.items():
            path = library.SOURCE / f"synthetic-{name}.txt"
            path.write_text("\n\f\n".join(pages), encoding="utf-8")
            revision = library.digest(path)
            key = ids[name] = revision[:20]
            db.execute(
                "INSERT INTO docs(id,name,course,count,path,rev,profile) VALUES(?,?,?,?,?,?,?)",
                (
                    key,
                    path.name,
                    "미분류",
                    len(pages),
                    str(path),
                    revision,
                    library.PROFILE,
                ),
            )
            db.executemany(
                "INSERT INTO pages(doc,n,body,vec) VALUES(?,?,?,?)",
                [
                    (key, n, text, next(vectors).tobytes())
                    for n, text in enumerate(pages, 1)
                ],
            )
    return ids


def reference(ref):
    return ref["doc"], ref["page"]


def link_results(concepts, ids, upload):
    scope = list(ids.values())
    samples = {}
    for _, (name, page), _, _ in LINKS:
        doc = ids[name]
        if (doc, page) in samples:
            continue
        if upload:
            result = concepts.upload_links(doc, scope)
            items = result["concepts"]
            linked = {hit["doc"] for item in items for hit in item["targets"]}
            assert result["documents"] == len(linked)
        else:
            items = concepts.page_links(doc, page, scope)
        for item in items:
            assert reference(item["source"]) == (doc, page)
            targets = {hit["doc"] for hit in item["targets"]}
            assert targets <= set(scope) - {doc} and item["count"] == len(targets)
        samples[doc, page] = items

    cases = []
    for name, source, target, expected in LINKS:
        origin = (ids[source[0]], source[1])
        destination = (ids[target[0]], target[1])
        links = [
            item
            for item in samples[origin]
            if any(reference(hit) == destination for hit in item["targets"])
        ]
        labels = [item["label"] for item in links]
        matched = bool(links)
        if expected:
            pattern = CONCEPT_TERMS[source[0]]
            matched = any(
                re.search(pattern, term, re.I)
                for item in links
                for term in [item["label"], *item["terms"]]
            )
        cases.append(
            dict(
                name=name,
                source=source,
                target=target,
                expected=expected,
                labels=labels,
                passed=matched == expected,
            )
        )
    positives = [case for case in cases if case["expected"]]
    negatives = [case for case in cases if not case["expected"]]
    return dict(
        covered=sum(case["passed"] for case in positives),
        positives=len(positives),
        false_positives=sum(not case["passed"] for case in negatives),
        negatives=len(negatives),
        cases=cases,
    )


def study_case(engine, Ask, Page, ids, case):
    name, page = case["source"]
    other = case.get("other")
    request = Ask(
        doc=ids[name],
        page=page,
        q=case["q"],
        selection=case.get("selection", ""),
        thread="synthetic-" + case["name"],
        scope=[ids[key] for key in case["scope"]],
        other=Page(doc=ids[other[0]], page=other[1]) if other else None,
        compare=bool(other),
    )
    start = time.monotonic()
    result = {"name": case["name"], "question": case["q"], "passed": False}
    for line in engine.turn(request):
        event = json.loads(line)
        if event["type"] == "error":
            result["error"] = event["value"]
        if event["type"] == "done":
            turn = event["value"]
            answer = turn["answer"]
            sources = [reference(ref) for ref in turn["sources"]]
            cited = {int(n) for n in re.findall(r"\[(\d+)\]", answer)}
            prose = re.sub(r"(?m)^> .*?$", "", answer)
            # The comparison stream labels each document before its answer.
            sections = {
                int(n): text.strip().split("\n\n")[0]
                for n, text in re.findall(
                    r"\*\*[^\n]+?\*\*\s*\[(\d+)\](.*?)(?=\*\*[^\n]+?\*\*\s*\[\d+\]|$)",
                    prose,
                    re.S,
                )
            }
            checks = []
            for (doc, n), pattern in case["facts"]:
                required = (ids[doc], n)
                rank = sources.index(required) + 1 if required in sources else None
                checks.append(
                    dict(
                        source=required,
                        pattern=pattern,
                        fact_present=bool(
                            re.search(pattern, sections.get(rank, prose), re.I)
                        ),
                        cited=rank in cited,
                    )
                )
            in_scope = all(doc in request.scope for doc, _ in sources)
            contradictory = bool(
                case.get("exclude") and re.search(case["exclude"], answer, re.I)
            )
            result.update(
                answer=answer,
                contradictory=contradictory,
                sources=sources,
                plan=turn["inspector"]["plan"],
                in_scope=in_scope,
                checks=checks,
                passed=in_scope
                and not contradictory
                and all(c["fact_present"] and c["cited"] for c in checks),
            )
    result["seconds"] = round(time.monotonic() - start, 3)
    return result


def benchmark(report):
    # Import after redirecting paths so any module-level paths are also isolated.
    from backend import concepts, discovery, engine
    from backend.main import Ask, Page

    start = time.monotonic()
    ids = index_notes()
    report["documents"] = ids
    report["index_seconds"] = round(time.monotonic() - start, 3)
    with engine.running():
        start = time.monotonic()
        report["prepared"] = {doc: discovery.prepare(doc) for doc in ids.values()}
        report["discovery_seconds"] = round(time.monotonic() - start, 3)
        report["courses"] = {row["id"]: row["course"] for row in library.files()}
        for label, upload in [("page_links", False), ("upload_links", True)]:
            start = time.monotonic()
            result = link_results(concepts, ids, upload)
            result["seconds"] = round(time.monotonic() - start, 3)
            report[label] = result
            print(
                f"{label}  {result['covered']}/{result['positives']} covered, "
                f"{result['false_positives']}/{result['negatives']} false positives"
            )
        report["qa"] = []
        for case in QUESTIONS:
            result = study_case(engine, Ask, Page, ids, case)
            report["qa"].append(result)
            print(f"{case['name']}  passed={result['passed']}  {result['seconds']}s")
        report["qa_passed"] = sum(case["passed"] for case in report["qa"])


def main():
    destination = library.DATA / "generalization.json"
    report = {
        "dataset": "Synthetic bilingual study notes",
        "limitations": (
            "Coverage and false positives count only the specified page pairs. "
            "QA checks text patterns and cited source IDs, using labeled sections when present. "
            "These checks do not measure overall accuracy or verify every claim."
        ),
    }
    start = time.monotonic()
    try:
        with tempfile.TemporaryDirectory(
            prefix="synthetic-", dir=library.DATA
        ) as directory:
            root = Path(directory)
            source, uploads = root / "sources", root / "uploads"
            source.mkdir()
            uploads.mkdir()
            with patch.multiple(library, DATA=root, SOURCE=source, UPLOADS=uploads):
                benchmark(report)
    except Exception as error:
        report["error"] = f"{type(error).__name__}: {error}"
        raise
    finally:
        report["seconds"] = round(time.monotonic() - start, 3)
        destination.write_text(
            json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        print(f"Report saved to {destination}")


if __name__ == "__main__":
    main()
