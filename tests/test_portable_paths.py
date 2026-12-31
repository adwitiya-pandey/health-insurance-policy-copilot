from pathlib import Path
import subprocess


ALLOWLIST = {
    "DOWNLOAD_REQUEST.md",
    "reports/preflight/inventory.json",
    "reports/preflight/verification.json",
    "reports/corpus/manifest.json",
    "reports/preflight/acceptance_local_cpu.json",
    "reports/preflight/bootstrap_local_cpu.json",
    "reports/preflight/retrieval_local_cpu.json",
    "reports/preflight/acceptance_local_cpu.md",
    "reports/preflight/bootstrap_local_cpu.md",
    "reports/preflight/retrieval_local_cpu.md",
}


def test_tracked_text_has_no_new_absolute_windows_paths():
    root = Path(__file__).resolve().parents[1]
    tracked = subprocess.run(
        ["git", "ls-files"],
        cwd=root,
        check=True,
        capture_output=True,
        text=True,
    ).stdout.splitlines()
    for relative in tracked:
        path = root / relative
        if not path.is_file():
            continue
        relative = path.relative_to(root).as_posix()
        if relative in ALLOWLIST or relative.startswith(".git/"):
            continue
        if path.suffix.lower() not in {".md", ".yaml", ".yml", ".json", ".py", ".toml"}:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        windows_drive = ("D:" + "\\\\" )
        windows_drive_c = ("C:" + "\\\\" )
        assert not (windows_drive in text or windows_drive_c in text), relative
