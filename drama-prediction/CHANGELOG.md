# drama-prediction Skill 更新日志

---

## [2026-05-06] v0.2.2 — README重写 + map_team大小写修复

### README.md 全面重写

旧版 README 面向混乱（目录结构错误、与 SKILL.md 内容重复），本次重写为**面向所有用户**的统一说明文档：

- **定位明确**：跳过 Claude Code Skill 机制，直接用 Python 方式使用，包里人人可上手
- **新增「一、能做什么」**：5项核心能力一览
- **新增「三、快速开始」**：3步：安装依赖 → 验证示例 → 预测自己的项目
- **新增「七、版权费建议逻辑」**：三档逻辑说明 + 关键发现（20-30万版权性价比最优）
- **新增「八、数据输入规范」**：字段格式/示例一目了然，版权成本必须填整数"元"
- **新增「九、Claude Code 使用说明」**：可选使用，步骤清晰
- **新增「十、数据从哪里来」**：首次明确说明 `refresh_drama_data` Skill 的关系与完整流程
- **团队代码表**：补全所有14个团队，与 clean_new_data.py 完全一致
- **文件头元信息**：更新为"来自 `refresh_drama_data` Skill（观阅 + Gaia + 飞书 + 风神）"
- **使用条件 → 数据局限**：更新为 `refresh_drama_data` 数据源说明

### map_team() 修复（两处核心逻辑）

**1. 单字母小写处理修复**

旧逻辑：`'k'` → `k_team`（小写，不命中任何 HEX_TEAM）

新逻辑：单字母优先大写查 HEX_TEAM，查不到才小写兜底

```python
if len(s) == 1 and s.isalpha():
    h_up = s.upper().encode('utf-8').hex()   # 优先大写查
    for k, val in HEX_TEAM.items():
        if h_up.startswith(k): return val
    return s.lower() + '_team'                 # 兜底小写
```

影响：`'k'`、`'K'` 都能正确命中 K 团队（`skit_center`）

**2. ENGLISH 检查改为大小写不敏感**

旧逻辑：`'a_team'` in ENGLISH → False（ENGLISH 里只有 `A_team`，大小写严格比较）

新逻辑：`'a_team'.lower() in {x.lower() for x in ENGLISH}` → True（不敏感比较，保留原样返回）

```python
if s.lower() in {x.lower() for x in ENGLISH}:  # 大小写不敏感
    return s                                    # 但返回原始大小写
```

影响：`'A_team'`、`'a_team'`、`'aTEAM'` 都能通过检查，保留原样

**3. ENGLISH 集合补全**

添加 `'C_team'`（之前遗漏），共14个团队完整覆盖：
`l_skit_group / skit_center / q_team / star_team / q_skit_group / s_team / m_team / a_team / r_team / y_team / i_team / C_team / content_center / import_project_team`

### SKILL.md 同步更新

- `map_team()` 示例代码与 `clean_new_data.py` 完全一致（含大小写不敏感修复）
- HEX_TEAM 注释加上"大小写敏感：C_team vs c_team"
- ENGLISH 集完整列出（不再用 `...` 省略）

### 虚构项目预测验证

本次同时完成两个虚构项目预测（L团队版 vs K团队版），验证模型端到端正常：

| 版本 | 团队 | 中性策略收入 | 中性策略盈亏 | 特点 |
|------|------|------------|------------|------|
| L团队版 | L团队（100%盈利率） | 477.7万 | +38.4万 | 团队历史更强 |
| K团队版 | K团队（83.6%盈利率） | 464.5万 | +38.4万 | 团队历史偏弱，有亏损记录 |

### 本次修改文件清单

| 文件 | 修改类型 |
|------|---------|
| `README.md` | 重写（新增6节，更新多处） |
| `SKILL.md` | map_team 示例同步更新 |
| `prediction_system/scripts/clean_new_data.py` | map_team 逻辑修复 + ENGLISH 补全 |

---

## [2026-05-06] v0.2.3 — 文档流程简化 + 路径修正

### 修复内容

**SKILL.md frontmatter 版本号修正**

CHANGELOG 记录了 v0.2.2 但 frontmatter 仍为 `version: 0.2.0`，本次修正为 `version: 0.2.2`。

**clean_new_data.py NEW_IN 路径泛化**

旧路径硬编码为打包机器上的桌面路径 `..\..\真人剧项目资料库_20260505_202013.xlsx`，其他用户拿到包后无法直接使用。改为：
```python
NEW_IN = r'../../真人剧项目资料库_清洗后.xlsx'
```
附带注释说明用户需改为实际文件名。

**SKILL.md Q3 / 12.2 流程简化**

原流程要求用户：①手动移动文件 → ②修改 `config.py` 两行路径 → ③再运行清洗脚本，三步冗余且容易出错。简化为：
1. 将 refresh_drama_data 生成的 Excel 放入 `scripts/` 目录
2. 修改 `clean_new_data.py` 第 6 行 `NEW_IN`
3. 运行脚本 → 直接输出到 `data/drama_revenue_YYYYMMDD.xlsx`（与 config.py 默认一致，**无需修改 config.py**）

README.md Step 2/3 同步更新，SKILL.md Q3 + 12.2 节同步简化，12.3 示例路径更新为 `data/drama_revenue_20260505.xlsx`。

### 本次修改文件清单

| 文件 | 修改类型 |
|------|---------|
| `SKILL.md` | frontmatter 版本修正、Q3 简化、12.2 简化、12.3 路径更新 |
| `README.md` | Step 2/3 流程重写，删除冗余步骤 |
| `prediction_system/scripts/clean_new_data.py` | NEW_IN 路径泛化 |

---

## [2026-05-06] v0.2.1

### 修复内容

**SKILL.md 与实际包的一致性修复**

- **版本号修正**：`version: 0.1.0` → `version: 0.2.0`（CHANGELOG 已更新但 frontmatter 遗漏）
- **目录名修正**：所有 `短剧预测系统_发布版` → `短剧预测系统_完整包/`
- **data 目录说明**：合并为单行说明（实际只有 `drama_revenue_20260505.xlsx`，不列多余文件）
- **Step 3/4 流程修正**：拆分为"验证安装（跳过训练）" + "可选重新训练"两步，删除误导性的"首次必须训练"提示
- **Q3 数据更新流程**：删除不存在的 `drama-refresh` skill 引用，改为手动五步流程
- **12.6 路径修正**：`C:\Users\zy-user\Desktop\短剧预测系统\system\...` → `scripts/predict_synthetic.py`（外部用户无此路径）
- **12.5 错字**：`5档版权场景摸` → `5档版权场景表`
- **目录结构补全**：在目录树底部补入 `scripts/clean_new_data.py` + `scripts/predict_synthetic.py`
- **12.2 补全路径**：`按 12.1 清洗数据` → `按 12.1 清洗数据（用 scripts/clean_new_data.py）`

### 本次新增内容

**打包结构改为自包含**

- skill 目录从"仅 SKILL.md + CHANGELOG"升级为完整可独立打包目录：同步 `prediction_system/` + `README.md` 到 skill 目录，**无需再从飞书下载任何文件**，对方拿到文件夹即可使用
- SKILL.md 路径全面改为本地引用：`Step 1/3/4` 均改为"解压后直接 cd 进入 `prediction_system`"，删除"从飞书下载 zip"的说明
- 第十一节删除"发布包下载"飞书 wiki 链接（不再需要）
- 目录结构图改为以 `drama-prediction/` 为根，清晰说明发送给对方的打包范围

### 核查发现（已处理）

- **生产团队映射补全**：发现数据中有 `C_team`（7条）+ 多个大写团队（S/M/A/R/Y_team），映射表原缺漏，补充完整并加备注区分大小写
- **clean_new_data.py 语法修复**：第56行 `df.replace('\N', ...)` 改为 `df.replace('\\N', ...)`，Python 3 对 `\N` Unicode 转义导致 SyntaxError
- **predict_synthetic.py 缺失**：从原始实现复制，路径适配为包内结构（`BASE_DIR` 指向上一级）
- **12.4 示例验证**：确认"苗朱王+马柏稀"历史0记录，示例真实有效；`predict_synthetic.py` 演示项目三档相同因演员组合历史有记录，符合 12.4 规律

### 模型性能数据修正（第8节）

文档原写 MAE=59.8万/R²=0.80 为 v2.1 原始训练指标，实际 `trained/` 模型为 804 条数据训练版本，实测性能：
- 收入预测：MAE=64.9万，R²=0.788
- IAA自投：MAE=43.7万，R²=0.714
- IAP自投：MAE=36.6万，R²=0.704
- 盈亏判断准确率：92.3%（不变）
- 渠道分配加权 MAE：32.9万（不变）
- 端到端 MAE：93万（不变）

### 验证通过的项

- `run_example.py` 端到端：0.1秒加载，三场景全通 ✅
- `clean_new_data.py` 语法：py_compile 通过 ✅
- `predict_synthetic.py` 语法：可导入执行 ✅
- 训练数据：804行×42列，关键列0缺失 ✅
- `K` → `skit_center` hex 映射：端到端验证通过 ✅

### 背景

本次更新为 skill 正式发布前的完整性检查与修复，修复了7处文档与代码不一致的问题，并补充了打包进度文档 `打包进度.md` 中的待办。

---

## [2026-05-06] v0.2.0

### 新增内容

**新增第十二节「实战经验总结」**

- **12.1 新数据清洗流程**：首次明确记录了将新数据（如 SQL 导出的 `真人剧项目资料库_20260505_202013.xlsx`）用于训练前的完整清洗步骤，包括：
  - `\N` 非法值去除
  - 生产团队 hex 前缀映射方案（绕过 Write 工具中文编码损坏）
  - 非法行过滤（总收入≤0、版权≤0、集数≤0）
  - 各字段缺失值填充规则

- **12.2 用新数据更新模型**：记录了修改 `config.py` 的具体方法（`DATA_REVENUE` 和 `DATA_CHANNEL` 均指向同一清洗后数据），以及 `python train_models.py` 完整流程

- **12.3 虚构项目验证（⚠️ 重要）**：明确记录了常见错误——从历史数据中随意找一个项目当虚构项目，导致预测值与真实值接近，无法体现策略差异。必须用历史0记录的全新演员/编剧/导演生成虚构项目

- **12.4 三档策略差异何时生效**：
  - 历史有记录 → 三档几乎相同
  - 历史0记录 → 三档大幅拉开（以苗朱王+马柏稀为例，差值达136万）

- **12.5 预测报告标准格式**：按飞书模板 `DjEAwvfSViAZcXkEyOjcMsmKnIh` 生成，三层递进结构（总结→审批参考→完整细节），附生成前必查项清单

- **12.6 快速预测脚本**：记录了绕过 `exec` 中文路径问题的预加载方式（`ShortDramaPredictionSystem.load()` → `system.revenue_system.dv`）

### 链接更新

- 审批报告模板链接更新为新模板：`DjEAwvfSViAZcXkEyOjcMsmKnIh`

### 背景

本次更新源于 2026-05-06 与用户的实际操作经验：
1. 下载发布包解压后目录名乱码 → 重命名为 `system/`
2. 新数据含 `\N` 非法值 + 生产团队中文 → 清洗后映射
3. 首次训练时 `DATA_CHANNEL` 文件缺失 → 两个路径指向同一清洗后数据
4. `run_example.py` exec 路径问题 → 预加载方式绕过
5. 虚构项目误用了真实历史项目"捡来的金丝雀她超能打" → 发现后修正为全新演员项目
6. 用户要求按飞书模板格式生成报告 → 读取模板 `DjEAwvfSViAZcXkEyOjcMsmKnIh` 并完成完整报告
7. 用户要求将以上经验写入 skill → 形成本章

---

## [2026-04-23] v0.1.0 — 初始版本

### 初始内容

- 真人剧盈亏预测模型 v2.1 + 渠道收入预测模型 v1.1
- 三档策略（保守/中性/乐观）说明
- 人员等级分档标准（SS/S/A/B/C/D）
- 生产团队映射表（中英文）
- 版权费建议逻辑
- 数据缺失项目审批报告格式（三层递进）
- 模型性能指标（收入 MAE=59.8万，毛利 MAE=12.4万，盈亏准确率 92.3%）
- 快速开始：下载→解压→安装依赖→训练→验证
- 相关文档链接（技术文档、业务说明、渠道模型、审批模板、数据更新SOP等）
