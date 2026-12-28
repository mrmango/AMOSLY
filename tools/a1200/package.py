#!/usr/bin/env python3
"""Package the compiled AMOS/ tree for THEA1200 (.zip) and real Amigas (.lha).

Usage: python3 tools/a1200/package.py dist
Standard library only. Does not assemble anything.
"""
import os, struct, sys, time, zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))
TOP = "AMOSPro-A1200"
STAMP = (2026, 12, 28, 12, 0, 0)


def read(*p):
    with open(os.path.join(*p), "rb") as f:
        return f.read()


def project_icon(tool_icon, default_tool):
    """Turn a tool icon into a project icon that opens with default_tool."""
    d = bytearray(tool_icon)
    assert d[:2] == b"\xe3\x10" and d[48] == 3
    assert d[50:54] == bytes(4), "icon already has a default tool"
    if d[54:58] != bytes(4):                    # drop an empty tool type list
        assert d[-4:] == struct.pack(">I", 4), "icon has tool types"
        del d[-4:]
        d[54:58] = bytes(4)
    d[48] = 4                                   # WBPROJECT
    d[50:54] = struct.pack(">I", 1)             # default tool present
    d[58:66] = struct.pack(">II", 0x80000000, 0x80000000)  # no fixed position
    d[74:78] = struct.pack(">I", 8192)          # stack
    s = default_tool.encode("ascii") + b"\0"
    return bytes(d) + struct.pack(">I", len(s)) + s


def collect():
    files = {}
    root = os.path.join(REPO, "AMOS")
    for d, dirs, names in os.walk(root):
        dirs.sort()
        rel = os.path.relpath(d, root).replace(os.sep, "/")
        for n in sorted(names):
            path = "AMOSPro/" + ("" if rel == "." else rel + "/") + n
            assert len(n) <= 30 and not n.startswith("__uae"), path
            files[path] = read(d, n)
    files["AMOSPro.info"] = read(REPO, "AMOS.info")
    files["LICENSE"] = read(REPO, "LICENSE")
    for n in ("Install", "ReadMe.txt"):
        data = read(HERE, n)
        assert b"\r" not in data and data.isascii()
        files[n] = data
    files["Install.info"] = project_icon(
        files["AMOSPro/Compiler_Shell.info"], "C:IconX")
    return files


def crc16(data, table=[]):
    if not table:
        for i in range(256):
            for _ in range(8):
                i = (i >> 1) ^ (0xA001 if i & 1 else 0)
            table.append(i)
    c = 0
    for b in data:
        c = (c >> 8) ^ table[(c ^ b) & 255]
    return c


def lha(entries):
    """Level 0 headers, stored (-lh0-): readable by every LhA version."""
    y, mo, d, h, mi, s = STAMP
    dos = ((y - 1980) << 25) | (mo << 21) | (d << 16) | (h << 11) | (mi << 5) | s // 2
    out = bytearray()
    for name, data in entries:
        n = name.encode("ascii")
        body = b"-lh0-" + struct.pack("<IIIBB", len(data), len(data), dos, 0, 0)
        body += bytes([len(n)]) + n + struct.pack("<H", crc16(data))
        out += bytes([len(body), sum(body) & 255]) + body + data
    return bytes(out + b"\0")


def main(outdir):
    os.makedirs(outdir, exist_ok=True)
    entries = [(f"{TOP}/{k}", v) for k, v in collect().items()]
    entries.append((TOP + ".info", read(REPO, "AMOS.info")))
    with zipfile.ZipFile(os.path.join(outdir, TOP + ".zip"), "w",
                         zipfile.ZIP_DEFLATED) as z:
        for name, data in entries:
            zi = zipfile.ZipInfo(name, STAMP)
            zi.compress_type = zipfile.ZIP_DEFLATED
            zi.external_attr = 0o644 << 16
            z.writestr(zi, data)
    with open(os.path.join(outdir, TOP + ".lha"), "wb") as f:
        f.write(lha(entries))
    print(len(entries), "files,", sum(len(v) for _, v in entries), "bytes")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
