#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""抓取教育部现行有效规章目录，保存官方标题和链接；仅用 Python 标准库。"""
from html.parser import HTMLParser
from urllib.parse import urljoin
from urllib.request import Request, urlopen
from pathlib import Path
import json
import re
import time

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "工作文件" / "教育部现行规章目录.json"
BASE = "https://www.moe.gov.cn/jyb_xxgk/xxgk/zhengce/guizhang/"
PAGES = [BASE] + [urljoin(BASE, f"index_{i}.html") for i in range(1, 4)]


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
    with urlopen(req, timeout=40) as response:
        raw = response.read()
    return raw.decode("utf-8", errors="replace")


records = []
seen = set()
for page_no, page in enumerate(PAGES, 1):
    parser = Links()
    parser.feed(fetch(page))
    for text, href in parser.items:
        url = urljoin(page, href)
        if not re.search(r"/t\d{8}_\d+\.html$", url):
            continue
        if "/jyb_xxgk/xxgk/zhengce/guizhang/" not in url:
            continue
        if text in {"下载文字版", "下载图片版"} or url in seen:
            continue
        seen.add(url)
        records.append({"catalog_order": len(records) + 1, "title": text, "url": url, "catalog_page": page})
    time.sleep(0.25)

OUT.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"saved={OUT}")
print(f"count={len(records)}")
for row in records:
    print(f"{row['catalog_order']:02d}\t{row['title']}\t{row['url']}")
