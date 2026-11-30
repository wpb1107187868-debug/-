# -*- coding: utf-8 -*-
"""从 content/book/*.md 生成 App 需要的内容包。

产物（写入 dist/）：
    content.json    正文数据，App 启动时加载
    manifest.json   版本清单，App 用它判断要不要更新

用法：
    python tools/build_content.py                 # 只生成到 dist/
    python tools/build_content.py --install        # 同时复制进 app/src/main/assets/

每次上游更新后重新跑一次，然后把这些文件推到你的内容仓库即可。
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT / "content" / "book"
DIST = ROOT / "dist"
ASSETS = ROOT / "app" / "src" / "main" / "assets"

CHAPTER_RE = re.compile(r"^# (\d+)\. (.+)$")
ENTRY_RE = re.compile(r"^### (\d+)\. (.+)$")
TAG_RE = re.compile(r"^<!-- 成本标签: (.*?) -->$")
FIELD_RE = re.compile(r"^- (成本|说人话|收益|证据等级|来源|备注)：(.*)$")
FIELD_MAP = {
    "成本": "cost",
    "说人话": "plain",
    "收益": "gain",
    "证据等级": "grade",
    "来源": "source",
    "备注": "note",
}

# 章节导语里要丢掉的导航行
NOISE_PREFIXES = ("[←", "[回到", "![", "<p align", "<div", "<img")


def clean(text: str) -> str:
    """去掉移动端不需要的 Markdown 标记，保留换行。"""
    text = text.replace("**", "").replace("`", "")
    text = re.sub(r"^\s*[-*]\s+", "", text, flags=re.M)
    return text.strip()


def parse_file(markdown: str) -> list[dict]:
    """解析单个章节 Markdown，返回章节列表（通常只有 1 个）。"""
    chapters: list[dict] = []
    chapter: dict | None = None
    entry: dict | None = None
    current_field: str | None = None
    intro_buf: list[str] = []
    seen_entry = False

    def flush_intro() -> None:
        if chapter is not None:
            chapter["intro"] = clean("\n".join(intro_buf))

    for raw in markdown.splitlines():
        line = raw.rstrip()

        m = CHAPTER_RE.match(line)
        if m:
            flush_intro()
            chapter = {
                "num": int(m.group(1)),
                "title": m.group(2).strip(),
                "intro": "",
                "entries": [],
            }
            chapters.append(chapter)
            entry = None
            current_field = None
            intro_buf = []
            seen_entry = False
            continue

        if chapter is None:
            continue

        m = ENTRY_RE.match(line)
        if m:
            entry = {
                "chapterNum": chapter["num"],
                "n": int(m.group(1)),
                "title": m.group(2).strip(),
                "tags": {},
                "cost": "",
                "plain": "",
                "gain": "",
                "grade": "",
                "source": "",
                "note": "",
            }
            chapter["entries"].append(entry)
            seen_entry = True
            current_field = None
            continue

        m = TAG_RE.match(line)
        if m and entry is not None:
            for part in m.group(1).split():
                if "=" in part:
                    k, v = part.split("=", 1)
                    entry["tags"][k] = v
            current_field = None
            continue

        m = FIELD_RE.match(line)
        if m and entry is not None:
            current_field = FIELD_MAP[m.group(1)]
            entry[current_field] = m.group(2).strip()
            continue

        if not line.strip() or line.startswith("---") or line.startswith("## "):
            current_field = None
            continue

        if entry is not None and current_field and not line.startswith("#"):
            entry[current_field] += "\n" + line.strip()
            continue

        if not seen_entry and not line.lstrip().startswith(NOISE_PREFIXES) and not line.startswith("#"):
            intro_buf.append(line.strip())

    flush_intro()
    return chapters


def load_chapters() -> list[dict]:
    files = sorted(SRC_DIR.glob("*.md"))
    if not files:
        raise SystemExit(f"没找到章节文件：{SRC_DIR}")

    chapters: list[dict] = []
    for f in files:
        chapters.extend(parse_file(f.read_text(encoding="utf-8")))

    chapters.sort(key=lambda c: c["num"])
    # 去掉空章节（没有条目的）
    chapters = [c for c in chapters if c["entries"]]
    for c in chapters:
        c["count"] = len(c["entries"])
    return chapters


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--install", action="store_true", help="同时复制进 app/src/main/assets/")
    ap.add_argument("--repo", default="https://github.com/eternity4719/HowToLiveBetter",
                    help="上游仓库地址，写进 manifest 供溯源")
    ap.add_argument("--base-url", default="",
                    help="内容包的公网前缀，例如 https://raw.githubusercontent.com/you/repo/main/dist")
    ap.add_argument("--version", default="", help="内容版本号，默认用当天日期")
    args = ap.parse_args()

    chapters = load_chapters()
    total = sum(len(c["entries"]) for c in chapters)
    version = args.version or datetime.now(timezone.utc).strftime("%Y.%m.%d")

    payload = {
        "schema": 1,
        "contentVersion": version,
        "title": "高性价比人生指南",
        "subtitle": "每一条都在回答：花掉什么，换回什么",
        "source": args.repo,
        "originalUrl": "https://eternity4719.github.io/HowToLiveBetter/",
        "license": "CC BY 4.0",
        "chapters": chapters,
    }

    DIST.mkdir(parents=True, exist_ok=True)
    content_path = DIST / "content.json"
    raw = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    content_path.write_bytes(raw)

    digest = hashlib.sha256(raw).hexdigest()
    manifest = {
        "schema": 1,
        "contentVersion": version,
        "chapters": len(chapters),
        "entries": total,
        "bytes": len(raw),
        "sha256": digest,
        "contentUrl": f"{args.base_url.rstrip('/')}/content.json" if args.base_url else "content.json",
        "generatedAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "upstream": args.repo,
        "license": "CC BY 4.0",
    }
    (DIST / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    if args.install:
        ASSETS.mkdir(parents=True, exist_ok=True)
        shutil.copy2(content_path, ASSETS / "content.json")
        print(f"installed -> {ASSETS / 'content.json'}")

    grades: dict[str, int] = {}
    for c in chapters:
        for e in c["entries"]:
            g = e["grade"].strip()
            grades[g] = grades.get(g, 0) + 1

    print(f"content : {content_path}  ({len(raw)/1024/1024:.2f} MB)")
    print(f"manifest: {DIST / 'manifest.json'}")
    print(f"chapters: {len(chapters)}  entries: {total}  version: {version}")
    print(f"sha256  : {digest}")
    print("grades  :", dict(sorted(grades.items(), key=lambda kv: -kv[1])))


if __name__ == "__main__":
    main()
