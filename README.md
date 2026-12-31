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
& .\.venv\Scripts\python.exe scripts\compare_runs.py reports\runs\run_a reports\runs\run_b --output reports\runs\comparison
```

Do not enter patient identifiers or patient data into the console. The server retains only ephemeral in-memory session state.
