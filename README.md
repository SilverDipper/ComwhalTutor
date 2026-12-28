# Comwhal Tutor | 컴활 튜터

Private work-in-progress source snapshot (v0.12). An offline Windows study application for the Korean Computer Specialist Level 2 written exam, developed with OpenAI Codex under the project owner's direction.

## Features
- Concept explanations for 22 units, original AI-assisted practice questions and answer feedback.
- Interactive spreadsheet exercises, practice exams, learning history and progress tracking.
- Python/PySide6 application with a separate SQLite-backed domain engine.

## Run locally
Windows, Python 3.12:
```powershell
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe app.py
```

This source snapshot intentionally excludes third-party past exam papers and question databases, source PDF cache, study history and user data, private logs, and bundled fonts. The default Windows font is used if SUITE is not installed or provided locally. The sample pack is marked as original AI-assisted demonstration material; its accuracy remains subject to review. Some tests and past-exam views require local fixtures excluded from GitHub. This is not a public distribution or a claim of endorsement by the exam administrator. Third-party dependencies retain their own licenses.

## Rights and updates
No public redistribution license is granted at this stage. Keep this repository private and use a reviewed source-only update. Do not commit external question banks, PDFs, personal study data, caches or credentials. Review dependency licenses and content provenance before publishing.
