"""Offline audit for local builds. Run with python -B -m tools.mobile_verify APK."""
import sys
import hashlib
import json
import struct
import zipfile
from pathlib import Path
from tools.mobile import ROOT, MAIN, pc


def verify(apk):
    with zipfile.ZipFile(apk) as z:
        assert not z.testzip()
        names = {name for name in z.namelist() if name.startswith("assets/")}
        allowed = {"assets/base.json", "assets/memory.json", "assets/rules.json"}
        assert names - allowed <= {"assets/dexopt/baseline.prof","assets/dexopt/baseline.profm"}, names
        for name in allowed:
            assert z.read(name) == (MAIN / Path(name).name).read_bytes()
        assert not any(name.lower().endswith((".sqlite3",".db",".pdf",".cwt",".jks",".keystore",".zip"))
                       or "private/" in name.lower() for name in z.namelist())
        public = json.loads(z.read("assets/base.json"))["items"]
        assert len(public) == 144 and all(q["kind"] in ("예상","자체 제작") for q in public)
    source = pc.validate(pc.content())
    expected = {k for k,q in source.items() if not pc.archived(q) and q["kind"] != "데모"}
    personal = ROOT / "private/personal.cwt"
    items = list(public)
    if personal.exists():
        with personal.open("rb") as f:
            def chunk():
                size = struct.unpack(">I",f.read(4))[0]
                digest = f.read(32)
                block = f.read(size)
                assert len(block)==size and hashlib.sha256(block).digest()==digest
                return digest.hex(),block
            assert f.read(4) == b"CWT1"
            rows = json.loads(chunk()[1])["items"]
            items += rows
            refs = sorted({k for q in rows for group in q["media"] for k in group})
            for key in refs:
                digest, data = chunk()
                assert digest == key and data.startswith(b"\x89PNG")
            assert not f.read(1)
            print("PNG",len(refs))
        assert len(items)==len(expected) and {q["id"] for q in items}==expected
    for q in items:
        original = source[q["id"]]
        for key in ("stem","answer","options","ids","feedback","subject","unit","kind","group",
                    "round","number","comment","disputed","compat","caution"):
            if key in original:
                assert q[key]==original[key],(q["id"],key)
        assert q["eligible"]==pc.core_question(original)
        if "pdf" in original:
            assert len(q["media"][0])==len(original["clips"])
            assert len(q["media"][5])==len(original["solution"])
        elif "pics" in original:
            assert list(map(len,q["media"][:5]))==list(map(len,original["pics"]))
    print("PC parity",len(items),"APK SHA256",hashlib.sha256(Path(apk).read_bytes()).hexdigest())


if __name__ == "__main__":
    verify(sys.argv[1])
