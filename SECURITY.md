# 安全说明

## 联网行为
仅在拉取或检索品牌图标时联网：`unpkg.com`、`cdn.jsdelivr.net`、`api.iconify.design`、`api.svgl.app`（检索结果中的 SVG 地址可能指向 `svgl.app` 等站点）。
设置 `ZHITU_OFFLINE=1` 后，`--brand` / `--brands` 只读本地缓存，`--search` 直接报错不联网。

## 本地写入
图标缓存位于 `skills/zhitu/icons/`。远程 SVG 按白名单清洗后使用。

## 浏览器沙箱
默认开启；仅 root 用户或设置 `ZHITU_NO_SANDBOX=1` 时关闭。只渲染你信任的 HTML。

## 报告漏洞
请使用 GitHub 仓库 Security 页的 “Report a vulnerability” 私下报告，不要公开提 issue。
