# -*- coding: utf-8 -*-
"""生成两个已知答案的 docx 用例，用于回归测试 bp_audit.py。

  python tests/make_cases.py            # 在 tests/cases/ 下生成两个 docx
  good.docx：合计正确、占比 100%、正文与表格一致 → 期望 exit 0
  bad.docx ：合计少 10、占比 90%、正文与表格差 0.01 → 期望 exit 1 且命中 A/B/D

不依赖 python-docx，直接拼最小 OOXML。
"""
import os
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "cases")

CT = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>
<Default Extension="xml" ContentType="application/xml"/>
<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>
</Types>"""

RELS = """<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>
</Relationships>"""


def para(text):
    return f"<w:p><w:r><w:t xml:space=\"preserve\">{text}</w:t></w:r></w:p>"


def table(rows):
    body = []
    for row in rows:
        cells = "".join(
            f"<w:tc><w:tcPr><w:tcW w:w=\"2000\" w:type=\"dxa\"/></w:tcPr>"
            f"<w:p><w:r><w:t xml:space=\"preserve\">{c}</w:t></w:r></w:p></w:tc>"
            for c in row)
        body.append(f"<w:tr>{cells}</w:tr>")
    return "<w:tbl>" + "".join(body) + "</w:tbl>"


def doc(body_xml):
    return ("""<?xml version="1.0" encoding="UTF-8" standalone="yes"?>
<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
<w:body>""" + body_xml + """</w:body></w:document>""")


def write(path, body_xml):
    os.makedirs(OUT, exist_ok=True)
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", CT)
        z.writestr("_rels/.rels", RELS)
        z.writestr("word/document.xml", doc(body_xml))
    return path


def build(good=True):
    # 表1：合计行=2027 列（个人 20 + 团队 10 = 30）。坏例写 25。
    total_rev = "30" if good else "25"
    # 表2：占比列两项应各 60/40 相加 100%。坏例 60/30。
    pct_mkt = "40.00%" if good else "30.00%"
    pct_total = "100.00%" if good else "90.00%"
    # 正文 vs 表1 的 2029 列（营业收入合计 30）。坏例差 0.01。
    text_val = "30.00" if good else "30.01"
    # 市场/渠道预算：峰值 12000 户 × CAC 160 元 = 192 万元。好例 200 够，坏例 110 不够。
    budget = "200" if good else "110"

    body = []
    body.append(para("测试用商业计划书"))
    body.append(para("一、收入测算"))
    body.append(table([
        ["收入与利润（万元）", "2027年", "2028年", "2029年"],
        ["个人订阅收入", "20", "60", "20"],
        ["团队订阅收入", "10", "20", "10"],
        ["营业收入合计", "30", "80", "30"],
        ["付费个人账户", "500", "3500", "12000"],
        ["合计", total_rev, "", ""],
    ]))
    body.append(para("二、资金投向"))
    body.append(table([
        ["资金投向", "金额（万元）", "占比"],
        ["研发", "30", "60.00%"],
        ["市场", "20", pct_mkt],
        ["合计", "50", pct_total],
    ]))
    body.append(para(f"2029年营业收入合计为{text_val}万元。"))
    body.append(para(f"CAC 为 160 元，峰值年付费账户 12000 个，市场预算 {budget} 万元。"))
    body.append(para("我们选择差异化，做不了成本领先，因为研发是固定大头。"))
    body.append(para("现金流预测表见附表，期末现金余额 200 万元；创始人持股 62%，期权池 8%。"))
    body.append(para("合规、伦理、授权、许可、隐私均有安排。"))
    body.append(para("来源：教育部公报、统计局公报，均已核验；引用日期 2026-11。"))
    body.append(para("团队、组织、岗位、职责齐全。里程碑、时间表、阶段齐备。"))
    body.append(para("风险、应对、止损、退出门槛均已写明。"))
    body.append(para("融资、募集、退出、并购、估值均有说明。"))
    body.append(para("护城河、壁垒、稀缺、不可模仿均已论证。"))
    body.append(para("客单价、定价、年费、订阅、单价均有。LTV、回本、单位经济均有。"))
    body.append(para("竞品、竞争、替代均有。获客、渠道、推广、转化均有。"))
    body.append(para("时机、周期、政策、趋势、演进均有。收入、成本、费用、利润均有。"))
    body.append(para("交付、流程、功能、闭环均有。解决、痛点、场景、一句话均有。"))
    body.append(para("试点、访谈、原型、PoC、验证均有。付费人、买单、决策、采购、PI 均有。"))
    body.append(para("TAM、SAM、SOM、市场规模、容量均有。"))
    return "".join(body)


if __name__ == "__main__":
    p1 = write(os.path.join(OUT, "good.docx"), build(True))
    p2 = write(os.path.join(OUT, "bad.docx"), build(False))
    print(p1)
    print(p2)
