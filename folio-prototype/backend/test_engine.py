"""Isolated tests. No live models, library writes or network requests."""

import json
import sqlite3
import unittest
from unittest.mock import patch

import numpy as np

from . import engine
from .main import Ask


class RetrievalTests(unittest.TestCase):
    def test_pool_ranks_entire_scope(self):
        scores = {(str(n), 1): [n / 100, n / 100] for n in range(100)}
        args = (("0", 1), None, True, "", {})
        pool = engine._pool(scores, *args)
        self.assertEqual(pool[0], ("99", 1))
        self.assertEqual(pool, engine._pool(dict(reversed(scores.items())), *args))
        self.assertEqual(len(pool), 10)

    def test_budget_preserves_question(self):
        question = "?" * 1200
        data = {"question": question, "candidates": ["문장" * 2000] * 10}
        result = engine._bounded(data)
        self.assertEqual(result["question"], question)
        self.assertTrue(all(result["candidates"]))
        self.assertLessEqual(
            len(json.dumps(result, ensure_ascii=False).encode()), 13200
        )

    def test_exact_or_empty(self):
        data = {"text": "Poésie du\nmonde."}
        with patch.object(
            engine,
            "structured",
            return_value={"quote": "Imaginary quote", "term": "Poésie"},
        ):
            self.assertEqual(engine._quotation(data), {"quote": "", "term": ""})
        with patch.object(
            engine,
            "structured",
            return_value={"quote": "poésie du monde", "term": "wrong"},
        ):
            self.assertEqual(
                engine._quotation(data), {"quote": "Poésie du\nmonde", "term": ""}
            )

    def setUp(self):
        db = sqlite3.connect(":memory:")
        self.addCleanup(db.close)
        db.execute(
            "CREATE TABLE turns(id INTEGER PRIMARY KEY, thread TEXT, payload TEXT)"
        )
        self.enterContext(patch.object(engine, "db", return_value=db))
        self.enterContext(patch.object(engine, "checked"))
        self.enterContext(
            patch.object(
                engine,
                "files",
                return_value=[{"id": d, "name": d + ".pdf"} for d in ["a", "b"]],
            )
        )
        self.pages = {
            ("a", 3): ("서론 " * 2000 + "빛과 색의 관계", np.array([1.0, 0.0])),
            ("b", 7): ("La lumière et la couleur", np.array([0.0, 1.0])),
        }
        self.enterContext(
            patch.object(
                engine,
                "corpus",
                side_effect=lambda scope: {
                    k: v for k, v in self.pages.items() if k[0] in scope
                },
            )
        )

    def ask(self, **opts):
        request = Ask(doc="a", page=3, thread="test", **opts)
        rows = [json.loads(row) for row in engine.turn(request)]
        self.assertEqual(rows[-1]["type"], "done")
        result = rows[-1]["value"]
        stream = "".join(r["value"] for r in rows if r["type"] == "token").strip()
        self.assertEqual(result["answer"], stream)
        return result

    def test_selection_and_independent_comparison(self):
        selection = "빛과 색의 관계"
        replies = [
            {
                "scope": "cross_source",
                "intent": "compare",
                "concept": "색",
                "query": "색",
            },
            {"quote": selection, "term": "색"},
            {"quote": "La lumière et la couleur", "term": "couleur"},
            {"kind": "same", "shared_topic": True},
            {"scope": "current", "intent": "explain", "concept": "색", "query": "색"},
        ]
        with (
            patch.object(engine, "structured", side_effect=replies),
            patch.object(
                engine, "generated", return_value=["답", "[", "7", "]"]
            ) as gen,
            patch.object(engine, "encode") as embed,
        ):
            first = self.ask(
                q="두 자료를 비교해 줘",
                scope=["a", "b"],
                selection=selection,
                other={"doc": "b", "page": 7},
                compare=True,
            )
            self.assertEqual([r["doc"] for r in first["sources"]], ["a", "b"])
            self.assertEqual(first["inspector"]["quotes"][1]["term"], "couleur")
            self.assertEqual(first["inspector"]["relation"], "same")
            self.assertEqual(engine.relation([{"quote": "one"}, {}]), "unknown")
            self.assertIn("a.pdf · 3쪽", first["answer"])
            self.assertIn("b.pdf · 7쪽", first["answer"])
            self.assertNotIn("[7]", first["answer"])
            self.assertNotIn("couleur", gen.call_args_list[0].args[1]["text"])
            self.assertNotIn("서론", gen.call_args_list[1].args[1]["text"])
            second = self.ask(q="이게 무슨 뜻이야?", scope=["a"], selection=selection)
            self.assertEqual(len(second["sources"]), 1)
            self.assertIn(selection, second["sources"][0]["excerpt"])
            self.assertIsNone(gen.call_args.args[1]["previous"])
            embed.assert_not_called()
