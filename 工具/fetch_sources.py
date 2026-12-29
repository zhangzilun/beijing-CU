#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""按追加清单保存国家官方原文，并抽取页面元数据；仅用标准库和 PyMuPDF。"""
from html.parser import HTMLParser
from urllib.parse import urljoin
from urllib.request import Request, urlopen
from pathlib import Path
from datetime import date
import json
import re
import time

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "工作文件"
TEXT_DIR = ROOT / "方案_双源交叉" / "正文"
RAW_DIR = ROOT / "方案_双源交叉" / "原文网页"
TEXT_DIR.mkdir(parents=True, exist_ok=True)
RAW_DIR.mkdir(parents=True, exist_ok=True)
TODAY = "2026-12-29"


class TextExtractor(HTMLParser):
    BLOCKS = {"p", "div", "br", "tr", "li", "h1", "h2", "h3", "h4", "h5", "h6", "table", "section", "article", "td", "th"}
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.skip = 0
        self.links = []
        self.current_link = None
    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style", "noscript", "svg"}:
            self.skip += 1
        if tag == "a":
            self.current_link = {"href": dict(attrs).get("href", ""), "text": []}
        if tag in self.BLOCKS:
            self.parts.append("\n")
    def handle_endtag(self, tag):
        if tag in {"script", "style", "noscript", "svg"} and self.skip:
            self.skip -= 1
        if tag == "a" and self.current_link is not None:
            self.current_link["text"] = re.sub(r"\s+", "", "".join(self.current_link["text"]))
            self.links.append(self.current_link)
            self.current_link = None
        if tag in self.BLOCKS:
            self.parts.append("\n")
    def handle_data(self, data):
        if not self.skip:
            self.parts.append(data)
            if self.current_link is not None:
                self.current_link["text"].append(data)
    def text(self):
        raw = "".join(self.parts).replace("\xa0", " ")
        lines = []
        for line in raw.splitlines():
            line = re.sub(r"[ \t\r\f\v]+", " ", line).strip()
            if line and (not lines or line != lines[-1]):
                lines.append(line)
        return "\n".join(lines)


def fetch(url, binary=False):
    last = None
    for attempt in range(3):
        try:
            req = Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept-Language": "zh-CN,zh;q=0.9"})
            with urlopen(req, timeout=45) as response:
                data = response.read()
            return data if binary else data.decode("utf-8", errors="replace")
        except Exception as exc:
            last = exc
            time.sleep(1.2 * (attempt + 1))
    raise last


def cn_date(value):
    match = re.search(r"(20\d{2}|19\d{2})年\s*(\d{1,2})月\s*(\d{1,2})日", value)
    return f"{match.group(1)}-{int(match.group(2)):02d}-{int(match.group(3)):02d}" if match else ""


def enrich(row, text):
    head = text[:5000]
    if not row.get("doc_no"):
        patterns = [
            r"(?:中华人民共和国)?(?:教育部|国家教育委员会|国家体育运动委员会|卫生部|国务院)(?:、[^\n（）]{1,25})?令第\s*\d+\s*号",
            r"教育部令第\s*\d+\s*号",
            r"国家教育委员会令第\s*\d+\s*号",
        ]
        for pattern in patterns:
            match = re.search(pattern, head)
            if match:
                row["doc_no"] = re.sub(r"\s+", "", match.group(0))
                break
        else:
            row["doc_no"] = "未标注"
    first_article = re.search(r"第[一二三四五六七八九十百零]+条", head)
    preface = head[:first_article.start()] if first_article else head[:2000]
    dates = re.findall(r"(?:20\d{2}|19\d{2})年\s*\d{1,2}月\s*\d{1,2}日", preface)
    order_date = ""
    for order in re.finditer(r"令第\s*\d+\s*号", preface):
        nearby = preface[max(0, order.start() - 180):order.start()]
        nearby_dates = re.findall(r"(?:20\d{2}|19\d{2})年\s*\d{1,2}月\s*\d{1,2}日", nearby)
        if nearby_dates:
            order_date = nearby_dates[-1]
            break
    if not row.get("pub_date"):
        if order_date:
            row["pub_date"] = cn_date(order_date)
        elif dates:
            row["pub_date"] = cn_date(dates[0])
    if not row.get("effective"):
        effective_matches = re.findall(r"自\s*((?:20\d{2}|19\d{2})年\s*\d{1,2}月\s*\d{1,2}日)\s*起?(?:施行|实施)", text)
        if effective_matches:
            row["effective"] = cn_date(effective_matches[-1])
        elif "自发布之日起施行" in text or "自公布之日起施行" in text:
            row["effective"] = row.get("pub_date", "")
        else:
            row["effective"] = row.get("pub_date", "")
    if not row.get("pub_date"):
        row["pub_date"] = "未标注"
    if not row.get("effective"):
        row["effective"] = "未标注"


rows = json.loads((WORK / "国家层面新增清单.json").read_text(encoding="utf-8"))
errors = []
for index, row in enumerate(rows, 1):
    try:
        html = fetch(row["url"])
        parser = TextExtractor()
        parser.feed(html)
        page_text = parser.text()
        if len(page_text) < 300:
            raise ValueError(f"正文过短：{len(page_text)}")
        (RAW_DIR / f"{row['id']}.html").write_text(html, encoding="utf-8")
        full_text = f"{row['title']}\n来源URL：{row['url']}\n抓取日期：{TODAY}\n\n{page_text}\n"
        if row.get("attachment_text"):
            link = next((x for x in parser.links if row["attachment_text"] in x["text"]), None)
            if not link:
                raise ValueError("未找到指定附件：" + row["attachment_text"])
            attachment_url = urljoin(row["url"], link["href"])
            pdf_data = fetch(attachment_url, binary=True)
            pdf_path = TEXT_DIR / f"{row['id']}_{row['attachment_text']}"
            pdf_path.write_bytes(pdf_data)
            import pymupdf
            with pymupdf.open(pdf_path) as doc:
                attachment_text = "\n\n".join(page.get_text("text", sort=True) for page in doc)
            full_text += f"\n附件：{row['attachment_text']}\n附件URL：{attachment_url}\n\n{attachment_text}\n"
            row["attachment_url"] = attachment_url
        enrich(row, page_text)
        safe_title = re.sub(r'[\\/:*?"<>|]', "_", row["title"])
        text_path = TEXT_DIR / f"{row['id']}_{safe_title}.txt"
        text_path.write_text(full_text, encoding="utf-8")
        row["text_file"] = str(text_path.relative_to(ROOT))
        row["fetch_status"] = "已保存官方原文"
        print(f"[{index:02d}/{len(rows)}] {row['id']} {row['title']} | {row['doc_no']} | {row['pub_date']} | {row['effective']}")
        time.sleep(0.18)
    except Exception as exc:
        row["fetch_status"] = "抓取失败"
        row["fetch_error"] = str(exc)
        errors.append({"id": row["id"], "title": row["title"], "url": row["url"], "error": str(exc)})
        print(f"ERROR {row['id']} {row['title']}: {exc}")

out = WORK / "国家层面新增清单_已抓取.json"
out.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
(WORK / "原文抓取失败.json").write_text(json.dumps(errors, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"success={len(rows)-len(errors)} failed={len(errors)}")
print(f"output={out}")
