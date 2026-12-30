"""Isolated checks for scoped concept discovery. No model or real library required."""

import json
import sqlite3
import unittest
from unittest.mock import patch

import numpy as np

from . import concepts, discovery


class ConceptLinksTest(unittest.TestCase):
    def setUp(self):
        self.addCleanup(concepts._index.cache_clear)
        self.texts = {
            "a": ["Narrative\n" + "설명 " * 80 + " RVP"],
            "b": ["Notes\nRVP", "River Valley Plan (RVP)\nCoastal studies"],
            "c": ["The river valley plan"],
            "d": ["Rhythmic Voice Practice (RVP)"],
            "other": ["Unrelated material"],
        }
        self.conn = sqlite3.connect(":memory:")
        self.conn.row_factory = sqlite3.Row
        self.addCleanup(self.conn.close)
        self.conn.executescript(
            "CREATE TABLE docs(id,rev,profile,course); CREATE TABLE discovery(doc,version,payload);"
        )
        self.conn.executemany(
            "INSERT INTO docs VALUES(?,?,?,?)",
            [
                (doc, "rev", "test", "School" if doc in ("b", "c") else "미분류")
                for doc in self.texts
            ],
        )
        self.enterContext(patch.object(concepts, "db", return_value=self.conn))
        self.enterContext(patch.object(concepts, "corpus", side_effect=self.corpus))

    def corpus(self, scope):
        return {
            (doc, n): (text, np.array([1.0, 0.0]))
            for doc in scope
            for n, text in enumerate(self.texts[doc], 1)
        }

    def test_scope_and_literal_span(self):
        hits = concepts.page_links("a", 1, ["a", "b", "b"])
        self.assertEqual(len(hits), 1)
        item = hits[0]
        self.assertEqual(item["count"], 1)
        self.assertEqual(item["targets"][0]["page"], 2)
        self.assertIn("RVP", item["source"]["excerpt"])
        self.assertLessEqual(len(item["source"]["excerpt"]), 150)
        self.assertEqual(concepts.page_links("a", 1, ["a", "other"]), [])
        self.assertEqual(concepts.page_links("a", 1, ["a"]), [])
        with self.assertRaises(ValueError):
            concepts.page_links("a", 1, ["b"])
        with self.assertRaises(ValueError):
            concepts.page_links("a", 2, ["a"])

    def test_scope_alias_collision_and_upload(self):
        self.assertEqual(concepts.page_links("a", 1, list(self.texts)), [])
        self.assertEqual(concepts.page_links("a", 1, ["a", "c"]), [])
        result = concepts.upload_links("a", ["a", "b", "c"])
        self.assertEqual((result["documents"], result["courses"]), (2, 1))
        self.assertEqual(
            {t["doc"] for t in result["concepts"][0]["targets"]}, {"b", "c"}
        )

    def test_bilingual_and_morphology(self):
        self.texts["a"] = ["Color contrast (색상 대비)"]
        self.texts["b"] = ["색상 대비는 무엇인가?"]
        hit = concepts.page_links("a", 1, ["a", "b"])[0]
        self.assertIn("색상 대비", hit["terms"])
        self.assertIn("Color contrast", hit["terms"])

    def test_unverified_model_guess_is_not_a_link(self):
        self.texts["a"] = ["Gradient Descent"]
        self.texts["b"] = ["경사 하강법"]
        self.conn.execute(
            "INSERT INTO discovery VALUES(?,?,?)",
            ("a", "test", json.dumps({"Gradient Descent": "경사 하강법"})),
        )
        self.assertFalse(concepts.page_links("a", 1, ["a", "b"]))
        self.conn.execute(
            "INSERT INTO discovery VALUES(?,?,?)",
            ("b", "test", json.dumps({"경사 하강법": "Gradient Descent"})),
        )
        self.assertTrue(concepts.page_links("a", 1, ["a", "b"]))

    def test_generated_terms_and_course_must_be_anchored(self):
        result = {
            "course": "Imagined course",
            "terms": [
                {"term": "Imagined", "equivalent": ""},
                {"term": "빛의 산란", "equivalent": ""},
            ],
        }
        with patch.object(discovery.engine, "structured", return_value=result):
            self.assertEqual(
                discovery.extract(["빛의 산란을 배운다"]), ("미분류", {"빛의 산란": ""})
            )
