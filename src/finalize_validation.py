#!/usr/bin/env python3
"""Run the complete post-artifact test suite and finalize validation.json."""

from __future__ import annotations

import json
import re
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VALIDATION = ROOT / "results" / "validation.json"


def main() -> int:
    command = [sys.executable, "-m", "unittest", "discover", "-s", "tests", "-v"]
    completed = subprocess.run(command, cwd=ROOT, text=True, stdout=subprocess.PIPE,
                               stderr=subprocess.STDOUT, check=False)
    match = re.search(r"Ran\s+(\d+) tests?", completed.stdout)
    if completed.returncode != 0 or not match or int(match.group(1)) == 0:
        print(completed.stdout, file=sys.stderr)
        raise SystemExit("full unittest suite failed or discovered zero tests")
    result = json.loads(VALIDATION.read_text(encoding="utf-8"))
    result["artifact_test_suite"] = {
        "command": "python -m unittest discover -s tests -v",
        "status": "PASSED",
        "tests_run": int(match.group(1)),
        "completed_at_utc": datetime.now(timezone.utc).isoformat(),
        "output_tail": "\n".join(completed.stdout.splitlines()[-4:]),
    }
    core = next(check for check in result["checks"] if check.get("check") == "unittest suite")
    measurements_pass = all(
        value is True
        for check in result["checks"]
        for key, value in check.items()
        if key != "measurement" and isinstance(value, bool)
    )
    result["all_checks_passed"] = core.get("status") == "PASSED" and measurements_pass
    VALIDATION.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"Full validation passed: {match.group(1)} tests")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
