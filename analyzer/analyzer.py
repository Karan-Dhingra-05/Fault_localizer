"""
Fault Rank Analyzer Module
---------------------------------
This module accepts:
  • A coverage CSV showing which statements were executed by which test
  • A JSON outcomes file showing whether each test passed or failed

It converts raw data into a statement-by-test execution matrix,
then computes suspiciousness scores using configurable heuristics:
    - Ochiai
    - Tarantula
"""

from __future__ import annotations
from typing import Dict, List, Tuple, Optional, Any
import numpy as np
import pandas as pd
import json


def read_inputs(coverage_file: str, results_file: str) -> Tuple[pd.DataFrame, Dict[str, bool]]:
    """Load and validate coverage + result files provided by the collector."""
    
    df = pd.read_csv(coverage_file)

    required_headers = {"test", "file", "line", "executed"}
    if not required_headers.issubset(df.columns):
        raise KeyError(f"Missing required columns: {sorted(required_headers - set(df.columns))}")

    df = df.copy()
    df["line"] = df["line"].astype(int)
    df["executed"] = df["executed"].astype(int)

    with open(results_file, "r") as fp:
        loaded = json.load(fp)
        results = {str(test): bool(val) for test, val in loaded.items()}

    return df, results


def convert_to_matrix(df: pd.DataFrame, test_status: Dict[str, bool]) -> Tuple[np.ndarray, List[str], List[str]]:
    """Transform per-test-per-line data into a binary test×statement matrix."""
    
    active_tests = sorted([t for t in df["test"].unique() if t in test_status])
    if not active_tests:
        raise ValueError("No matching tests found between coverage and results file.")

    tmp = df.copy()
    tmp["stmt_id"] = tmp["file"].astype(str) + ":" + tmp["line"].astype(str)
    stmt_list = sorted(tmp["stmt_id"].unique())

    mat = np.zeros((len(active_tests), len(stmt_list)), dtype=int)

    test_pos = {t: i for i, t in enumerate(active_tests)}
    stmt_pos = {s: j for j, s in enumerate(stmt_list)}

    for rec in tmp.itertuples(index=False):
        if rec.test not in test_pos:
            continue
        mat[test_pos[rec.test], stmt_pos[rec.stmt_id]] = int(rec.executed)

    return mat, active_tests, stmt_list


class FaultScorer:
    def __init__(self, matrix: np.ndarray, results: List[bool], statements: Optional[List[str]] = None):
        self.matrix = np.asarray(matrix, dtype=int)
        self.results = np.asarray(results, dtype=bool)

        if self.matrix.ndim != 2:
            raise ValueError("Coverage matrix must be 2-dimensional (tests × statements)")

        self.T, self.S = self.matrix.shape

        if len(self.results) != self.T:
            raise ValueError("Length of results must match number of test rows")

        self.statements = statements if statements is not None else [
            f"stmt_{i}" for i in range(self.S)
        ]

    def _compute(self, mode: str = "ochiai") -> pd.DataFrame:
        mode = mode.lower()
        if mode not in ("ochiai", "tarantula"):
            raise ValueError("Unknown mode. Expected 'ochiai' or 'tarantula'")

        passed = int(np.sum(self.results))
        failed = int(np.sum(~self.results))

        rows = []
        for j in range(self.S):
            fail_hits = int(np.sum((~self.results) & (self.matrix[:, j] == 1)))
            pass_hits = int(np.sum(self.results & (self.matrix[:, j] == 1)))

            if mode == "ochiai":
                denom = np.sqrt(failed * (fail_hits + pass_hits))
                score = (fail_hits / denom) if denom > 0 else 0.0
            else:  # tarantula
                f_r = fail_hits / failed if failed > 0 else 0
                p_r = pass_hits / passed if passed > 0 else 0
                denom = f_r + p_r
                score = (f_r / denom) if denom > 0 else 0.0

            rows.append({
                "statement": self.statements[j],
                "fail_hits": fail_hits,
                "pass_hits": pass_hits,
                "score": float(score)
            })

        df = pd.DataFrame(rows)
        df["rank"] = df["score"].rank(method="min", ascending=False).astype(int)
        return df.sort_values(["score", "fail_hits"], ascending=[False, False]).reset_index(drop=True)

    def score(self, mode: str = "ochiai") -> pd.DataFrame:
        return self._compute(mode)

