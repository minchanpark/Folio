"""Run with python3 backend/smoke.py against the running local server."""

import json
import re
import signal
import sqlite3
import time
import uuid
from contextlib import closing
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen


BASE = "http://127.0.0.1:5173/api"
DATABASE = Path(__file__).resolve().parents[1] / "data" / "folio.db"
SELECTION = "LRU (least recently used)"


def check(condition, message):
    if not condition:
        raise AssertionError(message)


def request(path, payload=None, method=None):
    body = json.dumps(payload).encode() if payload is not None else None
    req = Request(
        BASE + path, body, {"Content-Type": "application/json"}, method=method
    )
    return urlopen(req, timeout=90)


def read(path, **kwargs):
    with request(path, **kwargs) as response:
        return json.load(response)


def history(thread):
    return [row for row in read("/history") if row["thread"] == thread]


def reject_scope(payload):
    try:
        with request("/ask", payload):
            raise AssertionError("Accepted a page outside the document scope")
    except HTTPError as error:
        with error:
            check(error.code == 400, f"Expected HTTP 400, got {error.code}")


def ask(label, payload):
    start = time.monotonic()
    tokens = []
    evidence = None
    done = None
    stage = ""
    with request("/ask", payload) as response:
        check(
            response.headers.get_content_type() == "application/x-ndjson",
            "Expected NDJSON",
        )
        for line in response:
            event = json.loads(line)
            kind, value = event["type"], event["value"]
            check(done is None, "Events after done")
            if kind == "error":
                raise RuntimeError(
                    f"{label} after {time.monotonic() - start:.2f}s ({stage}) {value}"
                )
            if kind == "stage":
                stage = value
            if kind == "evidence":
                evidence = value
            elif kind == "token":
                check(evidence is not None, "Token before evidence")
                if not tokens:
                    first = time.monotonic() - start
                tokens.append(value)
            elif kind == "done":
                done = value

    check(done and tokens and evidence, f"Incomplete {label} stream")
    answer = done["answer"]
    print(f"{label}  first token {first:.2f}s  total {time.monotonic() - start:.2f}s")
    print(answer)
    check(
        answer and answer == "".join(tokens).strip(), "Stream and saved answer differ"
    )
    check(
        all(done[key] == value for key, value in payload.items()),
        "Request context changed",
    )
    sources = evidence["sources"]
    check(sources and sources == done["sources"], "Missing or inconsistent evidence")
    # Completion adds the generation time to the earlier evidence snapshot.
    for key, value in evidence["inspector"].items():
        saved = done["inspector"][key]
        if key == "ms":
            check(all(saved[k] == v for k, v in value.items()), "Stage timing changed")
        else:
            check(saved == value, "Inspector differs from saved turn")
    for item in sources + evidence["inspector"]["candidates"]:
        check(item["doc"] in payload["scope"], "Evidence outside scope")
    check(
        (sources[0]["doc"], sources[0]["page"]) == (payload["doc"], payload["page"]),
        "Current page missing",
    )
    citations = [int(n) for n in re.findall(r"\[(\d+)\]", answer)]
    check(
        citations and all(1 <= n <= len(sources) for n in citations),
        "Missing or invalid citations",
    )
    return done


def run(thread):
    docs = {doc["name"]: doc["id"] for doc in read("/library")}
    cache = docs["09-caches.pdf"]
    replacement = docs["replace.pdf"]
    page = dict(thread=thread, doc=cache, page=50, scope=[cache])
    other = dict(doc=replacement, page=12)
    slide = read(f"/related/{cache}/50?scope={cache}")
    check(
        SELECTION in slide["body"] and not slide["links"],
        "Unexpected single-document context",
    )
    compare = dict(
        page,
        scope=[cache, replacement],
        other=other,
        compare=True,
        q="두 자료에서 LRU가 교체하는 단위는 각각 무엇인가요? 영어 원문 용어도 함께 알려 주세요.",
    )
    reject_scope(dict(compare, scope=[cache]))
    reject_scope(dict(compare, scope=[replacement]))
    check(not history(thread), "Rejected request created a turn")
    print("Scope validation passed")

    comparison = ask("Comparison", compare)
    sources = comparison["sources"]
    check(
        [(s["doc"], s["page"]) for s in sources] == [(cache, 50), (replacement, 12)],
        "Wrong comparison pages",
    )
    selected = ask(
        "Selection",
        dict(
            page,
            selection=SELECTION,
            q="선택한 표현은 캐시에서 어떤 블록을 교체한다는 뜻인가요?",
        ),
    )
    followup = ask("Follow-up", dict(page, q="왜 그걸 고르나요?"))
    check_history(thread, [comparison, selected, followup])

    # Check the generated claims against the two slides, allowing Korean terminology.
    answer = comparison["answer"].lower()
    first, _, second = answer.partition("[2]")
    check(
        "[1]" in first
        and re.search(r"block|블록|블럭", first)
        and re.search(r"page|페이지", second),
        "Comparison did not identify both replacement units",
    )
    check(
        re.search(r"최근|오래|least recently", selected["answer"], re.I),
        "Selection meaning missing",
    )
    check(
        re.search(
            r"지역성|locality|가능성|확률|다시|미래|앞으로", followup["answer"], re.I
        ),
        "Follow-up lacks a reason for the choice",
    )
    print("Study checks passed")


def check_history(thread, turns):
    rows = history(thread)
    check(len(rows) == len(turns), "Wrong history length")
    for row, turn in zip(rows, turns):
        check(all(row[key] == value for key, value in turn.items()), "History mismatch")
    for rating in (1, -1, 0):
        result = read(f"/rate/{turns[-1]['id']}/{rating}", method="POST")
        check(result["rating"] == rating, "Rating response mismatch")
        check(
            [row["rating"] for row in history(thread)]
            == [0] * (len(turns) - 1) + [rating],
            "Rating persistence failed",
        )
    print("History and ratings passed")


def timeout(*_):
    raise TimeoutError("Smoke test exceeded 180 seconds")


if __name__ == "__main__":
    thread = f"smoke-{uuid.uuid4().hex}"
    with closing(sqlite3.connect(DATABASE.as_uri() + "?mode=rw", uri=True)) as db:
        signal.signal(signal.SIGALRM, timeout)
        signal.alarm(180)
        try:
            run(thread)
        finally:
            signal.alarm(0)
            with db:
                removed = db.execute(
                    "DELETE FROM turns WHERE thread=?", (thread,)
                ).rowcount
            print(f"Removed {removed} test turns")
