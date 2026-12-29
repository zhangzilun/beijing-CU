#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""不重复联网，按已保存原文校正公布日期；供抓取后复核使用。"""
from pathlib import Path
import json
import re

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "工作文件"
path = WORK / "国家层面新增清单_已抓取.json"
rows = json.loads(path.read_text(encoding="utf-8"))

def cn_date(value):
    m = re.search(r"(20\d{2}|19\d{2})年\s*(\d{1,2})月\s*(\d{1,2})日", value)
    return f"{m.group(1)}-{int(m.group(2)):02d}-{int(m.group(3)):02d}" if m else ""

changed = []
for row in rows:
    if row["level"] not in {"行政法规", "部门规章"}:
        continue
    text = (ROOT / row["text_file"]).read_text(encoding="utf-8")
    head = text[:5500]
    first_article = re.search(r"第[一二三四五六七八九十百零]+条", head)
    preface = head[:first_article.start()] if first_article else head[:2200]
    order_date = ""
    for order in re.finditer(r"令第\s*\d+\s*号", preface):
        nearby = preface[max(0, order.start() - 180):order.start()]
        dates = re.findall(r"(?:20\d{2}|19\d{2})年\s*\d{1,2}月\s*\d{1,2}日", nearby)
        if dates:
            order_date = cn_date(dates[-1])
            break
    if order_date and row["pub_date"] != order_date:
        changed.append((row["id"], row["pub_date"], order_date))
        row["pub_date"] = order_date
    if "自发布之日起施行" in text or "自公布之日起施行" in text:
        row["effective"] = row["pub_date"]
    else:
        matches = re.findall(r"自\s*((?:20\d{2}|19\d{2})年\s*\d{1,2}月\s*\d{1,2}日)\s*起?(?:施行|实施)", text)
        if matches:
            row["effective"] = cn_date(matches[-1])

path.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"changed={len(changed)}")
for row in changed:
    print(*row, sep="\t")
