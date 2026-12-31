"""Personal, local use only. Never add output to Android assets."""
from collections import Counter
from hashlib import sha256
from struct import pack
import pymupdf as pdf
from PySide6.QtGui import QImage
from PySide6.QtCore import QBuffer, QIODevice
from tools.mobile import ROOT, bundle, question, encode, pc


def export():
    target = ROOT / "private" / "personal.cwt"
    target.parent.mkdir(exist_ok=True, parents=True)
    blobs = {}

    def store(raw):
        image = QImage.fromData(raw)
        assert not image.isNull() and image.width()*image.height() <= 8000000
        buf = QBuffer()
        buf.open(QIODevice.WriteOnly)
        if not image.save(buf, "PNG"):
            raise ValueError("PNG")
        data = bytes(buf.data())
        assert len(data) <= 1500000
        key = sha256(data).hexdigest()
        blobs[key] = data
        return key

    def render(doc, clip):
        page = doc[clip[0]]
        region = page.rect & pdf.Rect(*clip[1:])
        if region.is_empty:
            raise ValueError(clip)
        return store(page.get_pixmap(matrix=pdf.Matrix(4,4),clip=region).tobytes())

    rows = []
    for q in pc.validate(pc.content()).values():
        if q["kind"] not in {"정기 기출","복원"} or pc.archived(q):
            continue
        item = question(q)
        if "pdf" in q:
            with pdf.open(pc.P / q["pdf"]) as doc:
                media = [[render(doc,c) for c in q[k]] for k in ("clips","solution")]
                assert media[0]
                item["media"] = [media[0],[],[],[],[],media[1]]
        else:
            item["media"] = [[store((pc.P/"web"/n).read_bytes()) for n in g] for g in q["pics"]]+[[]]
        item["version"] = sha256(encode(item)).hexdigest()
        rows.append(item)
    if not rows:
        raise ValueError("개인 자료 없음")
    data = bundle(rows)
    tmp = target.with_suffix(".part")
    with tmp.open("wb") as out:
        out.write(b"CWT1")
        for chunk in [data,*[blobs[k] for k in sorted(blobs)]]:
            out.write(pack(">I",len(chunk)))
            out.write(sha256(chunk).digest())
            out.write(chunk)
    tmp.replace(target)
    print(target, target.stat().st_size, len(blobs), Counter(q["kind"] for q in rows),
          Counter(q["compat"] for q in rows), max(map(len,blobs.values())))


if __name__ == "__main__":
    export()
