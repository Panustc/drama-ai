# -*- coding: utf-8 -*-
"""
一次性训练所有模型并保存到 trained/ 目录
首次运行约 10 分钟，之后 run_example.py 可秒级加载使用

用法：
    python train_models.py
"""
import sys
import os
import time

# 加入发布包根目录到 sys.path
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE_DIR)

from config import DATA_REVENUE, DATA_CHANNEL, MODEL_REVENUE, MODEL_CHANNEL, TRAINED_DIR
from models.full_system import ShortDramaPredictionSystem


def main():
    print('=' * 80)
    print('短剧预测系统 - 模型训练')
    print('=' * 80)
    print(f'数据源:')
    print(f'  收入+毛利训练集: {DATA_REVENUE}')
    print(f'  渠道训练集:     {DATA_CHANNEL}')
    print(f'输出目录: {TRAINED_DIR}')
    print()

    # 检查数据文件
    for path in [DATA_REVENUE, DATA_CHANNEL]:
        if not os.path.exists(path):
            print(f'❌ 数据文件不存在: {path}')
            print('   请先把训练数据放到 data/ 目录下')
            sys.exit(1)

    os.makedirs(TRAINED_DIR, exist_ok=True)

    # 训练
    t0 = time.time()
    system = ShortDramaPredictionSystem()
    system.train(verbose=True)
    print(f'\n训练耗时: {time.time() - t0:.1f} 秒')

    # 保存
    print('\n保存模型...')
    system.save()

    print('\n' + '=' * 80)
    print('✅ 训练完成！现在可以运行 python run_example.py 体验预测')
    print('=' * 80)


if __name__ == '__main__':
    main()
