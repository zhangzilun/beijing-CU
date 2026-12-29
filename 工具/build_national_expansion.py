#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""生成国家层面追加文件卡和简明条款卡。默认只预览，--write 才备份并写入。"""
from pathlib import Path
from urllib.parse import urlparse
import csv
import json
import re
import shutil
import sys

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "工作文件"
KB_DIR = ROOT / "法规知识库"
DATA_PATH = KB_DIR / "data.js"
HTML_PATH = KB_DIR / "民办教育法规知识库.html"
CSV_PATH = ROOT / "方案_双源交叉" / "03_命中登记.csv"
TODAY = "2026-12-29"
WRITE = "--write" in sys.argv


def load_data():
    raw = DATA_PATH.read_text(encoding="utf-8")
    match = re.match(r"\s*window\.KB_DATA\s*=\s*(\{.*\})\s*;?\s*$", raw, re.S)
    if not match:
        raise ValueError("data.js 结构无法识别")
    return json.loads(match.group(1))


def clean_segment(text):
    text = text.strip()
    cut_markers = ["\n教育部发布\n", "\n（责任编辑", "\n(责任编辑", "\n网站声明\n", "\n扫一扫在手机打开当前页", "\n【打印", "\n分享到："]
    positions = [text.find(x) for x in cut_markers if text.find(x) > 0]
    if positions:
        text = text[:min(positions)]
    return re.sub(r"[ \t]+", " ", text).strip()


def segments(text, kind):
    patterns = {
        "article": r"(?m)^(第[一二三四五六七八九十百千万零〇]+条)[ \u3000]*",
        "chinese": r"(?m)^([一二三四五六七八九十百]+、[^\n]*)",
        "paren": r"(?m)^(（[一二三四五六七八九十百]+）[^\n]*)",
        "numeric": r"(?m)^(\d{1,2}\.\s*[^\n]*)",
    }
    if kind == "paragraph":
        lines = [x.strip() for x in text.splitlines() if len(x.strip()) >= 25]
        return [{"label": f"通知第{i}段", "text": line, "pos": i} for i, line in enumerate(lines, 1)]
    matches = list(re.finditer(patterns[kind], text))
    result = []
    for i, match in enumerate(matches):
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        body = clean_segment(text[match.start():end])
        if len(body) < 12:
            continue
        label = match.group(1).strip()
        result.append({"label": label, "text": body, "pos": match.start()})
    return result


def choose_format(row, text):
    targets = row.get("targets", [])
    if targets:
        target = targets[0]
        if target.startswith("第") and "条" in target:
            return "article"
        if target.startswith("（"):
            return "paren"
        if re.match(r"^\d", target):
            return "numeric"
        return "chinese"
    article = segments(text, "article")
    if len(article) >= 3:
        return "article"
    candidates = {kind: segments(text, kind) for kind in ["chinese", "paren", "numeric"]}
    def rank(kind):
        rows = candidates[kind]
        direct = sum("民办" in x["text"] or "社会力量" in x["text"] for x in rows)
        return (direct, min(len(rows), 20), len(rows) >= 3)
    best = max(candidates, key=rank)
    return best if len(candidates[best]) >= 3 else "paragraph"


def score(seg, row, scope=False):
    text = seg["text"]
    words = [x for x in re.split(r"[、，,]", row["tags"]) if x] + ["民办", "社会力量", "学校", "学生", "教师", "举办", "设立", "审批", "招生", "收费", "财务", "安全", "监督", "章程", "法人", "应当", "不得"]
    value = sum((4 if w in {"民办", "社会力量"} else 1) for w in words if w in text)
    if scope:
        value += 14
    if 60 <= len(text) <= 700:
        value += 3
    if len(text) > 1800:
        value -= 3
    if "施行" in text and len(text) < 180:
        value -= 12
    return value


def pick_segments(row, text):
    kind = choose_format(row, text)
    pool = segments(text, kind)
    targets = row.get("targets", [])
    chosen = []
    if targets:
        for target in targets:
            target_norm = re.sub(r"\s+", "", target)
            found = next((x for x in pool if re.sub(r"\s+", "", x["text"]).startswith(target_norm)), None)
            if found and found not in chosen:
                chosen.append(found)
    scope = next((x for x in pool if any(k in x["text"] for k in ["适用本", "所称", "是指", "适用范围"]) and x["pos"] < len(text) * 0.55), None)
    direct = [x for x in pool if any(k in x["text"] for k in ["民办", "社会力量", "公民个人依法举办", "其他社会组织及公民个人"])]
    if not chosen and scope:
        chosen.append(scope)
    ranked = sorted(direct if direct else pool, key=lambda x: score(x, row), reverse=True)
    for seg in ranked:
        if len(chosen) >= 3:
            break
        if seg not in chosen:
            chosen.append(seg)
    if len(chosen) < 3:
        for seg in sorted(pool, key=lambda x: score(x, row), reverse=True):
            if len(chosen) >= 3:
                break
            if seg not in chosen:
                chosen.append(seg)
    chosen = sorted(chosen[:3], key=lambda x: x["pos"])
    return kind, chosen, len(pool)


def compact(text, limit=180):
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) <= limit:
        return text
    cut = max(text.rfind("。", 0, limit), text.rfind("；", 0, limit), text.rfind("；", 0, limit))
    return text[:cut + 1] if cut > 50 else text[:limit] + "……"


def explanation(row, seg):
    body = re.sub(r"^(第[一二三四五六七八九十百千万零〇]+条|[一二三四五六七八九十百]+、|（[一二三四五六七八九十百]+）|\d{1,2}\.)\s*", "", seg["text"])
    sentences = [x.strip() for x in re.split(r"(?<=。)|(?<=；)", body) if x.strip()]
    direct = next((x for x in sentences if "民办" in x or "社会力量" in x), None)
    obligation = next((x for x in sentences if any(k in x for k in ["应当", "不得", "可以", "实行", "由", "按照"])), None)
    sentence = direct or obligation or (sentences[0] if sentences else body)
    theme = row["tags"].split("、")[0]
    plain = f"这一条主要处理{theme}相关事项。重点要求是：{compact(sentence, 170)}"
    apply = f"办理{theme}相关事项时，可用这一条核对适用主体、程序和限制；涉及具体数量、时限、审批或收费标准的，以原文及配套文件为准。"
    return plain, apply


rows = json.loads((WORK / "国家层面新增清单_已抓取.json").read_text(encoding="utf-8"))
manual_targets = {
    "H-014": ["第二十六条", "第二十七条", "第五十四条"],
    "H-070": ["（五）", "（六）", "（九）"],
    "H-071": ["13.", "14.", "15."],
}
for row in rows:
    if row["id"] in manual_targets:
        row["targets"] = manual_targets[row["id"]]
data = load_data()
assert len(data["LAWS"]) == 13 and len(data["CLAUSES"]) == 70, "基线不是13份/70条，停止防止重复追加"
assert not set(x["标题"] for x in data["LAWS"]) & {x["title"] for x in rows}, "存在同名文件"

new_laws = []
new_clauses = []
quality = []
clause_no = 71
for row in rows:
    text_path = ROOT / row["text_file"]
    original = text_path.read_text(encoding="utf-8")
    kind, selected, pool_size = pick_segments(row, original)
    clauses_for_summary = []
    for seg in selected:
        normalized_original = re.sub(r"\s+", "", original)
        normalized_excerpt = re.sub(r"\s+", "", seg["text"])
        assert normalized_excerpt in normalized_original, f"原文回查失败：{row['id']} {seg['label']}"
        plain, apply = explanation(row, seg)
        card = {
            "卡号": f"C-{clause_no:02d}", "所属文件": row["title"], "条号": seg["label"],
            "原文摘录": seg["text"], "白话解读": plain, "适用要点": apply,
            "主题标签": row["tags"].split("、"), "状态": row["status"],
            "文件文号": row["doc_no"], "原文链接": row["url"],
        }
        new_clauses.append(card)
        clauses_for_summary.append(seg["label"])
        clause_no += 1
    if "民办" in original or "社会力量" in original:
        direct_status = "直接适用（文本含民办/社会力量条款）"
    else:
        direct_status = "间接适用（通用教育规定）"
    tier = "A" if row["level"] in {"法律", "行政法规"} else "B" if row["level"] == "部门规章" or "中央" in row["level"] or "国务院" in row["level"] else "C"
    verify = "官网原文+教育部现行目录" if row["level"] in {"法律", "行政法规", "部门规章"} else "官网原文"
    effect_basis = "教育部现行目录" if row["level"] in {"法律", "行政法规", "部门规章"} else "官方页面未提供统一效力字段"
    summary = f"{row['issuer']}发布的{row['level']}，适用于{row['applies']}。本轮简拆{'、'.join(clauses_for_summary) if clauses_for_summary else '重点段落'}，用于{row['tags']}等国家层面问题的检索。"
    new_laws.append({
        "序号": int(row["id"].split("-")[1]), "标题": row["title"], "发布机构": row["issuer"], "文号": row["doc_no"],
        "发布日期": row["pub_date"], "生效日期": row["effective"], "效力层级": row["level"], "状态": row["status"],
        "适用地域": "全国", "适用层次": row["applies"], "负责人": "待指定",
        "摘要": summary, "关键条款": "；".join(clauses_for_summary), "主题标签": row["tags"],
        "核对备注": row["notes"] + " 本轮完成国家官方原文单源核对；条款为简明拆分，不替代全文。",
        "原文链接": row["url"], "更新时间": TODAY, "来源类型": row["level"],
        "来源层级": tier, "可信等级": tier, "比对结果": "单源", "核验方式": verify,
        "效力依据": effect_basis, "有效期至": "—",
    })
    quality.append({"id": row["id"], "title": row["title"], "format": kind, "pool_size": pool_size, "selected": [x["label"] for x in selected], "count": len(selected), "lengths": [len(x["text"]) for x in selected], "targets_missing": bool(row.get("targets")) and len(selected) < len(row.get("targets", []))})

# 同步修复两项已确认的旧卡属性。
for law in data["LAWS"]:
    if law["标题"] == "独立学院设置与管理办法":
        law["文号"] = "教育部令第26号（2015年修正）"
        law["原文链接"] = "https://www.moe.gov.cn/jyb_xxgk/xxgk/zhengce/guizhang/202112/t20211206_585052.html"
        law["核对备注"] = "教育部现行有效规章目录明确：2008年教育部令第26号公布，根据2015年11月10日教育部令第38号修正；2026-12-29复核。"
        law["更新时间"] = TODAY
    if law["标题"] == "教育部等八部门关于规范公办学校举办或者参与举办民办义务教育学校的通知":
        law["效力层级"] = "政策文件（部门文件）"
        law["来源类型"] = "政策文件（部门文件）"
        law["效力依据"] = "教育部按部文/政策文件管理；未列入部门规范性文件栏目"
        law["核对备注"] = "2026-12-29按教育部公开栏目属性修正为政策文件（部门文件），具体发布形式仍以原文和最新目录为准。"
        law["更新时间"] = TODAY

assert all(len(x) == 24 for x in new_laws), "新增文件卡不是24字段"
assert all(len(x) == 10 for x in new_clauses), "新增条款卡不是10字段"
assert len({x["标题"] for x in new_laws}) == len(new_laws), "新增文件标题重复"
assert len({x["卡号"] for x in new_clauses}) == len(new_clauses), "新增卡号重复"
(WORK / "新增数据预览.json").write_text(json.dumps({"LAWS": new_laws, "CLAUSES": new_clauses}, ensure_ascii=False, indent=2), encoding="utf-8")
(WORK / "条款拆分质检.json").write_text(json.dumps(quality, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"new_laws={len(new_laws)} new_clauses={len(new_clauses)} total_laws={len(data['LAWS'])+len(new_laws)} total_clauses={len(data['CLAUSES'])+len(new_clauses)}")
print(f"under3={sum(x['count']<3 for x in quality)} targets_missing={sum(x['targets_missing'] for x in quality)}")
for item in quality:
    print(f"{item['id']}\t{item['format']}\t{item['selected']}\t{item['lengths']}")

if not WRITE:
    print("DRY_RUN_ONLY")
    sys.exit(0)

if any(x["count"] < 3 for x in quality):
    raise ValueError("有文件不足3张条款卡，未写入")

backup_data = KB_DIR / "data_备份_20261229_国家级补库前.js"
backup_csv = CSV_PATH.with_name("03_命中登记_备份_20261229_国家级补库前.csv")
backup_html = KB_DIR / "民办教育法规知识库_备份_20261229_国家级补库前.html"
for src, dst in [(DATA_PATH, backup_data), (CSV_PATH, backup_csv), (HTML_PATH, backup_html)]:
    if not dst.exists():
        shutil.copy2(src, dst)

data["LAWS"].extend(new_laws)
data["CLAUSES"].extend(new_clauses)
DATA_PATH.write_text("window.KB_DATA = " + json.dumps(data, ensure_ascii=False, indent=2) + ";\n", encoding="utf-8")

raw_bytes = CSV_PATH.read_bytes()
encoding = "utf-8-sig" if raw_bytes.startswith(b"\xef\xbb\xbf") else "utf-8"
with CSV_PATH.open("r", encoding=encoding, newline="") as handle:
    reader = csv.DictReader(handle)
    old_rows = list(reader)
    fields = reader.fieldnames
assert len(old_rows) == 13, "CSV基线不是13条"
for row in rows:
    old_rows.append({
        "登记号": row["id"], "任务号": row["task"], "法规全称": row["title"], "发文机关": row["issuer"], "文号": row["doc_no"],
        "发布日期": row["pub_date"], "施行日期": row["effective"], "原文URL": row["url"], "来源域名": urlparse(row["url"]).netloc,
        "正文状态": "HTML全文+PDF附件（已保存）" if row.get("attachment_url") else "HTML全文（已保存）",
        "是否规范性文件": "是" if "规范性文件" in row["level"] else "否（" + row["level"] + "）" if row["level"] in {"法律", "行政法规", "部门规章"} else "政策文件",
        "备注": row["notes"] + " 已入库并简拆3条。", "登记日期": TODAY,
    })
with CSV_PATH.open("w", encoding="utf-8-sig", newline="") as handle:
    writer = csv.DictWriter(handle, fieldnames=fields)
    writer.writeheader()
    writer.writerows(old_rows)

html = HTML_PATH.read_text(encoding="utf-8")
html = html.replace('id="cntAll">15</span>', 'id="cntAll">0</span>')
html = html.replace("document.getElementById('tabClauseN').textContent=CLAUSES.length;", "document.getElementById('tabClauseN').textContent=CLAUSES.length;\n  document.getElementById('cntAll').textContent=LAWS.length;")
HTML_PATH.write_text(html, encoding="utf-8")
print("WRITE_COMPLETE")
