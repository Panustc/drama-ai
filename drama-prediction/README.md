# 真人剧盈亏预测系统

> 真人剧短剧项目盈利预测工具，含收入预测、毛利预测、8渠道收入分配、版权费建议
>
> 模型版本：v2.1（收入+毛利）+ v1.1（渠道分配）
> 训练数据：804条，来自 `refresh_drama_data` Skill（观阅 + Gaia + 飞书 + 风神）

---

## 这个压缩包里有什么

| 文件/目录 | 说明 |
|-----------|------|
| `prediction_system/` | 预测系统核心代码（Python） |
| `SKILL.md` | Claude Code Skill 定义文件 |
| `CHANGELOG.md` | 更新日志 |
| `README.md` | 本文件 |

---

## 一，能做什么

- **预测项目收入**：给定任意短剧项目信息，预测总收入
- **预测项目毛利**：预测毛利及盈亏结果
- **8渠道收入分配**：IAA自投/IAP自投/分销/红果/KOC 等各渠道收入明细
- **版权费合理性判断**：给定版权成本，输出保守/中性/乐观三档建议
- **三档策略对比**：保守（风险厌恶）/中性（标准决策）/乐观（精选班底）

---

## 二，使用条件

### 运行环境

- **操作系统**：Windows / macOS / Linux 均可
- **Python 版本**：3.8 及以上（检查方法：命令行运行 `python --version`）
- **依赖包**：pandas、numpy、scikit-learn、xgboost、openpyxl

> ⚠️ **重要**：解压路径**不能包含中文或特殊字符**（如桌面路径 `C:\Users\用户名\Desktop` 有时会出问题）。建议解压到类似 `D:\drama-prediction\` 这样的纯英文路径。

### 数据局限

- 当前训练数据由 `refresh_drama_data` Skill 生成（数据来源：观阅 + Gaia + 飞书 + 风神）
- 数据截止 2026-04，共 804 条历史项目
- 对 2026-04 之后上线的新项目，预测仅供参考，存在不确定性
- 模型是辅助决策工具，不能替代业务判断

---

## 三，快速开始（5分钟上手）

### Step 1：安装依赖

解压后，进入 `prediction_system` 目录，安装 Python 依赖：

```bash
cd prediction_system
pip install -r requirements.txt
```

### Step 2：运行示例（验证系统正常）

```bash
python run_example.py
```

正常情况下，你会看到三个场景的输出：

```
场景1：端到端预测（中性策略）
场景2：三档策略对比
场景3：版权费建议
示例运行完成
```

> ✅ 示例能跑通，说明整个系统安装成功，无需任何额外配置。

### Step 3：预测自己的项目

修改 `run_example.py` 中的 `PROJECT` 字典，或者新建一个文件：

```python
from models.full_system import ShortDramaPredictionSystem

# 加载模型（已预训练，秒级启动）
system = ShortDramaPredictionSystem.load()

# 你的项目信息
project = {
    '项目名称': '我的项目',
    '版权成本(元)': 350000,      # 整数，单位是"元"，不是"万"
    '集数': 50,
    '剧本质量分': 8.0,
    '演员': '张三,李四',         # 多位演员用英文逗号分隔
    '题材': '女频-打脸',         # 格式："受众-题材"
    '受众': '女频',               # 男频 / 女频 / 世情
    '编剧': '某人',
    '导演': '某人',
    '主编': '某主编',
    '生产团队': 'K',             # 见下方"团队代码对照表"
    '渠道分类': '投流剧',         # 投流剧 / 红果剧 / 拼多多
    '上线月份': '2026-04',        # 格式：YYYY-MM
    'IP改编': '否',               # 是 / 否
    '责编': '未知',
    '时长(分钟)': 90,
}

# 中性策略预测（推荐）
result = system.predict_project(project, strategy='neutral', verbose=True)

# 三档策略对比（一次性看保守/中性/乐观三种结果）
results = system.predict_multiple_strategies(project, verbose=True)
```

---

## 四，三档策略怎么选

| 策略 | 适用场景 |
|------|---------|
| **保守** | 全新班底、历史记录少、风险厌恶 |
| **中性 ⭐（推荐）** | 日常项目评估，模型准确率最高（盈亏准确率 92.3%） |
| **乐观** | 精选班底、历史表现优秀、有信心项目 |

> 💡 三档差距只在"历史查不到对应演员组合"时才显著。如果演员/导演/编剧在历史数据中已有记录，三档结果接近。

---

## 五，团队代码对照表

在代码中填写 `生产团队` 时，使用下方的**英文代码**：

| 英文代码 | 中文名称 | 备注 |
|----------|----------|------|
| `l_skit_group` | L团队 | — |
| `skit_center` | K团队 | — |
| `q_team` | Q团队 | — |
| `star_team` | 星辰工作室 | 归属 Q团队 |
| `q_skit_group` | 惊雷工作室 | 归属 Q团队 |
| `S_team` | S | 注意大写 S |
| `M_team` | M | 注意大写 M |
| `A_team` | A | 注意大写 A |
| `R_team` | R | 注意大写 R |
| `Y_team` | Y | 注意大写 Y |
| `C_team` | C | 2025年后新增团队 |
| `i_team` | i团队 | — |
| `content_center` | 内容中台 | — |
| `import_project_team` | 引入项目 | — |

> ⚠️ 如果填写了数据中没有的新团队代码，模型会标记为 unknown，用默认等级替代，可能影响预测准确性。

---

## 六，模型性能指标

| 模型 | MAE | R² | 说明 |
|------|-----|-----|------|
| 收入预测 | 64.9万 | 0.788 | XGBoost，26特征 |
| IAA自投渠道 | 43.7万 | 0.714 | — |
| IAP自投渠道 | 36.6万 | 0.704 | — |
| 盈亏判断准确率 | — | 92.3% | 10折交叉验证 |
| 渠道分配加权误差 | 32.9万 | — | — |
| 端到端综合误差 | 93万 | — | 误差累积 |

> 💡 MAE = 平均绝对误差，R² = 模型解释力（越接近1越好）

---

## 七，版权费建议逻辑

系统会分析三类版权建议：

| 档位 | 计算方式 | 适用场景 |
|------|---------|---------|
| 保守建议 | 盈亏平衡点 × 0.7 | 留 30% 安全边际 |
| **中性建议 ⭐（推荐）** | **盈亏平衡点 × 0.85** | **日常决策** |
| 激进建议 | 盈亏平衡点 × 1.0 | 刚好盈亏平衡 |

**重要发现**：历史数据显示，版权成本与收入**不是简单的正相关**。20-30万版权区间平均收入反而最高（208.8万），不要盲目追求高版权。

---

## 八，数据输入规范

| 字段 | 必填 | 格式要求 | 示例 |
|------|------|---------|------|
| 项目名称 | ✅ | 任意字符串 | `"我的项目"` |
| 版权成本(元) | ✅ | 整数，单位"元" | `350000`（不是35万）|
| 集数 | ✅ | 正整数 | `50` |
| 演员 | ✅ | 英文逗号分隔多人 | `"张三,李四"` |
| 题材 | ✅ | 格式：`受众-题材` | `"女频-复仇"` |
| 受众 | ✅ | 男频 / 女频 / 世情 | `"女频"` |
| 编剧 | ✅ | 单人姓名 | `"摇摇"` |
| 导演 | ✅ | 单人姓名 | `"谢帅"` |
| 主编 | ✅ | 单人姓名 | `"李富强"` |
| 渠道分类 | ✅ | 投流剧 / 红果剧 / 拼多多 | `"投流剧"` |
| 生产团队 | ✅ | 英文代码 | `"skit_center"` |
| 上线月份 | ✅ | `YYYY-MM` 格式 | `"2026-04"` |
| IP改编 | ✅ | 是 / 否 | `"否"` |
| 剧本质量分 | — | 数字，建议 0-10 | `8.0` |
| 时长(分钟) | — | 正整数 | `90` |
| 责编 | — | 单人姓名 | `"某人"` |

---

## 九，如何用 Claude Code 使用（可选）

如果你的同事已安装 Claude Code，可以直接用对话方式使用：

1. 将本压缩包解压到任意目录
2. 找到解压后的 `SKILL.md` 文件路径
3. 将 `SKILL.md` 复制到 Claude Code 的 skills 目录：
   - Windows：`C:\Users\<用户名>\.claude\skills\drama-prediction\SKILL.md`
   - macOS：`~/.claude/skills/drama-prediction/SKILL.md`
4. 重启 Claude Code
5. 对 AI 说：`"用 drama-prediction 预测 XXX 项目"`，并提供项目信息

> 不使用 Claude Code 的用户，直接用上面的 Python 方式即可，无需关心 Skill 相关内容。

---

## 十，数据从哪里来

本系统的训练数据由 `refresh_drama_data` Skill（真人自制剧生产资料库刷新）生成，从多个数据源自动汇总合并，无需手动导出。

### 完整数据更新流程

```
refresh_drama_data Skill（真人剧资料库刷新）
        ↓ 运行 refresh_main.py
生成 Excel（如 真人剧项目资料库_20260506_095808.xlsx）
        ↓
drama-prediction prediction_system/data/ 目录
        ↓ 放入 + 修改 config.py
        ↓ 运行 train_models.py
更新后的预测模型
```

### Step 1：运行数据刷新

**方式 A**：在 Claude Code 中说"数据刷新"或"refresh_drama_data"

**方式 B**：命令行直接运行：

```bash
python C:\Users\用户名\.claude\skills\refresh_drama_data\refresh_main.py all
```

运行后，桌面会生成一个 Excel 文件，文件名类似：
```
真人剧项目资料库_20260506_095808.xlsx
```

> ⚠️ **首次使用**需要配置 token：打开 `refresh_drama_data` 目录下的 `refresh_main.py`，找到顶部配置区，填入观阅 x-token、Gaia token、Gaia cookie。获取方式见脚本顶部说明。数据源包括：观阅排期日历、观阅生产资料、飞书基础信息表、Gaia 收入数据、版权成本表、风神 datawind。

### Step 2：清洗数据

**第一步**：将 `refresh_drama_data` 生成的 Excel 文件（文件名类似 `真人剧项目资料库_20260506_095808.xlsx`）放到 `prediction_system/scripts/` 目录下。

**第二步**：修改 `scripts/clean_new_data.py` 第 6 行的 `NEW_IN` 路径，改为该文件名：
```python
NEW_IN = r'./真人剧项目资料库_20260506_095808.xlsx'
```

**第三步**：运行清洗脚本：
```bash
cd prediction_system/scripts
python clean_new_data.py
```
脚本会直接输出清洗后的文件到 `prediction_system/data/drama_revenue_YYYYMMDD.xlsx`（覆盖原文件），同时完成：去除 `\N` 非法值、中文团队名映射为英文代码、过滤无效行、填充缺失值。

### Step 3：验证模型可用

清洗完成后，直接运行即可，无需修改 `config.py`（输出文件名已与配置一致）：
```bash
cd prediction_system
python run_example.py
```

> 如需用新数据重新训练模型（约3-10分钟），运行 `python train_models.py`。如只需用新数据查人员等级/团队指标，可跳过此步。

> 💡 建议每月运行一次数据刷新 + 模型更新，保持预测准确性。

---

## 十一，常见问题

**Q：预测结果和实际差异很大？**
A：可能原因：① 输入数据填写有误（如版权填成"35万"而非350000）；② 项目班底是全新组合，模型依赖默认值；③ 项目本身存在偶然性。模型是参考工具，请结合业务经验综合判断。

**Q：三档策略结果几乎一样是怎么回事？**
A：说明演员/编剧/导演在历史数据中已有记录，模型读取了真实历史数据——这恰恰说明结果更可信，不是问题。

**Q：演员/编剧在历史数据中查不到怎么办？**
A：模型会自动使用策略默认等级（中性策略为A级）。建议用保守策略做风险评估。

**Q：`run_example.py` 报路径错误或乱码？**
A：检查解压路径是否包含中文/特殊字符，建议重命名为纯英文路径（如 `D:\drama-prediction\`）。

---

## 十二，文件结构

```
drama-prediction/
├── SKILL.md                        # Claude Code Skill 定义（可选使用）
├── CHANGELOG.md                    # 更新日志
├── README.md                       # 本文件
└── prediction_system/
    ├── config.py                   # 全局配置（路径/策略/阈值）
    ├── requirements.txt             # Python 依赖列表
    ├── run_example.py               # 一键示例脚本
    ├── train_models.py             # 模型训练脚本（更新数据后运行）
    ├── models/
    │   ├── full_system.py          # 端到端预测主程序
    │   ├── revenue_margin.py       # 收入+毛利预测模型
    │   ├── channel.py              # 8渠道分层预测
    │   ├── strategy.py             # 三档策略逻辑
    │   └── copyright_advisor.py    # 版权费建议工具
    ├── trained/
    │   ├── revenue_margin_model.pkl  # 预训练收入+毛利模型
    │   └── channel_model.pkl         # 预训练渠道模型
    ├── data/
    │   └── drama_revenue_20260505.xlsx  # 训练数据（804条）
    └── scripts/
        ├── clean_new_data.py       # 新数据清洗脚本
        └── predict_synthetic.py     # 虚构项目快速预测
```

---

## 十三，联系方式与文档

- 完整技术文档：https://q7w8vltyes.feishu.cn/wiki/NhMMwXmkUijtifkPkaqcAgklnhe
- 业务版说明：https://q7w8vltyes.feishu.cn/wiki/RdbJdo2mzoQaNmxZTgIcGqbvnbN
- 渠道收入模型：https://q7w8vltyes.feishu.cn/wiki/DKPWdgQrsowC7DxK7RDcMS71n9b
- 审批报告模板：https://q7w8vltyes.feishu.cn/wiki/DjEAwvfSViAZcXkEyOjcMsmKnIh
- 数据更新 SOP：https://q7w8vltyes.feishu.cn/docx/DturdOg6woJbidxBZu2cW9Yvnfh

> 本工具仅供内部研究使用，模型预测结果仅供参考，不构成投资决策依据。
