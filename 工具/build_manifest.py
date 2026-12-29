#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""根据国家官方目录和已核实页面生成本轮追加清单；不写知识库。"""
from pathlib import Path
import json

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / "工作文件"
TODAY = "2026-12-29"


def load(name):
    return json.loads((WORK / name).read_text(encoding="utf-8"))


def meta_for(title):
    if "幼儿园" in title or "学前" in title:
        return "各类幼儿园及学前教育机构（含民办）", "学前教育、幼儿园、规范办园"
    if "校外" in title or "培训" in title:
        return "校外培训机构及相关学校", "校外培训、准入、收费、监管"
    if "中外合作" in title or "涉外办学" in title:
        return "中外合作办学机构、项目及相关学校", "中外合作办学、审批、招生、收费、监管"
    if "营利性民办学校名称" in title:
        return "营利性民办学校及营利性民办培训机构", "名称登记、分类管理、法人登记"
    if "民间非营利组织会计" in title:
        return "民间非营利组织（含符合条件的非营利性民办学校）", "非营利性、会计、财务、资产"
    if "教师" in title:
        return "各级各类学校及其他教育机构的教师（含民办学校教师）", "教师、资格、权利义务、待遇"
    if "高等" in title or "高校" in title or "学位" in title or "学术" in title or "辅导员" in title:
        return "高等学校及相关主体（含民办高校）", "高等教育、学校治理、教育教学、监督"
    if "职业" in title:
        return "职业学校和职业培训机构（含民办）", "职业教育、民办学校、教师、学生"
    if "中小学" in title or "小学" in title or "义务教育" in title or "未成年人" in title or "校车" in title:
        return "中小学校、幼儿园及相关教育机构（含民办）", "基础教育、学生保护、安全、规范办学"
    return "各级各类学校和教育机构（含民办学校）", "学校治理、教育教学、师生权益、监督"

records = []
law_catalog = {r["title"]: r for r in load("教育部教育法律目录.json")}
law_meta = {
    "中华人民共和国教育法": ("1995年通过，2021年第三次修正", "2021-04-29", "1995-09-01"),
    "中华人民共和国高等教育法": ("1998年通过，2018年第二次修正", "2018-12-29", "1999-01-01"),
    "中华人民共和国职业教育法": ("主席令第一一二号（2022年修订）", "2022-04-20", "2022-05-01"),
    "中华人民共和国义务教育法": ("1986年通过，2018年第二次修正", "2018-12-29", "2006-09-01"),
    "中华人民共和国学前教育法": ("2024年11月8日通过", "2024-11-08", "2025-06-01"),
    "中华人民共和国教师法": ("1993年通过，2009年修正", "2009-08-27", "1994-01-01"),
    "中华人民共和国学位法": ("主席令第二十二号", "2024-04-26", "2025-01-01"),
    "中华人民共和国国家通用语言文字法": ("2000年通过，2025年修订", "2025-12-27", "2026-01-01"),
}
for title, (doc_no, pub, effective) in law_meta.items():
    applies, tags = meta_for(title)
    records.append({"title": title, "url": law_catalog[title]["url"], "issuer": "全国人民代表大会常务委员会", "doc_no": doc_no, "pub_date": pub, "effective": effective, "level": "法律", "status": "现行有效", "applies": applies, "tags": tags, "notes": "教育部教育法律目录现行文本；国家法律法规数据库来源。"})
records.append({"title": "中华人民共和国未成年人保护法", "url": "https://www.mca.gov.cn/n2445/n2575/n2576/c1662004999980004490/content.html", "issuer": "全国人民代表大会常务委员会", "doc_no": "1991年通过，2024年修正", "pub_date": "2024-04-26", "effective": "2021-06-01", "level": "法律", "status": "现行有效", "applies": "学校、幼儿园及未成年人相关主体（含民办学校）", "tags": "未成年人、学校保护、学生权益、安全", "notes": "民政部公布的2024年修正现行文本；2020年修订文本自2021年6月1日起施行，2024年修正。"})

admin_titles = ["学校体育工作条例", "残疾人教育条例", "教育督导条例", "校车安全管理条例", "教师资格条例", "学校卫生工作条例", "幼儿园管理条例", "普通高等学校设置暂行条例", "高等教育管理职责暂行规定"]
admin_catalog = {r["title"]: r for r in load("教育行政法规目录.json")}
for title in admin_titles:
    applies, tags = meta_for(title)
    records.append({"title": title, "url": admin_catalog[title]["url"], "issuer": "国务院", "doc_no": "", "pub_date": "", "effective": "", "level": "行政法规", "status": "现行有效", "applies": applies, "tags": tags, "notes": "教育部教育行政法规目录现行文本。"})

rule_titles = [
    "校外培训行政处罚暂行办法", "中小学法治副校长聘任与管理办法", "未成年人学校保护规定", "中小学教育惩戒规则（试行）",
    "新时代高等学校思想政治理论课教师队伍建设规定", "学校食品安全与营养健康管理规定", "教育统计管理规定",
    "普通高等学校辅导员队伍建设规定", "学校招收和培养国际学生管理办法", "普通高等学校学生管理规定",
    "高等学校预防与处理学术不端行为办法", "幼儿园工作规程", "普通高等学校理事会规程（试行）",
    "普通高等学校招生违规行为处理暂行办法", "高等学校学术委员会规程", "学位论文作假行为处理办法",
    "学校教职工代表大会规定", "高等学校章程制定暂行办法", "高等学校信息公开办法", "高等学校消防安全管理规定",
    "高等学校档案管理办法", "中小学幼儿园安全管理办法", "学校艺术教育工作规程", "学生伤害事故处理办法",
    "《教师资格条例》实施办法", "中小学校长培训规定", "中小学教师继续教育规定", "高等学校知识产权保护管理规定",
    "特殊教育学校暂行规程", "小学管理规程", "高等学校实验室工作规程", "普通高等学校教育评估暂行规定"
]
rule_catalog = {r["title"]: r for r in load("教育部现行规章目录.json")}
for title in rule_titles:
    applies, tags = meta_for(title)
    issuer = "教育部"
    if title == "学校食品安全与营养健康管理规定": issuer = "教育部、国家市场监督管理总局、国家卫生健康委员会"
    if title == "中小学幼儿园安全管理办法": issuer = "教育部等十部门"
    if title == "学校招收和培养国际学生管理办法": issuer = "教育部、外交部、公安部"
    if title == "高等学校消防安全管理规定": issuer = "教育部、公安部"
    if title == "高等学校档案管理办法": issuer = "教育部、国家档案局"
    records.append({"title": title, "url": rule_catalog[title]["url"], "issuer": issuer, "doc_no": "", "pub_date": "", "effective": "", "level": "部门规章", "status": "现行有效", "applies": applies, "tags": tags, "notes": "教育部现行有效49部规章目录在列。"})

policies = [
    {"title": "工商总局 教育部关于营利性民办学校名称登记管理有关工作的通知", "url": "http://www.moe.gov.cn/jyb_xxgk/moe_1777/moe_1779/201709/t20170901_312956.html", "issuer": "工商总局、教育部", "doc_no": "工商企注字〔2017〕156号", "pub_date": "2017-08-31", "effective": "2017-09-01", "level": "部门规范性文件", "status": "现行有效", "targets": ["二、", "七、", "八、"]},
    {"title": "中共中央办公厅 国务院办公厅印发《关于深化新时代教育督导体制机制改革的意见》", "url": "http://www.moe.gov.cn/jyb_xxgk/moe_1777/moe_1778/202002/t20200219_422406.html", "issuer": "中共中央办公厅、国务院办公厅", "doc_no": "未标注", "pub_date": "2020-02-19", "effective": "2020-02-19", "level": "政策文件（中央文件）", "status": "现行有效", "targets": ["（八）", "（九）", "（十八）"]},
    {"title": "中共中央 国务院印发《教育强国建设规划纲要（2024—2035年）》", "url": "http://www.moe.gov.cn/jyb_xxgk/moe_1777/moe_1778/202501/t20250119_1176193.html", "issuer": "中共中央、国务院", "doc_no": "未标注", "pub_date": "2025-01-19", "effective": "2025-01-19", "level": "政策文件（中央文件）", "status": "现行有效", "targets": []},
    {"title": "教育部关于开展中小学幼儿园校（园）长任期结束综合督导评估工作的意见", "url": "http://www.moe.gov.cn/srcsite/A11/s7057/202201/t20220124_596061.html", "issuer": "教育部", "doc_no": "教督〔2021〕3号", "pub_date": "2021-12-27", "effective": "2021-12-27", "level": "部门规范性文件", "status": "现行有效", "targets": ["（一）督导评估对象", "（二）督导评估重点", "（四）严格工作要求"]},
    {"title": "教育部关于印发《幼儿园督导评估办法》的通知", "url": "https://hudong.moe.gov.cn/srcsite/A11/s6500/202402/t20240201_1113827.html", "issuer": "教育部", "doc_no": "教督〔2023〕5号", "pub_date": "2023-12-29", "effective": "2024-01-29", "level": "部门规范性文件", "status": "现行有效", "targets": ["第四条", "第十条", "第十七条"]},
    {"title": "中共中央 国务院关于学前教育深化改革规范发展的若干意见", "url": "https://www.gov.cn/gongbao/content/2018/content_5343737.htm", "issuer": "中共中央、国务院", "doc_no": "未标注", "pub_date": "2018-11-07", "effective": "2018-11-07", "level": "政策文件（中央文件）", "status": "现行有效", "targets": []},
    {"title": "国务院办公厅关于规范校外培训机构发展的意见", "url": "https://www.gov.cn/zhengce/zhengceku/2018-08/22/content_5315668.htm", "issuer": "国务院办公厅", "doc_no": "国办发〔2018〕80号", "pub_date": "2018-08-06", "effective": "2018-08-06", "level": "政策文件（国务院规范性文件）", "status": "现行有效", "targets": ["（五）", "（六）", "（十五）"]},
    {"title": "中共中央办公厅 国务院办公厅印发《关于进一步减轻义务教育阶段学生作业负担和校外培训负担的意见》", "url": "https://www.gov.cn/zhengce/2021-07/24/content_5627132.htm", "issuer": "中共中央办公厅、国务院办公厅", "doc_no": "未标注", "pub_date": "2021-07-24", "effective": "2021-07-24", "level": "政策文件（中央文件）", "status": "现行有效", "targets": []},
    {"title": "教育部等十三部门关于规范面向中小学生的非学科类校外培训的意见", "url": "http://www.moe.gov.cn/srcsite/A29/202212/t20221229_1036959.html", "issuer": "教育部等十三部门", "doc_no": "教监管〔2022〕4号", "pub_date": "2022-12-28", "effective": "2022-12-28", "level": "部门规范性文件", "status": "现行有效", "targets": ["8.", "10.", "11."]},
    {"title": "财政部关于印发《民间非营利组织会计制度》的通知", "url": "https://kjs.mof.gov.cn/zhengcefabu/202501/t20250103_3951055.htm", "issuer": "财政部", "doc_no": "财会〔2024〕25号", "pub_date": "2024-12-20", "effective": "2026-01-01", "level": "部门规范性文件", "status": "现行有效", "targets": [], "attachment_text": "民间非营利组织会计制度.pdf"},
    {"title": "教育部关于进一步规范中外合作办学秩序的通知", "url": "https://jsj.moe.gov.cn/n2/1/1/272.shtml", "issuer": "教育部", "doc_no": "教外综〔2007〕14号", "pub_date": "2007-04-06", "effective": "2007-04-06", "level": "部门规范性文件", "status": "待核实", "targets": ["二、", "三、", "六、"]},
    {"title": "教育部关于做好中外合作办学机构和项目复核工作的通知", "url": "https://jsj.moe.gov.cn/n2/1/1/64.shtml", "issuer": "教育部", "doc_no": "未标注", "pub_date": "2004-08-12", "effective": "2004-08-12", "level": "政策文件（部门文件）", "status": "历史专项文件（效力待核）", "targets": ["二、", "三、", "四、"]},
    {"title": "教育部办公厅关于开展中外合作办学评估工作的通知", "url": "http://www.moe.gov.cn/srcsite/A20/moe_862/200907/t20090715_77977.html", "issuer": "教育部办公厅", "doc_no": "教外厅〔2009〕1号", "pub_date": "2009-07-15", "effective": "2009-07-15", "level": "部门规范性文件", "status": "待核实", "targets": []},
    {"title": "关于进一步做好申请举办实施本科以上高等学历教育的中外合作办学项目形式审查和实质内容初审工作的通知", "url": "https://hudong.moe.gov.cn/srcsite/A20/moe_862/200908/t20090810_77976.html", "issuer": "教育部国际合作与交流司", "doc_no": "教外司综〔2009〕1083号", "pub_date": "2009-08-10", "effective": "2009-08-10", "level": "政策文件（部门文件）", "status": "待核实", "targets": ["二、", "三、", "四、"]},
    {"title": "教育部办公厅关于加强涉外办学规范管理的通知", "url": "http://www.moe.gov.cn/srcsite/A20/moe_861/201203/t20120329_133915.html", "issuer": "教育部办公厅", "doc_no": "教外厅〔2012〕2号", "pub_date": "2012-03-29", "effective": "2012-03-29", "level": "部门规范性文件", "status": "待核实", "targets": ["二、", "三、", "五、"]},
]
for row in policies:
    applies, tags = meta_for(row["title"])
    row.update({"applies": applies, "tags": tags, "notes": "国家部门官方原文；政策文件未提供统一效力字段，状态按本轮目录与专项核验记录。"})
    records.append(row)

for index, row in enumerate(records, 14):
    row["id"] = f"H-{index:03d}"
    row["task"] = "N01" if row["level"] == "法律" else "N02" if row["level"] == "行政法规" else "N03" if row["level"] == "部门规章" else "N04"
    row["registered"] = TODAY

out = WORK / "国家层面新增清单.json"
out.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")
print(f"count={len(records)}")
print(f"ids={records[0]['id']}..{records[-1]['id']}")
print(f"output={out}")
