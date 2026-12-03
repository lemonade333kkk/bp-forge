# BP Forge · BP 锻造师

**一句话想法 → 一份能被追问的商业计划书。**

不问 AI 答不出的问题，也不替 AI 编它不知道的数。31 件事只能问创始人，25 件事我查我算，30 件选答留白——最后合成 86 题答案稿 + 17 页 BP，每个数字都带来源标签。

## 三种做法，差在哪

| | 一句话生成 BP | 86 题问卷型 | BP Forge |
|---|---|---|---|
| 问题从哪来 | AI 自己编 | 固定问卷，答完就算 | 31 题只问创始人 + 25 题自答 |
| 数字可信度 | 无法核对 | 无来源标注 | **每个数字四标签，脚本卡口** |
| 编造空间 | 大 | 大（填不满就编） | **小（没答案只能写"待验证 + 怎么验证"）** |
| 产出 | 一段漂亮文字 | 答案稿 + PPT | 答案稿 + PPT + 12 处风险点 + 可交体检 |

核心差异就一句：**别的工具帮你把话说圆，这个工具帮你把数说清。**

## 流程

```
S0 素材表（31 题，分 5 轮问，约 40 分钟）
   ↓ 每轮给回执："现在能量化的是这些，还缺这些"
S1 自答（25 题：市场·竞争·品类·财务，我查我算）
   ↓
S2 汇总 86 题答案稿（每题：答 / 标签 / 去向页）
   ↓ python scripts/provenance_check.py → 必须 0 硬错误
S3 出 17 页 PPT（一页一个论点，一页一个数，待验证挂角标）
   ↓
S4 交检（12 处最可能被问倒的地方 + 交给 bp-doctor 跑 37 条判据）
```

## 数字四标签

| 标签 | 必须带 | 含义 |
|---|---|---|
| `【实测】` | 样本 + 时间 + 口径 | 你自己系统/合同/后台里的数 |
| `【外部】` | 机构 + 年份 | 公开资料；超 18 个月降级为 `【外部·过期】` |
| `【推算】` | 算式或两个以上除数 | 你自己算的，可复算 |
| `【待验证】` | 验证方式 + 截止时间 | 现在没有，但知道怎么拿（**这是加分项，不是减分项**） |

`provenance_check.py` 会揪出：无标签数字、待验证不完整、外部缺年份、86 题缺号。**有一项不过，不许出片。**

## 目录结构

```
bp-forge/
├── SKILL.md                      主文件：四条铁律、S0–S4 流程、交付 checklist
├── README.md                     本文件
├── references/
│   ├── intake-form.md            31 题必答（问法/好答案/坏答案/答不上的后果）
│   ├── question-bank.md          86 题总表（题号 → 类型 → 去向页）
│   ├── auto-research.md          25 题自答（三层漏斗 + 竞争/品类/财务公式）
│   ├── provenance.md             四标签规则 + 答案稿模板 + 禁用写法
│   ├── deck-17.md                17 页骨架 + 三种长度换算
│   └── theory-map.md             20 个管理学框架落位表（含"什么时候别用"）
├── scripts/
│   ├── provenance_check.py       答案稿来源扫描器（--partial 支持写一半就查）
│   └── bp_audit.py               已有稿八类硬伤审计器（--json / --md）
├── examples/
│   └── sample-answer-sheet.md    完整 86 题示范稿（虚构示范，只抄结构不抄数字）
└── tests/
    ├── make_cases.py             生成 good/bad 两个最小 docx 用例
    └── run_tests.py              回归测试（3/3）
```

## 怎么装

**方式零：从 GitHub 拿**

仓库：<https://github.com/lemonade333kkk/bp-forge>

```powershell
# 直接下载整包
curl.exe -L -o bp-forge.zip https://github.com/lemonade333kkk/bp-forge/archive/refs/heads/main.zip
# 或 git clone
git clone https://github.com/lemonade333kkk/bp-forge.git
```

拉下来就是一个文件夹，丢进任意支持 Skill 的 agent 的 skills 目录即可。**方式一：装进豆包（本机）**

```
C:\Users\<你的用户名>\Doubao\skills\bp-forge
```

重开对话后说"帮我写一份 BP"或"用 bp-forge"，技能被唤起。

**方式二：装进 Claude Code**

```powershell
# 把文件夹复制到 Claude 的 skills 目录
Copy-Item -Recurse .\bp-forge "$env:USERPROFILE\.claude\skills\bp-forge"
```

**方式三：发给别人**

压缩成 zip，对方解压到自己的 skills 目录即可。**Skill 就是一个文件夹 + 一个 SKILL.md，没有依赖、没有安装程序。**

## 两个脚本，不是摆设

| 脚本 | 用在哪 | 查什么 |
|---|---|---|
| `scripts/bp_audit.py` | **已有稿**（.docx/.txt/.md） | 8 类硬伤：表格合计、占比列、跨表冲突、正文与表格打架、CAC 与预算对账、20 主题覆盖、战略唯一性、现金与股权 |
| `scripts/provenance_check.py` | **自造稿**（86 题答案稿） | 无标签数字、待验证不完整、外部缺年份、缺号 |

```powershell
# 审一份别人的/自己的成稿（可直接出 Markdown 报告）
python .\scripts\bp_audit.py 你的BP.docx --md 审计报告.md

# 审自己按 86 题写的答案稿
python .\scripts\provenance_check.py .\answer-sheet.md
```

两个脚本都是**纯规则 + 标准库**：同样的输入必然得到同样的输出，不依赖模型心情。报的每一条都附了数字，能手工复核。

## 试跑

```powershell
# 用示范稿验证来源扫描器（应输出"可以出片"，退出码 0）
python .\scripts\provenance_check.py .\examples\sample-answer-sheet.md

# 用任意成稿验证审计器（有 HIGH 时退出码 1）
python .\scripts\bp_audit.py 任意BP.docx
```

## 和 bp-doctor 一起用

- `bp-forge`：从零**造**一份稿
- [`bp-doctor`](https://github.com/lemonade333kkk/bp-doctor)：拿现成稿**查**37 条判据
- 串联：`bp-forge` 出 `answer-sheet.md` + `deck.md` → 交给 `bp-doctor` 体检 → 回改装掉红项

别人只有"写"，你多了"查"和"改"。

两件可以单独装：只想查稿就只装 bp-doctor；想从零造就装这个。要写完立刻自查，两个都装。

## 边界

- 只做中国大陆比赛/融资类 BP，不做法律意见、不做投资建议。
- 不做版式设计（美化交给 PPT 工具），只给结构与每页论点。
- 行业基准区间是区间不是定论；用户行业特殊时以用户口径为准，但必须标出来。
- 31 题里答不上来的，一律标 `【待验证】`，**绝不代替创始人编答案**。
