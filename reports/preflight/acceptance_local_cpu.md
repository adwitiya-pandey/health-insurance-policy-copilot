# Preflight: local_cpu / acceptance

Result: FAIL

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
| uv_lock_consistency | pass | uv lock --check --offline exits 0 | {'returncode': 0, 'output': 'Resolved 25 packages in 7ms\n'} |
| profile_configs | pass | valid base and profile YAML | ['configs\\base.yaml', 'configs\\local_cpu.yaml'] |
| platform | pass | native Windows | {'platform': 'Windows-10-10.0.19045-SP0', 'windows_version': '10.0.19045'} |
| python | pass | supported Python | {'version': '3.12.14', 'executable': 'D:\\projects\\health-insurance-copilot\\.venv\\Scripts\\python.exe'} |
| memory | pass | host memory recorded | {'total_bytes': 8500912128, 'available_bytes': 1521496064} |
| cpu | pass | physical and logical core count | {'physical': 4, 'logical': 8} |
| disk_space | pass | free disk space recorded | {'total_bytes': 241171427328, 'free_bytes': 151022845952} |
| avx2 | advisory | detected without adding dependency or unknown | not probed; no supported built-in Windows API in this script |
| ide_hosted_agent_cli | advisory | inspect only if explicitly configured | No CLAUSE_ASSIST_AGENT_CLI configured; IDE-hosted agent |
| manifest_coverage_hash_audit | pass | 98 exact files with SHA-256 and audit status | {'documents': 98, 'actual_files': 98, 'dataset_hash': '94c475140c21e7f9a72236e84a2c280f048c4320eee5f408980090b8afc8dede'} |
| profile_index_pointer | fail | ready, profile-scoped pointer matching corpus and non-empty chunk set | {'profile': 'local_cpu', 'status': 'blocked_no_audited_chunks', 'corpus_version': 'corpus-v1.0', 'chunking_version': 'clause-exception-bundle-v1', 'embedding_revision': None, 'lexical_configuration': 'sqlite_fts5:unicode61', 'reranker_revision': None, 'index_path': 'artifacts\\indexes\\local_cpu.sqlite', 'chunk_count': 0, 'integrity_check': 'pass', 'created_at': '2026-12-31T15:42:08.609378+00:00'} |
| no_unresolved_duplicate_exposure | pass | no duplicate identity exposed to retrieval | [] |
| lexical_index_file | pass | pointer target exists | D:\projects\health-insurance-copilot\artifacts\indexes\local_cpu.sqlite |
| retrievable_chunk_metadata | fail | every retrievable chunk has doc_id/source/qualified section/clause/page | {'chunk_count': 0, 'invalid_lines': []} |
| generated_schema_drift | pass | all generated schema files match Pydantic contracts | True |
| field_schema_loads | pass | field_schema.yaml parses with version 1 | True |
| tier_a_embedder_cache | SKIPPED_NOT_CACHED | only check local cache; no download | no BAAI/bge-small-en-v1.5 cache found |
| prompt_files | fail | prompt files present with hashes | [] |
| generator_model | fail | pinned local model file configured and hash-verified | Run 1 does not configure or cache a generator model |
| offline_network_smoke | fail | zero external requests evidenced | not run in Run 1 |
