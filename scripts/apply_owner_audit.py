from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from clause_assist.audit_sheet import apply_owner_sheet, read_owner_csv, write_json_atomically


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Validate owner-reviewed CSV decisions; changes are dry-run unless --apply is passed."
    )
    parser.add_argument("--manifest", type=Path, default=ROOT / "reports" / "corpus" / "manifest.json")
    parser.add_argument("--csv", type=Path, default=ROOT / "reports" / "corpus" / "owner_audit_sheet.csv")
    parser.add_argument("--output", type=Path, default=ROOT / "reports" / "corpus" / "owner_audit_dry_run.json")
    parser.add_argument("--apply", action="store_true", help="Apply explicitly owner-reviewed rows to the manifest.")
    args = parser.parse_args()
    for name in ("manifest", "csv", "output"):
        path = getattr(args, name)
        if not path.is_absolute():
            setattr(args, name, ROOT / path)

    manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    rows = read_owner_csv(args.csv)
    updated, counts = apply_owner_sheet(manifest, rows)
    if args.apply:
        updated["owner_audit_applied"] = True
        updated["owner_audit_applied_at"] = datetime.now(timezone.utc).isoformat()
    output = args.manifest if args.apply else args.output
    write_json_atomically(output, json.dumps(updated, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({"mode": "apply" if args.apply else "dry_run", "output": str(output), "counts": counts}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
