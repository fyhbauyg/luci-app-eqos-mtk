# luci-app-eqos-mtk

C2000MAX 加速感知的 IP / MAC 限速 LuCI 插件（C2000MAX acceleration-aware IP and MAC rate limits）。

源码导出自 [fyhbauyg/immortalwrt-c2000-max](https://github.com/fyhbauyg/immortalwrt-c2000-max) 的 `37.5` 分支，原始目录
`package/mtk/applications/luci-app-eqos-mtk`（提交 `db0fe7c05db59fbcfcb035617fcea2c642158382`）。
本仓库只做了独立导出与打包，未改动插件源码。

- 包名：`luci-app-eqos-mtk`
- 版本：`26.235.1-r9`（源 Makefile：`PKG_VERSION:=26.235.1`、`PKG_RELEASE:=9`）
- 架构：`all`

## 下载

到 [Releases](https://github.com/fyhbauyg/luci-app-eqos-mtk/releases/tag/v26.235.1-r9) 下载：

| 文件 | 适用包管理器 |
|---|---|
| [luci-app-eqos-mtk_26.235.1-r9_all.ipk](https://github.com/fyhbauyg/luci-app-eqos-mtk/releases/download/v26.235.1-r9/luci-app-eqos-mtk_26.235.1-r9_all.ipk) | opkg（OpenWrt 24.10 及更早风格） |
| [luci-app-eqos-mtk-26.235.1-r9.apk](https://github.com/fyhbauyg/luci-app-eqos-mtk/releases/download/v26.235.1-r9/luci-app-eqos-mtk-26.235.1-r9.apk) | apk / apk-tools 3（OpenWrt 25.12+，本仓库源分支默认 `CONFIG_USE_APK=y`） |
| [SHA256SUMS](https://github.com/fyhbauyg/luci-app-eqos-mtk/releases/download/v26.235.1-r9/SHA256SUMS) | 校验值 |

包文件也同步放在本仓库 `dist/` 目录。

## 安装

### ipk（opkg）

```sh
opkg install /tmp/luci-app-eqos-mtk_26.235.1-r9_all.ipk
```

### apk（apk-tools 3）

```sh
apk add --allow-untrusted /tmp/luci-app-eqos-mtk-26.235.1-r9.apk
```

`--allow-untrusted` 是因为此包没有用设备固件的签名密钥签名；这不代表要把整机软件源切到不受信任模式。

### 依赖

```
tc nftables conntrack kmod-sched-core kmod-sched-flower
kmod-sched-act-police kmod-ifb kmod-mediatek_hnat ip-full flock
```

与本仓库源 Makefile 的 `LUCI_DEPENDS` 一致。原 Makefile 用 `@!PACKAGE_luci-app-eqos` 声明与
`luci-app-eqos` 互斥；如果设备上已经装了 `luci-app-eqos`，请先卸载它（两者都会使用 `/etc/config/eqos`）。

### 安装后

- 配置：`/etc/config/eqos`
- 菜单：LuCI → 服务 → 网速控制
- 首次安装会通过 `uci-defaults` 启用 `eqos` init 脚本（配置 `enabled 0`，不会立即限速）。

## 包内容

安装到设备根文件系统的 9 个文件：

```
/www/luci-static/resources/view/eqos.js
/etc/config/eqos
/etc/hotplug.d/iface/10-eqos
/etc/init.d/eqos
/etc/uci-defaults/luci-eqos
/usr/libexec/rpcd/c2000max.eqos
/usr/sbin/eqos
/usr/share/luci/menu.d/luci-app-eqos.json
/usr/share/rpcd/acl.d/luci-app-eqos.json
```

- conffile：`/etc/config/eqos`
- 脚本：`postinst` / `postinst-pkg` / `prerm`（ipk）或 `post-install` / `post-upgrade` / `pre-deinstall`（apk），用于清理 LuCI 缓存、reload rpcd，并按 OpenWrt 惯例处理 init 脚本。
- `po/` 翻译不单独打包（JS 文案本身已是中文）。

## 构建

仓库自带 GitHub Actions 工作流（`.github/workflows/build.yml`）：推送 `v*` 标签时自动构建 ipk + apk 并创建 Release；也可在 Actions 页手动触发（只上传 artifact）。

本地构建 ipk（纯 Python）：

```sh
python3 scripts/build_ipk.py package/luci-app-eqos-mtk dist/luci-app-eqos-mtk_26.235.1-r9_all.ipk
```

apk 用 apk-tools 3 的 `apk mkpkg` 构建：先把包内容按 OpenWrt `package-pack.mk` 的布局写到暂存目录（含 `/lib/apk/packages/*.list`、`.conffiles`、`.conffiles_static`），再调用

```
apk.static mkpkg --info "name:luci-app-eqos-mtk" ... --files build/apk-root --output dist/luci-app-eqos-mtk-26.235.1-r9.apk
```

具体参数见工作流；暂存脚本为 `scripts/stage_apk.py`。

## 来源与致谢

插件源码：fyhbauyg/immortalwrt-c2000-max（`37.5` 分支），原作者/维护者信息见源 Makefile
（`PKG_MAINTAINER:=Jianhui Zhao <jianhuizhao329@gmail.com>`）。本仓库仅做导出与打包分发。
