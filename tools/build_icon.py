"""Export the sidebar mark as a Windows multi-resolution icon."""

import struct
from pathlib import Path

from PySide6.QtCore import QBuffer, QIODevice, Qt
from PySide6.QtWidgets import QApplication

from design import vector

SIZES = (16, 20, 24, 32, 40, 48, 64, 96, 128, 256)


def export():
    folder = Path(__file__).resolve().parents[1] / "assets"
    header = bytearray(struct.pack("<HHH", 0, 1, len(SIZES)))
    data = bytearray()
    for size in SIZES:
        mark = vector("brand", size, "").toImage()
        mark.setDevicePixelRatio(1)
        mark = mark.scaledToWidth(size, Qt.SmoothTransformation)
        buf = QBuffer()
        buf.open(QIODevice.WriteOnly)
        if not mark.save(buf, "PNG"):
            raise RuntimeError(size)
        png = bytes(buf.data())
        offset = 6 + 16 * len(SIZES) + len(data)
        header.extend(
            struct.pack(
                "<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(png), offset
            )
        )
        data.extend(png)
    (folder / "ComwhalTutor.ico").write_bytes(header + data)
    (folder / "ComwhalTutor.png").write_bytes(png)


if __name__ == "__main__":
    app = QApplication([])
    export()
