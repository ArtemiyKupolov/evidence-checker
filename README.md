# Evidence Checker · v0.1 prototype

Small, offline, dependency-free validator for exact quotations in source-grounded answers. Designed to be useful in research assistants, education, editorial systems and retrieval-augmented generation (RAG), independently of any language model or cloud provider.

## What it checks
- Unique stable source IDs; SHA-256 of exact UTF-8 source text (no Unicode normalization).
- Citation source ID and source version hash.
- Exact half-open Unicode code-point offsets and verbatim quoted text.
- Explicit operation permission: internal review or public quotation; only `ALLOW` passes. HOLD, DENY and missing/malformed rights fail closed.
- Duplicate JSON keys and IDs, malformed inputs and oversized files.
- Machine-readable errors and return code; source content is not echoed in diagnostics.

**What it does not check:** truth, semantic entailment, completeness, correct attribution, actual copyright permissions or wisdom of an answer. Rights values are externally supplied decisions, not legal determinations. A successful result is mechanical integrity only. It is not approval for publication, training, indexing or external transfer.

## Run locally
Requires Python 3.10+ using only the standard library.

```sh
python evidence_checker.py examples/corpus.json examples/answer.json
python -m unittest discover -s tests -v
```

Exit statuses: 0 accepted mechanically; 1 integrity/declared rights failure; 2 input error. JSON stdout is intended for integration with local CI.

## Input format (schema version 1)

The corpus JSON contains `schema_version: "1"` and a list of `sources`. Each source has `id`, `text`, `sha256`, and distinct `rights.internal_review` and `rights.public_quote` fields (ALLOW/HOLD/DENY).

The answer JSON contains `schema_version: "1"`, `operation` (internal_review/public_quote), and `citations`. Each citation has `id`, `source_id`, `source_sha256`, `start`, `end`, and `quote`. Indices use Python Unicode code points, zero-based half-open spans; not UTF-8 bytes, UTF-16 code units, grapheme clusters, or normalized text.

All examples are fictional synthetic data, not from a real religious or historical source. No real corpus, external models, credentials or network calls.

## Development status and license

Early prototype, v0.1. No production readiness or adoption is claimed. Released under the MIT license (see LICENSE). Issues and feedback are welcome.

A future release may add an evidence-ID/quote-ID contract, schemas, adapters and broader language tests; claim support and legal determinations must remain distinct.
