#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""第二轮：补入228部规范性文件正文中直接涉及民办教育的25份文件。"""
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.parse import urlparse
from html.parser import HTMLParser
import csv
import json
import re
import shutil
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "工作文件"
TOOLS = ROOT / "工具"
# 复用第一轮已经验证的条款拆分函数，但不执行其数据写入主流程。
namespace = {"__file__": str(TOOLS / "build_national_expansion.py")}
prefix = (TOOLS / "build_national_expansion.py").read_text(encoding="utf-8").split('rows = json.loads')[0]
exec(prefix, namespace)
pick_segments = namespace["pick_segments"]
explanation = namespace["explanation"]

TODAY = "2026-12-29"
WRITE = "--write" in sys.argv
DATA_PATH = ROOT / "法规知识库" / "data.js"
CSV_PATH = ROOT / "方案_双源交叉" / "03_命中登记.csv"
TEXT_DIR = ROOT / "方案_双源交叉" / "正文"
RAW_DIR = ROOT / "方案_双源交叉" / "原文网页"

SELECTED = [
    (1, "教育部", "高校研究生招生、民办高校、招生管理"),
    (30, "教育部等六部门", "高校教师、民办高校、师德、聘用"),
    (44, "教育部", "学前督导、普惠民办园、督导评估"),
    (55, "教育部等十一部门", "在线教育、民办高校、教育资源"),
    (57, "教育部", "幼儿园督导、民办园、责任督学"),
    (62, "教育部等九部门", "中小学减负、民办学校、招生、校外培训"),
    (65, "教育部", "高校师德、民办高校、教师处理"),
    (66, "教育部", "中小学教师、民办学校、师德处理"),
    (67, "教育部", "幼儿园教师、民办园、师德处理"),
    (92, "教育部、人力资源社会保障部", "高校职称、民办高校、评审监管"),
    (102, "教育部", "义务教育督导、民办学校、优质均衡"),
    (108, "教育部、国家体育总局", "体育场馆、民办学校、社会开放"),
    (109, "教育部", "高校设置、民办高校、设置规划"),
    (137, "教育部、公安部", "高考招生、民办高校、户籍学籍"),
    (138, "教育部", "高职招生、民办高校、计划管理"),
    (166, "教育部", "教育治理、民办学校、管办评分离"),
    (188, "教育部", "高校学籍、民办高校、学历注册"),
    (203, "教育部", "小升初、民办初中、免试入学"),
    (213, "教育部等五部门", "港澳台学生、民办高校、医疗保险"),
    (215, "教育部", "校长培训、民办中小学、校长"),
    (216, "教育部、公安部、共青团中央、全国妇联", "学生保护、民办学校、防性侵"),
    (218, "教育部", "教师资格、民办学校、定期注册"),
]
TITLE_OVERRIDES = {
    213: "教育部等五部门关于将在内地（大陆）就读的港澳台大学生纳入城镇居民基本医疗保险范围的通知",
    218: "教育部关于印发《中小学教师资格考试暂行办法》《中小学教师资格定期注册暂行办法》的通知",
}
STATUS_OVERRIDES = {1: "年度文件（2025招生周期）", 109: "待核实"}
PUB_OVERRIDES = {65: "2018-11-08"}  # N065正文落款：2018年11月8日。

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
            line = re.sub(r"[ \t]+", " ", line).strip()
            if line:
                lines.append(line)
        return "\n".join(lines)

def fetch(url):
    last = None
    for attempt in range(3):
        try:
            req = Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urlopen(req, timeout=40) as response:
                return response.read().decode("utf-8", errors="replace")
        except Exception as exc:
            last = exc
            time.sleep(attempt + 1)
    raise last

def iso_date(text):
    match = re.search(r"(20\d{2}|19\d{2})年\s*(\d{1,2})月\s*(\d{1,2})日", text)
    return f"{match.group(1)}-{int(match.group(2)):02d}-{int(match.group(3)):02d}" if match else ""

def metadata(text):
    doc = re.search(r"[\u4e00-\u9fff]{1,12}〔(?:19|20)\d{2}〕\d+号", text[:6000])
    tail = text
    attachment = re.search(r"\n附件(?:[：:0-9]|$)", tail)
    if attachment:
        tail = tail[:attachment.start()]
    chapter = re.search(r"\n第一章", tail)
    if chapter:
        tail = tail[:chapter.start()]
    for marker in ["\n教育部发布", "\n（责任编辑", "\n(责任编辑", "\n扫一扫", "\n网站声明"]:
        pos = tail.find(marker)
        if pos > 0:
            tail = tail[:pos]
            break
    dates = re.findall(r"(?:19|20)\d{2}年\s*\d{1,2}月\s*\d{1,2}日", tail)
    pub = iso_date(dates[-1]) if dates else ""
    effective_matches = re.findall(r"自\s*((?:19|20)\d{2}年\s*\d{1,2}月\s*\d{1,2}日)\s*起?(?:施行|实施)", text)
    effective = iso_date(effective_matches[-1]) if effective_matches else pub
    return (doc.group(0) if doc else "未标注", pub or "未标注", effective or "未标注")

catalog = {x["catalog_order"]: x for x in json.loads((WORK / "教育部规范性文件目录.json").read_text(encoding="utf-8"))}
# 清理本脚本此前预生成、且尚未入库的第二轮原文，避免筛选调整后留下错位编号。
for number in range(79, 104):
    for path in TEXT_DIR.glob(f"H-{number:03d}_*"):
        path.unlink()
    raw_path = RAW_DIR / f"H-{number:03d}.html"
    if raw_path.exists():
        raw_path.unlink()
rows = []
for seq, (n, issuer, tags) in enumerate(SELECTED, 79):
    source = catalog[n]
    title = TITLE_OVERRIDES.get(n, source["title"])
    html = fetch(source["url"])
    parser = TextExtractor()
    parser.feed(html)
    page_text = parser.text()
    if len(page_text) < 300:
        raise ValueError(f"正文过短：{n} {title}")
    doc_no, pub, effective = metadata(page_text)
    pub = PUB_OVERRIDES.get(n, pub)
    if effective == "未标注":
        effective = pub
    assert pub != "未标注" and effective != "未标注", f"日期待人工补核：{n} {title}"
    row = {
        "id": f"H-{seq:03d}", "title": title, "url": source["url"], "issuer": issuer, "tags": tags,
        "doc_no": doc_no, "pub_date": pub, "effective": effective, "level": "部门规范性文件",
        "status": STATUS_OVERRIDES.get(n, "现行有效"), "applies": "相关学校、教师、学生或教育管理主体（含文本明确涉及的民办学校）",
        "notes": f"教育部现行规范性文件228条目录第{n}条；正文直接命中民办教育。",
        "task": "N04", "targets": [],
    }
    safe_title = re.sub(r'[\\/:*?"<>|]', "_", title)
    text_path = TEXT_DIR / f"{row['id']}_{safe_title}.txt"
    text_path.write_text(f"{title}\n来源URL：{source['url']}\n抓取日期：{TODAY}\n\n{page_text}\n", encoding="utf-8")
    (RAW_DIR / f"{row['id']}.html").write_text(html, encoding="utf-8")
    row["text_file"] = str(text_path.relative_to(ROOT))
    rows.append(row)
    print(f"FETCH {row['id']} {title} | {doc_no} | {pub} | {effective}")
    time.sleep(0.15)

(WORK / "规范性直接命中新增清单.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
data = namespace["load_data"]()
assert len(data["LAWS"]) == 78 and len(data["CLAUSES"]) == 265, "第二轮基线应为78份/265条"
assert not set(x["标题"] for x in data["LAWS"]) & {x["title"] for x in rows}, "第二轮存在同名文件"

new_laws, new_clauses, quality = [], [], []
clause_no = 266
for row in rows:
    original = (ROOT / row["text_file"]).read_text(encoding="utf-8")
    assert re.search(r"民办(?:学校|高校|园|幼儿园|中小学|初中|教师|教育|高等|普通|职业)|含民办", original), f"仅为误命中：{row['id']} {row['title']}"
    kind, selected, pool_size = pick_segments(row, original)
    labels = []
    for seg in selected:
        assert re.sub(r"\s+", "", seg["text"]) in re.sub(r"\s+", "", original)
        plain, apply = explanation(row, seg)
        new_clauses.append({
            "卡号": f"C-{clause_no:02d}", "所属文件": row["title"], "条号": seg["label"], "原文摘录": seg["text"],
            "白话解读": plain, "适用要点": apply, "主题标签": row["tags"].split("、"),
            "状态": row["status"], "文件文号": row["doc_no"], "原文链接": row["url"],
        })
        labels.append(seg["label"])
        clause_no += 1
    summary = f"{row['issuer']}发布的部门规范性文件，{row['applies']}。本轮简拆{'、'.join(labels)}，用于{row['tags']}等问题的国家层面检索。"
    new_laws.append({
        "序号": int(row["id"].split("-")[1]), "标题": row["title"], "发布机构": row["issuer"], "文号": row["doc_no"],
        "发布日期": row["pub_date"], "生效日期": row["effective"], "效力层级": row["level"], "状态": row["status"],
        "适用地域": "全国", "适用层次": row["applies"], "负责人": "待指定", "摘要": summary,
        "关键条款": "；".join(labels), "主题标签": row["tags"],
        "核对备注": row["notes"] + " 本轮完成国家官方原文单源核对；条款为简明拆分，不替代全文。",
        "原文链接": row["url"], "更新时间": TODAY, "来源类型": row["level"], "来源层级": "C", "可信等级": "C",
        "比对结果": "单源", "核验方式": "官网原文+教育部现行规范性文件目录", "效力依据": "教育部现行规范性文件目录", "有效期至": "—",
    })
    quality.append({"id": row["id"], "title": row["title"], "format": kind, "pool_size": pool_size, "selected": [x["label"] for x in selected], "count": len(selected), "lengths": [len(x["text"]) for x in selected]})

assert all(len(x) == 24 for x in new_laws)
assert all(len(x) == 10 for x in new_clauses)
assert all(x["count"] == 3 for x in quality)
(WORK / "规范性直接命中新增预览.json").write_text(json.dumps({"LAWS": new_laws, "CLAUSES": new_clauses}, ensure_ascii=False, indent=2), encoding="utf-8")
(WORK / "规范性直接命中拆条质检.json").write_text(json.dumps(quality, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"new_laws={len(new_laws)} new_clauses={len(new_clauses)} total={len(data['LAWS'])+len(new_laws)}/{len(data['CLAUSES'])+len(new_clauses)}")
for item in quality:
    print(f"{item['id']}\t{item['selected']}\t{item['lengths']}")
if not WRITE:
    print("DRY_RUN_ONLY")
    sys.exit(0)

backup_data = DATA_PATH.with_name("data_备份_20261229_规范性直接命中补库前.js")
backup_csv = CSV_PATH.with_name("03_命中登记_备份_20261229_规范性直接命中补库前.csv")
for src, dst in [(DATA_PATH, backup_data), (CSV_PATH, backup_csv)]:
    if not dst.exists():
        shutil.copy2(src, dst)
data["LAWS"].extend(new_laws)
data["CLAUSES"].extend(new_clauses)
DATA_PATH.write_text("window.KB_DATA = " + json.dumps(data, ensure_ascii=False, indent=2) + ";\n", encoding="utf-8")
with CSV_PATH.open("r", encoding="utf-8-sig", newline="") as handle:
    reader = csv.DictReader(handle)
    old_rows = list(reader)
    fields = reader.fieldnames
assert len(old_rows) == 78
for row in rows:
    old_rows.append({
        "登记号": row["id"], "任务号": "N04", "法规全称": row["title"], "发文机关": row["issuer"], "文号": row["doc_no"],
        "发布日期": row["pub_date"], "施行日期": row["effective"], "原文URL": row["url"], "来源域名": urlparse(row["url"]).netloc,
        "正文状态": "HTML全文（已保存）", "是否规范性文件": "是", "备注": row["notes"] + " 已入库并简拆3条。", "登记日期": TODAY,
    })
with CSV_PATH.open("w", encoding="utf-8-sig", newline="") as handle:
    writer = csv.DictWriter(handle, fieldnames=fields)
    writer.writeheader()
    writer.writerows(old_rows)
print("WRITE_COMPLETE")
