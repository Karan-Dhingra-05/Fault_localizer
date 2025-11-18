"""
collect_per_test.py
-------------------
Runs pytest for each discovered test individually and records:
  - executed source lines per test (via coverage)
  - pass/fail outcome per test

Outputs two files inside a `demo/` folder:
  1. coverage_per_test.csv
  2. outcomes.json
"""

import os
import csv
import json
import subprocess
from pathlib import Path
import sys

# Ensure project root is importable
PROJECT_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(PROJECT_ROOT))


def discover_tests():
    """Return a list of pytest test identifiers."""
    try:
        result = subprocess.check_output(["pytest", "--collect-only", "-q"], text=True)
        tests = [line.strip() for line in result.splitlines() if "::" in line]
        return tests
    except Exception as e:
        print(f"❌ Error collecting tests: {e}")
        return []


def run_single_test(test_id: str):
    """
    Run pytest for a single test while using a unique coverage file.
    Returns: (return_code, coverage_file_path)
    """
    safe_name = test_id.replace("::", "_").replace("/", "_").replace(".", "_")
    coverage_data = f".covdata_{safe_name}"

    env = os.environ.copy()
    env["PYTHONPATH"] = str(PROJECT_ROOT) + os.pathsep + env.get("PYTHONPATH", "")

    cmd = ["coverage", "run", "--data-file", coverage_data, "-m", "pytest", test_id, "-q"]
    result = subprocess.run(cmd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

    return result.returncode, coverage_data


def extract_coverage(coverage_files: dict, csv_destination: Path):
    """Convert coverage files into a CSV listing executed source lines."""
    rows = []

    for test_id, cov_file in coverage_files.items():
        json_report = f"{cov_file}.json"

        # Convert coverage DB to JSON
        subprocess.run(["coverage", "json", "-o", json_report, "--data-file", cov_file],
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

        if not Path(json_report).exists():
            print(f"⚠ No JSON created for {test_id}, skipping.")
            continue

        with open(json_report, "r") as jf:
            payload = json.load(jf)

        for filepath, meta in payload.get("files", {}).items():
            if filepath.startswith("tests/") or "/tests/" in filepath:
                continue

            executed_lines = meta.get("executed_lines") or meta.get("executed") or []
            for ln in executed_lines:
                rows.append({
                    "test": test_id,
                    "file": filepath,
                    "line": ln,
                    "executed": 1
                })

    if not rows:
        print("❌ No coverage data collected.")
        return False

    # Write CSV
    with open(csv_destination, "w", newline="") as fp:
        writer = csv.DictWriter(fp, fieldnames=["test", "file", "line", "executed"])
        writer.writeheader()
        writer.writerows(rows)

    print(f"✓ Coverage exported → {csv_destination}")
    return True


def purge_temp_cov_files():
    """Remove leftover .covdata / .json coverage artifacts."""
    for trash in Path(".").glob(".covdata_*"):
        trash.unlink(missing_ok=True)
    for trash in Path(".").glob(".covdata_*.json"):
        trash.unlink(missing_ok=True)


def main():
    demo_dir = PROJECT_ROOT / "demo"
    demo_dir.mkdir(exist_ok=True)

    purge_temp_cov_files()

    tests = discover_tests()
    print(f"🔍 Tests found: {len(tests)}")

    if not tests:
        print("❌ No tests available to process.")
        return

    per_test_cov_files = {}
    test_results = {}

    print("\n🚀 Beginning test execution...\n")
    for idx, test_id in enumerate(tests, start=1):
        print(f"[{idx}/{len(tests)}] Running {test_id} ... ", end="")
        rc, cov_file = run_single_test(test_id)

        per_test_cov_files[test_id] = cov_file
        test_results[test_id] = (rc == 0)

        print("PASS" if rc == 0 else "FAIL")

    print("\n📦 Exporting results...\n")

    csv_path = demo_dir / "coverage_per_test.csv"
    json_path = demo_dir / "outcomes.json"

    ok = extract_coverage(per_test_cov_files, csv_path)

    with open(json_path, "w") as jf:
        json.dump(test_results, jf, indent=2)
    print(f"✓ Test outcomes saved → {json_path}")

    summary = f"{sum(test_results.values())} passed, {sum(not v for v in test_results.values())} failed"
    print(f"\n📊 Summary: {summary}")

    purge_temp_cov_files()


if __name__ == "__main__":
    main()
