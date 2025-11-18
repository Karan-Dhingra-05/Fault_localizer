📌 **AI-Assisted Fault Localization Tool**

A tool that automatically analyzes Python code using test coverage and spectrum-based fault localization (SBFL) techniques such as Ochiai and Tarantula, and highlights the most suspicious lines of code where bugs are likely to exist.
The system includes a frontend built with Streamlit, and a backend using pytest + coverage.py to generate test outcomes and line execution data.

🚀 **Features**

✔ Upload any Python project as a .zip

✔ Automatically detect & run unit tests

✔ Collect per-test coverage information

✔ Apply suspiciousness ranking algorithms (Ochiai / Tarantula)

✔ Display Top-K most likely buggy lines

✔ View code snippets directly in the UI

✔ Works without modifying user’s source code


🧩 **Architecture Overview**

User ZIP Upload → Extract → Run Tests → Collect Coverage → Analyze → Display Results

**Core Components:**

| Component          | Technology      | Description                          |
| ------------------ | --------------- | ------------------------------------ |
| Frontend           | Streamlit       | User uploads ZIP and views results   |
| Test Runner        | pytest          | Executes each unit test individually |
| Coverage Collector | coverage.py     | Stores executed lines per test       |
| Analyzer           | SBFL algorithms | Calculates suspiciousness scores     |

**Supported Algorithms**

| Name          | Formula                    | Notes                     |
| ------------- | -------------------------- | ------------------------- |
| **Ochiai**    | ef / sqrt(F × (ef + ep))   | Most accurate in research |
| **Tarantula** | (ef/F) / ((ef/F) + (ep/P)) | Easy to interpret         |

Where:

ef = # of failing tests that execute the statement

ep = # of passing tests that execute the statement

F = total failing tests

P = total passing tests




