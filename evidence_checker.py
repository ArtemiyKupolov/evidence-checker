"""Offline mechanical verification of source-grounded quotations.

This tool does not evaluate truth, semantic entailment, or legal ownership.
Inputs are local, UTF-8 JSON files. No third-party dependencies or network.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

SCHEMA_VERSION = "1"
HEX64 = re.compile(r"[0-9a-f]{64}\Z")
IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.:-]{0,127}\Z")
MAX_FILE_BYTES = 16 * 1024 * 1024


def digest(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8", errors="strict")).hexdigest()


def _id(value: Any) -> bool:
    return isinstance(value, str) and IDENTIFIER.fullmatch(value) is not None


def _integer(value: Any) -> bool:
    return type(value) is int


def verify(corpus: Any, answer: Any) -> dict[str, Any]:
    """Return a machine-readable verdict without echoing input text or quotes."""
    errors: list[dict[str, Any]] = []

    def fail(code: str, where: str) -> None:
        errors.append({"code": code, "where": where})

    if not isinstance(corpus, dict) or corpus.get("schema_version") != SCHEMA_VERSION:
        fail("CORPUS_SCHEMA", "corpus")
    if not isinstance(answer, dict) or answer.get("schema_version") != SCHEMA_VERSION:
        fail("ANSWER_SCHEMA", "answer")
    if errors:
        return {"ok": False, "checked_citations": 0, "errors": errors}

    sources, citations = corpus.get("sources"), answer.get("citations")
    if not isinstance(sources, list) or not sources:
        fail("SOURCES_REQUIRED", "corpus.sources")
    if not isinstance(citations, list) or not citations:
        fail("CITATIONS_REQUIRED", "answer.citations")
    if errors:
        return {"ok": False, "checked_citations": 0, "errors": errors}

    policy = answer.get("operation")
    if policy not in ("internal_review", "public_quote"):
        fail("UNKNOWN_OPERATION", "answer.operation")

    indexed: dict[str, dict[str, Any]] = {}
    seen: set[str] = set()
    for i, record in enumerate(sources):
        p = f"corpus.sources[{i}]"
        if not isinstance(record, dict):
            fail("SOURCE_SHAPE", p)
            continue
        sid = record.get("id")
        txt = record.get("text")
        expected = record.get("sha256")
        if not _id(sid):
            fail("SOURCE_ID", p)
            continue
        if sid in seen:
            fail("DUPLICATE_SOURCE_ID", p)
            indexed.pop(sid, None)
            continue
        seen.add(sid)
        if not isinstance(txt, str) or not txt:
            fail("SOURCE_TEXT", p)
            continue
        if not isinstance(expected, str) or not HEX64.fullmatch(expected):
            fail("SOURCE_HASH_FORMAT", p)
            continue
        try:
            actual = digest(txt)
        except UnicodeEncodeError:
            fail("SOURCE_UTF8", p)
            continue
        if actual != expected:
            fail("SOURCE_HASH_MISMATCH", p)
            continue
        rights = record.get("rights")
        if not isinstance(rights, dict) or any(
            rights.get(op) not in ("ALLOW", "HOLD", "DENY")
            for op in ("internal_review", "public_quote")
        ):
            fail("RIGHTS_SCHEMA", p)
            continue
        indexed[sid] = record

    checked = 0
    quote_ids: set[str] = set()
    for j, citation in enumerate(citations):
        p = f"answer.citations[{j}]"
        if not isinstance(citation, dict):
            fail("CITATION_SHAPE", p)
            continue
        qid = citation.get("id")
        if not _id(qid) or qid in quote_ids:
            fail("CITATION_ID", p)
            continue
        quote_ids.add(qid)

        sid = citation.get("source_id")
        if not _id(sid) or sid not in indexed:
            fail("MISSING_OR_INVALID_SOURCE", p)
            continue
        record = indexed[sid]
        if policy not in ("internal_review", "public_quote") or record["rights"].get(policy) != "ALLOW":
            fail("OPERATION_NOT_ALLOWED", p)
            continue
        if citation.get("source_sha256") != record["sha256"]:
            fail("CITATION_SOURCE_VERSION_MISMATCH", p)
            continue
        txt = record["text"]
        start, end = citation.get("start"), citation.get("end")
        if not _integer(start) or not _integer(end) or not 0 <= start < end <= len(txt):
            fail("INVALID_CODEPOINT_SPAN", p)
            continue
        quote = citation.get("quote")
        if not isinstance(quote, str) or quote != txt[start:end]:
            fail("QUOTE_MISMATCH", p)
            continue
        checked += 1

    return {"ok": not errors, "checked_citations": checked, "errors": errors}


def _reject_duplicates(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("Duplicate JSON key")
        result[key] = value
    return result


def read_json(path: Path) -> Any:
    with path.open("rb") as f:
        data = f.read(MAX_FILE_BYTES + 1)
    if len(data) > MAX_FILE_BYTES:
        raise ValueError("Input file too large")
    return json.loads(data.decode("utf-8", errors="strict"),
                      object_pairs_hook=_reject_duplicates)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpus", type=Path)
    parser.add_argument("answer", type=Path)
    args = parser.parse_args(argv)
    try:
        result = verify(read_json(args.corpus), read_json(args.answer))
    except (OSError, UnicodeError, ValueError, RecursionError):
        print(json.dumps({"ok": False, "checked_citations": 0,
                          "errors": [{"code": "INPUT_READ_ERROR", "where": "input"}]}))
        return 2
    print(json.dumps(result, ensure_ascii=False))
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
