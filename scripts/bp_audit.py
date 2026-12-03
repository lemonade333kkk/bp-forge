# -*- coding: utf-8 -*-
"""BP Forge 稿件审计器（面对任意成稿）

用法:
  python bp_audit.py 你的BP.docx
  python bp_audit.py 你的BP.docx --json report.json
  python bp_audit.py 你的BP.txt --md report.md

能查（纯规则，可复现，不需要模型）：
  A 表格合计自洽     —— 标"合计"的行是否等于上方各行之和
  B 占比列自洽       —— 百分比列是否合计 100%
  C 跨表标签冲突     —— 同一指标在不同表里数值不一致
  D 正文与表格打架   —— 正文"约 209.97 万元" vs 表格 209.96
  E 假设—预算对账    —— CAC × 新增付费数 是否被市场/渠道预算覆盖
  F 主题覆盖         —— 86 题映射成 20 个主题，哪些整块空缺
  G 通用战略唯一性   —— 是否同时宣称成本领先与差异化
  H 现金与股权       —— 有没有现金流表、股权/期权安排

不做的事：不评价文采、不猜结论、不重写。启发式审计，报的每一条都能手工复核。
退出码：0 = 无高风险问题；1 = 有 HIGH；2 = 文件读不出来
"""
import argparse
import html
import json
import os
import re
import sys
import zipfile

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

NUM_RE = re.compile(r"(?<![0-9.])(\d{1,3}(?:,\d{3})+\.?\d*|\d+\.?\d*)")
GRAND = ("合计", "总计", "合 计")
SUB_TOTAL_KW = ("收入", "成本", "费用", "毛利", "期间", "资产", "负债", "权益", "支出", "金额")
COUNT_SUFFIX = ("账户", "账户数", "人数", "数量", "份", "席", "家", "人次", "单量", "杯")
RATIO_KW = ("份额", "占比", "比例", "率", "增速", "增长")


def is_count_label(label):
    """只有"整张表这一行是计数口径"才排除；含份额/占比/率的行不是计数行。
    旧版用 in 匹配，导致"市场份额"被当计数行踢出合计，合计差 0.2 变成误报。"""
    s = re.sub(r"\s", "", label or "")
    if any(k in s for k in RATIO_KW):
        return False
    return s.endswith(COUNT_SUFFIX)
YEAR_IN_TEXT = [(re.compile(r"第三年|2029年|2029"), 2029),
                (re.compile(r"第二年|2028年|2028"), 2028),
                (re.compile(r"第一年|2027年|2027"), 2027)]

# 指标别名：同一个意思的不同写法归到一个标签
ALIAS = {
    "团队订阅收入": ["团队订阅收入", "团队订阅约", "团队收入"],
    "个人订阅收入": ["个人订阅收入", "个人订阅约"],
    "机构合同收入": ["机构合同收入", "机构收入"],
    "营业收入合计": ["营业收入合计", "营业收入约", "收入合计"],
    "服务成本合计": ["服务成本合计", "服务成本"],
    "毛利": ["毛利额", "毛利"],
    "毛利率": ["毛利率"],
    "税前结果": ["税前简化经营结果", "税前经营结果", "简化税前"],
    "付费账户": ["付费个人账户", "付费账户"],
    "CAC": ["CAC", "获客成本"],
    "流失率": ["流失率"],
}


def die(msg):
    print(f"[错误] {msg}")
    sys.exit(2)


def read_docx(path):
    try:
        with zipfile.ZipFile(path) as z:
            xml = z.read("word/document.xml").decode("utf-8", "replace")
    except Exception as e:
        die(f"docx 解析失败：{e}")
    tables = []
    for tbl in re.findall(r"<w:tbl(?:\s[^>]*)?>.*?</w:tbl>", xml, re.S):
        rows = []
        for tr in re.findall(r"<w:tr(?:\s[^>]*)?>.*?</w:tr>", tbl, re.S):
            cells = []
            for tc in re.findall(r"<w:tc(?:\s[^>]*)?>.*?</w:tc>", tr, re.S):
                txt = "".join(re.findall(r"<w:t(?:\s[^>]*)?>(.*?)</w:t>", tc, re.S))
                cells.append(html.unescape(txt).strip())
            if cells:
                rows.append(cells)
        if rows:
            tables.append(rows)
    body = re.sub(r"<w:tbl(?:\s[^>]*)?>.*?</w:tbl>", "\n", xml, flags=re.S)
    body = re.sub(r"</w:p>", "\n", body)
    body = re.sub(r"<w:tab/>", " ", body)
    text = html.unescape(re.sub(r"<[^>]+>", "", body))
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    return "\n".join(lines), lines, tables


def read_plain(path):
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        text = f.read()
    lines = [l.strip() for l in text.splitlines() if l.strip()]
    return text, lines, []


def cell_num(s):
    """单元格 → (数值, 是否百分比)。取不到返回 (None, False)。"""
    s = s.replace(",", "")
    m = re.search(r"(\d+\.?\d*)\s*%", s)
    if m:
        return float(m.group(1)), True
    m = re.search(r"\d+\.?\d*", s)
    if m:
        return float(m.group(0)), False
    return None, False


def year_cols(header):
    """表头行 → {列号: 年份}"""
    out = {}
    for i, h in enumerate(header):
        for y in (2027, 2028, 2029):
            if str(y) in h:
                out[i] = y
    return out


def audit_tables(tables, issues):
    """A/B/C：合计、占比、跨表标签冲突"""
    label_store = {}
    for ti, rows in enumerate(tables, 1):
        head_idx, ycols = None, {}
        for ri, row in enumerate(rows):
            hit = year_cols(row)
            if len(hit) >= 1:
                head_idx, ycols = ri, hit
                break
        header = rows[head_idx] if head_idx is not None else (rows[0] if rows else [])

        # A 总计行自洽（只认"合计/总计"本身，不认"营业收入合计"这类小计）
        for ri, row in enumerate(rows):
            if not row:
                continue
            label = re.sub(r"\s", "", row[0])
            if not any(g == label for g in GRAND):
                continue
            for ci in range(1, len(row)):
                st, pct = cell_num(row[ci])
                if st is None:
                    continue
                acc, n = 0.0, 0
                for r2 in rows[:ri]:
                    if not r2 or len(r2) <= ci:
                        continue
                    if year_cols(r2):          # 表头行
                        continue
                    if re.search(r"20\d\d", r2[ci]):   # 年份被当数字
                        continue
                    if any(k in r2[0] for k in SUB_TOTAL_KW) and "合计" in r2[0]:
                        continue
                    if is_count_label(r2[0]):   # 账户数/份数不参与金额合计
                        continue
                    v, p2 = cell_num(r2[ci])
                    if v is None or p2 != pct:
                        continue
                    acc += v
                    n += 1
                if n >= 2 and abs(acc - st) > 0.05:
                    issues["HIGH"].append(
                        f"[A 表{ti}] 合计行第{ci + 1}列写 {st:g}，上方 {n} 行相加为 {round(acc, 2):g}"
                        f"（差 {round(acc - st, 2):+g}）")

        # B 占比列（按表头锁定"占比/比例/%"列）
        pct_cols = [i for i, h in enumerate(header) if any(k in h for k in ("占比", "比例", "%"))]
        for ci in pct_cols:
            vals = []
            for r in rows:
                if ci >= len(r) or year_cols(r):
                    continue
                if r and any(g == re.sub(r"\s", "", r[0]) for g in GRAND):
                    continue          # 合计行不参与占比合计
                v, p = cell_num(r[ci])
                if v is not None and p:
                    vals.append(v)
            if len(vals) >= 2 and abs(sum(vals) - 100) > 0.5:
                issues["HIGH"].append(
                    f"[B 表{ti}] 占比列合计 {round(sum(vals), 2):g}%，不等于 100%"
                    f"（差 {round(sum(vals) - 100, 2):+g}）")

        # C 跨表同标签冲突
        for row in rows:
            if not row or len(row) < 2 or year_cols(row):
                continue
            label = re.sub(r"\s", "", row[0])
            if len(label) < 2 or label in GRAND or cell_num(row[1])[0] is None:
                continue
            vals = []
            for ci, v in enumerate(row[1:], 1):
                if re.search(r"20\d\d", v):
                    continue
                n, p = cell_num(v)
                if n is not None:
                    vals.append((ycols.get(ci, "?"), n, p))
            if not vals:
                continue
            key = (label, vals[0][2])
            if key in label_store and label_store[key][0] != vals:
                issues["WARN"].append(
                    f"[C 表{label_store[key][1]} vs 表{ti}] 「{label}」两表数值不同："
                    f"{label_store[key][0]} ≠ {vals}")
            label_store.setdefault(key, (vals, ti))


def audit_text_vs_table(text, tables, issues):
    """D 正文数值与表格打架"""
    table_vals = {}
    for rows in tables:
        ycols, head = {}, None
        for row in rows:
            hit = year_cols(row)
            if hit:
                ycols, head = hit, row
                break
        for row in rows:
            if not row or len(row) < 2:
                continue
            label = re.sub(r"\s", "", row[0])
            for ci, v in enumerate(row[1:], 1):
                n, p = cell_num(v)
                if n is not None and ycols.get(ci) and not p:
                    table_vals.setdefault(label, {})[ycols[ci]] = n

    for alias, names in ALIAS.items():
        if alias not in table_vals:
            continue
        for line in text.splitlines():
            names_hit = [nm for nm in names if nm in line]
            if not names_hit:
                continue
            # 「毛利」不得吃「毛利率」
            if alias == "毛利" and "毛利率" in line and not any(
                    k in line for k in ("毛利额", "毛利为", "毛利约", "毛利 ")):
                continue
            year = None
            for pat, y in YEAR_IN_TEXT:
                if pat.search(line):
                    year = y
                    break
            if not year or year not in table_vals[alias]:
                continue
            tv = table_vals[alias][year]
            cands = [float(m.group(1).replace(",", "")) for m in NUM_RE.finditer(line)]
            cands = [c for c in cands if c < 3000]      # 排掉年份
            if not cands or tv == 0:
                continue
            close = min(cands, key=lambda v: abs(v - tv) / abs(tv))
            diff = abs(close - tv)
            if diff > 0.06:
                issues["HIGH"].append(
                    f"[D 正文 vs 表格] {year} 年「{alias}」：正文 {close:g} / 表格 {tv:g}"
                    f"（差 {round(close - tv, 3):+g}）→ {line[:46]}…")
                break
            if diff > 0.004:
                issues["WARN"].append(
                    f"[D 舍入不一致] {year} 年「{alias}」：正文 {close:g} / 表格 {tv:g}"
                    f"（差 {round(close - tv, 3):+g}，同一数两种舍入，评委会翻页对）")
                break


def _table_rows(tables):
    for rows in tables:
        for row in rows:
            yield row


def audit_budget_reconcile(text, tables, issues):
    """E 假设—预算对账：CAC × 新增付费数 vs 市场/渠道预算"""
    # 1) CAC：优先"混合/加权 CAC"（用于预算对账），否则用单渠道 CAC（偏保守）
    cac = None
    for pat in (r"(?:混合|加权|综合)\s*CAC\s*(?:为|约|＝|=|：|:)?\s*(\d{1,5}(?:\.\d+)?)\s*元",
                r"(?:CAC|获客成本)\s*(?:为|约|＝|=|：|:)?\s*(\d{1,5}(?:\.\d+)?)\s*元"):
        m = re.search(pat, text)
        if m:
            cac = float(m.group(1))
            break

    # 2) 付费账户规模：优先取"一行多年"的时间序列（可算三年累计），其次正文"X.X万"
    series = []
    for row in _table_rows(tables):
        if row and ("付费" in row[0] or "账户" in row[0]):
            vals = []
            for c in row[1:]:
                n, p = cell_num(c)
                if n is not None and not p and 10 <= n <= 1e6:
                    vals.append(n)
            if len(vals) >= 2:
                series.append(vals)
    accs = [max(s) for s in series]
    for m in re.finditer(r"(\d+(?:\.\d+)?)\s*万(?:个)?(?:个人)?(?:付费)?账户", text):
        accs.append(float(m.group(1)) * 1e4)
    # 正文里成句列出的账户数（如"期末付费账户 500/3,500/12,000 个"）
    for line in text.splitlines():
        if "付费账户" in line or "付费个人账户" in line:
            for m in NUM_RE.finditer(line):
                v = float(m.group(1).replace(",", ""))
                if 10 <= v <= 1e6:
                    accs.append(v)

    # 3) 市场/渠道预算：先认正文里明确的"预算/费用/投入"，再认表里带"预算"的科目；
    #    表里只写"市场"的是资金投向科目，不是获客预算，不认。
    budget = None
    for pat in (r"(?:市场|渠道|营销|推广)[^0-9。\n]{0,10}(?:预算|费用|投入)[^0-9。\n]{0,8}(\d{2,4})\s*万元",
                r"(?:市场|渠道|营销|推广)(?:预算|费用|投入)[^0-9。\n]{0,8}(\d{2,4})"):
        m = re.search(pat, text)
        if m:
            budget = float(m.group(1))
            break
    if budget is None:
        for row in _table_rows(tables):
            if row and any(k in row[0] for k in ("市场", "渠道", "营销", "推广")) \
                    and any(k in row[0] for k in ("预算", "费用", "投入", "建设", "推广", "验证")):
                for c in row[1:]:
                    n, p = cell_num(c)
                    if n is not None and not p and 10 <= n <= 5000:
                        budget = n
                        break
                if budget is not None:
                    break

    if cac and accs and budget:
        peak = max(accs)
        need_peak = peak * cac / 1e4
        cum = max((sum(s) for s in series), default=peak)
        need_cum = cum * cac / 1e4
        if need_peak - budget > 0:
            issues["HIGH"].append(
                f"[E 对账] 峰值年付费账户 {peak:g} × CAC {cac:g} 元 = {round(need_peak, 1):g} 万元获客成本，"
                f"市场/渠道预算仅 {budget:g} 万元 → 缺口 {round(need_peak - budget, 1):g} 万元；"
                f"若按三年累计新增 {cum:g} 个算则需 {round(need_cum, 1):g} 万元，缺口 {round(need_cum - budget, 1):g} 万元。"
                f"三选一：下调账户数 / 补预算 / 说明 CAC 为何更低")
        else:
            issues["INFO"].append(
                f"[E 对账] CAC×峰值年账户 {round(need_peak, 1):g} 万元 ≤ 预算 {budget:g} 万元，通过")
    else:
        miss = [n for n, v in (("CAC", cac), ("付费账户数", accs), ("市场/渠道预算", budget)) if not v]
        issues["WARN"].append("[E 对账] 缺 " + "、".join(miss) + "，无法对账（任缺一项都是追问点）")


THEMES = [
    ("定义与场景", ["解决", "痛点", "场景", "一句话"]),
    ("交付与流程", ["交付", "流程", "功能", "闭环"]),
    ("最小验证", ["试点", "访谈", "原型", "PoC", "验证"]),
    ("付费人与决策链", ["付费人", "买单", "决策", "采购", "PI"]),
    ("客单价与频次", ["客单", "定价", "年费", "订阅", "单价"]),
    ("单位经济", ["LTV", "CAC", "回本", "毛利", "单位经济"]),
    ("市场规模", ["TAM", "SAM", "SOM", "市场规模", "容量"]),
    ("竞争与替代", ["竞品", "竞争", "替代"]),
    ("护城河", ["护城河", "壁垒", "差异化", "稀缺", "不可模仿"]),
    ("获客与渠道", ["获客", "渠道", "推广", "转化"]),
    ("品类与时机", ["时机", "周期", "政策", "趋势", "演进"]),
    ("三年财务", ["收入", "成本", "费用", "利润"]),
    ("现金流与跑道", ["现金流", "现金", "跑道", "安全垫", "营运资金"]),
    ("团队与组织", ["团队", "组织", "岗位", "职责", "人周"]),
    ("激励与股权", ["股权", "期权", "激励", "分红", "持股"]),
    ("里程碑", ["里程碑", "90天", "时间表", "阶段"]),
    ("风险与应对", ["风险", "应对", "止损", "退出门槛"]),
    ("诉求与退出", ["融资", "募集", "退出", "并购", "估值"]),
    ("合规与伦理", ["合规", "伦理", "授权", "许可", "隐私"]),
    ("数据来源", ["来源", "公报", "统计局", "核验", "引用"]),
]


def audit_themes(text, issues):
    miss = []
    for name, kws in THEMES:
        if not any(k in text for k in kws):
            miss.append(name)
    if miss:
        issues["WARN"].append(f"[F 主题] 整块无痕迹的 {len(miss)} 个主题：" + "、".join(miss))
    else:
        issues["INFO"].append("[F 主题] 20 个主题均有痕迹")


def audit_strategy(text, issues):
    has_cost = "成本领先" in text or "低成本战略" in text
    has_diff = "差异化" in text
    if has_cost and has_diff:
        lim = any(k in text for k in ("做不了成本领先", "不做成本领先", "无法成本领先", "不选成本领先"))
        if not lim:
            issues["WARN"].append(
                "[G 战略] 同时出现「成本领先」与「差异化」，未见二选一的排他表述"
                "（C6 判据要求唯一主战略，答辩必问）")
    elif has_diff and not has_cost:
        issues["WARN"].append(
            "[G 战略] 只写了「差异化」，没写「为什么做不了成本领先」（一句排他理由就能堵住追问）")


def audit_cash_equity(text, issues):
    # 现金流：有表 ≠ 只在正文说"建议编制"
    has_table = any(k in text for k in ("现金流量表", "现金流预测表", "月度现金流表", "现金余额"))
    if not has_table:
        if "建议" in text and "现金流" in text:
            issues["WARN"].append(
                "[H 现金] 正文写了「建议编制现金流预测」，但稿中没有这张表 —— 只建议等于没有，"
                "「钱能撑几个月」仍答不出")
        else:
            issues["WARN"].append(
                "[H 现金] 未见现金流量表或现金余额（只有利润表时，答不出「钱能撑几个月」）")
    else:
        if not re.search(r"现金[^。\n]{0,12}\d+(?:\.\d+)?\s*万元", text):
            issues["WARN"].append("[H 现金] 提到现金流，但没有一个具体的现金余额数字")

    # 股权：有"待定"表述但无持股比例，等于没写
    has_equity_num = bool(re.search(r"(持股|出资|股权|期权池)[^。\n]{0,16}\d+(?:\.\d+)?\s*%", text))
    if not has_equity_num:
        if "股权" in text:
            issues["WARN"].append(
                "[H 股权] 出现「股权」但没有任何持股比例或期权池数字（多为「待确定」表述），"
                "团队页会被追问「凭什么留下」")
        else:
            issues["WARN"].append("[H 股权] 未见股权结构与激励安排")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--json", dest="json_out", default=None)
    ap.add_argument("--md", dest="md_out", default=None)
    args = ap.parse_args()

    if not os.path.exists(args.file):
        die(f"文件不存在：{args.file}")
    ext = os.path.splitext(args.file)[1].lower()
    if ext == ".docx":
        text, lines, tables = read_docx(args.file)
    elif ext in (".txt", ".md", ".csv"):
        text, lines, tables = read_plain(args.file)
    else:
        die(f"暂不支持 {ext}，请先另存为 .docx / .txt / .md")

    issues = {"HIGH": [], "WARN": [], "INFO": []}
    short = len(text) < 300
    if short:
        issues["WARN"].append(f"[门] 全文仅 {len(text)} 字，不像一份完整 BP，以下结论仅供参考")
    audit_tables(tables, issues)
    audit_text_vs_table(text, tables, issues)
    audit_budget_reconcile(text, tables, issues)
    audit_themes(text, issues)
    audit_strategy(text, issues)
    audit_cash_equity(text, issues)

    print("=" * 66)
    print("BP Forge 稿件审计（启发式规则，每条可手工复核）")
    print("=" * 66)
    print(f"文件：{os.path.basename(args.file)}")
    print(f"规模：{len(text)} 字 / {len(lines)} 段 / {len(tables)} 张表")
    print()

    for level, title in (("HIGH", "高风险（会被评委当场问倒）"),
                         ("WARN", "中风险（答得出但要主动补）"),
                         ("INFO", "通过项")):
        items = issues[level]
        print(f"[{level}] {title}：{len(items)} 条")
        for it in items:
            print("    - " + it)
        print()

    if issues["HIGH"]:
        print(f"结论：有 {len(issues['HIGH'])} 处高风险，改完再上台。")
    elif short:
        print("结论：文本过短，无法判定；请给完整 BP。")
    else:
        print("结论：未发现算术或对账级别的硬伤。仍建议人工复核口径。")

    payload = {"file": args.file, "chars": len(text), "paras": len(lines),
               "tables": len(tables), "issues": issues}
    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
        print(f"\nJSON 已写入 {args.json_out}")
    if args.md_out:
        with open(args.md_out, "w", encoding="utf-8") as f:
            f.write(f"# 稿件审计：{os.path.basename(args.file)}\n\n")
            for level in ("HIGH", "WARN", "INFO"):
                f.write(f"## {level}（{len(issues[level])}）\n\n")
                for it in issues[level]:
                    f.write(f"- {it}\n")
                f.write("\n")
        print(f"Markdown 已写入 {args.md_out}")

    sys.exit(1 if issues["HIGH"] else 0)


if __name__ == "__main__":
    main()

