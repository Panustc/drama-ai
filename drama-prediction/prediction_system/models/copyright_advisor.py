# -*- coding: utf-8 -*-
"""
版权费建议工具 v2 - 优化版
结合盈亏平衡分析 + 同类项目参考，给出版权费建议
优化：只训练一次模型，批量预测不同版权成本
"""
import pandas as pd
import numpy as np
import sys
import os

# 从发布包根目录导入配置和兄弟模块
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import STRATEGIES, HEAT_DATA, DATA_REVENUE
from models.revenue_margin import (
    PERSON_FEATURES, CATEGORY_FEATURES, REVENUE_FEATURES, MARGIN_FEATURES,
    load_and_preprocess_data, build_revenue_features,
    calc_person_level, calc_individual_levels,
    calc_3month_avg, calc_heat_trend,
    get_combo_level, get_indiv_level,
    RevenuePredictionModel, MarginPredictionModel,
)


def find_breakeven_point(project_info, data_path, strategy='neutral',
                         min_cost=50000, max_cost=1500000, step=50000,
                         default_cost_honguo=700000, default_cost_touliu=350000):
    """
    盈亏平衡分析：找到使预测毛利≈版权成本的平衡点
    优化版：只训练一次模型，批量预测

    参数:
        project_info: 项目信息字典（不含版权成本）
        data_path: 训练数据路径
        strategy: 预测策略 ('conservative', 'neutral', 'optimistic')
        min_cost: 最小测试成本（默认5万）
        max_cost: 最大测试成本（默认150万）
        step: 测试步长（默认5万，加快速度）
        default_cost_honguo: 红果剧默认版权成本（默认70万）
        default_cost_touliu: 投流剧默认版权成本（默认35万）

    返回:
        {
            'breakeven_cost': 盈亏平衡点版权成本,
            'breakeven_revenue': 平衡点对应的预测收入,
            'breakeven_margin': 平衡点对应的预测毛利,
            'cost_revenue_curve': [(成本, 收入, 毛利), ...],
            'max_profitable_cost': 最大盈利成本（预测毛利>成本的最大值）,
            'default_cost': 使用的默认版权成本,
            'default_revenue': 默认成本下的预测收入,
            'default_margin': 默认成本下的预测毛利
        }
    """
    print('   加载训练数据...')
    # 加载数据
    dv = load_and_preprocess_data(data_path)
    dv = build_revenue_features(dv)

    # 确定默认版权成本（用于收入预测）
    if '红果' in project_info['渠道分类'] or '纯分成' in project_info['渠道分类']:
        default_cost = default_cost_honguo
        cost_type = '红果剧'
    else:
        default_cost = default_cost_touliu
        cost_type = '投流剧'

    print(f'   项目类型：{cost_type}，默认版权成本：{default_cost/10000:.1f}万')

    # 计算全局等级
    print('   计算人员等级...')
    global_combo_rev = {}
    global_indiv_rev = {}
    global_combo_mar = {}
    global_indiv_mar = {}
    for pc in PERSON_FEATURES:
        global_combo_rev[pc] = calc_person_level(dv, pc, '总收入(元)')
        global_indiv_rev[pc] = calc_individual_levels(dv, pc, '总收入(元)')
        global_combo_mar[pc] = calc_person_level(dv, pc, '总毛利(元)')
        global_indiv_mar[pc] = calc_individual_levels(dv, pc, '总毛利(元)')

    # 策略配置（从 config 统一导入，避免循环依赖）
    default_level = STRATEGIES[strategy]['default_level']
    actor_level = STRATEGIES[strategy]['actor_level']

    # 训练集人员等级（收入）
    for pc in PERSON_FEATURES:
        dv[pc+'组合等级'] = dv[pc].apply(lambda x: get_combo_level(x, {}, global_combo_rev[pc], 2))
        dv[pc+'个体等级'] = dv[pc].apply(lambda x: get_indiv_level(x, {}, global_indiv_rev[pc], 2))

    # 训练收入模型
    print('   训练收入预测模型...')
    X_train_rev = dv[REVENUE_FEATURES].fillna(0).values
    y_train_rev = dv['总收入(元)'].values
    rev_model = RevenuePredictionModel()
    rev_model.fit(X_train_rev, y_train_rev)

    # 训练集人员等级（毛利）
    for pc in PERSON_FEATURES:
        dv[pc+'组合等级_margin'] = dv[pc].apply(lambda x: get_combo_level(x, {}, global_combo_mar[pc], 2))
        dv[pc+'个体等级_margin'] = dv[pc].apply(lambda x: get_indiv_level(x, {}, global_indiv_mar[pc], 2))

    # 训练毛利模型
    print('   训练毛利预测模型...')
    X_train_margin = dv[MARGIN_FEATURES].fillna(0).values
    y_train_margin = dv['总毛利(元)'].values
    margin_model = MarginPredictionModel()
    margin_model.fit(X_train_margin, y_train_margin)

    # 先用默认版权成本预测一次（作为参考）
    print(f'   使用默认版权成本{default_cost/10000:.1f}万预测收入...')
    proj_default = project_info.copy()
    proj_default['版权成本(元)'] = default_cost

    # 构建默认项目特征
    default_df = pd.DataFrame([proj_default])
    default_df['剧本质量分_clean'] = default_df['剧本质量分']
    default_df['单集成本'] = default_df['版权成本(元)'] / default_df['集数']
    default_df['IP改编_bin'] = default_df['IP改编'].apply(lambda x: 1 if x == '是' else 0)
    default_df['log_版权'] = np.log1p(default_df['版权成本(元)'])
    default_df['热力值'] = default_df['上线月份'].apply(lambda x: HEAT_DATA.get(x, 12.5))
    default_df['热力值_3月均'] = default_df['上线月份'].apply(lambda x: calc_3month_avg(x, HEAT_DATA))
    year_avg = np.mean(list(HEAT_DATA.values()))
    default_df['热力值_偏离年均'] = default_df['热力值'] - year_avg
    default_df['热力值_每项目'] = default_df['生产团队'].apply(
        lambda x: dv[dv['生产团队']==x]['热力值'].mean() if x in dv['生产团队'].values else dv['热力值'].mean()
    )
    default_df['热力值_趋势'] = default_df['上线月份'].apply(lambda x: calc_heat_trend(x, HEAT_DATA))
    default_df['是618双11'] = default_df['上线月份'].apply(
        lambda x: 1 if x in ['2025-06', '2025-11', '2026-06', '2026-11'] else 0
    )

    # 类别编码
    for col in CATEGORY_FEATURES:
        le_map = dict(zip(dv[col], dv[col+'_le']))
        default_df[col+'_le'] = default_df[col].apply(lambda x: le_map.get(x, dv[col+'_le'].mode()[0]))

    # 人员等级
    for pc in PERSON_FEATURES:
        if pc == '演员':
            level = actor_level
        else:
            level = default_level
        combo = get_combo_level(project_info[pc], {}, global_combo_rev[pc], level)
        indiv = get_indiv_level(project_info[pc], {}, global_indiv_rev[pc], default_level)
        default_df[pc+'组合等级'] = combo
        default_df[pc+'个体等级'] = indiv

    # 预测默认收入
    X_default_rev = default_df[REVENUE_FEATURES].fillna(0).values
    default_revenue = rev_model.predict(X_default_rev)[0]

    # 预测默认毛利
    default_df['总收入(元)'] = default_revenue
    for pc in PERSON_FEATURES:
        if pc == '演员':
            level = actor_level
        else:
            level = default_level
        combo = get_combo_level(project_info[pc], {}, global_combo_mar[pc], level)
        indiv = get_indiv_level(project_info[pc], {}, global_indiv_mar[pc], default_level)
        default_df[pc+'组合等级_margin'] = combo
        default_df[pc+'个体等级_margin'] = indiv

    X_default_margin = default_df[MARGIN_FEATURES].fillna(0).values
    default_margin = margin_model.predict(X_default_margin, default_revenue)[0]

    print(f'   默认预测：收入{default_revenue/10000:.1f}万，毛利{default_margin/10000:.1f}万，净利润{(default_margin-default_cost)/10000:.1f}万')

    # 批量构建不同版权成本的项目
    print(f'   批量测试版权成本（{min_cost//10000}万-{max_cost//10000}万，步长{step//10000}万）...')
    test_costs = list(range(min_cost, max_cost + step, step))
    all_projects = []

    for cost in test_costs:
        proj = project_info.copy()
        proj['版权成本(元)'] = cost
        all_projects.append(proj)

    # 批量特征工程
    batch_df = pd.DataFrame(all_projects)
    batch_df['剧本质量分_clean'] = batch_df['剧本质量分']
    batch_df['单集成本'] = batch_df['版权成本(元)'] / batch_df['集数']
    batch_df['IP改编_bin'] = batch_df['IP改编'].apply(lambda x: 1 if x == '是' else 0)
    batch_df['log_版权'] = np.log1p(batch_df['版权成本(元)'])
    batch_df['热力值'] = batch_df['上线月份'].apply(lambda x: HEAT_DATA.get(x, 12.5))
    batch_df['热力值_3月均'] = batch_df['上线月份'].apply(lambda x: calc_3month_avg(x, HEAT_DATA))
    year_avg = np.mean(list(HEAT_DATA.values()))
    batch_df['热力值_偏离年均'] = batch_df['热力值'] - year_avg
    batch_df['热力值_每项目'] = batch_df['生产团队'].apply(
        lambda x: dv[dv['生产团队']==x]['热力值'].mean() if x in dv['生产团队'].values else dv['热力值'].mean()
    )
    batch_df['热力值_趋势'] = batch_df['上线月份'].apply(lambda x: calc_heat_trend(x, HEAT_DATA))
    batch_df['是618双11'] = batch_df['上线月份'].apply(
        lambda x: 1 if x in ['2025-06', '2025-11', '2026-06', '2026-11'] else 0
    )

    # 类别编码
    for col in CATEGORY_FEATURES:
        le_map = dict(zip(dv[col], dv[col+'_le']))
        batch_df[col+'_le'] = batch_df[col].apply(lambda x: le_map.get(x, dv[col+'_le'].mode()[0]))

    # 人员等级（收入）
    for pc in PERSON_FEATURES:
        if pc == '演员':
            level = actor_level
        else:
            level = default_level

        combo = get_combo_level(project_info[pc], {}, global_combo_rev[pc], level)
        indiv = get_indiv_level(project_info[pc], {}, global_indiv_rev[pc], default_level)

        batch_df[pc+'组合等级'] = combo
        batch_df[pc+'个体等级'] = indiv

    # 批量预测收入
    X_batch_rev = batch_df[REVENUE_FEATURES].fillna(0).values
    revenue_preds = rev_model.predict(X_batch_rev)

    # 批量预测毛利
    batch_df['总收入(元)'] = revenue_preds

    # 人员等级（毛利）
    for pc in PERSON_FEATURES:
        if pc == '演员':
            level = actor_level
        else:
            level = default_level

        combo = get_combo_level(project_info[pc], {}, global_combo_mar[pc], level)
        indiv = get_indiv_level(project_info[pc], {}, global_indiv_mar[pc], default_level)

        batch_df[pc+'组合等级_margin'] = combo
        batch_df[pc+'个体等级_margin'] = indiv

    X_batch_margin = batch_df[MARGIN_FEATURES].fillna(0).values
    margin_preds = margin_model.predict(X_batch_margin, revenue_preds)

    # 分析结果 - 找到最接近盈亏平衡的点（预测毛利≈版权成本）
    cost_revenue_curve = list(zip(test_costs, revenue_preds, margin_preds))

    breakeven_cost = 0
    breakeven_revenue = 0
    breakeven_margin = 0
    max_profitable_cost = 0
    min_diff = float('inf')

    for cost, rev, margin in cost_revenue_curve:
        # 找最接近盈亏平衡的点
        diff = abs(margin - cost)
        if diff < min_diff:
            min_diff = diff
            breakeven_cost = cost
            breakeven_revenue = rev
            breakeven_margin = margin

        # 找最大盈利成本
        if margin > cost:
            max_profitable_cost = cost

    return {
        'breakeven_cost': breakeven_cost,
        'breakeven_revenue': breakeven_revenue,
        'breakeven_margin': breakeven_margin,
        'cost_revenue_curve': cost_revenue_curve,
        'max_profitable_cost': max_profitable_cost,
        'default_cost': default_cost,
        'default_revenue': default_revenue,
        'default_margin': default_margin
    }


def get_similar_projects_reference(project_info, data_path):
    """
    同类项目参考：找历史上相似且盈利的项目，统计版权成本

    参数:
        project_info: 项目信息字典
        data_path: 训练数据路径

    返回:
        {
            'similar_count': 同类项目数,
            'profitable_count': 盈利项目数,
            'cost_median': 版权成本中位数,
            'cost_p75': 版权成本75分位,
            'cost_p90': 版权成本90分位,
            'profit_rate': 盈利率,
            'avg_revenue': 平均收入,
            'avg_margin': 平均毛利,
            'cost_revenue_pattern': 版权成本-收入分段统计
        }
    """
    df = pd.read_excel(data_path)

    # 筛选同类项目（题材+受众）
    similar = df[
        (df['题材'] == project_info['题材']) &
        (df['受众'] == project_info['受众'])
    ].copy()

    if len(similar) == 0:
        return None

    # 筛选盈利项目
    profitable = similar[similar['总毛利(元)'] > similar['版权成本(元)']].copy()

    # 分析版权成本-收入关系（分段统计）
    cost_revenue_pattern = None
    if len(similar) >= 20:  # 样本量足够才分析
        bins = [0, 200000, 300000, 400000, 500000, 10000000]
        labels = ['<20万', '20-30万', '30-40万', '40-50万', '>50万']
        similar['版权分段'] = pd.cut(similar['版权成本(元)'], bins=bins, labels=labels)

        pattern = similar.groupby('版权分段', observed=True).agg({
            '总收入(元)': ['count', 'mean', 'median'],
            '总毛利(元)': 'mean'
        }).reset_index()

        pattern.columns = ['版权分段', '项目数', '平均收入', '中位数收入', '平均毛利']

        # 只保留项目数>=3的区间
        pattern = pattern[pattern['项目数'] >= 3]

        if len(pattern) >= 3:  # 至少3个区间才有意义
            cost_revenue_pattern = pattern.to_dict('records')

    if len(profitable) == 0:
        return {
            'similar_count': len(similar),
            'profitable_count': 0,
            'cost_median': 0,
            'cost_p75': 0,
            'cost_p90': 0,
            'profit_rate': 0,
            'avg_revenue': similar['总收入(元)'].mean(),
            'avg_margin': similar['总毛利(元)'].mean(),
            'cost_revenue_pattern': cost_revenue_pattern
        }

    return {
        'similar_count': len(similar),
        'profitable_count': len(profitable),
        'cost_median': profitable['版权成本(元)'].median(),
        'cost_p75': profitable['版权成本(元)'].quantile(0.75),
        'cost_p90': profitable['版权成本(元)'].quantile(0.90),
        'profit_rate': len(profitable) / len(similar),
        'avg_revenue': profitable['总收入(元)'].mean(),
        'avg_margin': profitable['总毛利(元)'].mean(),
        'cost_revenue_pattern': cost_revenue_pattern
    }


def recommend_copyright_cost(project_info, data_path, target_roi=0.2):
    """
    综合建议版权费

    参数:
        project_info: 项目信息字典（不含版权成本）
        data_path: 训练数据路径
        target_roi: 目标ROI（默认20%）

    返回:
        {
            'conservative': 保守建议,
            'neutral': 中性建议,
            'aggressive': 激进建议,
            'breakeven_analysis': 盈亏平衡分析结果,
            'similar_reference': 同类项目参考,
            'recommendation_logic': 建议逻辑说明
        }
    """
    print('正在分析项目...')
    print('1/3 盈亏平衡分析（中性策略）...')

    # 盈亏平衡分析（使用中性策略）
    breakeven = find_breakeven_point(project_info, data_path, strategy='neutral')

    print('2/3 同类项目参考...')

    # 同类项目参考
    similar = get_similar_projects_reference(project_info, data_path)

    print('3/3 生成建议...')

    # 综合建议逻辑
    breakeven_cost = breakeven['breakeven_cost']
    max_profitable = breakeven['max_profitable_cost']

    # 保守建议：盈亏平衡点 × 0.7（留30%安全边际）
    conservative = int(breakeven_cost * 0.7)

    # 中性建议：盈亏平衡点 × 0.85（留15%安全边际）
    neutral = int(breakeven_cost * 0.85)

    # 激进建议：盈亏平衡点 × 1.0（刚好盈亏平衡）
    aggressive = int(breakeven_cost * 1.0)

    # 如果有同类项目参考，调整建议
    if similar and similar['profitable_count'] >= 5:
        # 保守建议不超过同类中位数
        conservative = min(conservative, int(similar['cost_median']))
        # 中性建议参考同类75分位
        neutral = min(neutral, int(similar['cost_p75']))
        # 激进建议参考同类90分位
        aggressive = min(aggressive, int(similar['cost_p90']))

    # 建议逻辑说明
    logic = []
    logic.append(f"盈亏平衡点：{breakeven_cost/10000:.1f}万（预测收入{breakeven['breakeven_revenue']/10000:.1f}万）")

    if similar and similar['profitable_count'] >= 5:
        logic.append(f"同类盈利项目（{similar['profitable_count']}个）：中位数{similar['cost_median']/10000:.1f}万，75分位{similar['cost_p75']/10000:.1f}万")
        logic.append(f"同类盈利率：{similar['profit_rate']*100:.1f}%")
    elif similar:
        logic.append(f"同类项目较少（{similar['similar_count']}个），其中盈利{similar['profitable_count']}个")
    else:
        logic.append("数据库中无同类项目（题材+受众）")

    logic.append(f"保守建议：盈亏平衡点×0.7（留30%安全边际）")
    logic.append(f"中性建议：盈亏平衡点×0.85（留15%安全边际）")
    logic.append(f"激进建议：盈亏平衡点×1.0（刚好盈亏平衡）")

    return {
        'conservative': conservative,
        'neutral': neutral,
        'aggressive': aggressive,
        'breakeven_analysis': breakeven,
        'similar_reference': similar,
        'recommendation_logic': logic
    }


def print_recommendation(recommendation, project_info):
    """打印版权费建议报告"""
    print('\n' + '='*80)
    print('版权费建议报告')
    print('='*80)

    print(f'\n📋 项目信息：')
    print(f'   题材：{project_info["题材"]} | 受众：{project_info["受众"]} | 渠道：{project_info["渠道分类"]}')
    print(f'   集数：{project_info["集数"]}集 | 剧本质量：{project_info["剧本质量分"]}分')
    print(f'   演员：{project_info["演员"]}')
    print(f'   导演：{project_info["导演"]}')

    breakeven = recommendation['breakeven_analysis']

    print(f'\n📊 默认版权成本预测（{breakeven["default_cost"]/10000:.1f}万）：')
    print(f'   预测收入：{breakeven["default_revenue"]/10000:.1f}万')
    print(f'   预测毛利：{breakeven["default_margin"]/10000:.1f}万')
    print(f'   净利润：{(breakeven["default_margin"]-breakeven["default_cost"])/10000:+.1f}万')
    if breakeven["default_margin"] > breakeven["default_cost"]:
        print(f'   结论：✓ 盈利')
    else:
        print(f'   结论：✗ 亏损')

    print(f'\n💰 版权费建议：')
    print(f'   保守建议：≤ {recommendation["conservative"]/10000:.1f}万（留30%安全边际）')
    print(f'   中性建议：≤ {recommendation["neutral"]/10000:.1f}万（留15%安全边际）⭐推荐')
    print(f'   激进建议：≤ {recommendation["aggressive"]/10000:.1f}万（刚好盈亏平衡）')

    print(f'\n📈 盈亏平衡分析：')
    print(f'   盈亏平衡点：{breakeven["breakeven_cost"]/10000:.1f}万')
    print(f'   平衡点预测收入：{breakeven["breakeven_revenue"]/10000:.1f}万')
    print(f'   平衡点预测毛利：{breakeven["breakeven_margin"]/10000:.1f}万')
    print(f'   说明：当版权成本={breakeven["breakeven_cost"]/10000:.1f}万时，预测毛利≈版权成本（盈亏平衡）')
    if breakeven['max_profitable_cost'] > 0:
        print(f'   最大盈利成本：{breakeven["max_profitable_cost"]/10000:.1f}万（超过此成本预测亏损）')

    print(f'\n📊 同类项目参考（{project_info["题材"]}+{project_info["受众"]}）：')
    similar = recommendation['similar_reference']
    if similar and similar['profitable_count'] >= 5:
        print(f'   同类项目数：{similar["similar_count"]}个，其中盈利{similar["profitable_count"]}个（{similar["profit_rate"]*100:.1f}%）')
        print(f'   盈利项目版权成本：中位数{similar["cost_median"]/10000:.1f}万，75分位{similar["cost_p75"]/10000:.1f}万，90分位{similar["cost_p90"]/10000:.1f}万')
        print(f'   盈利项目平均收入：{similar["avg_revenue"]/10000:.1f}万')
        print(f'   盈利项目平均毛利：{similar["avg_margin"]/10000:.1f}万')

        # 版权成本-收入关系分析
        if similar['cost_revenue_pattern']:
            print(f'\n   ⚠️  版权成本-收入关系分析（同类项目历史数据）：')
            print(f'   {"版权成本区间":<12} {"项目数":<8} {"平均收入":<12} {"中位数收入":<12}')
            print(f'   {"-"*50}')
            for row in similar['cost_revenue_pattern']:
                print(f'   {row["版权分段"]:<12} {row["项目数"]:<8} {row["平均收入"]/10000:>8.1f}万   {row["中位数收入"]/10000:>8.1f}万')

            # 判断是否存在非单调关系
            revenues = [row["平均收入"] for row in similar['cost_revenue_pattern']]
            is_monotonic = all(revenues[i] <= revenues[i+1] for i in range(len(revenues)-1))

            if not is_monotonic:
                print(f'\n   💡 注意：历史数据显示版权成本与收入不是简单的正相关关系')
                print(f'       可能存在"性价比最优区间"，建议结合实际情况判断')

    elif similar:
        print(f'   同类项目较少（{similar["similar_count"]}个），其中盈利{similar["profitable_count"]}个')
        print(f'   建议参考盈亏平衡分析')
    else:
        print(f'   数据库中无同类项目')
        print(f'   建议参考盈亏平衡分析')

    print(f'\n💡 建议逻辑：')
    for i, logic in enumerate(recommendation['recommendation_logic'], 1):
        print(f'   {i}. {logic}')

    print('\n' + '='*80)


def main():
    """示例：预测版权费建议"""

    # 真实项目：被实习生打假后，全公司的人急了
    project_info = {
        '项目名称': '被实习生打假后，全公司的人急了',
        '集数': 31,
        '剧本质量分': 8.5,
        '生产团队': 'K',
        '题材': '女频-打脸',
        '受众': '女频',
        '渠道分类': '投流剧',
        '上线月份': '2026-04',
        'IP改编': '是',
        '演员': '杨雪儿',
        '导演': '向芳林',
        '编剧': '葳光',
        '主编': '山山',
        '责编': '未知'
    }

    data_path = DATA_REVENUE

    # 生成建议
    recommendation = recommend_copyright_cost(project_info, data_path)

    # 打印报告
    print_recommendation(recommendation, project_info)


if __name__ == '__main__':
    main()
