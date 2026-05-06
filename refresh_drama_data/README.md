# 真人自制剧生产资料库刷新

从观阅、Gaia、飞书、风神等多个数据源自动抓取数据，合并生成标准 42 列 Excel，作为真人剧盈亏预测模型的训练数据。

---

## 一、这个工具能做什么

- 自动从 4 个数据源（观阅排期、观阅生产资料、飞书基础表、Gaia 收入）汇总项目信息
- 自动抓取版权成本、主创团队、渠道收入等 42 个字段
- 输出与预测模型训练集格式完全一致的 Excel，可直接用于模型更新
- 支持分步运行（调试）和一键全流程（日常使用）

---

## 二、Skill 包目录结构

```
refresh_drama_data/
├── SKILL.md          ← Claude Code skill 入口（解压后放到 skills 目录）
├── README.md         ← 本文件，详细说明
├── refresh_main.py   ← 主脚本（运行前需配置 token）
├── mcp_client.py     ← 风神 MCP 客户端（Step 6 使用）
└── CHANGELOG.md     ← 变更日志
```

---

## 三、安装步骤

### 3.1 放到 Claude Code skills 目录

解压后，将整个 `refresh_drama_data` 文件夹复制到 Claude Code skills 目录：

```
Windows: C:\Users\{你的用户名}\.claude\skills\refresh_drama_data\
Mac:     ~/.claude/skills/refresh_drama_data/
```

确认 `C:\Users\{用户名}\.claude\skills\refresh_drama_data\SKILL.md` 文件存在，即为安装成功。

### 3.2 配置 token

打开 `refresh_main.py`，找到顶部【配置】区域，填入你自己的凭证：

```python
GUANYUE_X_TOKEN = "你的x-token"
GAIA_TOKEN = "Bearer 你的完整token"
GAIA_COOKIE = "你的cookie值"
```

**如何获取三个 token**：
1. 浏览器打开 https://guanyue.zhangyue-inc.com
2. 按 F12 打开开发者工具 → 切换到 Network（网络）标签
3. 刷新页面，随便点击一个接口请求
4. 在右侧 Request Headers 中查找：

| 字段 | 对应配置 |
|------|---------|
| `x-token` | `GUANYUE_X_TOKEN` |
| `Authorization: Bearer xxx` | `GAIA_TOKEN`（含 Bearer 前缀）|
| `cookie` 中的 `token_key=xxx` | `GAIA_COOKIE` |

**更安全的方式**（不在文件中留 token）：
```powershell
$env:GUANYUE_X_TOKEN="你的x-token"
$env:GAIA_TOKEN="Bearer 你的token"
$env:GAIA_COOKIE="你的cookie值"
python refresh_main.py all
```
→ 环境变量优先级高于脚本中填的占位符。

### 3.3 验证安装

```bash
# 安装 Python 依赖（如已安装可跳过）
pip install requests pandas openpyxl

# 验证 Python 版本
python --version   # 应为 3.14+

# 验证 lark-cli 登录状态
lark-cli auth status

# 运行一次完整流程
python refresh_main.py all
```

---

## 四、使用方式

### 方式 A：通过 Claude Code（推荐）

安装并配置 token 后，在 Claude Code 对话中直接说：

- "数据刷新"
- "refresh_drama_data"
- "真人剧资料库"

Claude Code 会自动读取 SKILL.md 中的说明来执行任务。

### 方式 B：命令行直接运行

```bash
# 全流程刷新（推荐）
python refresh_main.py all

# 分步运行（调试用）
python refresh_main.py 1    # Step 1：观阅排期日历
python refresh_main.py 2    # Step 2：观阅生产资料
python refresh_main.py 3    # Step 3：飞书基础信息表
python refresh_main.py 4    # Step 4：Gaia 收入数据
python refresh_main.py 5    # Step 5：版权成本表
python refresh_main.py 55   # Step 5.5：Detail API（并发抓取）
python refresh_main.py 6    # Step 6：风神 datawind
python refresh_main.py merge # Step 7：合并导出 Excel
```

---

## 五、各步详解

### Step 1 — 观阅排期日历
- 接口：`GET https://guanyue.zhangyue-inc.com/guanyue/shortplay/calendar/list`
- 参数：`type=ad_serving, is_new=1, production_format=1`
- 按 `project_id` 去重，保留最早排期时间，cohort 格式为 YYYY-MM

### Step 2 — 观阅生产资料
- 接口：`GET https://guanyue.zhangyue-inc.com/guanyue/shortplay/list`
- 过滤条件：`production_method=self_made AND production_format=1`

### Step 3 — 飞书基础信息表
- 工具：`lark-cli sheets +read`
- 范围：A1:S500（注意是 S500，不是 S600）
- 读取字段：生产团队(K)、主编(L)、导演(M)、编剧(N)、CP方(O)、集数(P)、时长(Q)、渠道(F)、题材(G)、受众(H)、IP改编(I)、剧本质量分(S)

### Step 4 — Gaia 收入数据
- 接口：`POST https://gaia.zhangyue-inc.com/gaia/v1/open_api/real_report/play/let/data`
- 每批 100 个项目，两次调用（主渠道 + 端原生/红果）

### Step 5 — 版权成本
- 工具：`lark-cli sheets +read`
- 范围：A2:R2000，列 K~Q 累加（**不用 R 列**，R 列含公式会返回文本）

### Step 5.5 — Detail API（10并发）
- 观阅 Detail 接口补充：主编、集数、渠道分类（红果/投流）、演员、导演
- 两步：① 获取 short_play_id → ② 获取演员/导演等

### Step 6 — 风神 datawind MCP
- 用于补充 KOC 数据（全时段）以及端原生/红果近两月数据（Gaia 有结算延迟）
- API Key 配置在 `~/.config/bigdata-skill/.api-key` 或环境变量 `BIGDATA_API_KEY`

### Step 7 — 合并导出
- 将 Step 1-6 的临时 JSON 合并，按字段优先级取数
- 输出 Excel，按总收入降序排列

---

## 六、输出规格

- **路径**：`~/Desktop/短剧/真人剧项目资料库_{YYYYMMDD_HHMMSS}.xlsx`
- **列数**：42 列（与训练集格式完全一致）
- **排序**：按总收入降序
- **临时文件**：各 step 的中间 JSON 保存在同一目录，供 merge 复用

### 42 列清单

| 序号 | 字段 |
|------|------|
| 1 | 项目ID |
| 2 | 项目名称 |
| 3 | 体裁 |
| 4 | 渠道分类（投流剧/红果剧） |
| 5 | 剧本质量分 |
| 6 | 演员 |
| 7 | 题材 |
| 8 | 受众（男频/女频/世情） |
| 9 | 编剧 |
| 10 | 导演 |
| 11 | 主编 |
| 12 | 集数 |
| 13 | IP改编 |
| 14 | 生产团队 |
| 15 | CP方 |
| 16 | 时长(分钟) |
| 17 | 责编 |
| 18 | 上线月份 |
| 19 | 总收入(元) |
| 20 | 总毛利(元) |
| 21 | 版权成本(元) |
| 22-23 | 三方_收入 / 三方_毛利 |
| 24-25 | 端原生_收入 / 端原生_毛利 |
| 26-27 | 红果_收入 / 红果_毛利 |
| 28-30 | IAP分销_收入 / IAP分销_毛利 / IAP分销_分成 |
| 31-33 | IAA分销_收入 / IAA分销_毛利 / IAA分销_分成 |
| 34-36 | IAP自投_收入 / IAP自投_毛利 / IAP自投_消耗 |
| 37-39 | IAA自投_收入 / IAA自投_毛利 / IAA自投_消耗 |
| 40-42 | KOC_收入 / KOC_分成 / KOC_利润 |

---

## 七、数据清洗规则

### 7.1 空值标准化
`\N`、`/`、`''`、`None` → `None`

### 7.2 剧本质量分
- `\`、`\N` → `None`
- `>= 50` → 除以 10（如 85 → 8.5）
- 其他原始值保留

### 7.3 生产团队（双层映射，禁止直接写英文）
```
飞书K列值 → feishu_letter_map → guanyue_code_map
```
禁止直接以英文代码（如 `skit_center`）写入输出表。

| 英文代码 | 中文名称 |
|---------|---------|
| `l_skit_group` | L团队 |
| `skit_center` | K团队 |
| `q_team` | Q团队 |
| `star_team` | 星辰工作室（归属Q团队）|
| `q_skit_group` | 惊雷工作室（归属Q团队）|
| `s_team` / `S_team` | S |
| `m_team` / `M_team` | M |
| `a_team` / `A_team` | A |
| `r_team` / `R_team` | R |
| `y_team` / `Y_team` | Y |
| `i_team` | i团队 |
| `C_team` | C |
| `content_center` | 内容中台 |
| `import_project_team` | 引入项目 |

### 7.4 题材 / 受众 TG 代码映射

| 代码前缀 | 题材分类 |
|---------|---------|
| TG0001 / TG0008-TG0014 | 男频 / 男频-子分类 |
| TG0002 / TG0015-TG0023 / TG0156 | 女频 / 女频-子分类 |
| TG0003 / TG0024 | 世情 / 世情-其他 |

---

## 八、字段优先级（多数据源时）

| 字段 | 优先级1 | 优先级2 | 优先级3 |
|------|---------|---------|---------|
| 主编 | 飞书 L 列 | Detail API | 观阅生产资料 |
| 集数 | 飞书 P 列 | Detail episode_count | — |
| 渠道分类 | 飞书 F 列 | Detail API | 投流剧（默认）|
| 导演 | 飞书 M 列 | Detail episode_directors | — |
| 编剧 | 飞书 N 列 | 观阅 dramatist | — |
| 项目名称 | 观阅 name | — | — |
| 端原生/红果 | Gaia 数据 | 风神 DR（取 max）| — |

---

## 九、常见问题

| 症状 | 解决方案 |
|------|---------|
| 观阅 API 401 | x-token 过期，浏览器 F12 重新获取并更新脚本 |
| Gaia 返回空数据 | Bearer token 过期，重新获取 |
| lark-cli 读取失败 | `lark-cli auth login --domain sheets` 重新登录 |
| MCP session 错误 | 重试一次，Step 6 有自动续期 |
| 端原生/红果全为 0 | 检查风神看板数据是否在近两月范围内 |
| 生产团队显示英文 | 新英文代码未加入映射表，需手动补充 |
| 剧本质量分 > 100 | 已在脚本中自动处理（>=50 除以 10）|
| 脚本找不到 | cd 到脚本所在目录，或用绝对路径运行 |

---

## 十、相关文档

| 文档 | 链接 |
|------|------|
| 完整技术文档 | https://q7w8vltyes.feishu.cn/wiki/NhMMwXmkUijtifkPkaqcAgklnhe |
| SOP 文档 | https://q7w8vltyes.feishu.cn/docx/DturdOg6woJbidxBZu2cW9Yvnfh |
| 真人剧盈亏预测 | 配合 `drama-prediction` skill 使用 |
