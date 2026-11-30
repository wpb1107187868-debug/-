# 高性价比人生指南 · 内容包

这是《高性价比人生指南》App 的内容更新源。App 每次打开会先拉 `dist/manifest.json`，
发现版本变了才下载 `dist/content.json`。

- 正文：35 章 / 785 条（CC BY 4.0，上游 [eternity4719/HowToLiveBetter](https://github.com/eternity4719/HowToLiveBetter)）
- 当前版本：2026.11.30

## 目录

```
dist/manifest.json   版本清单（App 只先拉这个，几百字节）
dist/content.json    正文数据（2.42 MB，版本变了才下）
book/                源 Markdown（从上游同步）
tools/build_content.py  重新生成 dist/ 的脚本
.github/workflows/sync.yml  每日自动同步上游（可选）
```

## 重新生成

```bash
python tools/build_content.py --install
```

会重新计算 sha256 并输出 `dist/content.json` + `dist/manifest.json`。
版本号默认用当天日期，改了版本号 App 就会提示更新。
