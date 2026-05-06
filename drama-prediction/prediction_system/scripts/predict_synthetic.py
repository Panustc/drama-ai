# -*- coding: utf-8 -*-
"""
短剧预测系统 - 虚构项目预测脚本
直接使用预训练模型，对虚构项目做三档策略预测
"""
import sys, os
# scripts/ 的上一级即为 prediction_system/
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_DIR = os.path.dirname(SCRIPT_DIR)
sys.path.insert(0, BASE_DIR)

import pandas as pd
import numpy as np
from config import STRATEGIES, HEAT_DATA
from models.revenue_margin import (
    PERSON_FEATURES, CATEGORY_FEATURES, REVENUE_FEATURES, MARGIN_FEATURES,
    build_revenue_features,
    calc_person_level, calc_individual_levels,
    calc_3month_avg, calc_heat_trend,
    get_combo_level, get_indiv_level,
    RevenuePredictionModel, MarginPredictionModel,
)


def predict_with_preloaded_dv(dv, project_info, strategy='neutral',
                               actor_boost=0, director_boost=0):
    """
    使用已预加载的训练数据 dv 进行预测（绕过文件路径乱码问题）
    """
    dv = dv.copy()
    dv = build_revenue_features(dv)

    global_combo_rev, global_indiv_rev = {}, {}
    global_combo_mar, global_indiv_mar = {}, {}
    for pc in PERSON_FEATURES:
        global_combo_rev[pc] = calc_person_level(dv, pc, '总收入(元)')
        global_indiv_rev[pc] = calc_individual_levels(dv, pc, '总收入(元)')
        global_combo_mar[pc] = calc_person_level(dv, pc, '总毛利(元)')
        global_indiv_mar[pc] = calc_individual_levels(dv, pc, '总毛利(元)')

    new = pd.DataFrame([project_info])
    new['剧本质量分_clean'] = new['剧本质量分']
    new['单集成本'] = new['版权成本(元)'] / new['集数']
    new['IP改编_bin'] = 1 if project_info['IP改编'] == '是' else 0
    new['log_版权'] = np.log1p(new['版权成本(元)'])
    new['热力值'] = HEAT_DATA.get(project_info['上线月份'], 12.5)
    new['热力值_3月均'] = calc_3month_avg(project_info['上线月份'], HEAT_DATA)
    year_avg = np.mean(list(HEAT_DATA.values()))
    new['热力值_偏离年均'] = new['热力值'] - year_avg
    team_in = project_info['生产团队'] in dv['生产团队'].values
    new['热力值_每项目'] = dv[dv['生产团队']==project_info['生产团队']]['热力值'].mean() \
                           if team_in else dv['热力值'].mean()
    new['热力值_趋势'] = calc_heat_trend(project_info['上线月份'], HEAT_DATA)
    new['是618双11'] = 1 if project_info['上线月份'] in ['2025-06','2025-11','2026-06','2026-11'] else 0

    for col in CATEGORY_FEATURES:
        le_map = dict(zip(dv[col], dv[col+'_le']))
        new[col+'_le'] = le_map.get(project_info[col], dv[col+'_le'].mode()[0])

    default_lv = STRATEGIES[strategy]['default_level']
    actor_lv   = STRATEGIES[strategy]['actor_level']

    for pc in PERSON_FEATURES:
        dv[pc+'组合等级'] = dv[pc].apply(lambda x: get_combo_level(x,{},global_combo_rev[pc],2))
        dv[pc+'个体等级'] = dv[pc].apply(lambda x: get_indiv_level(x,{},global_indiv_rev[pc],2))
        combo = get_combo_level(project_info[pc],{},global_combo_rev[pc],
                                actor_lv if pc=='演员' else default_lv)
        indiv = get_indiv_level(project_info[pc],{},global_indiv_rev[pc],default_lv)
        if pc == '演员':
            combo = max(0, min(5, combo + actor_boost))
        elif pc == '导演':
            combo = max(0, min(5, combo + director_boost))
        new[pc+'组合等级'] = combo
        new[pc+'个体等级'] = indiv

    X_train = dv[REVENUE_FEATURES].fillna(0).values
    y_train = dv['总收入(元)'].values
    X_new   = new[REVENUE_FEATURES].fillna(0).values
    rev_model = RevenuePredictionModel()
    rev_model.fit(X_train, y_train)
    rev_pred = rev_model.predict(X_new)[0]

    for pc in PERSON_FEATURES:
        dv[pc+'组合等级_margin'] = dv[pc].apply(lambda x: get_combo_level(x,{},global_combo_mar[pc],2))
        dv[pc+'个体等级_margin'] = dv[pc].apply(lambda x: get_indiv_level(x,{},global_indiv_mar[pc],2))
        combo = get_combo_level(project_info[pc],{},global_combo_mar[pc],
                                actor_lv if pc=='演员' else default_lv)
        indiv = get_indiv_level(project_info[pc],{},global_indiv_mar[pc],default_lv)
        if pc == '演员':
            combo = max(0, min(5, combo + actor_boost))
        elif pc == '导演':
            combo = max(0, min(5, combo + director_boost))
        new[pc+'组合等级_margin'] = combo
        new[pc+'个体等级_margin'] = indiv

    new['总收入(元)'] = rev_pred
    new['收入成本比'] = rev_pred / project_info['版权成本(元)']
    dv['收入成本比'] = dv['总收入(元)'] / dv['版权成本(元)']

    X_train_m = dv[MARGIN_FEATURES].fillna(0).values
    y_train_m = dv['总毛利(元)'].values
    X_new_m   = new[MARGIN_FEATURES].fillna(0).values
    mar_model = MarginPredictionModel()
    mar_model.fit(X_train_m, y_train_m)
    mar_pred  = mar_model.predict(X_new_m, np.array([rev_pred]))[0]

    cost = project_info['版权成本(元)']
    profit = mar_pred - cost
    return {
        'strategy':      STRATEGIES[strategy]['name'],
        'revenue':       rev_pred,
        'margin':        mar_pred,
        'margin_rate':   mar_pred / rev_pred * 100 if rev_pred > 0 else 0,
        'profit':        '盈利' if profit > 0 else '亏损',
        'profit_amount': profit,
        'roi':           (mar_pred / cost - 1) * 100 if cost > 0 else 0,
        'rev_wan':       rev_pred / 1e4,
        'mar_wan':       mar_pred / 1e4,
        'profit_wan':    profit / 1e4,
        'is_profit':     profit > 0,
    }


# ============================================================================
# 主程序
# ============================================================================
from models.full_system import ShortDramaPredictionSystem

# 加载预训练模型（0.1秒启动）
system = ShortDramaPredictionSystem.load()
dv = system.revenue_system.dv
print(f'✓ 预训练模型加载成功，训练集 {len(dv)} 条\n')

# 两个虚构项目
projects = [
    {
        '项目名称': '虚构项目_1（女频-复仇 | L团队 | 版权34万 | 45集）',
        '版权成本(元)': 340000, '集数': 45, '剧本质量分': 8.0,
        '演员': '赵婉鹭山,侯海涛,聂子轩,魏心宁',
        '题材': '女频-复仇', '受众': '女频',
        '编剧': '摇摇', '导演': '谢帅', '主编': '李富强',
        '生产团队': 'L团队', '渠道分类': '投流剧',
        '责编': '未知', 'IP改编': '否', '上线月份': '2025-07',
    },
    {
        '项目名称': '虚构项目_2（男频-打脸 | L团队 | 版权56万 | 60集）',
        '版权成本(元)': 560000, '集数': 60, '剧本质量分': 8.0,
        '演员': '王熳熳,丘子健',
        '题材': '男频-打脸', '受众': '女频',
        '编剧': '艾梦伟', '导演': '赵博伟', '主编': '欧阳志杰',
        '生产团队': 'L团队', '渠道分类': '投流剧',
        '责编': '未知', 'IP改编': '否', '上线月份': '2025-05',
    },
]

for p in projects:
    print('=' * 80)
    print('项目:', p['项目名称'])
    print('=' * 80)
    for strat in ['conservative', 'neutral', 'optimistic']:
        r = predict_with_preloaded_dv(dv, p, strategy=strat)
        tag = {'conservative': '保守', 'neutral': '中性', 'optimistic': '乐观'}[strat]
        print(f"  [{tag}策略] 收入={r['rev_wan']:.1f}万  毛利={r['mar_wan']:.1f}万"
              f"  盈亏={r['profit_wan']:+.1f}万  ROI={r['roi']:.0f}%  {r['profit']}")
    print()
