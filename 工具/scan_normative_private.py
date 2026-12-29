#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""扫描教育部228部规范性文件正文，找出标题未命中但正文直接涉及民办教育的文件。"""
from concurrent.futures import ThreadPoolExecutor, as_completed
from html.parser import HTMLParser
from urllib.request import Request, urlopen
from pathlib import Path
import json
import re

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "工作文件"
HIT_DIR = WORK / "规范性文件民办命中正文"
HIT_DIR.mkdir(parents=True, exist_ok=True)

class TextExtractor(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts = []
        self.skip = 0
    def handle_starttag(self, tag, attrs):
        if tag in {"script", "style", "noscript", "svg"}:
            self.skip += 1
        if tag in {"p", "div", "br", "tr", "li", "h1", "h2", "h3", "td"}:
            self.parts.append("\n")
    def handle_endtag(self, tag):
        if tag in {"script", "style", "noscript", "svg"} and self.skip:
            self.skip -= 1
        if tag in {"p", "div", "br", "tr", "li", "h1", "h2", "h3", "td"}:
            self.parts.append("\n")
    def handle_data(self, data):
        if not self.skip:
            self.parts.append(data)
    def text(self):
        lines = []
        for line in "".join(self.parts).splitlines():
            line = re.sub(r"\s+", " ", line).strip()
            if line:
                lines.append(line)
        return "\n".join(lines)

def fetch(row):
    req = Request(row["url"], headers={"User-Agent": "Mozilla/5.0"})
    with urlopen(req, timeout=40) as response:
        html = response.read().decode("utf-8", errors="replace")
    parser = TextExtractor()
    parser.feed(html)
    text = parser.text()
    markers = ["民办", "社会力量", "非国家财政性经费"]
    counts = {m: text.count(m) for m in markers}
    snippets = []
    for match in re.finditer("民办|社会力量|非国家财政性经费", text):
        snippets.append(text[max(0, match.start()-100):match.end()+180].replace("\n", " "))
        if len(snippets) >= 5:
            break
    result = dict(row)
    result.update({"counts": counts, "snippets": snippets, "text_length": len(text)})
    if snippets:
        path = HIT_DIR / f"N-{row['catalog_order']:03d}.txt"
        path.write_text(text, encoding="utf-8")
        result["text_file"] = str(path.relative_to(ROOT))
    return result

catalog = json.loads((WORK / "教育部规范性文件目录.json").read_text(encoding="utf-8"))
kb_raw = (ROOT / "法规知识库" / "data.js").read_text(encoding="utf-8")
existing = set(re.findall(r'"标题": "([^"]+)"', kb_raw))
rows = [r for r in catalog if r["title"] not in existing]
results = []
errors = []
with ThreadPoolExecutor(max_workers=4) as pool:
    futures = {pool.submit(fetch, row): row for row in rows}
    for index, future in enumerate(as_completed(futures), 1):
        row = futures[future]
        try:
            result = future.result()
            if result["snippets"]:
                results.append(result)
        except Exception as exc:
            errors.append({"title": row["title"], "url": row["url"], "error": str(exc)})
        if index % 25 == 0:
            print(f"processed={index}/{len(rows)} hits={len(results)} errors={len(errors)}")
results.sort(key=lambda x: x["catalog_order"])
(WORK / "规范性文件民办正文命中.json").write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
(WORK / "规范性文件扫描失败.json").write_text(json.dumps(errors, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"scanned={len(rows)} hits={len(results)} errors={len(errors)} existing={len(catalog)-len(rows)}")
for row in results:
    print(f"HIT\t{row['catalog_order']}\t{row['title']}\t{row['counts']}\t{row['url']}")
