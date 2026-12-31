# ADR-03 Run 1 Chunking and Lexical Spike

Status: `measured_owner_quality_review_required`
Dataset SHA-256: `44ea50efa3ec1aad78b90860816ea367cd02c6f55d141bbb3b01535000ec822c`
Config SHA-256: `ce888f0c333675cddd8aa1d9cb0a515edb198c30a86e6a852508445191d9725a`
Versions: Python 3.12.14, SQLite 3.53.1, pdfplumber 0.11.9, rank_bm25 0.2.2
Torture set: 3 document(s)

| Variant | Chunks | Mean chars | Max chars | Chunks with clause ID | Chunks with qualified section | FTS5 build/query seconds | BM25 build/query seconds |
| --- | ---: | ---: | ---: | ---: | ---: | --- | --- |
| clause_boundary | 78 | 2213.51 | 55827 | 75 | 72 | 0.004577 / 0.005248 | 0.010653 / 0.008966 |
| clause_exception_bundle | 74 | 2333.22 | 55827 | 71 | 68 | 0.003774 / 0.006101 | 0.013309 / 0.008739 |
| section_window | 175 | 986.69 | 1200 | 0 | 0 | 0.005527 / 0.020265 | 0.012521 / 0.041821 |
| table_aware_rule | 115 | 1745.2 | 55827 | 71 | 68 | 0.005121 / 0.010695 | 0.012366 / 0.019705 |

## Provisional choices

- chunking: `clause_exception_bundle`
- lexical: `sqlite_fts5`
- basis: `Bundle-oriented candidate aligns with locked clause/exception completeness; FTS5 provides embedded persistence and metadata filtering. No claim of superior retrieval quality.`

## Limitations

- Clause and section recognition is heuristic; all chunks in this spike are for comparison only and are not retrieval evidence.
- No owner-labelled bundle or relevance set exists; quality metrics are not reported.
- Source documents remain quarantined pending audit; full-corpus chunking is gated on that review.
- Metrics are limited to mechanically selected 18-24 page documents.
