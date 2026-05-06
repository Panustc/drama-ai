# CLAUDE.md — drama-ai 开发规范

## 项目背景

**drama-ai** 是一个真人短剧盈利预测与生产资料管理的 AI 工程系统，包含两个核心 Skill：
- `drama-prediction`：基于机器学习的盈亏预测模型
- `refresh_drama_data`：多数据源 ETL Pipeline

## 核心数据

- **训练集**：`drama-prediction/prediction_system/data/drama_revenue_20260505.xlsx`
- **规模**：804 条项目，42 个特征变量
- **时间范围**：2025-01 ~ 2026-04

## 机器学习模型架构

### 收入预测（v2.1）
- **方法**：四区间 XGBoost 混合策略
- **特征**：26 个（版权、集数、剧本质量分、热力值 + 演员/导演/编剧/主编/责编的组合等级 + 个体等级）
- **关键创新**：演员组合等级占收入预测权重 30.3%，是最重要的单一特征
- **性能**：MAE = 59.8 万，R² = 0.80

### 毛利预测（v2.1）
- **方法**：GradientBoosting 回归，17 特征
- **性能**：MAE = 12.4 万，R² = 0.90

### 渠道分配（v1.1）
- 三层分级：Layer 1 主力（IAA/IAP自投、分销）→ Layer 2 关联（端原生、红果）→ Layer 3 固定（KOC 10%、三方 2%）
- **性能**：端到端渠道加权 MAE = 32.9 万

## 版权费建议逻辑
- 盈亏平衡点 = 预测毛利 ≈ 版权成本
- 保守 = 平衡点 × 0.7（30% 安全边际）
- 中性 = 平衡点 × 0.85（15% 安全边际）⭐
- 激进 = 平衡点 × 1.0

## 生产团队映射
| 英文代码 | 中文名称 |
|---|---|
| l_skit_group | L团队 |
| skit_center | K团队 |
| q_team | Q团队 |
| star_team | 星辰工作室 |
| q_skit_group | 惊雷工作室 |
| 其他 | 对应字母+_team |

## 开发规范
- 每次修改模型后，必须用已知真实项目做虚构项目验证（`scripts/predict_synthetic.py`）
- 版权费建议仅作参考，最终决策需结合审批报告中的同类项目锚点

## 相关文档
- 飞书技术文档：https://q7w8vltyes.feishu.cn/wiki/NhMMwXmkUijtifkPkaqcAgklnhe
