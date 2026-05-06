---
name: drama-prediction
version: 0.2.3
description: "真人剧盈亏预测技能。根据项目信息预测收入、毛利、盈亏，判断版权费合理性。触发词：预测、盈亏、版权费、项目评估、短剧预测、真人剧"
---

# 真人剧盈亏预测技能

> 真人剧盈亏预测模型 v2.1 + 渠道收入预测模型 v1.1
> 文档：https://q7w8vltyes.feishu.cn/wiki/NhMMwXmkUijtifkPkaqcAgklnhe
> Claude操作指南：https://q7w8vltyes.feishu.cn/wiki/RM4JdKlaNoUnhoxd6O2cWA78nue

## 一，快速开始

### 安装条件
- Claude Code 已安装
- Python 3.8+ 已安装（检查：命令行运行 `python --version`）

### Step 1：解压到本地
将本文件夹（`drama-prediction/`）解压到任意目录（路径不含中文/特殊字符）。

### Step 2：安装依赖
```bash
# 进入 prediction_system 子目录
cd prediction_system

# 安装 Python 依赖
pip install -r requirements.txt
```

### Step 3：验证安装（推荐，首次体验跳过训练）
```bash
cd prediction_system
python run_example.py
```
> 一键包已包含预训练模型，**无需运行 `train_models.py`**，0.1 秒直接加载即可预测。

### Step 4（可选）：重新训练（当更新了训练数据时）
```bash
cd prediction_system
python train_models.py
```
> 仅在替换 `data/` 下的 Excel 文件后才需要运行，约 3-10 分钟。

### Step 5：验证 Skill 可用
重启 Claude Code，对 AI 说："你能用 drama-prediction 技能吗？"

如果 AI 回答可以，说明安装成功。

### 目录结构

```
drama-prediction/               ← 解压后本文件夹，可直接打包发送
├── SKILL.md                   ← Skill 定义（Claude Code 自动加载）
├── CHANGELOG.md               ← 更新日志
├── README.md                  ← 使用说明（可选阅读）
└── prediction_system/          ← 预测系统代码
    ├── README.md              ← 同上，双份说明
    ├── requirements.txt       ← Python 依赖
    ├── config.py              ← 全局配置
    ├── train_models.py        ← 模型训练脚本
    ├── run_example.py         ← 一键示例脚本
    ├── models/                ← 核心模型（6个 .py）
    ├── data/                  ← 训练数据（804条，已清洗）
    ├── trained/               ← 预训练模型（跳过训练直接加载）
    └── scripts/               ← 辅助脚本
        ├── clean_new_data.py  ← 新数据清洗脚本
        └── predict_synthetic.py ← 虚构项目预测脚本
```

---

## 二，预测项目

### 标准预测

创建 `my_prediction.py`：

```python
from models.full_system import ShortDramaPredictionSystem

# 加载系统
system = ShortDramaPredictionSystem.load()

# 项目信息
project = {
    '项目名称': '我的项目',
    '版权成本(元)': 350000,      # 整数，单位元
    '集数': 31,
    '剧本质量分': 8.5,
    '演员': '张三,李四',         # 多人用英文逗号分隔
    '主编': '某人',
    '生产团队': 'K',             # K/L/Q/S/M/A/R/Y/i/星辰/惊雷/内容中台/引入项目
    '题材': '女频-打脸',          # 格式：受众-题材
    '受众': '女频',               # 男频/女频/世情
    '编剧': '某人',
    '导演': '某人',
    '渠道分类': '投流剧',        # 投流剧/红果剧/拼多多
    '责编': '未知',
    'IP改编': '是',              # 是/否
    '上线月份': '2026-04',
    '时长(分钟)': 75,
}

# 中性策略预测（推荐）
result = system.predict_project(project, strategy='neutral', verbose=True)

# 三档策略对比
results = system.predict_multiple_strategies(project, verbose=True)
```

### 一键示例

```bash
python run_example.py
```

输出三个场景：端到端预测、三档对比、版权费建议。

---

## 三，三档策略说明

| 策略 | 演员等级 | 其他等级 | 适用场景 |
|------|----------|----------|----------|
| 保守 | B级 | B级 | 全新班底、风险厌恶 |
| **中性⭐** | **A级** | **B级** | **标准评估、日常决策** |
| 乐观 | S级 | A级 | 精选班底、有信心项目 |

**为什么中性策略演员比其他人高一级？**
- 演员组合权重30.03%，是最重要特征
- 其他所有人员权重合计35.7%
- 演员≈其他所有人，所以演员往上调一档更平衡

---

## 四，人员等级分档标准

| 等级 | 名称 | 历史排名 | 说明 |
|------|------|----------|------|
| 5 | SS级 | 前2% | 顶级班底 |
| 4 | S级 | 前10% | 优秀班底 |
| 3 | A级 | 前40% | 良好班底 |
| 2 | B级 | 30%-60% | 中等班底 |
| 1 | C级 | 后30% | 较差班底 |
| 0 | D级 | 后10% | 很差班底 |

**填写规则**：
- 老组合（历史有过的搭档）→ 组合等级+个体等级
- 新组合（有老演员）→ 个体等级
- 完全新人 → 默认策略等级（用保守策略）

---

## 五，生产团队映射

| 英文代码 | 中文名称 | 备注 |
|----------|----------|------|
| l_skit_group | L团队 | — |
| skit_center | K团队 | — |
| q_team | Q团队 | — |
| star_team | 星辰工作室 | 归属 Q团队 |
| q_skit_group | 惊雷工作室 | 归属 Q团队 |
| S_team | S | 注意大写 S，与配置代码 s_team 区分 |
| M_team | M | 注意大写 M，与配置代码 m_team 区分 |
| A_team | A | 注意大写 A，与配置代码 a_team 区分 |
| R_team | R | 注意大写 R，与配置代码 r_team 区分 |
| Y_team | Y | 注意大写 Y，与配置代码 y_team 区分 |
| C_team | C | 2025年后新增团队 |
| i_team | i团队 | — |
| content_center | 内容中台 | — |
| import_project_team | 引入项目 | — |

---

## 六，版权费建议

### 版权费建议工具

```python
from models.copyright_advisor import recommend_copyright_cost, print_recommendation
from config import DATA_REVENUE

project = {
    '集数': 60,
    '剧本质量分': 8.0,
    '生产团队': 'K',
    '题材': '女频-打脸',
    '受众': '女频',
    '渠道分类': '投流剧',
    '上线月份': '2026-05',
    'IP改编': '否',
    '演员': '张三,李四',
    '导演': '某人',
    '编剧': '某人',
    '主编': '某人',
    '责编': '某责编',
    '时长(分钟)': 120,
}

rec = recommend_copyright_cost(project, DATA_REVENUE)
print_recommendation(rec, project)
```

### 三档版权建议

| 档位 | 计算方式 | 适用 |
|------|----------|------|
| 保守建议 | 平衡点×0.7 | 留30%安全边际 |
| **中性建议⭐** | **平衡点×0.85** | **推荐** |
| 激进建议 | 平衡点×1.0 | 刚好盈亏平衡 |

### 性价比最优区间

- **20-30万版权**：平均收入最高（208.8万）
- **30-40万版权**：反而下降（165.2万）
- 不要盲目追求高版权成本！

---

## 七，数据缺失项目（审批场景）

### 触发条件（满足任一）

- 集数/版权/主演/导演/责编/时长 缺失≥3项
- 生产团队是新团队（训练集没有）
- 班底全员未知

### 处理步骤

1. **多场景预测**：用不同默认值组合测试
   - 集数：50/70/80/90 四档
   - 版权：投流35万/红果70万 默认
   - 时长：90/120/150 三档

2. **生成审批报告**：三层递进结构
   - 第一层：30秒总结（赛道盈利率+项目因素+建议）
   - 第二层：2分钟详情（不利/有利信号+策略汇总）
   - 第三层：完整数据（五场景完整预测）

### 审批报告格式

```
1. 💡 总结性判断
   ├─ 🎯 一句话结论（赛道盈利率 + 三重因素 + 模型走向）
   ├─ 📈 同类型剧锚点（3个bullet）
   └─ 📎 详细见下方章节

2. 📋 审批参考详情
   ├─ 🔍 不利/有利信号（5行表格）
   ├─ 📊 多场景×三档策略汇总
   └─ 🎯 按版权档位审批建议

3. 完整细节（按需翻）
   ├─ 五场景完整预测
   ├─ 版权费建议
   └─ 同类项目参考
```

---

## 八，模型性能

| 模型 | MAE | R² | 说明 |
|------|-----|-----|------|
| 收入预测 | 64.9万 | 0.788 | 26特征XGBoost（804条数据训练） |
| IAA自投 | 43.7万 | 0.714 | 8渠道分层模型 |
| IAP自投 | 36.6万 | 0.704 | 8渠道分层模型 |
| 盈亏判断 | — | 92.3% | 准确率 |
| 渠道分配 | 32.9万 | — | 加权MAE |
| 端到端 | 93万 | — | 含误差累积 |

---

## 九，数据输入规范

| 字段 | 格式 | 示例 |
|------|------|------|
| 演员/导演/编剧 | 逗号分隔 | "张三,李四" |
| 版权成本 | 整数/元 | 350000 |
| 题材 | 受众-题材 | "女频-打脸" |
| 受众 | 男频/女频/世情 | "女频" |
| 渠道分类 | 投流剧/红果剧/拼多多 | "投流剧" |
| IP改编 | 是/否 | "是" |
| 上线月份 | YYYY-MM | "2026-04" |
| 生产团队 | 见映射表 | "K" |

---

## 十，常见问题

### Q1：新演员/新团队怎么处理？
- 模型自动使用策略默认等级
- 建议用保守策略评估
- 标注"新团队首作"，建议小成本试水

### Q2：预测与实际差异大？
1. 检查输入数据准确性
2. 查看同类项目历史盈利率
3. 模型是参考，不是决策
4. 结合业务经验判断

### Q3：如何更新模型数据？
1. 运行 `refresh_drama_data` Skill，下载最新 Excel（文件名类似 `真人剧项目资料库_20260506_095808.xlsx`）
2. 将该文件放入 `prediction_system/scripts/` 目录
3. 修改 `scripts/clean_new_data.py` 第 6 行的 `NEW_IN` 为该文件名
4. 运行 `python scripts/clean_new_data.py`，脚本自动输出清洗后文件到 `data/drama_revenue_YYYYMMDD.xlsx`（覆盖原文件）
5. 完成后直接运行 `python run_example.py` 验证，无需修改 `config.py`
6. （可选）运行 `python train_models.py` 重新训练模型（3-10分钟）

---

## 十一，相关文档

| 文档 | 链接 |
|------|------|
| 完整技术文档 | https://q7w8vltyes.feishu.cn/wiki/NhMMwXmkUijtifkPkaqcAgklnhe |
| 业务版说明 | https://q7w8vltyes.feishu.cn/wiki/RdbJdo2mzoQaNmxZTgIcGqbvnbN |
| 渠道收入模型 | https://q7w8vltyes.feishu.cn/wiki/DKPWdgQrsowC7DxK7RDcMS71n9b |
| 审批报告模板 | https://q7w8vltyes.feishu.cn/wiki/DjEAwvfSViAZcXkEyOjcMsmKnIh |
| 数据更新SOP | https://q7w8vltyes.feishu.cn/docx/DturdOg6woJbidxBZu2cW9Yvnfh |
| 训练数据表 | https://q7w8vltyes.feishu.cn/sheets/Hw54s8MMLhhqFstTi6LcDnfOn8e |

> 注：本文件夹已包含完整预测系统和所有代码，参考上述链接获取背景文档即可，无需额外下载。

---

## 十二，实战经验总结（2026-05 补充）

### 12.1 新数据清洗流程（必读）

新数据（如 `真人剧项目资料库_20260505_202013.xlsx`）在用于训练前必须经过以下清洗步骤，否则模型报错：

#### Step 1：去除 `\N` 非法值

原始数据来自 SQL 导出，数值列含字符串 `\N`，直接转数值会报错：

```python
df = pd.read_excel(new_data_path)
df = df.replace('\\N', pd.NA)
for col in NUM_COLS:
    if col in df.columns:
        df[col] = pd.to_numeric(df[col], errors='coerce')
```

#### Step 2：生产团队中文→英文映射

新数据中团队名是中文（`K团队`、`L团队`），模型内部用英文代码（`skit_center`、`l_skit_group`）。

**推荐用 hex 前缀匹配**（避免 Write 工具写入中文时的编码损坏问题）：

```python
# 通过 hex 直接建映射（绕过 Write 工具中文编码问题）
HEX_TEAM = {
    '4b': 'skit_center',       # K团队
    '4c': 'l_skit_group',      # L团队
    '51': 'q_team',             # Q团队
    'e58685': 'content_center',  # 内容中台
    'e5bc95': 'import_project_team',  # 引入项目
    '69': 'i_team',            # i团队
    'e6989f': 'star_team',     # 星辰工作室
    'e6838a': 'q_skit_group', # 惊雷工作室
}
# 英文代码原样保留（含大小写敏感：C_team vs c_team）
ENGLISH = {'l_skit_group','skit_center','q_team','star_team','q_skit_group',
           's_team','m_team','a_team','r_team','y_team','i_team','C_team',
           'content_center','import_project_team'}

def map_team(v):
    if pd.isna(v): return 'unknown'
    s = str(v).strip()
    if s.lower() in {x.lower() for x in ENGLISH}:
        return s
    h = s.encode('utf-8', errors='replace').hex()
    for k, val in HEX_TEAM.items():
        if h.startswith(k): return val
    # 单字母：优先大写查 HEX_TEAM，查不到则小写 _team 兜底
    if len(s) == 1 and s.isalpha():
        h_up = s.upper().encode('utf-8').hex()
        for k, val in HEX_TEAM.items():
            if h_up.startswith(k): return val
        return s.lower() + '_team'
    return 'unknown'
    return 'unknown'
```

#### Step 3：过滤非法行

```python
df = df[df['总收入(元)'] > 0]     # 有实际收入
df = df[df['版权成本(元)'] > 0]    # 版权成本合法
df = df[df['集数'] > 0]           # 集数合法
```

#### Step 4：缺失值填充

| 字段 | 填充方式 |
|------|---------|
| 上线月份 | 填众数（如 `2025-08`） |
| 集数 | 填中位数（如 `60`） |
| 版权成本 | 填中位数 |
| 剧本质量分 | 填中位数（通常 8.0） |
| 演员/题材/编剧等 | 填 `未知` |

#### Step 5：保存清洗后数据

```python
df_clean.to_excel('真人剧项目资料库_20260505_清洗后.xlsx',
                  index=False, engine='openpyxl')
```

### 12.2 用新数据更新模型的完整步骤

1. 运行 `refresh_drama_data` Skill，下载最新 Excel（文件名类似 `真人剧项目资料库_YYYYMMDD_HHMMSS.xlsx`）
2. 将该文件放入 `prediction_system/scripts/` 目录
3. 修改 `scripts/clean_new_data.py` 第 6 行的 `NEW_IN` 为该文件名
4. 运行 `python scripts/clean_new_data.py`，脚本自动输出到 `data/drama_revenue_YYYYMMDD.xlsx`（覆盖原文件）
5. 无需修改 `config.py`，直接运行 `python run_example.py` 验证
6. （可选）运行 `python train_models.py` 重新训练

### 12.3 虚构项目验证（⚠️ 重要）

生成虚构项目做预测时，**必须验证所用演员/班底在历史数据中不存在**，否则预测结果不真实：

```python
df = pd.read_excel('data/drama_revenue_20260505.xlsx')
for actor in ['张三', '李四']:
    exists = df['演员'].fillna('').str.contains(actor).any()
    if exists:
        print(f'⚠️ {actor} 在历史数据中存在，请更换！')
    else:
        print(f'✅ {actor} 历史无记录，可用')
```

**常见错误**：从历史数据中随意找一个项目（比如"捡来的金丝雀她超能打"），当虚构项目做预测——这是错的，因为该剧有真实历史毛利，预测值必然与真实值接近，无法体现策略差异。正确做法是用全新演员/编剧/导演生成虚构项目。

### 12.4 三档策略差异何时生效

三档策略（保守/中性/乐观）只在**历史数据中完全查不到对应组合**时才生效：

| 情况 | 三档差异 |
|------|---------|
| 演员/编剧/导演组合在历史中出现过 | 三档几乎相同（用真实历史值） |
| 演员全新、历史0记录 | **三档大幅拉开**（用策略默认等级代入模型） |

示例：虚构项目"苗朱王+马柏稀"（历史0记录）：
- 保守（演员B级）：盈亏 **-18.4万**
- 中性（演员A级）：盈亏 **+17.0万**
- 乐观（演员S级）：盈亏 **+118.1万**
→ 差距达 136 万，策略选择至关重要

### 12.5 预测报告标准格式

按飞书模板 [DjEAwvfSViAZcXkEyOjcMsmKnIh](https://q7w8vltyes.feishu.cn/wiki/DjEAwvfSViAZcXkEyOjcMsmKnIh) 生成，分三层递进：

```
📊 项目预测报告：XXX
├── 💡 总结性判断（30秒读完）
│   ├── 🎯 一句话结论（赛道盈利率 + 有利/不利因素 + 模型走向）
│   ├── 📈 同类锚点（3个bullet，对照组统计）
│   ├── 📊 中性策略5档版权场景表（表格）
│   └── ⚠️ 主要风险提示
├── 📋 审批参考详情（2分钟详情）
│   ├── ✅ 有利信号（表格）
│   ├── ⚠️ 不利信号（表格）
│   ├── 📊 五场景×三档汇总表
│   └── 🎯 按版权档位审批建议
└── 📖 完整细节（按需翻）
    ├── 一、项目基本信息
    ├── 二、班底命中情况（演员/导演/编剧/主编/责编逐个说明等级来源）
    ├── 三、五场景完整预测（三档对比表格）
    ├── 四、渠道收入分配
    ├── 五、版权费建议（三档）
    ├── 六、同类项目深度参考
    ├── 七、团队历史表现
    └── 八、综合评价与建议
```

**生成报告前必做**：
1. 查询虚构班底的历史命中情况（特别是编剧/导演/主编是否有真实记录）
2. 查询同类对照组统计数据（赛道盈利率、版权分布）
3. 五场景版权建议：20/30/35/44/60 万
4. 中性版权建议 = 盈亏平衡点 × 0.85

### 12.6 快速预测脚本（绕过 exec 路径问题）

`run_example.py` 每次预测都会重新读数据文件，中文路径会导致失败。正确做法是用预加载方式：

```python
from models.full_system import ShortDramaPredictionSystem

system = ShortDramaPredictionSystem.load()  # 0.1秒加载预训练模型
dv = system.revenue_system.dv            # 直接用内存中的训练数据

# 用 predict_synthetic.py 中的 predict_with_preloaded_dv(dv, project, strategy)
# 而不是 exec 执行 strategy.py 里的原始函数
```

完整参考：`scripts/predict_synthetic.py`（包内自带，无需外部路径） |