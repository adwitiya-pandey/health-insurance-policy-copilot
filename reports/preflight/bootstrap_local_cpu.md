# Preflight: local_cpu / bootstrap

Result: PASS

| Check | Status | Expected | Observed |
| --- | --- | --- | --- |
| git_feature_branch | pass | not main | feat/vs1-corpus-foundation |
| environment_pythonutf8 | pass | 1 | 1 |
| environment_git_pager | pass | cat | cat |
| environment_hf_hub_offline | pass | 1 | 1 |
| environment_transformers_offline | pass | 1 | 1 |
| utf8_smoke | pass | round trip | ₹ ✓ √ देवनागरी |
| sqlite_fts5 | pass | create and query FTS5 | ('clause evidence',) |
| corpus_pdf_split | pass | {'hdfc_ergo': 92, 'irdai': 6, 'total': 98} | {'hdfc_ergo': 92, 'irdai': 6, 'total': 98} |
| corpus_count_delta_from_frozen_baseline | advisory | original baseline 83; launch override 98 | 98 expected by Run 1 override; requirements.md remains unchanged |
| skill_frontmatter | pass | both skill files with YAML frontmatter | ['.agents\\skills\\code-review\\SKILL.md', '.agents\\skills\\evaluation\\SKILL.md'] |
| uv_lock_present | pass | uv.lock exists | True |
| uv_lock_consistency | pass | uv lock --check --offline exits 0 | {'returncode': 0, 'output': 'Resolved 25 packages in 4ms\n'} |
| profile_configs | pass | valid base and profile YAML | ['configs\\base.yaml', 'configs\\local_cpu.yaml'] |
| platform | pass | native Windows | {'platform': 'Windows-10-10.0.19045-SP0', 'windows_version': '10.0.19045'} |
| python | pass | supported Python | {'version': '3.12.14', 'executable': 'D:\\projects\\health-insurance-copilot\\.venv\\Scripts\\python.exe'} |
| memory | pass | host memory recorded | {'total_bytes': 8500912128, 'available_bytes': 1517375488} |
| cpu | pass | physical and logical core count | {'physical': 4, 'logical': 8} |
| disk_space | pass | free disk space recorded | {'total_bytes': 241171427328, 'free_bytes': 151022845952} |
| avx2 | advisory | detected without adding dependency or unknown | not probed; no supported built-in Windows API in this script |
| ide_hosted_agent_cli | advisory | inspect only if explicitly configured | No CLAUSE_ASSIST_AGENT_CLI configured; IDE-hosted agent |
