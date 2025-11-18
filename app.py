import streamlit as st
import tempfile
import zipfile
import subprocess
import os
import shutil
import pandas as pd
import json

# Updated imports from rewritten analyzer
from analyzer.analyzer import read_inputs, convert_to_matrix, FaultScorer


st.set_page_config(page_title="AI-Assisted Fault Localization", layout="wide")

st.title("🔍 AI-Based Fault Localization System")
st.write("Upload your Python project as a ZIP and automatically identify fault-prone code segments.")


uploaded_zip = st.file_uploader("Upload Project ZIP", type=["zip"])

method = st.selectbox("Choose Suspiciousness Algorithm", ["ochiai", "tarantula"])
topk = st.number_input("Show Top-K Results", min_value=1, max_value=100, value=10)


if uploaded_zip:
    # Create workspace
    work_dir = tempfile.mkdtemp()
    proj_dir = os.path.join(work_dir, "project")
    os.makedirs(proj_dir, exist_ok=True)

    # Save and extract
    zip_file = os.path.join(work_dir, "incoming.zip")
    with open(zip_file, "wb") as f:
        f.write(uploaded_zip.read())

    with zipfile.ZipFile(zip_file) as zf:
        zf.extractall(proj_dir)

    st.success(f"📁 Extracted at: `{proj_dir}`")

    # ---------------------------- TEST + COVERAGE COLLECTION ----------------------------
    st.info("🏃 Running tests and collecting coverage data...")

    # Copy coverage runner (renamed module)
    # Copy collector script inside uploaded project folder
    shutil.copy("collector/collect_per_test.py", os.path.join(proj_dir, "collect_per_test.py"))

    # Run collector
    run_cmd = ["python", "collect_per_test.py"]
    exec_out = subprocess.run(run_cmd, cwd=proj_dir, capture_output=True, text=True)


    st.text(exec_out.stdout)

    if exec_out.returncode != 0:
        st.error("❌ Tests failed to execute properly. Ensure requirements are installed.")
        st.stop()

    coverage_path = os.path.join(proj_dir, "demo", "coverage_per_test.csv")
    outcome_path = os.path.join(proj_dir, "demo", "outcomes.json")

    if not (os.path.exists(coverage_path) and os.path.exists(outcome_path)):
        st.error("❌ Coverage or outcome files missing.")
        st.stop()

    st.success("✔ Test results successfully captured!")

    # ---------------------------- ANALYSIS ----------------------------
    df_cov, outcomes = read_inputs(coverage_path, outcome_path)
    matrix, tests, stmts = convert_to_matrix(df_cov, outcomes)
    test_results = [outcomes[t] for t in tests]

    engine = FaultScorer(matrix, test_results, stmts)
    results_df = engine.score(method)

    final_rows = results_df.head(topk)

    st.subheader("🏁 Most Suspicious Code Lines")
    st.dataframe(final_rows)

    # Optional Code Viewer
    if st.checkbox("📜 Show Code Snippets"):
        for _, row in final_rows.iterrows():
            stmt = row["statement"]
            filepath, lineno = stmt.split(":")
            fullpath = os.path.join(proj_dir, filepath)

            st.markdown(f"### 📌 `{filepath}` (Line {lineno})")

            if os.path.exists(fullpath):
                with open(fullpath) as f:
                    lines = f.readlines()

                formatted = "".join(
                    f"➡️ {i+1}: {l}" if str(i+1) == lineno else f"{i+1}: {l}"
                    for i, l in enumerate(lines)
                )

                st.code(formatted, language="python")
            else:
                st.warning("File not found in extracted project.")
