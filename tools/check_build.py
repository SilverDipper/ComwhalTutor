"""Exercise the local and isolated Windows bundles without any user database."""

import os
import shutil
import struct
import subprocess
import tempfile
import time
from contextlib import closing
from datetime import date
from pathlib import Path

from engine import Store, assemble, content, validate
from revision import priorities


def migration_fixture(folder):
    # The transferable record uses only bundled, original exercises.
    bank = validate(q for q in content() if q["kind"] == "자체 제작")
    sheet = assemble([q for q in bank.values() if q["unit"] != "U15"])
    sheet[20] = bank["U15-COUNTIF"]
    source = Store(Path(folder) / "source.sqlite3")
    backup = Path(folder) / "migration.bak"
    with closing(source.db):
        source.save_plan(date(2027, 3, 1), 20)
        with source.db:
            source.db.execute("insert into reading values ('U15',1)")
        for _ in range(2):
            sid = source.start(sheet, "백업 검사", "모의")
            for i, q in enumerate(sheet):
                source.change(sid, "move", i)
                choice = next(k for k in q["ids"] if (k != q["answer"]) == (i == 20))
                source.change(sid, "choose", choice)
            source.change(sid, "submit")
        history = source.history(False)
        plan = priorities(
            source.events(False), bank, [e["id"] for e in history], [100, 95]
        )
        if (
            len(plan) != 1
            or plan[0].wrong_sessions != 2
            or plan[0].ids != ("U15-COUNTIF",)
        ):
            raise ValueError("백업 전 복습 기록 불일치")
        source.backup(backup)
    return backup


def verify(folder, env, *args):
    exe = folder / "ComwhalTutor.exe"
    subprocess.run(
        [str(exe), "--self-test", *args],
        cwd=folder,
        env=env,
        check=True,
        timeout=60,
        creationflags=subprocess.CREATE_NO_WINDOW,
    )
    print("Windows OK", folder.name, *args, flush=True)


def verify_icon(exe, source):
    import pefile

    from tools.build_icon import SIZES

    raw = source.read_bytes()
    with pefile.PE(str(exe), fast_load=True) as pe:
        pe.parse_data_directories(
            directories=[pefile.DIRECTORY_ENTRY["IMAGE_DIRECTORY_ENTRY_RESOURCE"]]
        )

        def resources(kind):
            root = next(e for e in pe.DIRECTORY_ENTRY_RESOURCE.entries if e.id == kind)
            result = {}
            for item in root.directory.entries:
                data = item.directory.entries[0].data.struct
                result[item.id] = pe.get_data(data.OffsetToData, data.Size)
            return result

        icons = resources(3)
        (group,) = resources(14).values()
        if group[:6] != struct.pack("<HHH", 0, 1, len(SIZES)) or raw[:6] != group[:6]:
            raise ValueError("Icon group mismatch")
        for index, size in enumerate(SIZES):
            entry = 6 + index * 14
            offset = 6 + index * 16
            key = struct.unpack_from("<H", group, entry + 12)[0]
            length, start = struct.unpack_from("<II", raw, offset + 8)
            if (
                group[entry : entry + 12] != raw[offset : offset + 12]
                or icons[key] != raw[start : start + length]
                or struct.unpack_from(">II", icons[key], 16) != (size, size)
            ):
                raise ValueError(f"Icon mismatch at {size}px")
    print("EXE icon OK", SIZES, flush=True)


def main():
    root = Path(__file__).resolve().parents[1]
    folder = root / "dist/ComwhalTutor-1.0"
    if not (folder / "ComwhalTutor.exe").is_file():
        raise FileNotFoundError(folder)
    verify_icon(folder / "ComwhalTutor.exe", root / "assets/ComwhalTutor.ico")
    for file in folder.rglob("*"):
        if (
            file.suffix.lower() in {".db", ".bak", ".sqlite", ".sqlite3", ".pdf"}
            or "private" in file.parts
        ):
            raise ValueError(file)
    work = tempfile.TemporaryDirectory()
    try:
        tmp = work.name
        isolated = Path(tmp) / "설치 테스트"
        env = dict(os.environ, COMWHAL_DATA=tmp)
        if (root / "content/past/private/bank.sqlite3").exists():
            verify(folder, env, "--expect-private")
        shutil.copytree(folder, isolated)
        backup = migration_fixture(tmp)
        verify(isolated, env, "--verify-migration", str(backup))
    finally:
        # Windows sometimes keeps the executable mapped briefly after exit.
        for attempt in range(6):
            try:
                work.cleanup()
                break
            except PermissionError:
                if attempt == 5:
                    raise
                time.sleep(0.25 * (attempt + 1))


if __name__ == "__main__":
    main()
