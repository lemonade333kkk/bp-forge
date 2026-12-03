# -*- coding: utf-8 -*-
"""bp_audit.py 回归测试：三个用例，期望结果写死在下面。

  python tests/run_tests.py

1. good.docx  —— 合计对、占比 100%、正文一致、预算够  → 期望 exit 0，无 A/B
2. bad.docx   —— 合计差 5、占比 90%、正文差 0.01、预算不够 → 期望 exit 1，命中 A/B/D/E
3. 真稿（可选）—— 传入任意真实 BP 路径，期望有输出且不崩溃
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
AUDIT = os.path.join(ROOT, "scripts", "bp_audit.py")


def run(path):
    p = subprocess.run([sys.executable, AUDIT, path],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    return p.returncode, (p.stdout or "") + (p.stderr or "")


def main():
    subprocess.run([sys.executable, os.path.join(HERE, "make_cases.py")],
                   check=True, capture_output=True)
    good = os.path.join(HERE, "cases", "good.docx")
    bad = os.path.join(HERE, "cases", "bad.docx")

    cases = [
        ("good.docx", good, 0, ["风险（会被评委当场问倒）：0 条"], ["[A 表", "[B 表", "[D ", "[H "]),
        ("bad.docx", bad, 1, ["[A 表1]", "[B 表2]", "[E 对账]", "[D 舍入不一致"], []),
    ]
    ok = 0
    for name, path, want_exit, must, must_not in cases:
        code, out = run(path)
        fails = []
        if code != want_exit:
            fails.append(f"exit={code}，期望 {want_exit}")
        for m in must:
            if m not in out:
                fails.append(f"缺少预期命中：{m}")
        for m in must_not:
            if m in out:
                fails.append(f"出现不应有的：{m}")
        if fails:
            print(f"[FAIL] {name}")
            for f in fails:
                print("       " + f)
            print(out)
        else:
            print(f"[PASS] {name}（exit={code}）")
            ok += 1

    if len(sys.argv) > 1:
        real = sys.argv[1]
        code, out = run(real)
        if "稿件审计" in out and "结论" in out:
            print(f"[PASS] 真稿 {os.path.basename(real)}（exit={code}，HIGH {out.count('[E 对账]')} 条对账问题）")
            ok += 1
        else:
            print(f"[FAIL] 真稿解析异常\n{out[:800]}")

    total = 2 + (1 if len(sys.argv) > 1 else 0)
    print(f"\n结果：{ok}/{total} 通过")
    sys.exit(0 if ok == total else 1)


if __name__ == "__main__":
    main()
