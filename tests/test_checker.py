import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from evidence_checker import verify, digest, read_json


class VerificationTests(unittest.TestCase):
    def setUp(self):
        text = "Синтетический текст. Ábc 🧪\nA second line."
        self.corpus = {"schema_version": "1", "sources": [
            {"id": "demo-1", "text": text, "sha256": digest(text),
             "rights": {"internal_review": "ALLOW", "public_quote": "HOLD"}}]}
        self.answer = {"schema_version": "1", "operation": "internal_review", "citations": [
            {"id": "q1", "source_id": "demo-1", "source_sha256": digest(text),
             "start": 0, "end": 18, "quote": text[:18]}]}

    def assert_error(self, code):
        result = verify(self.corpus, self.answer)
        self.assertFalse(result["ok"])
        self.assertIn(code, [e["code"] for e in result["errors"]])

    def test_exact_quote(self):
        self.assertEqual(verify(self.corpus, self.answer),
                         {"ok": True, "checked_citations": 1, "errors": []})

    def test_modified_quote(self):
        self.answer["citations"][0]["quote"] += "!"
        self.assert_error("QUOTE_MISMATCH")

    def test_wrong_version(self):
        self.answer["citations"][0]["source_sha256"] = "0"*64
        self.assert_error("CITATION_SOURCE_VERSION_MISMATCH")

    def test_modified_source(self):
        self.corpus["sources"][0]["text"] += "!"
        self.assert_error("SOURCE_HASH_MISMATCH")

    def test_hold_public(self):
        self.answer["operation"] = "public_quote"
        self.assert_error("OPERATION_NOT_ALLOWED")

    def test_allow_public(self):
        self.answer["operation"] = "public_quote"
        self.corpus["sources"][0]["rights"]["public_quote"] = "ALLOW"
        self.assertTrue(verify(self.corpus, self.answer)["ok"])

    def test_no_unknown_operation(self):
        self.answer["operation"] = "train"
        self.assert_error("UNKNOWN_OPERATION")

    def test_missing_rights(self):
        del self.corpus["sources"][0]["rights"]["internal_review"]
        self.assert_error("RIGHTS_SCHEMA")

    def test_unknown_source(self):
        self.answer["citations"][0]["source_id"] = "missing"
        self.assert_error("MISSING_OR_INVALID_SOURCE")

    def test_duplicate_source(self):
        self.corpus["sources"].append(copy.deepcopy(self.corpus["sources"][0]))
        self.assert_error("DUPLICATE_SOURCE_ID")

    def test_duplicate_quote_id(self):
        self.answer["citations"].append(copy.deepcopy(self.answer["citations"][0]))
        self.assert_error("CITATION_ID")

    def test_boolean_span(self):
        self.answer["citations"][0]["start"] = False
        self.assert_error("INVALID_CODEPOINT_SPAN")

    def test_empty_span(self):
        self.answer["citations"][0]["end"] = 0
        self.assert_error("INVALID_CODEPOINT_SPAN")

    def test_out_of_bounds(self):
        self.answer["citations"][0]["end"] = 9999
        self.assert_error("INVALID_CODEPOINT_SPAN")

    def test_unicode_no_normalization(self):
        text = self.corpus["sources"][0]["text"]
        start = text.index("Á")
        self.answer["citations"][0].update(start=start, end=start+2, quote="Á")
        self.assert_error("QUOTE_MISMATCH")

    def test_emoji_span(self):
        text = self.corpus["sources"][0]["text"]
        start = text.index("🧪")
        self.answer["citations"][0].update(start=start, end=start+1, quote="🧪")
        self.assertTrue(verify(self.corpus, self.answer)["ok"])

    def test_no_text_leaks(self):
        self.answer["citations"][0]["quote"] = "SECRET_TEST_MARKER"
        self.assertNotIn("SECRET_TEST_MARKER", json.dumps(verify(self.corpus, self.answer)))

    def test_shape_invalid(self):
        self.answer["citations"][0]["source_id"] = []
        self.assert_error("MISSING_OR_INVALID_SOURCE")

    def test_duplicate_json_key(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d)/"duplicate.json"
            p.write_text('{"a":1,"a":2}', encoding="utf-8")
            with self.assertRaises(ValueError):
                read_json(p)

    def test_cli_valid_and_invalid(self):
        with tempfile.TemporaryDirectory() as d:
            c, a = Path(d)/"corpus.json", Path(d)/"answer.json"
            c.write_text(json.dumps(self.corpus),encoding="utf-8")
            a.write_text(json.dumps(self.answer),encoding="utf-8")
            cmd=[sys.executable,"evidence_checker.py",str(c),str(a)]
            result=subprocess.run(cmd,capture_output=True,text=True,check=False)
            self.assertEqual(result.returncode,0)
            self.answer["citations"][0]["quote"]="wrong"
            a.write_text(json.dumps(self.answer),encoding="utf-8")
            result=subprocess.run(cmd,capture_output=True,text=True,check=False)
            self.assertEqual(result.returncode,1)
            self.assertFalse(json.loads(result.stdout)["ok"])


if __name__ == "__main__":
    unittest.main()
