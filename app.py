import streamlit as st
import tempfile
import zipfile
import subprocess
import os
import shutil
import pandas as pd
import json
import sys

# Add current directory to path for imports
sys.path.insert(0, os.path.dirname(__file__))

from analyzer.analyzer import read_inputs, convert_to_matrix, FaultScorer

st.set_page_config(page_title="AI-Assisted Fault Localization", layout="wide")
st.title("🔍 AI-Based Fault Localization System")
st.write("Upload your Python project as a ZIP and automatically identify fault-prone code segments.")

uploaded_zip = st.file_uploader("Upload Project ZIP", type=["zip"])
method = st.selectbox("Choose Suspiciousness Algorithm", ["ochiai", "tarantula"])
topk = st.number_input("Show Top-K Results", min_value=1, max_value=100, value=10)

if uploaded_zip:
    try:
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
        
        st.success(f"📁 Project extracted successfully!")
        
        # ---------------------------- TEST + COVERAGE COLLECTION ----------------------------
        st.info("🏃 Running tests and collecting coverage data...")
        
        # Get the path to collect_per_test.py
        collector_script = os.path.join(os.path.dirname(__file__), "collector", "collect_per_test.py")
        
        if not os.path.exists(collector_script):
            st.error("❌ Collector script not found. Please ensure 'collector/collect_per_test.py' exists.")
            st.stop()
        
        # Copy collector script inside uploaded project folder
        shutil.copy(collector_script, os.path.join(proj_dir, "collect_per_test.py"))
        
        # Run collector
        run_cmd = [sys.executable, "collect_per_test.py"]
        exec_out = subprocess.run(
            run_cmd, 
            cwd=proj_dir, 
            capture_output=True, 
            text=True,
            timeout=300  # 5 minute timeout
        )
        
        st.text(exec_out.stdout)
        
        if exec_out.stderr:
            with st.expander("⚠️ Show stderr output"):
                st.text(exec_out.stderr)
        
        coverage_path = os.path.join(proj_dir, "demo", "coverage_per_test.csv")
        outcome_path = os.path.join(proj_dir, "demo", "outcomes.json")
        
        if not (os.path.exists(coverage_path) and os.path.exists(outcome_path)):
            st.error("❌ Coverage or outcome files missing.")
            st.error("Please ensure your project has pytest tests and all dependencies are listed in requirements.txt")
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
        st.dataframe(final_rows, use_container_width=True)
        
        # Download results
        csv = final_rows.to_csv(index=False)
        st.download_button(
            label="📥 Download Results as CSV",
            data=csv,
            file_name="fault_localization_results.csv",
            mime="text/csv"
        )
        
        # Optional Code Viewer
        if st.checkbox("📜 Show Code Snippets"):
            for _, row in final_rows.iterrows():
                stmt = row["statement"]
                if ":" not in stmt:
                    continue
                    
                filepath, lineno = stmt.split(":", 1)
                fullpath = os.path.join(proj_dir, filepath)
                
                st.markdown(f"### 📌 `{filepath}` (Line {lineno})")
                
                if os.path.exists(fullpath):
                    try:
                        with open(fullpath, 'r', encoding='utf-8') as f:
                            lines = f.readlines()
                        
                        # Show context: 5 lines before and after
                        line_num = int(lineno)
                        start = max(0, line_num - 6)
                        end = min(len(lines), line_num + 5)
                        
                        code_snippet = ""
                        for i in range(start, end):
                            prefix = "➡️ " if i == line_num - 1 else "   "
                            code_snippet += f"{prefix}{i+1}: {lines[i]}"
                        
                        st.code(code_snippet, language="python")
                    except Exception as e:
                        st.warning(f"Could not read file: {e}")
                else:
                    st.warning("File not found in extracted project.")
        
        # Cleanup
        shutil.rmtree(work_dir, ignore_errors=True)
        
    except subprocess.TimeoutExpired:
        st.error("❌ Test execution timed out (5 minutes). Your project may have too many tests or hanging tests.")
    except Exception as e:
        st.error(f"❌ An error occurred: {str(e)}")
        st.exception(e)
else:
    st.info("👆 Upload a ZIP file containing your Python project with pytest tests to begin analysis.")
    
    with st.expander("📖 How to use this tool"):
        st.markdown("""
        ### Instructions:
        1. **Prepare your project:**
           - Ensure it has pytest tests
           - **IMPORTANT:** Add `__init__.py` files in your source and test folders
           - ZIP the entire project folder
        
        2. **Upload the ZIP file** using the uploader above
        
        3. **Select analysis method:**
           - **Ochiai**: Good general-purpose fault localization
           - **Tarantula**: Alternative algorithm that may work better for some projects
        
        4. **View results:**
           - Statements are ranked by suspiciousness score (higher = more likely to contain bug)
           - Check code snippets to inspect suspicious lines
        
        ### Example Project Structure:
        ```
        my_project/
        |
        ├── src/
        │   ├── __init__.py          ← REQUIRED: Makes src a Python package
        │   └── calculator.py
        └── tests/
            ├── __init__.py          ← REQUIRED: Makes tests discoverable
            └── test_calculator.py
        ```
        
        ### ⚠️ Critical Requirements:
        - **`__init__.py` files**: Your `src/` and `tests/` folders MUST contain `__init__.py` files (they can be empty)
        - **Pytest tests**: Use pytest format (`test_*.py` or `*_test.py`)
        
        ### What is `__init__.py`?
        An `__init__.py` file (can be completely empty) tells Python that a directory is a package.
        Without it, Python cannot import modules from that directory, and tests won't be discovered.
        
        **To create one:**
        ```bash
        # In your project directory
        touch src/__init__.py
        touch tests/__init__.py
        ```
        """)