# ADR-02 Run 1 Loader Spike

Status: `measured_owner_quality_review_required`

- Dataset SHA-256: `94c475140c21e7f9a72236e84a2c280f048c4320eee5f408980090b8afc8dede`
- Torture set: 3 document(s), 18-24 pages each
- Provisional winner: pdfplumber_thin_border
- Config SHA-256: `df2bb8344499f17220de8f635a7317df73b2071174e61998516e334d30e41ed2`

## Options matrix

| Candidate | Version | Licence metadata | Documents | Extracted chars | Elapsed seconds | Tables / cells | Errors |
| --- | --- | --- | ---: | ---: | ---: | --- | ---: |
| pdfplumber_thin_border | 0.11.9 | None | 3 | 172671 | 15.944 | 41 / 487 | 0 |
| pdfplumber_default | 0.11.9 | None | 3 | 172671 | 14.824 | 0 / 0 | 0 |
| pypdf | 6.21.4 | BSD-3-Clause | 3 | 176749 | 5.374 | 0 / 0 | 0 |
| pypdfium2 | 4.30.0 | (Apache-2.0 OR BSD-3-Clause) AND LicenseRef-PdfiumThirdParty | 3 | 176753 | 0.689 | 0 / 0 | 0 |

## Caveats

- Torture set is selected mechanically from 18-24 page PDFs; page-level layout hazards are not owner-labelled.
- Package licence values come from installed distribution metadata and require primary-source verification.
- The provisional winner is based on table extraction coverage and lack of observed page errors, not audited content fidelity.
