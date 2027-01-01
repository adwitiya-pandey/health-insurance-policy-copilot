# Cashless Pre-authorisation Clause Assist

Synthetic and mocked Phase 1 checkpoint. Real model, real-corpus, Colab, and G1 verification remain pending.

## Windows PowerShell

```powershell
& .\.venv\Scripts\python.exe -m pytest
& .\.venv\Scripts\python.exe scripts\list_components.py
& .\.venv\Scripts\python.exe scripts\validate_experiment.py configs\experiments\baseline_pdfplumber_hybrid.yaml
npm run build
& .\.venv\Scripts\python.exe -m uvicorn clause_assist.api:app --host 127.0.0.1 --port 8000
npm run dev
& .\.venv\Scripts\python.exe scripts\evaluate_retrieval.py --dataset evaluation\synthetic_retrieval.jsonl --config configs\experiments\baseline_pdfplumber_hybrid.yaml --output reports\runs\retrieval_synthetic
& .\.venv\Scripts\python.exe scripts\evaluate_e2e.py --dataset evaluation\synthetic_retrieval.jsonl --config configs\experiments\evidence_only.yaml --output reports\runs\e2e_synthetic
& .\.venv\Scripts\python.exe scripts\build_index.py --config configs\experiments\baseline_pdfplumber_hybrid.yaml --fixture evaluation\synthetic_retrieval.jsonl --output reports\runs\index_synthetic
& .\.venv\Scripts\python.exe scripts\compare_runs.py reports\runs\run_a reports\runs\run_b --output reports\runs\comparison
Invoke-RestMethod http://127.0.0.1:8000/api/health
Invoke-RestMethod http://127.0.0.1:8000/api/components
Invoke-RestMethod http://127.0.0.1:8000/api/documents
```

Do not enter patient identifiers or patient data into the console. The server retains only ephemeral in-memory session state.
The left panel has a prominent **Claim triage / Clause lookup** mode switch. Claim triage expands schema-defined fields; clause lookup requires only policy identity and a question.
Questions and responses remain visible in the current ephemeral chat, with independently scrollable conversation and case-context panes and the composer kept in view. **Copy Audit Note** copies the displayed evidence excerpts with their citation and page details, rather than a generic fixture message. The IRDAI evidence badge uses the same style as **Evidence Only**.

The default experiment is deliberately `evidence_only`; it does not invoke an LLM. To enable the local llama.cpp model, set the verified local paths before starting FastAPI:

```powershell
$env:CLAUSE_ASSIST_GENERATOR = "exact_sompoa_gguf"
$env:CLAUSE_ASSIST_LLAMA_CLI = "C:\path\to\llama-cli.exe"
$env:CLAUSE_ASSIST_GGUF_PATH = "C:\path\to\Qwen3.5-4B-SOMPOA-heresy-v2.Q4_K_M.gguf"
& .\.venv\Scripts\python.exe -m uvicorn clause_assist.api:app --host 127.0.0.1 --port 8000
```

The app reports the selected generator in the header and health endpoint. If the path is missing or the memory guard blocks loading, `/api/ask` returns a structured error; it never silently switches to evidence-only.
