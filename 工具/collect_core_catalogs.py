#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""保存教育部教育法律、教育行政法规目录及官方链接。"""
from pathlib import Path
from urllib.parse import urljoin
import json
import re
from collect_moe_rules import Links, fetch

ROOT = Path(__file__).resolve().parents[1]
BASE = "https://www.moe.gov.cn/jyb_sjzl/sjzl_zcfg/"
for folder, name in [("zcfg_jyfl", "教育部教育法律目录"), ("zcfg_jyxzfg", "教育行政法规目录")]:
    page = urljoin(BASE, folder + "/")
    parser = Links()
    parser.feed(fetch(page))
    rows = []
    seen = set()
    for text, href in parser.items:
        url = urljoin(page, href)
        if f"/jyb_sjzl/sjzl_zcfg/{folder}/" not in url:
            continue
        if not re.search(r"(?:/t\d{8}_\d+\.html|/tnull_\d+\.html)", url) or url in seen:
            continue
        seen.add(url)
        rows.append({"catalog_order": len(rows) + 1, "title": text, "url": url, "catalog_page": page})
    out = ROOT / "工作文件" / f"{name}.json"
    out.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{name}: {len(rows)}条 -> {out}")
    for row in rows:
        print(f"{row['catalog_order']:02d}\t{row['title']}\t{row['url']}")
