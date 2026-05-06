---
name: refresh_drama_data
version: 3.0.0
description: "真人自制剧生产资料库刷新。从观阅、Gaia、飞书、风神等多数据源获取数据，合并后生成42列Excel。触发词：数据刷新、refresh_drama_data、真人剧资料库、SOP、数据更新"
---

# 真人自制剧生产资料库刷新 Skill

> **完整说明文档**: `README.md`（含各步详解、数据规格、故障排除）
> **SOP 文档**: https://q7w8vltyes.feishu.cn/docx/DturdOg6woJbidxBZu2cW9Yvnfh
> **输出**: `~/Desktop/短剧/真人剧项目资料库_{YYYYMMDD_HHMMSS}.xlsx`（42列）

---

## ⭐ 首次使用检查清单（接收方必读）

运行前必须全部确认，否则脚本会失败：

- [ ] **观阅 x-token** → 浏览器打开 https://guanyue.zhangyue-inc.com，F12 抓包任意请求 Headers 里的 `x-token`
- [ ] **Gaia Bearer token** → 同上 F12，找 `Authorization: Bearer xxx`，完整字符串（含 Bearer 前缀）
- [ ] **Gaia cookie token_key** → 同上 F12，找 `cookie: token_key=xxx` 中的值
- [ ] **Python 3.14+** → 运行 `python --version` 确认
- [ ] **lark-cli 已登录** → 运行 `lark-cli auth status` 确认
- [ ] **风神 API Key（Step 6 需要）** → 配置方式二选一：① 运行 `refresh_main.py setup <你的API_KEY>` 或 ② 在 `~/.config/bigdata-skill/.api-key` 文件中写入 API Key
- [ ] **已配置 token** → 打开 `refresh_main.py` 顶部配置区，填入上述三个 token
- [ ] **运行测试** → 在 Claude Code 中说"数据刷新"，或手动运行 `python refresh_main.py all`

> 三个 token 为个人凭证，**必须用自己的**，无法通用。
> lark-cli 登录方式：`lark-cli auth login`
> 风神 API Key 初始化：`python mcp_client.py setup <API_KEY>`

---

## 一、安装

将本 skill 文件夹解压后放到 Claude Code skills 目录：

```
Windows: C:\Users\{你的用户名}\.claude\skills\refresh_drama_data\
Mac:     ~/.claude/skills/refresh_drama_data/
```

确认 `C:\Users\{用户名}\.claude\skills\refresh_drama_data\SKILL.md` 文件存在，即为安装成功。

---

## 二、配置 token

打开 `refresh_main.py` 顶部【配置】区域，填入你自己的凭证：

```python
GUANYUE_X_TOKEN = "你的x-token"
GAIA_TOKEN = "Bearer 你的完整token"
GAIA_COOKIE = "你的cookie值"
```

**获取方式**：浏览器 F12 → Network → 任意请求 Headers 中找。

**更安全的方式（环境变量）**：
```powershell
$env:GUANYUE_X_TOKEN="你的x-token"
$env:GAIA_TOKEN="Bearer 你的token"
$env:GAIA_COOKIE="你的cookie值"
```
→ 环境变量优先级高于脚本中的占位符。

---

## 三、运行

```powershell
# 通过 Claude Code（推荐）：直接说"数据刷新"或"refresh_drama_data"

# 或命令行运行：
python refresh_main.py all
```

| 命令 | 说明 |
|------|------|
| `python refresh_main.py all` | 全流程刷新 Step 1-7（推荐） |
| `python refresh_main.py 1` | Step 1：观阅排期日历 |
| `python refresh_main.py 2` | Step 2：观阅生产资料 |
| `python refresh_main.py 3` | Step 3：飞书基础信息表 |
| `python refresh_main.py 4` | Step 4：Gaia 收入数据 |
| `python refresh_main.py 5` | Step 5：版权成本表 |
| `python refresh_main.py 55` | Step 5.5：Detail API |
| `python refresh_main.py 6` | Step 6：风神 datawind |
| `python refresh_main.py merge` | Step 7：合并导出 Excel |

---

## 四、前置依赖

| 工具 | 说明 |
|------|------|
| Python | 3.14+，含 requests、pandas、openpyxl |
| lark-cli | 已登录飞书，用于读取飞书表格 |
| 风神 API Key | Step 6 可选，配置在 `~/.config/bigdata-skill/.api-key` |

---

## 五、目录结构

```
refresh_drama_data/
├── SKILL.md          ← Claude Code skill 入口（本文件）
├── README.md         ← 完整说明文档
├── refresh_main.py   ← 主脚本（需先配置 token）
├── mcp_client.py     ← 风神 MCP 客户端
└── CHANGELOG.md     ← 变更日志
```
