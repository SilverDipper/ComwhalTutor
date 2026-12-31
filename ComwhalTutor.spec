# Build with python -m PyInstaller ComwhalTutor.spec from the project folder.
# Explicit allowlist. Private bank, cached documents and learning data stay external.
from pathlib import Path

files = [
    "content/sources/official.json", "content/sources/scope.json",
    "content/sample/catalog.json", "content/sample/questions.json",
    "assets/arrow.svg", "assets/fonts/LICENSE", "assets/ComwhalTutor.ico",
]
for name in ("applied", "basic", "checks", "depth", "depth_checks", "expected_2027", "lessons","final_review",
             "points", "term_notes", "distractors", "variations", "worked", "workshop"):
    files.append(f"content/{name}.txt")
data = [(name, str(Path(name).parent)) for name in files]
data.append(("assets/fonts/SUITE-*.ttf","assets/fonts"))
a = Analysis(["desktop_entry.py"], datas=data, hiddenimports=["PySide6.QtSvg"])
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="ComwhalTutor",
          icon="assets/ComwhalTutor.ico", console=False, upx=False)
bundle = COLLECT(exe, a.binaries, a.datas, name="ComwhalTutor-1.0", upx=False)
