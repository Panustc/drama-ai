# drama-ai：真人剧 AI 预测与数据工程

> 用 Claude Code + Python 构建的真人短剧盈利预测系统与生产资料库自动化刷新 pipeline。

## 项目亮点

| 维度 | 内容 |
|---|---|
| **业务闭环** | 数据采集 → 特征工程 → 机器学习模型 → 版权费建议 → 审批报告 |
| **ML 模型** | XGBoost 四区间混合收入预测 + GBM 毛利预测 + 渠道分层模型，804 条真实项目数据 |
| **性能指标** | 收入 MAE = 59.8 万，盈亏准确率 92.3%，渠道加权 MAE = 32.9 万 |
| **多 Skill 协同** | drama-prediction 预测 + refresh_drama_data 数据刷新，完整覆盖训练→预测→审批流程 |
| **Agent 工程化** | 全程使用 Claude Code 开发，含 Agent 开发 SOP、虚构项目验证实战经验 |
| **MCP 集成** | refresh_drama_data 通过 MCP 协议接入风神 Datawind API，实现 BI 数据自动拉取 |

## Skill 1：drama-prediction — 真人剧盈亏预测

预测给定项目的收入、毛利、盈亏情况，并给出版权费建议。

```
drama-prediction/
├── prediction_system/         # 完整预测系统（含预训练模型）
│   ├── models/
│   │   ├── revenue_margin.py  # 收入 + 毛利预测（XGBoost + GradientBoosting）
│   │   ├── channel.py         # 8 渠道分层分配
│   │   ├── strategy.py         # 三档策略调度器
│   │   ├── copyright_advisor.py # 版权费盈亏平衡分析
│   │   └── full_system.py     # 端到端编排器
│   ├── trained/               # 预训练模型（可直接加载）
│   └── data/                  # 训练数据（804 条 × 42 列）
├── SKILL.md                   # Skill 入口
└── README.md                  # 详细技术文档
```

三档策略：

| 策略 | 演员组合等级 | 其他人员等级 | 适用场景 |
|---|---|---|---|
| 保守 | B | B | 全新班底、风险厌恶 |
| **中性** ⭐ | **A** | **B** | 标准评估（盈亏准确率 92.3%）|
| 乐观 | S | A | 精选班底、风险偏好 |

## Skill 2：refresh_drama_data — 生产资料库刷新

从观阅、Gaia、飞书、风神四个数据源自动采集数据，合并为 42 列标准训练集 Excel。

```
refresh_drama_data/
├── refresh_main.py   # 7步 ETL（观阅→飞书→Gaia→风神 MCP→合并导出）
├── mcp_client.py    # 风神 MCP 客户端（JSON-RPC 2.0，10并发）
├── SKILL.md
└── README.md
```

## 快速开始

```bash
# 预测系统依赖
cd drama-prediction/prediction_system
pip install -r requirements.txt
python run_example.py   # 0.1秒加载预训练模型，无需重新训练

# 数据刷新
cd refresh_drama_data
python refresh_main.py all   # 执行全部7步
python refresh_main.py merge # 仅合并已有数据
```

## 模型性能

| 模型 | MAE | R² | 说明 |
|---|---|---|---|
| 收入预测（四区间 XGBoost） | **59.8 万** | 0.80 | 26 特征，含演员/导演/编剧历史 |
| 毛利预测（GradientBoosting） | **12.4 万** | 0.90 | 17 特征 |
| 盈亏判断 | — | 92.3% 准确率 | 10 折交叉验证 |
| 端到端渠道加权 | **32.9 万** | — | 全渠道加权平均 |

## 项目结构

```
drama-ai/
├── README.md
├── CLAUDE.md          # Claude Code 开发规范
├── .gitignore
├── LICENSE            # MIT
├── drama-prediction/  # Skill 1：盈亏预测
└── refresh_drama_data/ # Skill 2：资料库刷新
```

## License

MIT License
