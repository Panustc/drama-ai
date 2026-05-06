# -*- coding: utf-8 -*-
"""
一键运行示例：被实习生打假后，全公司的人急了

依次演示模型的三种核心能力：
  场景1：端到端预测（中性策略）— 收入+毛利+8渠道
  场景2：三档策略对比（保守/中性/乐观）
  场景3：版权费建议（盈亏平衡 + 同类项目参考）

前置条件：
  直接运行即可（已包含预训练模型，无需重新训练）
"""
import sys
import os
import time

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE_DIR)

from config import MODEL_REVENUE, MODEL_CHANNEL, DATA_REVENUE
from models.full_system import ShortDramaPredictionSystem
from models.copyright_advisor import recommend_copyright_cost, print_recommendation


# ============================================================================
# 示例项目：被实习生打假后，全公司的人急了
# ============================================================================
PROJECT = {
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
    '上线月份': '2026-04',
    '时长(分钟)': 75,
}


def main():
    # 检查模型文件
    if not os.path.exists(MODEL_REVENUE) or not os.path.exists(MODEL_CHANNEL):
        print('❌ 未找到训练后的模型文件')
        print('请先运行: python train_models.py')
        sys.exit(1)

    print('=' * 80)
    print('短剧预测系统 - 示例运行')
    print(f'示例项目: {PROJECT["项目名称"]}')
    print('=' * 80)

    # 加载模型
    print('\n加载预训练模型...')
    t0 = time.time()
    system = ShortDramaPredictionSystem.load()
    print(f'加载耗时: {time.time() - t0:.1f} 秒')

    # ========================================================================
    # 场景1：端到端预测（中性策略）
    # ========================================================================
    print('\n\n' + '█' * 80)
    print('█ 场景1：端到端预测（中性策略）')
    print('█' * 80)
    result = system.predict_project(PROJECT, strategy='neutral', verbose=True)

    # ========================================================================
    # 场景2：三档策略对比
    # ========================================================================
    print('\n\n' + '█' * 80)
    print('█ 场景2：三档策略对比（保守 / 中性 / 乐观）')
    print('█' * 80)
    results_3 = system.predict_multiple_strategies(PROJECT, verbose=True)

    # ========================================================================
    # 场景3：版权费建议
    # ========================================================================
    print('\n\n' + '█' * 80)
    print('█ 场景3：版权费建议（盈亏平衡 + 同类项目参考）')
    print('█' * 80)

    # 版权费建议不需要"版权成本"输入
    project_no_cost = {k: v for k, v in PROJECT.items() if k != '版权成本(元)'}
    rec = recommend_copyright_cost(project_no_cost, DATA_REVENUE)
    print_recommendation(rec, project_no_cost)

    print('\n\n' + '=' * 80)
    print('✅ 示例运行完成')
    print('=' * 80)
    print('\n如需预测自己的项目：')
    print('  1. 复制本文件并修改 PROJECT 字典中的字段')
    print('  2. 运行 python run_example.py')


if __name__ == '__main__':
    main()
