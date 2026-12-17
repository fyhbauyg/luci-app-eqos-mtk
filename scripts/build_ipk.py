#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build luci-app-eqos-mtk ipk from an exported source tree.

Usage: python build_luci-app-eqos-mtk_ipk.py [source_dir] [output.ipk]

Output format: OpenWrt ipk = gzip tar containing ./debian-binary,
./control.tar.gz, ./data.tar.gz. Architecture: all.
"""
import io
import os
import sys
import gzip
import time
import tarfile
import pathlib

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parent
SRC = pathlib.Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else REPO / "package" / "luci-app-eqos-mtk"
OUT = pathlib.Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else REPO / "dist" / "luci-app-eqos-mtk_26.235.1-r9_all.ipk"

PKG_NAME = "luci-app-eqos-mtk"
PKG_VERSION = "26.235.1-r9"
PKG_DEPENDS = (
    "tc, nftables, conntrack, kmod-sched-core, kmod-sched-flower, "
    "kmod-sched-act-police, kmod-ifb, kmod-mediatek_hnat, ip-full, flock"
)

# (source relative to SRC, destination path inside the rootfs, mode)
FILES = [
    ("htdocs/luci-static/resources/view/eqos.js",
     "www/luci-static/resources/view/eqos.js", 0o644),
    ("root/etc/config/eqos", "etc/config/eqos", 0o644),
    ("root/etc/hotplug.d/iface/10-eqos", "etc/hotplug.d/iface/10-eqos", 0o755),
    ("root/etc/init.d/eqos", "etc/init.d/eqos", 0o755),
    ("root/etc/uci-defaults/luci-eqos", "etc/uci-defaults/luci-eqos", 0o755),
    ("root/usr/libexec/rpcd/c2000max.eqos", "usr/libexec/rpcd/c2000max.eqos", 0o755),
    ("root/usr/sbin/eqos", "usr/sbin/eqos", 0o755),
    ("root/usr/share/luci/menu.d/luci-app-eqos.json",
     "usr/share/luci/menu.d/luci-app-eqos.json", 0o644),
    ("root/usr/share/rpcd/acl.d/luci-app-eqos.json",
     "usr/share/rpcd/acl.d/luci-app-eqos.json", 0o644),
]

CONFFILES = "/etc/config/eqos\n"

POSTINST = """#!/bin/sh
[ "${IPKG_NO_SCRIPT}" = "1" ] && exit 0
[ -s ${IPKG_INSTROOT}/lib/functions.sh ] || exit 0
. ${IPKG_INSTROOT}/lib/functions.sh
default_postinst $0 $@
"""

# luci.mk Package/$(PKG_NAME)/postinst
POSTINST_PKG = """[ -n "${IPKG_INSTROOT}" ] || { rm -f /tmp/luci-indexcache.*
\trm -rf /tmp/luci-modulecache/
\t/etc/init.d/rpcd reload 2>/dev/null
\texit 0
}
"""

PRERM = """#!/bin/sh
[ -s ${IPKG_INSTROOT}/lib/functions.sh ] || exit 0
. ${IPKG_INSTROOT}/lib/functions.sh
default_prerm $0 $@
"""


def tarinfo(name, mode, size, mtime, kind=tarfile.REGTYPE):
    ti = tarfile.TarInfo(name)
    ti.size = size
    ti.mode = mode
    ti.uid = 0
    ti.gid = 0
    ti.uname = "root"
    ti.gname = "root"
    ti.mtime = int(mtime)
    ti.type = kind
    return ti


def make_tar_gz(entries, mtime):
    """entries: list of (name, mode, bytes or None for dir) with dirs sorted first."""
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w", format=tarfile.GNU_FORMAT) as tf:
        for name, mode, data in entries:
            if data is None:
                ti = tarinfo(name, mode, 0, mtime, tarfile.DIRTYPE)
                tf.addfile(ti)
            else:
                ti = tarinfo(name, mode, len(data), mtime)
                tf.addfile(ti, io.BytesIO(data))
    raw = buf.getvalue()
    out = io.BytesIO()
    with gzip.GzipFile(fileobj=out, mode="wb", compresslevel=9, mtime=0) as gz:
        gz.write(raw)
    return out.getvalue()


def main():
    if not SRC.is_dir():
        raise SystemExit(f"source dir not found: {SRC}")
    now = int(time.time())
    data_bytes = {}
    for src_rel, dst_rel, mode in FILES:
        p = SRC / src_rel
        if not p.is_file():
            raise SystemExit(f"missing source file: {p}")
        data_bytes[dst_rel] = (p.read_bytes(), mode, p.stat().st_mtime)

    # Collect directory entries (including root './')
    dirs = {".", "usr", "www", "etc"}
    for dst in data_bytes:
        parts = dst.split("/")[:-1]
        for i in range(1, len(parts) + 1):
            dirs.add("/".join(parts[:i]))
    # implicit parents of all paths
    all_dirs = set()
    for d in dirs:
        if d == ".":
            continue
        parts = d.split("/")
        for i in range(1, len(parts) + 1):
            all_dirs.add("/".join(parts[:i]))
    all_dirs = sorted(all_dirs, key=lambda x: (x.count("/"), x))

    data_entries = [("./", 0o755, None)]
    for d in all_dirs:
        data_entries.append(("./" + d, 0o755, None))
    for dst in sorted(data_bytes):
        b, mode, mt = data_bytes[dst]
        data_entries.append(("./" + dst, mode, b))

    installed_size = sum(((len(b) + 4095) // 4096) * 4096 for b, _, _ in data_bytes.values())

    control = (
        f"Package: {PKG_NAME}\n"
        f"Version: {PKG_VERSION}\n"
        f"Depends: {PKG_DEPENDS}\n"
        f"Conflicts: luci-app-eqos\n"
        f"Source: package/mtk/applications/luci-app-eqos-mtk\n"
        f"SourceName: {PKG_NAME}\n"
        f"Section: luci\n"
        f"Architecture: all\n"
        f"Maintainer: Jianhui Zhao <jianhuizhao329@gmail.com>\n"
        f"Installed-Size: {installed_size}\n"
        f"Description: C2000MAX acceleration-aware IP and MAC rate limits\n"
    )

    control_files = [
        ("control", 0o644, control.encode()),
        ("conffiles", 0o644, CONFFILES.encode()),
        ("postinst", 0o755, POSTINST.encode()),
        ("postinst-pkg", 0o755, POSTINST_PKG.encode()),
        ("prerm", 0o755, PRERM.encode()),
    ]
    control_entries = [("./", 0o755, None)]
    for name, mode, b in control_files:
        control_entries.append(("./" + name, mode, b))

    data_tgz = make_tar_gz(data_entries, now)
    control_tgz = make_tar_gz(control_entries, now)

    # Outer ipk: gzip tar with ./debian-binary, data.tar.gz, control.tar.gz
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w", format=tarfile.GNU_FORMAT) as tf:
        for name, b in (
            ("./debian-binary", b"2.0\n"),
            ("./data.tar.gz", data_tgz),
            ("./control.tar.gz", control_tgz),
        ):
            ti = tarinfo(name, 0o644, len(b), now)
            tf.addfile(ti, io.BytesIO(b))
    raw = buf.getvalue()
    with open(OUT, "wb") as f:
        with gzip.GzipFile(fileobj=f, mode="wb", compresslevel=9, mtime=0) as gz:
            gz.write(raw)

    print(f"built: {OUT}")
    print(f"size: {OUT.stat().st_size} bytes")
    print(f"installed-size: {installed_size}")
    print(f"files in data: {len(data_bytes)}")
    for k in sorted(data_bytes):
        print(f"  {oct(data_bytes[k][1])} {data_bytes[k][0].decode('utf-8', 'replace').count(chr(10)):>4} lines  /{k}")


if __name__ == "__main__":
    main()
