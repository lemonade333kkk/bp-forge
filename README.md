# BP Forge · BP 锻造师

**一句话想法 → 一份能被追问的商业计划书；已有稿 → 一份能落地的批注。**

一个技能干完三件事：**造 · 查 · 改**。不写一份、再换另一个技能查、再回来改——那套流程中间会掉东西。这里是一个文件夹，一条闭环。

## 为什么是一个而不是两个

| 分工 | 只做"造"的工具 | 只做"查"的工具 | 这里的做法 |
|---|---|---|---|
| 起稿 | 从零生成，数字来源不明 | 不负责 | 31 题只问创始人 + 25 题自己查算 |
| 体检 | 基本没有 | 37 条判据 + 财务 + 语言 | 同一套判据，内置，S4 自动跑 |
| 闭环 | 交付即结束 | 报完红项就停 | 红项回装成可粘贴文案，重跑到 `exit=0` |
| 数字 | 无法核对 | 能查但不改 | 四标签 + 脚本卡口，改完再生效 |

核心差异只有一句：**别的工具帮你把话说圆，这个帮你把数说清，并且改完还能自己验一遍。**

## 四条链路

```
M1 造  只有想法
  S0 素材表（31 题，5 轮，约 40 分钟，每轮给回执）
   ↓
  S1 自答（25 题：市场·竞争·品类·财务，我查我算）
   ↓
  S2 86 题答案稿（每题：答 / 标签 / 去向页）→ provenance_check.py
   ↓
  S2.5 理论校验（20 个框架落位 + TQ1–TQ6 六道追问）
   ↓
  S3 17 页骨架（一页一个论点，一页一个数，待验证挂角标）
   ↓
  S4 自检 → check_all.py 跑到 exit=0 → 12 处最可能被问倒的地方

M0 查  已有稿（docx/md/txt）
  结构解析 → 脚本先跑 → 37 条判据 → 6 类财务 →（按需）语言层
  → 四段式报告：原文引用 + 判据/算式 + 怎么改 + 风险，最多 12 条

M2 改  报告出来了
  只改红项 → 给"原句 → 新句"可粘贴文案 → 重跑脚本 → 改了什么/复跑结果对照表

M3 讲  要上台/要出片
  3 分钟六段逐字稿（含 90/60 秒压缩）+ 17 页骨架（含 10 页/6 页换算）
```

## 数字四标签

| 标签 | 必须带 | 含义 |
|---|---|---|
| `【实测】` | 样本 + 时间 + 口径 | 你自己系统/合同/后台里的数 |
| `【外部】` | 机构 + 年份 | 公开资料；超 18 个月降级为 `【外部·过期】` |
| `【推算】` | 算式或两个以上除数 | 你自己算的，可复算 |
| `【待验证】` | 验证方式 + 截止时间 | 现在没有，但知道怎么拿（**这是加分项，不是减分项**） |

`provenance_check.py` 会揪出：无标签数字、待验证不完整、外部缺年份、86 题缺号。**有一项不过，不许出片。**

## 五个脚本，不是摆设

| 脚本 | 查什么 | 退出码 |
|---|---|---|
| `scripts/check_all.py` | **总闸**：把下面几件按需串起来，一份稿子一次跑完 | 0 / 1 / 2 |
| `scripts/bp_audit.py` | 8 类硬伤：表格合计、占比列、跨表冲突、正文与表格打架（含 0.01 舍入）、CAC×付费账户 vs 市场预算、20 主题覆盖、战略唯一性、现金与股权 | 0 通过 / 1 有 HIGH |
| `scripts/provenance_check.py` | 答案稿来源标签、待验证完整性、86 题缺号（`--partial` 支持写一半就查） | 0 / 1 |
| `scripts/lint_text.py` | 语言层 14 条（空转句、套话、极端词、相对时间…） | 0 / 1 |
| `scripts/finance_check.py` | 6 类财务校验（收入拆解、毛利、盈亏平衡、单位经济、跑道） | 0 / 1 |

```powershell
# 一份稿子全查（推荐入口）
python .\scripts\check_all.py 你的BP.docx --md 审计报告.md

# 有财务数据一起查
python .\scripts\check_all.py 你的BP.docx --finance 财务.json

# 自造答案稿：写一半就想知道行不行
python .\scripts\provenance_check.py .\answer-sheet.md --partial

# 单独审一份成稿
python .\scripts\bp_audit.py 你的BP.docx --md 审计报告.md --json audit.json
```

五个脚本都是**纯规则 + 标准库**：同样的输入必然得到同样的输出，不依赖模型心情，报的每条都附数字、能手工复核。

## 回归测试

```powershell
python .\tests\run_tests.py                     # 只跑内置用例（good/bad 两个最小 docx）
python .\tests\run_tests.py 你的真稿.docx        # 顺带把真稿一起回归
```

期望：`good.docx` exit=0、`bad.docx` exit=1 且命中 A/B/D/E、真稿结论与手工核对一致。**改脚本一个字符都要跑一遍。**

## 目录结构

```
bp-forge/
├── SKILL.md                     主文件：四条铁律、M0–M3 四种模式、report 格式、checklist
├── README.md                    本文件
├── references/
│   ├── intake-form.md           31 题必答（问法/好答案/坏答案/答不上的后果）
│   ├── question-bank.md         86 题总表（题号 → 类型 → 去向页）
│   ├── auto-research.md         25 题自答（三层漏斗 + 竞争/品类/财务公式）
│   ├── provenance.md            四标签规则 + 答案稿模板 + 禁用写法
│   ├── theory-map.md            20 个管理学框架落位表（含"什么时候别用"）+ TQ1–TQ6
│   ├── rulebook.md              37 条判据（判定/反例/改法/严重度/执行者）
│   ├── finance-checks.md        6 类财务校验 + 行业基准区间表
│   ├── language-guide.md        语言层 14 条扫描 + 中英禁用词表
│   ├── interview.md             五种致命追问 + 10 问访谈稿
│   ├── json-spec.md             结构化输出 schema
│   ├── deck.md                  17 页骨架 + 附加页 + 三种长度换算 + 讲稿映射
│   └── pitch-script.md          3 分钟六段逐字稿 + 六个必答题 + 压缩法
├── scripts/
│   ├── check_all.py             总闸
│   ├── bp_audit.py              8 类硬伤审计器
│   ├── provenance_check.py      四标签扫描器
│   ├── lint_text.py             语言层扫描器
│   └── finance_check.py         财务一致性校验器
├── examples/
│   ├── sample-answer-sheet.md   86 题示范稿（虚构示范，只抄结构不抄数字）
│   ├── demo-report.md           完整体检报告示例（对齐输出格式）
│   ├── sample-bp.txt            语言扫描试跑素材
│   └── sample-finance.json      财务校验试跑素材
└── tests/
    ├── make_cases.py            生成 good/bad 两个最小 docx 用例
    └── run_tests.py             回归测试
```

## 怎么装

**方式零：从 GitHub 拿**

仓库：<https://github.com/lemonade333kkk/bp-forge>

```powershell
curl.exe -L -o bp-forge.zip https://github.com/lemonade333kkk/bp-forge/archive/refs/heads/main.zip
# 或
git clone https://github.com/lemonade333kkk/bp-forge.git
```

**方式一：装进豆包（本机）**

```
C:\Users\<你的用户名>\Doubao\skills\bp-forge
```

重开对话后说"帮我写一份 BP""看看这份稿子行不行"或"用 bp-forge"，技能被唤起。

**方式二：装进 Claude Code**

```powershell
Copy-Item -Recurse .\bp-forge "$env:USERPROFILE\.claude\skills\bp-forge"
```

**方式三：发给别人**

压缩成 zip，对方解压到自己的 skills 目录。**Skill 就是一个文件夹 + 一个 SKILL.md，没有依赖、没有安装程序。**

## 从旧版迁移

如果你之前装过 `bp-doctor`（只查）或旧版 `bp-forge`（只造），这个版本已经把两边合进来了：

- 原 `bp-doctor` 的 37 条判据、6 类财务校验、14 条语言扫描、四段式报告、3 分钟路演稿、18 页骨架 → 全部并入（骨架统一成 17 页 + 附加页，页码稳定以便答案稿映射）
- 原 `bp-forge` 的 31 题、86 题、四标签、17 页、theory-map → 原样保留
- 两个脚本目录合并到 `scripts/`，新增 `check_all.py` 总闸
- **装这一个就够，`bp-doctor` 可以卸掉**；`bp-doctor` 仓库保留作为历史版本入口，README 已指向这里

## 边界

- 只做中国大陆比赛/融资类 BP，不做法律意见、不做投资建议。
- 不做版式设计（美化交给 PPT 工具），只给结构与每页论点。
- 行业基准区间是区间不是定论；用户行业特殊时以用户口径为准，但必须标出来。
- 31 题里答不上来的，一律标 `【待验证】`，**绝不代替创始人编答案**。
- 脚本只能查"自洽"，查不出"这一步商业逻辑本身是否成立"——那要靠判据和追问，也就是人的判断。
