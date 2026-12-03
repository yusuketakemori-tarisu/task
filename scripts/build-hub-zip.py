#!/usr/bin/env python3
"""資料ハブの配布用 zip（dist/shiryo-hub.zip）を作る。

使い方:  python3 scripts/build-hub-zip.py
中身:    shiryo-hub/ フォルダをそのまま（index.html, manual.html, hub-data.js,
         README.txt, css/*, js/*）
"""
import pathlib
import zipfile

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "shiryo-hub"
OUT = ROOT / "dist" / "shiryo-hub.zip"


def payload(rel: str, src: pathlib.Path) -> bytes:
    data = src.read_bytes()
    if rel == "README.txt":
        # Windows のメモ帳でも確実に読めるよう BOM 付き UTF-8・CRLF にする
        text = data.decode("utf-8").lstrip("﻿").replace("\r\n", "\n").replace("\n", "\r\n")
        return "﻿".encode("utf-8") + text.encode("utf-8")
    return data


def main() -> None:
    files = sorted(p for p in SRC.rglob("*") if p.is_file() and not any(part.startswith(".") for part in p.relative_to(SRC).parts))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(OUT, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for src in files:
            rel = src.relative_to(SRC).as_posix()
            info = zipfile.ZipInfo(f"shiryo-hub/{rel}", date_time=(2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            z.writestr(info, payload(rel, src))
            print("  +", rel)
    print(f"wrote {OUT.relative_to(ROOT)} ({OUT.stat().st_size:,} bytes)")


if __name__ == "__main__":
    main()
