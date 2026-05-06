# -*- coding: utf-8 -*-
"""
新项目预测 - 多策略版本
支持保守/中性/乐观三种预测策略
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


def predict_with_strategy(project_info, data_path, strategy='neutral',
                          actor_boost=0, director_boost=0):
    """
    使用指定策略预测项目

    参数:
        project_info: 项目信息字典
        data_path: 训练数据路径
        strategy: 'conservative', 'neutral', 'optimistic'
        actor_boost: 演员等级额外提升（-2到+2）
        director_boost: 导演等级额外提升（-2到+2）

    返回:
        预测结果字典
    """
    # 加载数据
    dv = load_and_preprocess_data(data_path)
    dv = build_revenue_features(dv)

    # 计算全局等级
    global_combo_rev = {}
    global_indiv_rev = {}
    global_combo_mar = {}
    global_indiv_mar = {}
    for pc in PERSON_FEATURES:
        global_combo_rev[pc] = calc_person_level(dv, pc, '总收入(元)')
        global_indiv_rev[pc] = calc_individual_levels(dv, pc, '总收入(元)')
        global_combo_mar[pc] = calc_person_level(dv, pc, '总毛利(元)')
        global_indiv_mar[pc] = calc_individual_levels(dv, pc, '总毛利(元)')

    # 新项目
    new = pd.DataFrame([project_info])

    # 特征工程
    new['剧本质量分_clean'] = new['剧本质量分']
    new['单集成本'] = new['版权成本(元)'] / new['集数']
    new['IP改编_bin'] = 1 if project_info['IP改编'] == '是' else 0
    new['log_版权'] = np.log1p(new['版权成本(元)'])
    new['热力值'] = HEAT_DATA.get(project_info['上线月份'], 12.5)
    new['热力值_3月均'] = calc_3month_avg(project_info['上线月份'], HEAT_DATA)
    year_avg = np.mean(list(HEAT_DATA.values()))
    new['热力值_偏离年均'] = new['热力值'] - year_avg
    new['热力值_每项目'] = dv[dv['生产团队']==project_info['生产团队']]['热力值'].mean() \
                          if project_info['生产团队'] in dv['生产团队'].values \
                          else dv['热力值'].mean()
    new['热力值_趋势'] = calc_heat_trend(project_info['上线月份'], HEAT_DATA)
    new['是618双11'] = 1 if project_info['上线月份'] in ['2025-06', '2025-11', '2026-06', '2026-11'] else 0

    # 类别编码
    for col in CATEGORY_FEATURES:
        le_map = dict(zip(dv[col], dv[col+'_le']))
        new[col+'_le'] = le_map.get(project_info[col], dv[col+'_le'].mode()[0])

    # 获取策略默认等级
    default_level = STRATEGIES[strategy]['default_level']
    actor_level = STRATEGIES[strategy]['actor_level']

    # 人员等级（收入）
    for pc in PERSON_FEATURES:
        dv[pc+'组合等级'] = dv[pc].apply(lambda x: get_combo_level(x, {}, global_combo_rev[pc], 2))
        dv[pc+'个体等级'] = dv[pc].apply(lambda x: get_indiv_level(x, {}, global_indiv_rev[pc], 2))

        # 新项目：演员用actor_level，其他用default_level
        if pc == '演员':
            combo_level = get_combo_level(project_info[pc], {}, global_combo_rev[pc], actor_level)
        else:
            combo_level = get_combo_level(project_info[pc], {}, global_combo_rev[pc], default_level)

        indiv_level = get_indiv_level(project_info[pc], {}, global_indiv_rev[pc], default_level)

        # 应用boost
        if pc == '演员':
            combo_level = max(0, min(5, combo_level + actor_boost))
        elif pc == '导演':
            combo_level = max(0, min(5, combo_level + director_boost))

        new[pc+'组合等级'] = combo_level
        new[pc+'个体等级'] = indiv_level

    # 收入预测
    X_train = dv[REVENUE_FEATURES].fillna(0).values
    y_train = dv['总收入(元)'].values
    X_new = new[REVENUE_FEATURES].fillna(0).values

    rev_model = RevenuePredictionModel()
    rev_model.fit(X_train, y_train)
    rev_pred = rev_model.predict(X_new)[0]

    # 人员等级（毛利）
    for pc in PERSON_FEATURES:
        dv[pc+'组合等级_margin'] = dv[pc].apply(lambda x: get_combo_level(x, {}, global_combo_mar[pc], 2))
        dv[pc+'个体等级_margin'] = dv[pc].apply(lambda x: get_indiv_level(x, {}, global_indiv_mar[pc], 2))

        # 新项目：演员用actor_level，其他用default_level
        if pc == '演员':
            combo_level = get_combo_level(project_info[pc], {}, global_combo_mar[pc], actor_level)
        else:
            combo_level = get_combo_level(project_info[pc], {}, global_combo_mar[pc], default_level)

        indiv_level = get_indiv_level(project_info[pc], {}, global_indiv_mar[pc], default_level)

        if pc == '演员':
            combo_level = max(0, min(5, combo_level + actor_boost))
        elif pc == '导演':
            combo_level = max(0, min(5, combo_level + director_boost))

        new[pc+'组合等级_margin'] = combo_level
        new[pc+'个体等级_margin'] = indiv_level

    # 毛利预测
    new['总收入(元)'] = rev_pred
    new['收入成本比'] = rev_pred / project_info['版权成本(元)']
    dv['收入成本比'] = dv['总收入(元)'] / dv['版权成本(元)']

    X_train_m = dv[MARGIN_FEATURES].fillna(0).values
    y_train_m = dv['总毛利(元)'].values
    X_new_m = new[MARGIN_FEATURES].fillna(0).values

    mar_model = MarginPredictionModel()
    mar_model.fit(X_train_m, y_train_m)
    mar_pred = mar_model.predict(X_new_m, np.array([rev_pred]))[0]

    # 返回结果
    copyright_cost = project_info['版权成本(元)']
    return {
        'strategy': STRATEGIES[strategy]['name'],
        'revenue': rev_pred,
        'margin': mar_pred,
        'margin_rate': mar_pred / rev_pred * 100,
        'profit': '盈利' if mar_pred > copyright_cost else '亏损',
        'profit_amount': mar_pred - copyright_cost,
        'roi': (mar_pred / copyright_cost - 1) * 100
    }


def evaluate_project(results, project_info, data_path):
    """
    评估项目风险和盈利能力

    参数:
        results: 三档策略的预测结果字典 {'conservative': {...}, 'neutral': {...}, 'optimistic': {...}}
        project_info: 项目信息字典
        data_path: 历史数据路径

    返回:
        评估报告字典
    """
    # 加载历史数据
    df = pd.read_excel(data_path)
    dv = df[df['总收入(元)'] > 0].copy()

    # 计算历史数据的ROI
    dv['ROI'] = (dv['总毛利(元)'] - dv['版权成本(元)']) / dv['版权成本(元)'] * 100

    # 使用中性策略的预测结果作为主要评估依据
    neutral = results['neutral']
    conservative = results['conservative']
    optimistic = results['optimistic']

    copyright_cost = project_info['版权成本(元)']

    # ========== 1. 收入水平定位 ==========
    revenue_percentile = (dv['总收入(元)'] < neutral['revenue']).mean() * 100

    if revenue_percentile < 10:
        revenue_level = '极低'
    elif revenue_percentile < 25:
        revenue_level = '偏低'
    elif revenue_percentile < 50:
        revenue_level = '中低'
    elif revenue_percentile < 75:
        revenue_level = '中等'
    elif revenue_percentile < 90:
        revenue_level = '中高'
    else:
        revenue_level = '高'

    # ========== 2. 盈利能力评级 ==========
    roi = neutral['roi']

    if roi < -90:
        profit_ability = '强亏损'
    elif roi < -60:
        profit_ability = '亏损'
    elif roi < 0:
        profit_ability = '微亏/保本'
    elif roi < 50:
        profit_ability = '微利'
    elif roi < 200:
        profit_ability = '盈利'
    else:
        profit_ability = '强盈利'

    # ========== 3. 风险等级 ==========
    cons_profit = conservative['profit'] == '盈利'
    neut_profit = neutral['profit'] == '盈利'
    opti_profit = optimistic['profit'] == '盈利'

    if cons_profit and neut_profit and opti_profit:
        risk_level = '低风险'
        risk_desc = '三档策略均预测盈利，项目成功概率高'
    elif neut_profit and opti_profit:
        risk_level = '中低风险'
        risk_desc = '中性和乐观策略盈利，但保守策略亏损，需关注班底质量'
    elif opti_profit:
        risk_level = '中等风险'
        risk_desc = '仅乐观策略盈利，项目成功依赖班底超预期表现'
    else:
        risk_level = '高风险'
        risk_desc = '三档策略均预测亏损，不建议投资'

    # 判断是否为边界项目
    is_boundary = abs(neutral['profit_amount']) < copyright_cost * 0.2
    if is_boundary and neut_profit:
        risk_level += '（边界项目）'
        risk_desc += '，盈亏金额接近临界点，实际表现可能波动'

    # ========== 4. 同类项目对比 ==========
    # 找同题材+受众的项目
    same_type = dv[
        (dv['题材'] == project_info['题材']) &
        (dv['受众'] == project_info['受众'])
    ]

    if len(same_type) > 0:
        same_avg_revenue = same_type['总收入(元)'].mean()
        same_profit_rate = (same_type['总毛利(元)'] > same_type['版权成本(元)']).mean() * 100
        same_percentile = (same_type['总收入(元)'] < neutral['revenue']).mean() * 100

        same_type_analysis = {
            'count': len(same_type),
            'avg_revenue': same_avg_revenue,
            'profit_rate': same_profit_rate,
            'percentile': same_percentile
        }
    else:
        same_type_analysis = None

    # ========== 5. 综合评价 ==========
    # 生成综合评价文本
    comments = []

    if risk_level.startswith('低风险'):
        comments.append('该项目预测表现优秀，三档策略均盈利')
    elif risk_level.startswith('中低风险'):
        comments.append('该项目预测为中低风险，中性策略盈利')
        if is_boundary:
            comments.append('但盈利金额较小，属于边界项目')
    elif risk_level.startswith('中等风险'):
        comments.append('该项目风险较高，仅乐观策略盈利')
    else:
        comments.append('该项目风险很高，三档策略均亏损，不建议投资')

    if roi > 0 and roi < 20:
        comments.append('投资回报率偏低，盈利能力较弱')
    elif roi > 50:
        comments.append('投资回报率良好，盈利能力较强')

    if revenue_percentile < 25:
        comments.append('预测收入较低，建议严格控制版权成本')
    elif revenue_percentile > 75:
        comments.append('预测收入较高，有较大盈利空间')

    # 版权成本建议
    if neutral['profit'] == '亏损':
        break_even_cost = neutral['margin']
        if break_even_cost > 0:
            comments.append(f'建议版权成本控制在{break_even_cost/10000:.1f}万以内以实现盈利')

    综合评价 = '。'.join(comments) + '。'

    return {
        'revenue_level': revenue_level,
        'revenue_percentile': revenue_percentile,
        'profit_ability': profit_ability,
        'roi': roi,
        'risk_level': risk_level,
        'risk_desc': risk_desc,
        'is_boundary': is_boundary,
        'same_type_analysis': same_type_analysis,
        'comprehensive_comment': 综合评价
    }


def main():
    """主函数"""
    print('='*80)
    print('新项目预测 - 多策略对比')
    print('='*80)

    data_path = DATA_REVENUE

    # 项目信息
    project_info = {
        '项目名称': '被实习生打假后，全公司的人急了',
        '版权成本(元)': 350000,
        '集数': 31,
        '剧本质量分': 8.5,
        '演员': '杨雪儿',
        '主编': '山山',
        '生产团队': 'K',
        '题材': '女频-打脸',
        '受众': '女频',
        '编剧': '葳光',
        '导演': '向芳林',
        '渠道分类': '投流剧',
        '责编': '未知',
        'IP改编': '是',
        '上线月份': '2026-04'
    }

    print(f'\n项目: {project_info["项目名称"]}')
    print(f'版权成本: {project_info["版权成本(元)"]/10000:.1f}万')
    print(f'演员: {project_info["演员"]} | 导演: {project_info["导演"]} | 编剧: {project_info["编剧"]}')

    # 三种策略预测
    print('\n' + '='*80)
    print('策略对比')
    print('='*80)

    results = {}
    for strategy_key in ['conservative', 'neutral', 'optimistic']:
        print(f'\n加载数据... ({STRATEGIES[strategy_key]["name"]})')
        result = predict_with_strategy(project_info, data_path, strategy_key)
        results[strategy_key] = result

    # 输出对比表格
    print('\n' + '='*80)
    print('预测结果对比')
    print('='*80)
    print(f'\n{"指标":<15} {"保守策略":<15} {"中性策略":<15} {"乐观策略":<15}')
    print('-'*65)
    print(f'{"预测收入":<15} {results["conservative"]["revenue"]/10000:>12.1f}万 '
          f'{results["neutral"]["revenue"]/10000:>12.1f}万 '
          f'{results["optimistic"]["revenue"]/10000:>12.1f}万')
    print(f'{"预测毛利":<15} {results["conservative"]["margin"]/10000:>12.1f}万 '
          f'{results["neutral"]["margin"]/10000:>12.1f}万 '
          f'{results["optimistic"]["margin"]/10000:>12.1f}万')
    print(f'{"预测毛利率":<15} {results["conservative"]["margin_rate"]:>12.1f}% '
          f'{results["neutral"]["margin_rate"]:>12.1f}% '
          f'{results["optimistic"]["margin_rate"]:>12.1f}%')
    print(f'{"盈亏判断":<15} {results["conservative"]["profit"]:>14} '
          f'{results["neutral"]["profit"]:>14} '
          f'{results["optimistic"]["profit"]:>14}')
    print(f'{"盈亏金额":<15} {results["conservative"]["profit_amount"]/10000:>11.1f}万 '
          f'{results["neutral"]["profit_amount"]/10000:>11.1f}万 '
          f'{results["optimistic"]["profit_amount"]/10000:>11.1f}万')
    print(f'{"投资回报率":<15} {results["conservative"]["roi"]:>11.1f}% '
          f'{results["neutral"]["roi"]:>11.1f}% '
          f'{results["optimistic"]["roi"]:>11.1f}%')

    # 推荐策略
    print('\n' + '='*80)
    print('策略说明')
    print('='*80)
    for key in ['conservative', 'neutral', 'optimistic']:
        print(f'\n{STRATEGIES[key]["name"]}:')
        print(f'  {STRATEGIES[key]["description"]}')
        print(f'  适用场景: ', end='')
        if key == 'conservative':
            print('全新班底、无历史数据、风险厌恶型决策')
        elif key == 'neutral':
            print('标准评估（推荐）- 演员组合占30.0%权重，是最关键的单一特征')
        else:
            print('精选班底、有信心的项目、风险偏好型决策')

    print('\n' + '='*80)
    print('注：中性策略已调整为"演员组合A级+其他B级"，更符合实际投资场景')
    print('='*80)

    # 项目评估报告
    print('\n' + '='*80)
    print('项目评估报告')
    print('='*80)

    evaluation = evaluate_project(results, project_info, data_path)

    # 收入水平
    print(f'\n📊 收入水平：{evaluation["revenue_level"]}（超过{evaluation["revenue_percentile"]:.1f}%的历史项目）')
    print(f'   预测收入{results["neutral"]["revenue"]/10000:.1f}万，历史中位数74.1万')

    # 盈利能力
    print(f'\n💰 盈利能力：{evaluation["profit_ability"]}（ROI {evaluation["roi"]:+.1f}%）')
    print(f'   预测毛利{results["neutral"]["margin"]/10000:.1f}万，版权成本{project_info["版权成本(元)"]/10000:.1f}万，'
          f'净{"赚" if results["neutral"]["profit_amount"] > 0 else "亏"}{abs(results["neutral"]["profit_amount"])/10000:.1f}万')

    # 风险等级
    print(f'\n⚠️  风险等级：{evaluation["risk_level"]}')
    print(f'   保守策略：{results["conservative"]["profit"]} | '
          f'中性策略：{results["neutral"]["profit"]} | '
          f'乐观策略：{results["optimistic"]["profit"]}')
    print(f'   说明：{evaluation["risk_desc"]}')

    # 同类项目对比
    if evaluation['same_type_analysis']:
        same = evaluation['same_type_analysis']
        print(f'\n📈 同类项目对比（{project_info["题材"]}+{project_info["受众"]}，共{same["count"]}个项目）：')
        print(f'   同类平均收入：{same["avg_revenue"]/10000:.1f}万')
        print(f'   同类盈利率：{same["profit_rate"]:.1f}%')
        print(f'   预测收入排名：超过{same["percentile"]:.1f}%的同类项目')
    else:
        print(f'\n📈 同类项目对比：数据库中无相同题材+受众的项目')

    # 综合评价
    print(f'\n🏷️  综合评价：')
    print(f'   {evaluation["comprehensive_comment"]}')

    print('\n' + '='*80)


if __name__ == '__main__':
    main()
