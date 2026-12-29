#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""抓取教育部规范性文件检索目录，形成最新分母；只用标准库。"""
from html.parser import HTMLParser
from urllib.parse import urljoin
from urllib.request import Request, urlopen
from pathlib import Path
import json
import re
import time

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "工作文件" / "教育部规范性文件目录.json"
BASE = "https://www.moe.gov.cn/was5/web/search?channelid=267907&page={}"

class Links(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.items = []
        self.current = None
    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.current = {"href": dict(attrs).get("href", ""), "text": []}
    def handle_data(self, data):
        if self.current is not None:
            self.current["text"].append(data)
    def handle_endtag(self, tag):
        if tag == "a" and self.current is not None:
            text = re.sub(r"\s+", "", "".join(self.current["text"]))
            if text:
                self.items.append((text, self.current["href"]))
            self.current = None

def fetch(url):
    req = Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urlopen(req, timeout=45) as response:
        return response.read().decode("utf-8", errors="replace")

rows = []
seen = set()
for page in range(1, 31):
    url = "https://www.moe.gov.cn/was5/web/search?channelid=267907" if page == 1 else BASE.format(page)
    parser = Links()
    parser.feed(fetch(url))
    added = 0
    for text, href in parser.items:
        target = urljoin(url, href)
        if len(text) < 5 or target in seen:
            continue
        if not re.search(r"/t\d{8}_\d+\.html$", target):
            continue
        if "moe.gov.cn" not in target or text in {"下载文字版", "下载图片版"}:
            continue
        seen.add(target)
        rows.append({"catalog_order": len(rows) + 1, "title": text, "url": target, "page": page})
        added += 1
    print(f"page={page} added={added} total={len(rows)}")
    if page > 1 and added == 0:
        break
    time.sleep(0.2)

OUT.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"count={len(rows)} output={OUT}")
keywords = ["民办", "社会力量", "校外培训", "中外合作", "幼儿园", "中小学", "高等学校", "教育收费", "督导"]
for row in rows:
    if any(k in row["title"] for k in keywords):
        print(f"HIT\t{row['catalog_order']}\t{row['title']}\t{row['url']}")
