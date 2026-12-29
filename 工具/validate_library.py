from pathlib import Path
import csv
import json
import re
from collections import Counter
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "法规知识库" / "data.js"
CSV = ROOT / "方案_双源交叉" / "03_命中登记.csv"
TEXT_DIR = ROOT / "方案_双源交叉" / "正文"
OUT = ROOT / "工作文件" / "最终校验.json"
LAW_FIELDS = ["序号", "标题", "发布机构", "文号", "发布日期", "生效日期", "效力层级", "状态", "适用地域", "适用层次", "负责人", "摘要", "关键条款", "主题标签", "核对备注", "原文链接", "更新时间", "来源类型", "来源层级", "可信等级", "比对结果", "核验方式", "效力依据", "有效期至"]
CLAUSE_FIELDS = ["卡号", "所属文件", "条号", "原文摘录", "白话解读", "适用要点", "主题标签", "状态", "文件文号", "原文链接"]

def norm(text):
    return re.sub(r"\s+", "", text or "")

def source_norm(text):
    # PDF抽取会把页眉、页码插在连续条款中；只删除独立成行的页面装饰，不改正文。
    text = re.sub(r"(?m)^\s*(?:教育部规章|[IVX]+|教育部发布|[-—–]\s*\d+\s*[-—–])\s*$", "", text)
    return norm(text)

raw = DATA.read_text(encoding="utf-8")
data = json.loads(raw[raw.index("{"):raw.rindex("}") + 1])
laws = data["LAWS"]
clauses = data["CLAUSES"]
errors = []
warnings = []

if len(laws) != 100:
    errors.append(f"文件卡数量={len(laws)}，预期100")
if len(clauses) != 331:
    errors.append(f"条款卡数量={len(clauses)}，预期331")
if [x.get("序号") for x in laws] != list(range(1, 101)):
    errors.append("文件序号不是1—100连续且有序")
if [int(re.search(r"\d+", x["卡号"]).group()) for x in clauses] != list(range(1, 332)):
    errors.append("条款卡号不是1—331连续且有序")
for row in laws:
    if list(row.keys()) != LAW_FIELDS:
        errors.append(f"H-{row.get('序号', 0):03d}文件卡字段或顺序不符")
for row in clauses:
    if list(row.keys()) != CLAUSE_FIELDS:
        errors.append(f"{row.get('卡号')}条款卡字段或顺序不符")

law_by_title = {x["标题"]: x for x in laws}
if len(law_by_title) != len(laws):
    errors.append("文件标题存在重复")
source_cache = {}
source_counts = {}
for law in laws:
    lid = f"H-{law['序号']:03d}"
    paths = sorted(TEXT_DIR.glob(f"{lid}_*.txt"))
    source_counts[lid] = len(paths)
    if not paths:
        errors.append(f"{lid}缺少包内原文TXT")
        continue
    texts = [p.read_text(encoding="utf-8") for p in paths]
    source_cache[law["标题"]] = [source_norm(x) for x in texts]
    if not law["原文链接"].startswith(("http://", "https://")):
        errors.append(f"{lid}原文链接不是HTTP URL")

per_law = Counter()
for clause in clauses:
    title = clause["所属文件"]
    per_law[title] += 1
    law = law_by_title.get(title)
    if not law:
        errors.append(f"{clause['卡号']}找不到所属文件：{title}")
        continue
    if clause["文件文号"] != law["文号"]:
        errors.append(f"{clause['卡号']}文号与文件卡不一致")
    if clause["原文链接"] != law["原文链接"]:
        errors.append(f"{clause['卡号']}原文链接与文件卡不一致")
    excerpt = norm(clause["原文摘录"])
    if excerpt and not any(excerpt in text for text in source_cache.get(title, [])):
        errors.append(f"{clause['卡号']}原文摘录未在{law['序号']}号原文中回查到")
for law in laws:
    lid = f"H-{law['序号']:03d}"
    count = per_law[law["标题"]]
    if count == 0:
        errors.append(f"{lid}没有条款卡")
    if law["序号"] >= 14 and count != 3:
        errors.append(f"{lid}新增文件简拆条款数={count}，预期3")

with CSV.open("r", encoding="utf-8-sig", newline="") as f:
    csv_rows = list(csv.DictReader(f))
if len(csv_rows) != 100:
    errors.append(f"命中CSV记录={len(csv_rows)}，预期100")
csv_by_id = {x["登记号"]: x for x in csv_rows}
if len(csv_by_id) != len(csv_rows):
    errors.append("命中CSV登记号重复")
for law in laws:
    lid = f"H-{law['序号']:03d}"
    row = csv_by_id.get(lid)
    if not row:
        errors.append(f"命中CSV缺少{lid}")
        continue
    comparisons = [("法规全称", "标题"), ("文号", "文号"), ("发布日期", "发布日期"), ("施行日期", "生效日期"), ("原文URL", "原文链接")]
    for csv_key, law_key in comparisons:
        if row[csv_key] != law[law_key]:
            errors.append(f"{lid}的CSV.{csv_key}与文件卡.{law_key}不一致")

status_counts = dict(Counter(x["状态"] for x in laws))
level_counts = dict(Counter(x["效力层级"] for x in laws))
domains = dict(Counter(urlparse(x["原文链接"]).netloc for x in laws))
local_domains = sorted(d for d in domains if d.endswith(("edu.sh.gov.cn",)) or (".gov.cn" not in d and d))
report = {
    "result": "PASS" if not errors else "FAIL",
    "law_count": len(laws),
    "clause_count": len(clauses),
    "csv_count": len(csv_rows),
    "new_laws_H014_H100": sum(x["序号"] >= 14 for x in laws),
    "new_clauses_H014_H100": sum(per_law[x["标题"]] for x in laws if x["序号"] >= 14),
    "all_new_laws_have_3_clauses": all(per_law[x["标题"]] == 3 for x in laws if x["序号"] >= 14),
    "source_txt_files_for_H001_H100": sum(source_counts.values()),
    "status_counts": status_counts,
    "level_counts": level_counts,
    "source_domains": domains,
    "known_local_reprint_exception": "H-011使用地方转载PDF；其余新增按国家官方原文保存" if "edu.sh.gov.cn" in domains else "",
    "errors": errors,
    "warnings": warnings,
}
OUT.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps(report, ensure_ascii=False, indent=2))
if errors:
    raise SystemExit(1)
