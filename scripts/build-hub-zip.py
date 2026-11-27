#!/usr/bin/env python3
"""資料ハブの配布用 zip（dist/shiryo-hub.zip）を作る。

使い方:  python3 scripts/build-hub-zip.py
中身:    shiryo-hub/hub.html, hub-data.js, manual.html, README.txt
"""
import pathlib
import zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "dist" / "shiryo-hub.zip"
FOLDER = "shiryo-hub"
FILES = [
    ("hub.html", ROOT / "hub.html"),
    ("hub-data.js", ROOT / "hub-package" / "hub-data.js"),
    ("manual.html", ROOT / "hub-package" / "manual.html"),
    ("README.txt", ROOT / "hub-package" / "README.txt"),
]


def payload(name: str, src: pathlib.Path) -> bytes:
    data = src.read_bytes()
    if name == "README.txt":
        # Windows のメモ帳でも確実に読めるよう BOM 付き UTF-8・CRLF にする
        text = data.decode("utf-8").lstrip("﻿").replace("\r\n", "\n").replace("\n", "\r\n")
        return "﻿".encode("utf-8") + text.encode("utf-8")
    return data


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(OUT, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name, src in FILES:
            info = zipfile.ZipInfo(f"{FOLDER}/{name}", date_time=(2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            z.writestr(info, payload(name, src))
    print(f"wrote {OUT.relative_to(ROOT)} ({OUT.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
