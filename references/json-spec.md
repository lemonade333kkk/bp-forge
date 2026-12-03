# 结构化输出规范（BP Doctor JSON）

用途：让体检结论能被下游复用——接 PPT 结构、路演稿、批量对比、长期追踪。
默认仍在对话内给报告，只有在用户要"文件/JSON/接后续工具"时才生成。

---

## 顶层结构

```json
{
  "meta": {},
  "score": {},
  "verdicts": [],
  "finance": {},
  "language": {},
  "askFive": [],
  "roadmap": []
}
```

### meta

```json
{
  "slug": "yuanqi-forest-campus",
  "name_zh": "元气森林校园渠道方案",
  "name_en": "Genki Forest Campus Channel Plan",
  "industry_zh": "快消 / 饮料",
  "stage": "early",
  "reader": "contest",
  "version": "v1.0",
  "publishDate": "2026-12-02",
  "sourceDoc": { "file": "BP_final.docx", "pages": 24 }
}
```

- `stage`：`early | growth | scale`（用于 G1 阶段匹配）
- `reader`：`investor | contest | government | partner`（用于 A7 读者适配）
- `slug`：kebab-case，用于文件名与后续引用

### score

```json
{
  "total": 71,
  "grade": "B",
  "dimensions": { "logic": 74, "finance": 52, "market": 68, "expression": 82, "compliance": 76 },
  "counts": { "S1": 6, "S2": 9, "S3": 11 }
}
```

`total` 不加权平均，**S1 直接封顶**：S1 ≥ 6 → 不超过 75；S1 ≥ 10 → 不超过 60。
等级：A ≥ 85 / B 70-84 / C 55-69 / D < 55。

### verdicts（核心）

```json
{
  "id": "C7",
  "chapter": "strategy",
  "criterion": "护城河真伪：三模式判定",
  "verdict": "FAIL",
  "severity": "S1",
  "evidence": {
    "quote": "我们的核心优势是团队深耕行业十年",
    "location": "第 9 页 / 竞争分析 / 第 2 段"
  },
  "why": "判据要求回答'对手复制要多久、多少钱'；'深耕十年'是资历不是壁垒",
  "fix": "补'对手复制需 18 个月 + 3000 万'，或改称'先发窗口期 + 抢跑动作'",
  "risk": "评委最常追问的一条"
}
```

四条硬规则：

1. `quote` **原文照抄，一字不改**——它是回写批注的锚点。
2. `location` **到段落级**（页 / 章节 / 段号）。
3. `fix` **≤ 60 字**，只给方向，不给整段重写。
4. `why` **必须含判据原文或算式**，不能只写"不专业"。

`verdict` 三值：`PASS | FAIL | NA`。`NA` 表示缺数据无法判断，会进 `askFive`/追问清单。

### finance

```json
{
  "model": {
    "revenueFormula": "门店数 × 单店月销 × 客单价 × 12",
    "assumptions": [
      { "name": "单店月销", "value": 8000, "source": "未提供", "verdict": "NA" }
    ]
  },
  "checks": [
    {
      "check": "三表勾稽",
      "verdict": "FAIL",
      "expected": "净利润 120 + 折旧 10 − 应收 5 − 存货 3 ≈ 122",
      "actual": 480,
      "gap": 358,
      "note": "未计提营运资金，差额无解释"
    }
  ],
  "unitEconomics": { "cac": 200, "ltv": 319, "ratio": 1.6, "paybackMonths": 38, "verdict": "FAIL" },
  "valuation": { "preMoney": 19500, "raise": 500, "dilution": 2.5, "verdict": "FAIL" },
  "growth": { "revenueGrowth": 3.0, "nwcToRevenue": 0.25, "cashChange": -80, "financingInflow": 500, "verdict": "PASS" },
  "sensitivity": {
    "scenarios": [
      { "assumption": "客单价", "baseOutcome": 120, "stressedOutcome": -15 },
      { "assumption": "获客成本", "baseOutcome": 120, "stressedOutcome": 45 }
    ],
    "verdict": "WARN"
  }
}
```

`checks` 顺序固定：`三表勾稽` / `比率区间` / `单位经济` / `稀释比例` / `增长-现金流` / `敏感性`。

脚本输入字段见 `examples/sample-finance.json`：`growth` 节点除 `revenue_growth` 外，须提供 `nwc_to_revenue` 与 `cash_change`（或 `financing_inflow`）才能判定通过；`sensitivity.scenarios` 为多假设数组，旧的单对 `assumption` / `base_outcome` / `stressed_outcome` 字段兼容但只算 1 个假设。

### language

```json
{
  "enabled": false,
  "stats": { "chars": 8420, "sentences": 168, "avgSentenceLen": 50.1, "dashCount": 11, "boldCount": 14, "bannedHits": 23 },
  "scans": [
    { "id": "L2", "rule": "破折号 ≤ 4", "hits": 11, "verdict": "FAIL", "samples": ["第3段：护城河在表面上是渠道——在本质上是补贴"] }
  ]
}
```

`enabled` 默认 `false`。语言层默认关闭，这条不能破。

### askFive

```json
[
  { "q": "谁付钱", "answer": "未明确", "verdict": "NA", "why": "全文没有出现付费方角色" }
]
```

### roadmap（改稿优先级）

```json
[
  { "priority": 1, "item": "补三表勾稽", "chapter": "finance", "effort": "半天" },
  { "priority": 2, "item": "重写护城河段", "chapter": "strategy", "effort": "1 小时" }
]
```

排序原则：S1 先修，且优先修"改动成本低、收益高"的。

---

## 命名与语言规范

- 有通行中文名必须用（"英伟达"不写 NVIDIA）；**没有官方中文名就保留英文原名，严禁自行音译**。
- 中文字段一律用中文全角标点，不混半角。
- 生成 JSON 时：中文字段内的引用用全角弯引号 `“”`，**禁止用 `\"` 转义**；英文字段内的引用用单引号 `'...'`。这是实战里最容易导致解析失败、无限重试的坑。
