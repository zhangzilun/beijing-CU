from pathlib import Path
import json

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "工作文件"
raw = (ROOT / "法规知识库" / "data.js").read_text(encoding="utf-8")
data = json.loads(raw[raw.index("{"):raw.rindex("}") + 1])
titles = {x["标题"] for x in data["LAWS"]}

def clean(title):
    return title.replace("中华人民共和国", "").replace("《", "").replace("》", "").replace("（2018年修订）", "").strip()

def covered(title):
    if title in titles:
        return True
    target = clean(title)
    return any(clean(x) == target for x in titles)

result = {}
for key, filename in [("rules", "教育部现行规章目录.json"), ("admin", "教育行政法规目录.json"), ("laws", "教育部教育法律目录.json")]:
    catalog = json.loads((WORK / filename).read_text(encoding="utf-8"))
    included = [x for x in catalog if covered(x["title"])]
    unmatched = [x for x in catalog if not covered(x["title"])]
    result[key] = {"catalog_total": len(catalog), "included_count": len(included), "included": included, "unmatched": unmatched}
(WORK / "官方目录题名差集.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
for key, value in result.items():
    print(key, value["catalog_total"], value["included_count"])
    for row in value["unmatched"]:
        print(row["catalog_order"], row["title"])
