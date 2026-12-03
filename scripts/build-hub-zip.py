#!/usr/bin/env python3
"""資料ハブの配布用 zip を作る。

使い方:
  python3 scripts/build-hub-zip.py              # パスワードなし → dist/shiryo-hub.zip
  python3 scripts/build-hub-zip.py --password   # パスワード付き → dist/shiryo-hub-pw.zip
                                                 #   （パスワードは入力を求められます。
                                                 #    環境変数 HUB_ZIP_PASSWORD でも指定可）

中身: shiryo-hub/ フォルダをそのまま（index.html, manual.html, hub-data.js, README.txt）

パスワード付き zip は ZIP 標準の暗号化（ZipCrypto）です。Windows の「すべて展開」で
パスワードを入れれば開けます（追加ソフト不要）。強度は高くないため、
「うっかり社外で開かれない」ための鍵と考えてください。
"""
import argparse
import getpass
import os
import pathlib
import secrets
import struct
import sys
import zlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
SRC = ROOT / "shiryo-hub"
DOS_DATE = ((2026 - 1980) << 9) | (1 << 5) | 1   # 2026-01-01
DOS_TIME = 0


def payload(rel: str, src: pathlib.Path) -> bytes:
    data = src.read_bytes()
    if rel == "README.txt":
        # Windows のメモ帳でも確実に読めるよう BOM 付き UTF-8・CRLF にする
        text = data.decode("utf-8").lstrip("﻿").replace("\r\n", "\n").replace("\n", "\r\n")
        return "﻿".encode("utf-8") + text.encode("utf-8")
    return data


# ---------- ZipCrypto (PKWARE traditional encryption) ----------
_CRC_TABLE = []
for _n in range(256):
    _c = _n
    for _ in range(8):
        _c = (_c >> 1) ^ 0xEDB88320 if _c & 1 else _c >> 1
    _CRC_TABLE.append(_c)


class _ZipCrypto:
    def __init__(self, password: bytes):
        self.k0, self.k1, self.k2 = 0x12345678, 0x23456789, 0x34567890
        for b in password:
            self._update(b)

    @staticmethod
    def _crc(crc: int, b: int) -> int:
        return (crc >> 8) ^ _CRC_TABLE[(crc ^ b) & 0xFF]

    def _update(self, b: int) -> None:
        self.k0 = self._crc(self.k0, b)
        self.k1 = (self.k1 + (self.k0 & 0xFF)) & 0xFFFFFFFF
        self.k1 = (self.k1 * 134775813 + 1) & 0xFFFFFFFF
        self.k2 = self._crc(self.k2, self.k1 >> 24)

    def encrypt(self, data: bytes) -> bytes:
        out = bytearray(len(data))
        for i, b in enumerate(data):
            t = (self.k2 | 2) & 0xFFFF
            out[i] = b ^ (((t * (t ^ 1)) >> 8) & 0xFF)
            self._update(b)
        return bytes(out)


def write_zip(out: pathlib.Path, entries, password: bytes | None) -> None:
    """entries: [(name_in_zip, bytes)]. Writes a deflate zip, encrypted with ZipCrypto when password is given."""
    body = bytearray()
    central = bytearray()
    for name, data in entries:
        fname = name.encode("utf-8")
        flags = 0x0800 if any(ord(ch) > 127 for ch in name) else 0
        crc = zlib.crc32(data) & 0xFFFFFFFF
        co = zlib.compressobj(9, zlib.DEFLATED, -15)
        comp = co.compress(data) + co.flush()
        if password is not None:
            flags |= 0x0001
            header = secrets.token_bytes(11) + bytes([crc >> 24])
            comp = _ZipCrypto(password).encrypt(header + comp)
        offset = len(body)
        body += struct.pack("<IHHHHHIIIHH", 0x04034B50, 20, flags, 8, DOS_TIME, DOS_DATE,
                            crc, len(comp), len(data), len(fname), 0) + fname + comp
        central += struct.pack("<IHHHHHHIIIHHHHHII", 0x02014B50, (3 << 8) | 20, 20, flags, 8, DOS_TIME, DOS_DATE,
                               crc, len(comp), len(data), len(fname), 0, 0, 0, 0, 0o100644 << 16, offset) + fname
    end = struct.pack("<IHHHHIIH", 0x06054B50, 0, 0, len(entries), len(entries), len(central), len(body), 0)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(bytes(body + central + end))


def main() -> None:
    ap = argparse.ArgumentParser(description="資料ハブの配布用 zip を作る")
    ap.add_argument("--password", action="store_true", help="パスワード付き zip を作る")
    ap.add_argument("--out", help="出力先（省略時は dist/shiryo-hub.zip または dist/shiryo-hub-pw.zip）")
    args = ap.parse_args()

    password = None
    if args.password:
        pw = os.environ.get("HUB_ZIP_PASSWORD")
        if not pw:
            pw = getpass.getpass("zip のパスワード: ")
            if pw != getpass.getpass("もう一度入力: "):
                sys.exit("パスワードが一致しません")
        if len(pw) < 8:
            sys.exit("パスワードは8文字以上にしてください")
        if not pw.isascii():
            sys.exit("パスワードは半角英数字・記号にしてください（日本語は環境によって開けなくなります）")
        password = pw.encode("ascii")

    out = pathlib.Path(args.out) if args.out else ROOT / "dist" / ("shiryo-hub-pw.zip" if password else "shiryo-hub.zip")
    files = sorted(p for p in SRC.rglob("*")
                   if p.is_file() and not any(part.startswith(".") for part in p.relative_to(SRC).parts))
    entries = []
    for src in files:
        rel = src.relative_to(SRC).as_posix()
        entries.append((f"shiryo-hub/{rel}", payload(rel, src)))
        print("  +", rel)
    write_zip(out, entries, password)
    print(f"wrote {out} ({out.stat().st_size:,} bytes){' — パスワード付き' if password else ''}")


if __name__ == "__main__":
    main()
