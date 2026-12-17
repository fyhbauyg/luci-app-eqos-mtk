#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Stage files for `apk mkpkg` the same way OpenWrt's package-pack.mk does.

Usage: stage_apk.py <plugin-source-dir> <stage-root> <scripts-dir>

The stage root becomes --files for apk mkpkg. Besides the payload it contains
the /lib/apk/packages metadata that OpenWrt's apk package format carries
(package file list, conffiles and conffiles_static with sha256).
"""
import hashlib
import os
import pathlib
import shutil
import sys

PKG = "luci-app-eqos-mtk"

# (source relative to plugin dir, destination path inside the rootfs, mode)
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

CONFFILES = ["/etc/config/eqos"]

POSTINST_PKG = """[ -n "${IPKG_INSTROOT}" ] || { rm -f /tmp/luci-indexcache.*
\trm -rf /tmp/luci-modulecache/
\t/etc/init.d/rpcd reload 2>/dev/null
\texit 0
}
"""

POST_INSTALL = """#!/bin/sh
[ "${IPKG_NO_SCRIPT}" = "1" ] && exit 0
[ -s "${IPKG_INSTROOT}/lib/functions.sh" ] || exit 0
. ${IPKG_INSTROOT}/lib/functions.sh
export root="${IPKG_INSTROOT}"
export pkgname="luci-app-eqos-mtk"
add_group_and_user
default_postinst
""" + POSTINST_PKG

PRE_DEINSTALL = """#!/bin/sh
[ -s "${IPKG_INSTROOT}/lib/functions.sh" ] || exit 0
. ${IPKG_INSTROOT}/lib/functions.sh
export root="${IPKG_INSTROOT}"
export pkgname="luci-app-eqos-mtk"
default_prerm
"""


def post_upgrade(post_install: str) -> str:
    body = "".join(
        line for line in post_install.splitlines(keepends=True)
        if not line.lstrip().startswith("#!")
    )
    return "#!/bin/sh\nexport PKG_UPGRADE=1\n" + body


def main():
    if len(sys.argv) != 4:
        raise SystemExit(__doc__)
    src = pathlib.Path(sys.argv[1]).resolve()
    root = pathlib.Path(sys.argv[2]).resolve()
    scripts = pathlib.Path(sys.argv[3]).resolve()

    if root.exists():
        shutil.rmtree(root)
    if scripts.exists():
        shutil.rmtree(scripts)
    root.mkdir(parents=True)
    scripts.mkdir(parents=True)

    for src_rel, dst_rel, mode in FILES:
        s = src / src_rel
        if not s.is_file():
            raise SystemExit(f"missing source file: {s}")
        d = root / dst_rel
        d.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(s, d)
        os.chmod(d, mode)

    meta = root / "lib/apk/packages"
    meta.mkdir(parents=True, exist_ok=True)

    file_list = sorted("/" + f[1] for f in FILES)
    (meta / f"{PKG}.list").write_text("\n".join(file_list) + "\n", encoding="utf-8")

    (meta / f"{PKG}.conffiles").write_text("\n".join(CONFFILES) + "\n", encoding="utf-8")

    static_lines = []
    for conf in CONFFILES:
        data = (root / conf.lstrip("/")).read_bytes()
        static_lines.append(f"{conf} {hashlib.sha256(data).hexdigest()}")
    (meta / f"{PKG}.conffiles_static").write_text("\n".join(static_lines) + "\n", encoding="utf-8")

    (scripts / "post-install").write_text(POST_INSTALL, encoding="utf-8")
    (scripts / "post-upgrade").write_text(post_upgrade(POST_INSTALL), encoding="utf-8")
    (scripts / "pre-deinstall").write_text(PRE_DEINSTALL, encoding="utf-8")
    for p in scripts.iterdir():
        os.chmod(p, 0o755)

    print(f"staged root: {root}")
    print("files:")
    for f in file_list:
        print("  " + f)
    print("metadata:", sorted(p.name for p in meta.iterdir()))
    print("scripts:", sorted(p.name for p in scripts.iterdir()))


if __name__ == "__main__":
    main()
