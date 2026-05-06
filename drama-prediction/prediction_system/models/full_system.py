# -*- coding: utf-8 -*-
"""
短剧项目完整预测系统
功能：端到端预测（收入预测 + 渠道拆分）
版本：v1.1（发布版）
日期：2026-04-24

使用方法：
    from models.full_system import ShortDramaPredictionSystem

    # 方式1：从 pickle 加载已训练好的模型（推荐，秒级启动）
    system = ShortDramaPredictionSystem.load()
    result = system.predict_project(project_info)

    # 方式2：现场训练（首次约 10 分钟）
    system = ShortDramaPredictionSystem()
    system.train()
    result = system.predict_project(project_info)
"""

import pandas as pd
import numpy as np
import sys
import os
import pickle
import warnings
warnings.filterwarnings('ignore')

# 从发布包根目录导入配置和兄弟模块
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import DATA_REVENUE, DATA_CHANNEL, MODEL_REVENUE, MODEL_CHANNEL
from models import revenue_margin as revenue_model
from models.channel import ChannelRevenuePredictor


class ShortDramaPredictionSystem:
    """
    短剧项目完整预测系统

    功能：
    1. 预测项目总收入
    2. 预测项目总毛利
    3. 预测8个渠道的收入分配
    4. 判断项目盈亏
    """

    def __init__(self):
        self.revenue_system = None
        self.channel_predictor = None
        self.data_path_revenue = DATA_REVENUE
        self.data_path_channel = DATA_CHANNEL

    def train(self, verbose=True):
        """
        训练完整预测系统

        参数:
            verbose: 是否显示训练过程
        """
        if verbose:
            print('='*100)
            print('短剧项目完整预测系统 - 训练')
            print('='*100)

        # 第一步：训练收入预测模型
        if verbose:
            print('\n【第一步】训练收入预测模型...')

        self.revenue_system = revenue_model.EndToEndPredictionSystem(self.data_path_revenue)
        self.revenue_system.load_data()

        if verbose:
            print(f'  加载数据: {len(self.revenue_system.dv)}个项目')
            print('  训练完成')

        # 第二步：训练渠道预测模型
        if verbose:
            print('\n【第二步】训练渠道预测模型...')

        self.channel_predictor = ChannelRevenuePredictor()
        self.channel_predictor.train(self.data_path_revenue, self.data_path_channel)

        if verbose:
            print('\n' + '='*100)
            print('训练完成！')
            print('='*100)

        return self

    def predict_revenue(self, project_info, strategy='neutral'):
        """
        预测项目收入和毛利

        参数:
            project_info: 项目信息字典
            strategy: 预测策略 ('conservative', 'neutral', 'optimistic')

        返回:
            包含收入、毛利、盈亏等信息的字典
        """
        # 调用策略预测函数
        from models.strategy import predict_with_strategy

        result = predict_with_strategy(
            project_info,
            self.data_path_revenue,
            strategy=strategy
        )

        return result

    def predict_channels(self, project_info, total_revenue):
        """
        预测渠道收入分配

        参数:
            project_info: 项目信息字典
            total_revenue: 总收入预测值（元）

        返回:
            包含8个渠道收入的DataFrame
        """
        # 准备数据
        df_new = pd.DataFrame({
            '项目名称': [project_info['项目名称']],
            '版权成本(元)': [project_info['版权成本(元)']],
            '集数': [project_info['集数']],
            '题材': [project_info['题材']],
            '受众': [project_info['受众']],
            '渠道分类': [project_info['渠道分类']],
            '时长(分钟)': [project_info.get('时长(分钟)', 60)],
            '上线月份': [project_info['上线月份']],
            '总收入_预测': [total_revenue]
        })

        # 预测渠道收入
        result = self.channel_predictor.predict(df_new)

        return result

    def predict_project(self, project_info, strategy='neutral', verbose=True):
        """
        完整预测项目（收入 + 毛利 + 渠道分配）

        参数:
            project_info: 项目信息字典，必需字段：
                - 项目名称
                - 版权成本(元)
                - 集数
                - 剧本质量分
                - 演员
                - 主编
                - 生产团队
                - 题材
                - 受众
                - 编剧
                - 导演
                - 渠道分类
                - 责编
                - IP改编
                - 上线月份
            strategy: 预测策略 ('conservative', 'neutral', 'optimistic')
            verbose: 是否显示预测过程

        返回:
            完整预测结果字典
        """
        if verbose:
            print('='*100)
            print('短剧项目完整预测')
            print('='*100)
            print(f'\n项目名称: {project_info["项目名称"]}')
            print(f'版权成本: {project_info["版权成本(元)"]/10000:.1f}万元')
            print(f'预测策略: {strategy}')

        # 第一步：预测收入和毛利
        if verbose:
            print('\n【第一步】预测总收入和总毛利...')

        revenue_result = self.predict_revenue(project_info, strategy)

        if verbose:
            print(f'  预测总收入: {revenue_result["revenue"]/10000:.1f}万元')
            print(f'  预测总毛利: {revenue_result["margin"]/10000:.1f}万元')
            print(f'  预测毛利率: {revenue_result["margin_rate"]:.1f}%')
            print(f'  盈亏判断: {revenue_result["profit"]}')
            print(f'  盈亏金额: {revenue_result["profit_amount"]/10000:+.1f}万元')
            print(f'  投资回报率: {revenue_result["roi"]:+.1f}%')

        # 第二步：预测渠道分配
        if verbose:
            print('\n【第二步】预测渠道收入分配...')

        channel_result = self.predict_channels(project_info, revenue_result['revenue'])

        if verbose:
            print('  渠道收入分配:')
            channels = ['IAA自投_收入', 'IAP自投_收入', 'IAP分销_收入',
                       '端原生_收入', 'IAA分销_收入', '红果_收入',
                       '三方_收入', 'KOC_收入']

            total = channel_result['总收入_预测'].values[0]
            for ch in channels:
                value = channel_result[ch].values[0]
                ratio = (value / total) * 100
                ch_name = ch.replace('_收入', '')
                print(f'    {ch_name:<12} {value/10000:>8.1f}万元  ({ratio:>5.1f}%)')

        # 整合结果
        result = {
            'project_name': project_info['项目名称'],
            'strategy': strategy,
            'copyright_cost': project_info['版权成本(元)'],
            'total_revenue': revenue_result['revenue'],
            'total_margin': revenue_result['margin'],
            'margin_rate': revenue_result['margin_rate'],
            'profit_status': revenue_result['profit'],
            'profit_amount': revenue_result['profit_amount'],
            'roi': revenue_result['roi'],
            'channels': {}
        }

        # 添加渠道收入
        channels = ['IAA自投_收入', 'IAP自投_收入', 'IAP分销_收入',
                   '端原生_收入', 'IAA分销_收入', '红果_收入',
                   '三方_收入', 'KOC_收入']

        for ch in channels:
            ch_name = ch.replace('_收入', '')
            value = channel_result[ch].values[0]
            ratio = (value / result['total_revenue']) * 100
            result['channels'][ch_name] = {
                'revenue': value,
                'ratio': ratio
            }

        if verbose:
            print('\n' + '='*100)
            print('预测完成！')
            print('='*100)

        return result

    def predict_multiple_strategies(self, project_info, verbose=True):
        """
        使用三种策略预测项目

        参数:
            project_info: 项目信息字典
            verbose: 是否显示预测过程

        返回:
            包含三种策略预测结果的字典
        """
        if verbose:
            print('='*100)
            print('短剧项目完整预测 - 三档策略对比')
            print('='*100)
            print(f'\n项目名称: {project_info["项目名称"]}')
            print(f'版权成本: {project_info["版权成本(元)"]/10000:.1f}万元')

        results = {}
        strategies = ['conservative', 'neutral', 'optimistic']
        strategy_names = {'conservative': '保守策略', 'neutral': '中性策略', 'optimistic': '乐观策略'}

        for strategy in strategies:
            if verbose:
                print(f'\n【{strategy_names[strategy]}】')

            result = self.predict_project(project_info, strategy=strategy, verbose=False)
            results[strategy] = result

            if verbose:
                print(f'  总收入: {result["total_revenue"]/10000:.1f}万元')
                print(f'  总毛利: {result["total_margin"]/10000:.1f}万元')
                print(f'  盈亏: {result["profit_status"]} ({result["profit_amount"]/10000:+.1f}万元)')
                print(f'  ROI: {result["roi"]:+.1f}%')

        # 输出对比表格
        if verbose:
            print('\n' + '='*100)
            print('三档策略对比')
            print('='*100)
            print(f'\n{"指标":<15} {"保守策略":<15} {"中性策略":<15} {"乐观策略":<15}')
            print('-'*65)
            print(f'{"预测收入":<15} {results["conservative"]["total_revenue"]/10000:>12.1f}万 '
                  f'{results["neutral"]["total_revenue"]/10000:>12.1f}万 '
                  f'{results["optimistic"]["total_revenue"]/10000:>12.1f}万')
            print(f'{"预测毛利":<15} {results["conservative"]["total_margin"]/10000:>12.1f}万 '
                  f'{results["neutral"]["total_margin"]/10000:>12.1f}万 '
                  f'{results["optimistic"]["total_margin"]/10000:>12.1f}万')
            print(f'{"盈亏判断":<15} {results["conservative"]["profit_status"]:>14} '
                  f'{results["neutral"]["profit_status"]:>14} '
                  f'{results["optimistic"]["profit_status"]:>14}')
            print(f'{"盈亏金额":<15} {results["conservative"]["profit_amount"]/10000:>11.1f}万 '
                  f'{results["neutral"]["profit_amount"]/10000:>11.1f}万 '
                  f'{results["optimistic"]["profit_amount"]/10000:>11.1f}万')
            print(f'{"投资回报率":<15} {results["conservative"]["roi"]:>11.1f}% '
                  f'{results["neutral"]["roi"]:>11.1f}% '
                  f'{results["optimistic"]["roi"]:>11.1f}%')

            print('\n' + '='*100)

        return results

    def export_to_excel(self, result, output_path):
        """
        导出预测结果到Excel

        参数:
            result: predict_project返回的结果字典
            output_path: 输出文件路径
        """
        # 创建DataFrame
        data = {
            '项目名称': [result['project_name']],
            '预测策略': [result['strategy']],
            '版权成本(元)': [result['copyright_cost']],
            '预测总收入(元)': [result['total_revenue']],
            '预测总毛利(元)': [result['total_margin']],
            '预测毛利率(%)': [result['margin_rate']],
            '盈亏判断': [result['profit_status']],
            '盈亏金额(元)': [result['profit_amount']],
            '投资回报率(%)': [result['roi']]
        }

        # 添加渠道收入
        for ch_name, ch_data in result['channels'].items():
            data[f'{ch_name}_收入(元)'] = [ch_data['revenue']]
            data[f'{ch_name}_占比(%)'] = [ch_data['ratio']]

        df = pd.DataFrame(data)
        df.to_excel(output_path, index=False)

        print(f'结果已导出到: {output_path}')

    # ============================================================
    # 持久化：save / load（避免每次重训）
    # ============================================================
    def save(self, revenue_path=MODEL_REVENUE, channel_path=MODEL_CHANNEL):
        """保存训练好的模型到 pickle 文件"""
        os.makedirs(os.path.dirname(revenue_path), exist_ok=True)

        # 保存收入+毛利系统（包含全局人员等级字典）
        with open(revenue_path, 'wb') as f:
            pickle.dump(self.revenue_system, f)
        print(f'  收入+毛利模型已保存: {revenue_path}')

        # 保存渠道模型（复用其内部 save 方法）
        self.channel_predictor.save(channel_path)

    @classmethod
    def load(cls, revenue_path=MODEL_REVENUE, channel_path=MODEL_CHANNEL):
        """从 pickle 文件加载训练好的模型"""
        if not os.path.exists(revenue_path) or not os.path.exists(channel_path):
            raise FileNotFoundError(
                f'未找到训练后的模型文件，请先运行: python train_models.py\n'
                f'  期望路径: {revenue_path}\n  和: {channel_path}'
            )

        system = cls()
        with open(revenue_path, 'rb') as f:
            system.revenue_system = pickle.load(f)

        system.channel_predictor = ChannelRevenuePredictor()
        system.channel_predictor.load(channel_path)

        print(f'已加载预训练模型（{len(system.revenue_system.dv)}个项目训练）')
        return system


def main():
    """示例：预测"被实习生打假后，全公司的人急了"项目"""

    # 创建预测系统
    system = ShortDramaPredictionSystem()

    # 训练模型
    print('正在训练模型，请稍候...\n')
    system.train(verbose=False)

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
        '上线月份': '2026-04',
        '时长(分钟)': 75
    }

    # 方式1：单策略预测
    print('\n【方式1】单策略预测（中性策略）')
    print('='*100)
    result = system.predict_project(project_info, strategy='neutral')

    # 导出结果（保存到发布包根目录）
    output_path = os.path.join(
        os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
        '完整预测结果_被实习生打假.xlsx'
    )
    system.export_to_excel(result, output_path)

    # 方式2：三档策略对比
    print('\n\n【方式2】三档策略对比')
    print('='*100)
    results = system.predict_multiple_strategies(project_info)


if __name__ == '__main__':
    main()
