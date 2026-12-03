#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""BP 锻造师总闸：一份稿子，一次跑完。

它做的事就是把四个纯规则脚本按"该跑哪些"串起来，不新增判据：

  bp_audit.py        表格/占比/跨表/正文打架/预算对账/主题/战略/现金股权  → 硬伤
  provenance_check.py 四标签、86 题缺号（只在答案稿上跑）                → 硬伤
  lint_text.py       语言层 14 条                                        → 建议
  finance_check.py   6 类财务校验（需另给 --finance json）                → 硬伤

用法：
  python check_all.py 稿子.docx
  python check_all.py 稿子.docx --md 审计报告.md --json audit.json
  python check_all.py answer-sheet.md --partial
  python check_all.py 稿子.docx --finance 财务.json

退出码：0 全过 / 1 有硬错误 / 2 输入没读全（例如 docx 解析失败）
纯标准库，不联网、不依赖模型。
"""

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))

TAG = {
    "audit": "A 硬伤审计",
    "provenance": "P 来源标签",
    "lint": "L 语言层",
    "finance": "F 财务校验",
}


def run(script, args):
    """跑一个子脚本，返回 (exit_code, 输出文本)。"""
    exe = [sys.executable or "python", os.path.join(HERE, script)] + args
    try:
        p = subprocess.run(exe, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                           timeout=120)
    except subprocess.TimeoutExpired:
        return 2, "（超时 120s，可能是稿子过大）"
    out = p.stdout.decode("utf-8", "replace").strip()
    return p.returncode, out


def docx_text(path):
    """从 docx 抽纯文本，只给语言层用（硬伤审计仍交给 bp_audit.py 自己解析）。"""
    with zipfile.ZipFile(path) as z:
        xml = z.read("word/document.xml").decode("utf-8", "replace")
    xml = xml.replace("</w:p>", "\n")
    parts = re.findall(r"<w:t(?:\s[^>]*)?>(.*?)</w:t>", xml, re.S)
    text = "".join(parts)
    # 段落边界：重新按段落切，避免全部糊成一行
    chunks = re.split(r"\n", xml)
    out = []
    for ch in chunks:
        seg = "".join(re.findall(r"<w:t(?:\s[^>]*)?>(.*?)</w:t>", ch, re.S))
        if seg.strip():
            out.append(seg)
    return "\n\n".join(out) if out else text


def looks_like_answer_sheet(text):
    """答案稿的机械特征：成批的 Qxx 题号（允许 Markdown 标题前缀）。"""
    heads = re.findall(r"(?m)^[^\w]{0,6}Q(\d{1,2})\b", text)
    return len(set(heads)) >= 20


def main():
    ap = argparse.ArgumentParser(description="BP 锻造师总闸：审计 + 来源 + 语言（+ 财务）")
    ap.add_argument("file", help="稿子：.docx / .md / .txt")
    ap.add_argument("--finance", default=None, help="财务数据 .json（交给 finance_check.py）")
    ap.add_argument("--partial", action="store_true", help="答案稿没写完也查（缺号降级为提示）")
    ap.add_argument("--json", dest="json_out", default=None, help="汇总结果写 json")
    ap.add_argument("--md", dest="md_out", default=None, help="汇总结果写 markdown")
    args = ap.parse_args()

    if not os.path.exists(args.file):
        print("找不到文件：%s" % args.file)
        return 2

    ext = os.path.splitext(args.file)[1].lower()
    steps = []
    text = None

    # 0) 取纯文本（语言层与答案稿识别需要）
    if ext == ".docx":
        try:
            text = docx_text(args.file)
        except Exception as e:  # noqa: BLE001
            print("docx 解析失败：%s" % e)
            return 2
    else:
        with open(args.file, "r", encoding="utf-8", errors="replace") as f:
            text = f.read()

    tmpdir = tempfile.mkdtemp(prefix="bpforge_")

    # 1) 硬伤审计（docx / md / txt 都支持）
    code, out = run("bp_audit.py", [args.file])
    steps.append(("audit", code, out))

    # 2) 来源标签（只有答案稿才跑：普通 BP 没有 Qxx 结构，跑了只会制造噪音）
    if looks_like_answer_sheet(text):
        extra = ["--partial"] if args.partial else []
        code, out = run("provenance_check.py", [args.file] + extra)
        steps.append(("provenance", code, out))
    else:
        steps.append(("provenance", None, "跳过：未检出 Qxx 答案稿结构（普通成稿不跑来源扫描）"))

    # 3) 语言层（喂纯文本临时文件）
    tpath = os.path.join(tmpdir, "text.txt")
    with open(tpath, "w", encoding="utf-8") as f:
        f.write(text)
    code, out = run("lint_text.py", [tpath])
    steps.append(("lint", code, out))

    # 4) 财务校验（可选）
    if args.finance:
        code, out = run("finance_check.py", [args.finance])
        steps.append(("finance", code, out))

    # 汇总
    hard = [s for s in steps if s[1] == 1]
    partial = [s for s in steps if s[1] == 2]
    overall = 1 if hard else (2 if partial else 0)

    summary = []
    summary.append("# BP 锻造师总闸报告")
    summary.append("")
    summary.append("- 稿件：`%s`" % os.path.basename(args.file))
    summary.append("- 结论：**%s**" % ("有硬错误，先改红项" if overall == 1
                                     else ("没读全，结果不可信" if overall == 2 else "通过，可以出片")))
    summary.append("")
    summary.append("| 环节 | 结果 | 说明 |")
    summary.append("|---|---|---|")
    for key, code, _ in steps:
        label = TAG[key]
        if code is None:
            res = "⏭ 跳过"
        elif code == 0:
            res = "✅ 通过"
        elif code == 1:
            res = "❌ 有硬错误"
        else:
            res = "⚠ 未读全"
        note = "见下方明细" if code in (0, 1) else (
            "普通成稿不跑来源扫描" if code is None else "解析失败/超时")
        summary.append("| %s | %s | %s |" % (label, res, note))
    summary.append("")

    for key, code, out in steps:
        summary.append("## %s" % TAG[key])
        summary.append("")
        summary.append("```")
        summary.append(out if out else "（无输出）")
        summary.append("```")
        summary.append("")

    md = "\n".join(summary)
    print(md)

    if args.json_out:
        data = {"file": args.file, "overall_exit": overall,
                "steps": [{"step": k, "exit": c, "output": o} for k, c, o in steps]}
        with open(args.json_out, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
        print("\n[json] %s" % args.json_out)

    if args.md_out:
        with open(args.md_out, "w", encoding="utf-8") as f:
            f.write(md)
        print("[md] %s" % args.md_out)

    return overall


if __name__ == "__main__":
    sys.exit(main())
