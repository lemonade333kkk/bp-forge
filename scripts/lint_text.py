# -*- coding: utf-8 -*-
"""BP Doctor 语言扫描器
用法:
  python lint_text.py <文件>            # 人类可读报告
  python lint_text.py <文件> --json o.json
纯标准库，无需安装依赖。
"""
import argparse
import json
import re
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

BANNED = ["深耕", "赋能", "致力于", "构筑", "彰显", "重塑", "引领", "打造",
          "生态闭环", "全方位", "无缝", "抓手", "闭环", "底层逻辑", "风口",
          "蓝海", "颠覆", "重新定义", "一站式", "多维度", "沉淀", "心智",
          "链路", "颗粒度", "对齐", "打法", "势能", "组合拳", "破局"]

EMPTY_LEADS = ["值得注意的是", "值得警惕", "与此同时", "此外", "综上所述",
               "总而言之", "由此可见", "不难看出", "不可否认", "众所周知"]

EXTREME = ["极为", "极其", "最大", "最核心", "最领先", "第一", "唯一", "首创", "领先"]

REL_TIME = ["今年", "去年", "明年", "近期", "本月", "上个月"]

RE_TURN = re.compile(
    r"不是[^。！？\n]{0,25}而是|不仅仅是[^。！？\n]{0,25}更是|"
    r"并非[^。！？\n]{0,20}而是|不只是[^。！？\n]{0,20}更是"
)
RE_SEG_START = re.compile(r"^(随着|在[^。，]{0,12}背景下|近年来|当今)")
RE_SEG_END = re.compile(r"(这说明|由此可见|可以看出|综上)[。！？]?$")
RE_SENT = re.compile(r"[。！？；\n]")


def read_text(path):
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        return f.read()


def split_paras(text):
    parts = re.split(r"\n\s*\n", text)
    return [p.strip() for p in parts if p.strip()]


def sentences(text):
    return [s.strip() for s in RE_SENT.split(text) if s.strip()]


def ctx(text, m, width=18):
    a = max(0, m.start() - width)
    b = min(len(text), m.end() + width)
    return text[a:b].replace("\n", " ")


def sentence_at(text, pos):
    """取包含 pos 的完整句子（以 RE_SENT 分隔符为界），用于精确判断同句是否有数字。"""
    start = 0
    for sm in RE_SENT.finditer(text):
        if sm.end() <= pos:
            start = sm.end()
        else:
            break
    em = RE_SENT.search(text, pos)
    end = em.start() if em else len(text)
    return text[start:end].strip()


def add(scans, sid, rule, hits, count, samples, limit=3):
    scans.append({
        "id": sid,
        "rule": rule,
        "hits": len(hits),
        "scanned": count,
        "verdict": "FAIL" if hits else "PASS",
        "samples": [s for s in samples[:limit]],
    })


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--json", dest="json_out", default=None)
    args = ap.parse_args()

    text = read_text(args.file)
    paras = split_paras(text)
    sents = sentences(text)
    chars = len(re.sub(r"\s", "", text))

    scans = []

    # L1 转折句式
    hits = list(RE_TURN.finditer(text))
    add(scans, "L1", "转折句式（不是…而是 / 不仅仅是…更是）", hits, len(sents),
        [f"原句：{ctx(text, m, 25)}" for m in hits])

    # L2 破折号
    dash = text.count("——")
    samples = []
    idx = 0
    while len(samples) < 3:
        i = text.find("——", idx)
        if i == -1:
            break
        samples.append("位置：" + text[max(0, i - 20):i + 20].replace("\n", " "))
        idx = i + 2
    dash_hits = [1] * dash if dash > 4 else []
    add(scans, "L2", "破折号（阈值 ≤ 4 次）", dash_hits, chars, samples)

    # L3 空洞导入（段首）
    hits = [p for p in paras if any(p.startswith(w) for w in EMPTY_LEADS)]
    add(scans, "L3", "空洞导入词（段首）", hits, len(paras),
        [f"原句：{h[:40]}" for h in hits])

    # L4 AI 套话
    hits = []
    for w in BANNED:
        if w in text:
            hits.append(w)
    add(scans, "L4", "AI 套话词（须换成具体动作+数字）", hits, len(BANNED),
        ["命中词：" + w for w in hits])

    # L5 极限词无据——按完整句子判断，不再用 ±22 字符窗口近似
    hits = []
    for w in EXTREME:
        for m in re.finditer(re.escape(w), text):
            sent = sentence_at(text, m.start())
            if not re.search(r"\d", sent):
                hits.append(f"{w}（同句无数字）：{sent[:80]}")
    add(scans, "L5", "极限词无数据支撑", hits, len(sents),
        hits[:3])

    # L6 段首非判断
    hits = [p for p in paras if RE_SEG_START.match(p)]
    add(scans, "L6", "段首非判断（随着/近年来/当今开头）", hits, len(paras),
        [f"原句：{h[:40]}" for h in hits])

    # L7 段末总结句
    hits = [p for p in paras if RE_SEG_END.search(p)]
    add(scans, "L7", "段末总结句", hits, len(paras),
        [f"原句：{h[-40:]}" for h in hits])

    # L8 机械排比
    marks = [("首先", 0), ("其次", 1), ("再次", 2), ("最后", 3)]
    found = []
    for word, order in marks:
        pos = text.find(word)
        if pos >= 0:
            found.append((pos, order, word))
    found.sort()
    ordered = []
    for f in found:
        if not ordered or f[1] > ordered[-1][1]:
            ordered.append(f)
    if len(ordered) >= 3:
        add(scans, "L8", "机械排比（首先/其次/再次/最后跨段）", [1], len(paras),
            ["命中：" + "→".join(w for _, _, w in found)])
    else:
        add(scans, "L8", "机械排比（首先/其次/再次/最后跨段）", [], len(paras), [])

    # L9 长句
    long_sents = [s for s in sents if len(s) > 45]
    ratio = round(len(long_sents) / len(sents), 2) if sents else 0
    hits = long_sents if ratio > 0.3 else []
    add(scans, "L9", f"长句（>45字，占比 {ratio}，阈值 0.30）", hits, len(sents),
        [f"原句：{s[:50]}" for s in hits])

    # L10 相对时间
    hits = []
    for w in REL_TIME:
        if w in text:
            hits.append(w)
    add(scans, "L10", "相对时间（须换绝对年份）", hits, len(REL_TIME),
        ["命中词：" + w for w in hits])

    bold = len(re.findall(r"\*\*[^*]+\*\*", text))
    stats = {
        "chars": chars,
        "paragraphs": len(paras),
        "sentences": len(sents),
        "avgSentenceLen": round(sum(len(s) for s in sents) / len(sents), 1) if sents else 0,
        "dashCount": dash,
        "boldCount": bold,
        "bannedHits": sum(1 for w in BANNED if w in text),
    }

    fails = [s for s in scans if s["verdict"] == "FAIL"]
    print("=" * 60)
    print("BP Doctor 语言扫描报告")
    print("=" * 60)
    print(f"字数 {stats['chars']}｜段落 {stats['paragraphs']}｜句子 {stats['sentences']}"
          f"｜平均句长 {stats['avgSentenceLen']}｜破折号 {dash}｜粗体 {bold}")
    print(f"命中 {len(fails)} / 10 条规则\n")

    for s in scans:
        flag = "[FAIL]" if s["verdict"] == "FAIL" else "[PASS]"
        print(f"{flag} [{s['id']}] {s['rule']}")
        if s["hits"]:
            print(f"  扫描：{s['scanned']} 处，命中 {s['hits']}")
            for sm in s["samples"]:
                print(f"    - {sm}")
        else:
            print(f"  扫描：{s['scanned']} 处，0 命中")
        print()

    if fails:
        print("优先处理：" + "、".join(s["id"] for s in fails))
    else:
        print("本轮全部通过。注意：语言层通过不代表逻辑过关。")

    if args.json_out:
        payload = {"stats": stats, "scans": scans}
        with open(args.json_out, "w", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, indent=2)
        print(f"\nJSON 已写入 {args.json_out}")


if __name__ == "__main__":
    main()
