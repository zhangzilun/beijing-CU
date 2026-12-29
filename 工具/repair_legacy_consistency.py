from pathlib import Path
from urllib.parse import urlparse
import csv
import json
import shutil

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "法规知识库" / "data.js"
CSV = ROOT / "方案_双源交叉" / "03_命中登记.csv"
DATA_BACKUP = ROOT / "法规知识库" / "data_备份_20261229_最终校验修复前.js"
CSV_BACKUP = ROOT / "方案_双源交叉" / "03_命中登记_备份_20261229_最终校验修复前.csv"

raw = DATA.read_text(encoding="utf-8")
data = json.loads(raw[raw.index("{"):raw.rindex("}") + 1])
laws = data["LAWS"]
clauses = data["CLAUSES"]
assert len(laws) == 100 and len(clauses) == 331
law5 = next(x for x in laws if x["序号"] == 5)
assert law5["文号"] == "教育部令第26号（2015年修正）"
changed_clauses = []
for clause in clauses:
    if clause["所属文件"] == law5["标题"]:
        if clause["文件文号"] != law5["文号"] or clause["原文链接"] != law5["原文链接"]:
            changed_clauses.append(clause["卡号"])
        clause["文件文号"] = law5["文号"]
        clause["原文链接"] = law5["原文链接"]
assert changed_clauses == ["C-25", "C-26", "C-27", "C-28", "C-29"], changed_clauses

if not DATA_BACKUP.exists():
    shutil.copy2(DATA, DATA_BACKUP)
DATA.write_text("window.KB_DATA = " + json.dumps(data, ensure_ascii=False, indent=2) + ";\n", encoding="utf-8")

with CSV.open("r", encoding="utf-8-sig", newline="") as f:
    reader = csv.DictReader(f)
    fields = reader.fieldnames
    rows = list(reader)
assert len(rows) == 100
by_id = {f"H-{x['序号']:03d}": x for x in laws}
changed_csv = []
for row in rows:
    law = by_id[row["登记号"]]
    before = dict(row)
    row["法规全称"] = law["标题"]
    row["文号"] = law["文号"]
    row["发布日期"] = law["发布日期"]
    row["施行日期"] = law["生效日期"]
    row["原文URL"] = law["原文链接"]
    row["来源域名"] = urlparse(law["原文链接"]).netloc
    if row != before:
        changed_csv.append(row["登记号"])
if not CSV_BACKUP.exists():
    shutil.copy2(CSV, CSV_BACKUP)
with CSV.open("w", encoding="utf-8-sig", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=fields)
    writer.writeheader()
    writer.writerows(rows)
print(json.dumps({"changed_clauses": changed_clauses, "changed_csv": changed_csv}, ensure_ascii=False, indent=2))
