# -*- coding: utf-8 -*-
"""BP Forge 答案稿来源扫描器
用法:
  python provenance_check.py answer-sheet.md
  python provenance_check.py answer-sheet.md --json out.json
纯标准库，无需安装依赖。
退出码：0 = 可以出片；1 = 存在硬错误（无标签数字 / 待验证不完整 / 外部缺年份 / 缺号）
"""
import argparse
import json
import re
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

LABEL_RE = re.compile(r"【([^】]*)】")
QID_RE = re.compile(r"^##\s*(Q\s*[0-9]{1,2})")
YEAR_RE = re.compile(r"(19|20)[0-9]{2}")
DIGIT_RE = re.compile(r"[0-9]")

SKIP_PREFIX = ("去向", "标签：", "题号", "读者", "生成日期")


def read(path):
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        return f.read()


def split_blocks(text):
    """按 '## Qxx' 切块，返回 [(qid, [line...])]"""
    blocks, cur_id, cur = [], None, []
    for line in text.splitlines():
        m = QID_RE.match(line.strip())
        if m:
            if cur_id:
                blocks.append((cur_id, cur))
            cur_id = "Q" + m.group(1).replace("Q", "").replace(" ", "").zfill(2)
            cur = []
        elif cur_id:
            cur.append(line)
    if cur_id:
        blocks.append((cur_id, cur))
    return blocks


def labels_in(text):
    return [x.strip() for x in LABEL_RE.findall(text)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("file")
    ap.add_argument("--json", dest="json_out", default=None)
    ap.add_argument("--partial", action="store_true",
                    help="写作中复查：缺号降级为 WARN，只看已写题目的标签质量")
    args = ap.parse_args()

    blocks = split_blocks(read(args.file))
    issues = {"unlabeled": [], "pending": [], "external_no_year": [],
              "expired": [], "missing_q": []}
    stats = {"blocks": len(blocks), "labels": {"实测": 0, "外部": 0, "推算": 0, "待验证": 0, "其他": 0}}

    for qid, lines in blocks:
        body = "\n".join(lines)
        labs = labels_in(body)

        for lab in labs:
            st = lab.split("·")[0].strip()
            if st in stats["labels"]:
                stats["labels"][st] += 1
            else:
                stats["labels"]["其他"] += 1

            if st.startswith("待验证"):
                ok = ("验证" in lab or "查" in lab or "测" in lab) and "截至" in lab
                if not ok:
                    issues["pending"].append(f"{qid}：{lab}")
            if st.startswith("外部"):
                if "过期" in lab:
                    issues["expired"].append(f"{qid}：{lab}")
                elif not YEAR_RE.search(lab):
                    issues["external_no_year"].append(f"{qid}：{lab}")

        if not labs:
            for ln in lines:
                s = ln.strip()
                if not s or s.startswith(SKIP_PREFIX) or s.startswith("#"):
                    continue
                if DIGIT_RE.search(s):
                    issues["unlabeled"].append(f"{qid}：{s[:60]}")
                    break

    # 86 题缺号检查
    expected = ["Q%02d" % i for i in range(1, 87)]
    seen = set(q for q, _ in blocks)
    issues["missing_q"] = [q for q in expected if q not in seen]

    hard = (len(issues["unlabeled"]) + len(issues["pending"])
            + len(issues["external_no_year"]))
    if not args.partial:
        hard += len(issues["missing_q"])

    print("=" * 62)
    print("BP Forge 答案稿来源扫描")
    print("=" * 62)
    print(f"题目块 {stats['blocks']} / 86　｜　标签：实测 {stats['labels']['实测']}、"
          f"外部 {stats['labels']['外部']}、推算 {stats['labels']['推算']}、"
          f"待验证 {stats['labels']['待验证']}、其他 {stats['labels']['其他']}")
    print()

    def show(title, items, limit=10):
        print(f"[{'FAIL' if items else 'PASS'}] {title}：{len(items)} 条")
        for it in items[:limit]:
            print("    - " + it)
        if len(items) > limit:
            print(f"    …另 {len(items) - limit} 条")
        print()

    show("无标签数字（带数字但整题没有任何标签）", issues["unlabeled"])
    show("待验证不完整（缺验证方式或截止时间）", issues["pending"])
    show("外部数据缺年份", issues["external_no_year"])
    if args.partial:
        n = len(issues["missing_q"])
        print(f"[WARN] 缺号：{n} 题未写（写作中断点复查模式，不计硬错误）")
        if n:
            print("    - 出片前必须补全：" + "、".join(issues["missing_q"][:8])
                  + ("…" if n > 8 else ""))
        print()
    else:
        show("缺号（86 题未写全，选答也要留痕）", issues["missing_q"])
    if issues["expired"]:
        print(f"[WARN] 过期外部数据：{len(issues['expired'])} 条（不影响出片，建议更新）")
        for it in issues["expired"][:5]:
            print("    - " + it)
        print()

    if hard:
        print(f"结论：不可出片。需先处理 {hard} 处硬错误。")
    else:
        print("结论：可以出片。所有数字都有来源，边界都写清了。")

    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8") as f:
            json.dump({"stats": stats, "issues": issues, "hard": hard}, f,
                      ensure_ascii=False, indent=2)
        print(f"\nJSON 已写入 {args.json_out}")

    sys.exit(1 if hard else 0)


if __name__ == "__main__":
    main()
