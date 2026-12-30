"""Find shared concepts from evidence inside the requested documents only."""

import json
import re
from collections import defaultdict
from dataclasses import dataclass, field
from functools import lru_cache

from .library import UNASSIGNED, corpus, db

_TOKEN = re.compile(r"[^\W_]+", re.UNICODE)
_PARTICLE = re.compile(
    r"(?<=[가-힣]{2})(?:에서는|으로는|에서|에게|으로|은|는|이|가|을|를|에|의|와|과|도|로|란|만|이다|입니다)$"
)
_PAREN = re.compile(r"\(([^()\n]{2,68})\)")
_ACRONYM = re.compile(r"[A-Z][A-Z0-9]{1,9}s?")
_GAP = re.compile(r"[\s‐‑–'’/-]+")


def _word(token):
    # Morphological rules, no subject-specific exceptions.
    word = _PARTICLE.sub("", token).casefold()
    if word.endswith("ies") and len(word) > 4:
        return word[:-3] + "y"
    if word.endswith(("sses", "xes", "shes")):
        return word[:-2]
    if len(word) > 3 and word.endswith("s") and not word.endswith(("ss", "us", "is")):
        return word[:-1]
    return word


def _key(text):
    return " ".join(_word(t) for t in _TOKEN.findall(text))


def _short(text):
    return bool(_ACRONYM.fullmatch(text))


def _definitions(line):
    """Recover either expansion order and translations written in parentheses."""
    for m in _PAREN.finditer(line):
        right = m[1].strip()
        left = line[: m.start()].rstrip()
        if not left or not right or not _TOKEN.search(right):
            continue
        words = _TOKEN.findall(left)
        if not words:
            continue
        last = words[-1]
        if _short(right):
            size = len(right.rstrip("s"))
            part = words[-size:]
            if "".join(t[0] for t in part).casefold() == right.rstrip("s").casefold():
                yield right, " ".join(part)
                continue
        if (
            _short(last)
            and len(right.split()) > 1
            and (
                "".join(t[0] for t in _TOKEN.findall(right)).casefold()
                == last.rstrip("s").casefold()
            )
        ):
            yield last, right
            continue
        # Cross-script definitions only. Avoid joining a whole sentence to a parenthetical.
        if bool(re.search("[가-힣]", last)) != bool(re.search("[가-힣]", right)):
            tail = re.search(
                r"(?:[가-힣]+(?:\s+[가-힣]+){0,2}|[a-zA-Z]+(?:[ -]+[a-zA-Z]+){0,3})$",
                left,
            )
            if tail and len(_TOKEN.findall(right)) <= 5:
                yield (right, tail[0]) if _short(right) else (tail[0], right)


@dataclass
class Hit:
    start: int
    terms: dict = field(default_factory=dict)
    count: int = 0
    heading: bool = False
    defined: bool = False

    def weight(self):
        return (
            3 * self.heading
            + 2 * self.defined
            + min(self.count, 5) * 0.55
            + 0.65 / (1 + self.start / 100)
        )


def _vocabulary(texts, profiles):
    labels = {}
    expanded = defaultdict(set)
    proposals = defaultdict(set)
    direct = set()
    observed = set()
    for doc, pages in texts.items():
        for text, _ in pages.values():
            for line in text.splitlines():
                for short, long in _definitions(line):
                    a, b = _key(short), _key(long)
                    if not a or not b or a == b:
                        continue
                    expanded[a].add(b)
                    labels.setdefault(a, short)
                    labels.setdefault(b, long)
                    direct.update((a, b))
                for t in _TOKEN.findall(line):
                    if _short(t):
                        labels.setdefault(_key(t), t)
            # A concise heading can be matched even before a model profile is ready.
            title = text.partition("\n")[0].strip(" •♦:-")
            if (
                4 <= len(title) <= 55
                and 2 <= len(_TOKEN.findall(title)) <= 5
                and all(c.isalpha() or c in " -’'" for c in title)
            ):
                labels.setdefault(_key(title), title)
        for term, alt in profiles[doc].items():
            key = _key(term)
            if not key:
                continue
            observed.add(key)
            labels[key] = term
            if alt and _key(alt) and _key(alt) != key:
                proposals[key].add(_key(alt))
    # Conflicting expansions are not evidence of equivalence. In particular,
    # don't let a single bare acronym connect two unrelated definitions.
    blocked = {k for k, v in expanded.items() if len(v) > 1}
    aliases = {}
    for a, values in expanded.items():
        if a not in blocked:
            b = next(iter(values))
            if b not in blocked:
                aliases[b] = a
    for a, values in proposals.items():
        if len(values) != 1 or a in blocked or a in direct:
            continue
        b = next(iter(values))
        if b not in observed or b in blocked or b in direct:
            continue
        # Unattested model guesses cannot enter the index. For inferred synonyms
        # require independent agreement from the two source profiles.
        if proposals.get(b) == {a}:
            aliases[max(a, b)] = min(a, b)
    return labels, aliases, blocked, observed, direct


def _scan(text, lexicon):
    labels, aliases, blocked, _observed, direct = lexicon
    hits = {}
    title_end = len(text.partition("\n")[0])
    for line in re.finditer(r"[^\n]+", text):
        words = list(_TOKEN.finditer(line[0]))
        for i, t in enumerate(words):
            key = ""
            for j in range(i, min(i + 7, len(words))):
                token = words[j]
                if j > i and not _GAP.fullmatch(
                    line[0][words[j - 1].end() : token.start()]
                ):
                    break
                key = (key + " " + _word(token[0])).strip()
                if key in blocked or key not in labels:
                    continue
                if i == j and _short(labels[key]) and not _short(t[0]):
                    continue
                start = line.start() + t.start()
                end = line.start() + token.start() + len(_PARTICLE.sub("", token[0]))
                term = text[start:end]
                if len(term) > 76 or not term:
                    continue
                canonical = aliases.get(key, key)
                if canonical in blocked:
                    continue
                hit = hits.setdefault(canonical, Hit(start))
                hit.terms.setdefault(term.casefold(), term)
                hit.count += 1
                hit.heading |= start < title_end
                hit.defined |= key in direct or canonical in direct
    return hits


@lru_cache(maxsize=10)
def _index(signature):
    texts = {}
    profiles = {}
    for doc, rev, profile, raw in signature:
        texts[doc] = {n: t for (_, n), t in corpus([doc]).items()}
        profiles[doc] = json.loads(raw)
    lexicon = _vocabulary(texts, profiles)
    labels, _aliases, _blocked, observed, _direct = lexicon
    indexes = {}
    for doc, raw in texts.items():
        pages = {}
        terms = defaultdict(dict)
        for page, (body, vector) in raw.items():
            hits = _scan(body, lexicon)
            pages[page] = (body, vector, hits)
            for key, hit in hits.items():
                terms[key][page] = hit
        indexes[doc] = pages, dict(terms)
    return indexes, labels, observed


def _reference(doc, page, text, hit):
    title = text.partition("\n")[0].strip()[:150]
    center = hit.start + len(next(iter(hit.terms.values()))) // 2
    left = max(0, min(center - 73, len(text) - 148))
    right = min(len(text), left + 148)
    excerpt = (
        ("…" if left else "")
        + " ".join(text[left:right].split())
        + ("…" if right < len(text) else "")
    )
    return {"doc": doc, "page": page, "title": title, "excerpt": excerpt}


def _links(doc, scope, page=None):
    allowed = sorted(set(scope))
    if doc not in allowed:
        raise ValueError("현재 자료가 선택 범위에 없습니다.")
    with db() as conn:
        rows = conn.execute(
            "SELECT d.id,d.rev,d.profile,d.course,COALESCE(p.payload,'{}') AS terms FROM docs d LEFT JOIN discovery p ON d.id=p.doc WHERE d.id IN ("
            + ",".join("?" for _ in allowed)
            + ") ORDER BY d.id",
            allowed,
        ).fetchall()
    if len(rows) != len(allowed):
        raise ValueError("선택한 자료를 찾지 못했습니다.")
    courses = {r["id"]: r["course"] for r in rows}
    signature = tuple((r["id"], r["rev"], r["profile"], r["terms"]) for r in rows)
    indexes, labels, observed = _index(signature)
    pages, terms = indexes[doc]
    if page is not None and page not in pages:
        raise ValueError("페이지를 찾을 수 없습니다.")
    ranked = []
    for key in terms if page is None else pages[page][2]:
        n = (
            page
            if page is not None
            else max(terms[key], key=lambda p: terms[key][p].weight())
        )
        body, vector, hits = pages[n]
        hit = hits[key]
        matches = []
        for other, (remote, index) in indexes.items():
            if other == doc or key not in index:
                continue
            candidates = []
            for m, target in index[key].items():
                sim = float(vector @ remote[m][1])
                if (
                    not hit.defined
                    and key not in observed
                    and not (
                        hit.heading and target.heading and " " in key and sim >= 0.58
                    )
                ):
                    continue
                if " " not in key:
                    # An isolated word can mean different things across subjects. A
                    # gloss seen elsewhere in the library cannot disambiguate it.
                    shared_words = set(map(_key, hit.terms)) & set(
                        map(_key, target.terms)
                    )
                    if shared_words and all(" " not in word for word in shared_words):
                        if sim < 0.60 or not (
                            hit.heading
                            or target.heading
                            or hit.count + target.count >= 4
                        ):
                            continue
                    elif not hit.defined and sim < 0.48:
                        continue
                candidates.append((target.weight() + 3 * sim, -m))
            if candidates:
                score, neg = max(candidates)
                matches.append((score, other, -neg, index[key][-neg]))
        if not matches:
            continue
        matches.sort(key=lambda x: (-x[0], x[1]))
        variants = dict(hit.terms)
        targets = []
        for _, other, m, target in matches:
            variants.update(target.terms)
            targets.append(_reference(other, m, indexes[other][0][m][0], target))
        label = labels[key]
        if label.casefold() not in variants:
            label = next(iter(hit.terms.values()))
        concept = {
            "id": key,
            "label": label,
            "terms": sorted(variants.values(), key=len, reverse=True),
            "count": len(targets),
            "source": _reference(doc, n, body, hit),
            "targets": targets,
        }
        score = (
            hit.weight()
            + 0.5 * matches[0][0]
            + min(3, len(matches))
            + 1.2 * hit.defined
            + 0.4 * min(len(key.split()), 3)
        )
        ranked.append((score, concept))
    results = [c for _, c in sorted(ranked, key=lambda x: (-x[0], x[1]["id"]))]
    linked = {t["doc"] for c in results for t in c["targets"]}
    named = {courses[d] for d in linked if courses[d] and courses[d] != UNASSIGNED}
    return {"concepts": results, "documents": len(linked), "courses": len(named)}


def page_links(doc: str, page: int, scope: list[str]) -> list[dict]:
    return _links(doc, scope, page)["concepts"]


def upload_links(doc: str, scope: list[str]) -> dict:
    return _links(doc, scope)
