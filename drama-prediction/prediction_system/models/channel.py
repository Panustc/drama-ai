"""
渠道收入预测模型 - 最终版（方案B）
版本: v1.0
日期: 2026-04-23

功能：
1. 预测项目总收入
2. 预测8个渠道的收入分配

核心特性：
- 加入阶段特征（识别2025-08、2026-02两个拐点）
- 分层预测（主力渠道→关联渠道→小渠道）
- 归一化确保渠道之和=总收入

性能指标：
- 收入预测：MAE=59.8万，R²=0.799
- 渠道分配：加权MAE=32.4万
- 端到端：MAE=92.2万
"""

import pandas as pd
import numpy as np
from sklearn.model_selection import KFold, StratifiedKFold
from sklearn.preprocessing import LabelEncoder
from xgboost import XGBRegressor
from sklearn.metrics import mean_absolute_error, r2_score
import warnings
import sys
import io
import pickle
import os
warnings.filterwarnings('ignore')

try:
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
except Exception:
    pass

# 从发布包根目录导入配置和兄弟模块
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import DATA_REVENUE, DATA_CHANNEL
from models import revenue_margin as revenue_model


class ChannelRevenuePredictor:
    """渠道收入预测器"""

    def __init__(self):
        self.revenue_system = None
        self.channel_models = {}
        self.encoders = {}
        self.channels = ['IAA自投_收入', 'IAP自投_收入', 'IAP分销_收入',
                        '端原生_收入', 'IAA分销_收入', '红果_收入',
                        '三方_收入', 'KOC_收入']
        self.segment_ratios = {}  # 小渠道的分段比例

    def get_stage(self, month_str):
        """根据月份判断阶段"""
        if month_str < '2025-08':
            return 'A'
        elif month_str < '2026-02':
            return 'B'
        else:
            return 'C'

    def prepare_features(self, df):
        """准备特征"""
        df = df.copy()

        # 编码分类特征
        if '题材_encoded' not in df.columns:
            df['题材_encoded'] = self.encoders['题材'].transform(df['题材'].astype(str))
        if '受众_encoded' not in df.columns:
            df['受众_encoded'] = self.encoders['受众'].transform(df['受众'].astype(str))
        if '渠道分类_encoded' not in df.columns:
            df['渠道分类_encoded'] = self.encoders['渠道分类'].transform(df['渠道分类'].astype(str))

        # 填充缺失值
        if '时长(分钟)' in df.columns:
            df['时长(分钟)'] = df['时长(分钟)'].fillna(df['时长(分钟)'].median())

        # 阶段特征
        df['上线月份'] = df['上线月份'].astype(str)
        df['阶段'] = df['上线月份'].apply(self.get_stage)
        df['阶段_encoded'] = self.encoders['阶段'].transform(df['阶段'])

        # 月份序号
        df['月份序号'] = pd.to_datetime(df['上线月份']).apply(
            lambda x: (x.year - 2025) * 12 + x.month
        )

        # 阶段标志
        df['是否2025-08后'] = (df['上线月份'] >= '2025-08').astype(int)
        df['是否2026-02后'] = (df['上线月份'] >= '2026-02').astype(int)

        return df

    def train(self, data_path_revenue, data_path_channel):
        """
        训练模型

        参数:
            data_path_revenue: 收入预测数据路径（真人剧项目资料库_清洗后.xlsx）
            data_path_channel: 渠道数据路径（真人剧项目资料库_2025年首投.xlsx）
        """
        print("="*80)
        print("开始训练渠道收入预测模型")
        print("="*80)

        # ============================================================
        # 第一步：训练收入预测模型
        # ============================================================
        print("\n第一步：训练收入预测模型...")

        self.revenue_system = revenue_model.EndToEndPredictionSystem(data_path_revenue)
        self.revenue_system.load_data()

        y_revenue_true = self.revenue_system.dv['总收入(元)'].values
        y_revenue_pred = np.zeros(len(y_revenue_true))

        LOW_THRESHOLD = 800000
        MID_LOW_THRESHOLD = 3000000
        HIGH_THRESHOLD = 15000000

        y_class = np.zeros(len(y_revenue_true), dtype=int)
        y_class[y_revenue_true >= LOW_THRESHOLD] = 1
        y_class[y_revenue_true >= MID_LOW_THRESHOLD] = 2
        y_class[y_revenue_true >= HIGH_THRESHOLD] = 3

        skf = StratifiedKFold(n_splits=10, shuffle=True, random_state=42)

        for fold_idx, (train_idx, test_idx) in enumerate(skf.split(self.revenue_system.dv, y_class), 1):
            train_df = self.revenue_system.dv.iloc[train_idx].copy()
            test_df = self.revenue_system.dv.iloc[test_idx].copy()

            train_levels_combo = {}
            train_levels_indiv = {}
            for pc in revenue_model.PERSON_FEATURES:
                train_levels_combo[pc] = revenue_model.calc_person_level(train_df, pc, '总收入(元)')
                train_levels_indiv[pc] = revenue_model.calc_individual_levels(train_df, pc, '总收入(元)')

            for pc in revenue_model.PERSON_FEATURES:
                train_df[pc + '组合等级'] = train_df[pc].apply(
                    lambda x: revenue_model.get_combo_level(x, train_levels_combo[pc],
                                                            self.revenue_system.global_levels_revenue[pc + '_combo'], default=2)
                )
                train_df[pc + '个体等级'] = train_df[pc].apply(
                    lambda x: revenue_model.get_indiv_level(x, train_levels_indiv[pc],
                                                            self.revenue_system.global_levels_revenue[pc + '_indiv'], default=2)
                )

                test_df[pc + '组合等级'] = test_df[pc].apply(
                    lambda x: revenue_model.get_combo_level(x, train_levels_combo[pc],
                                                            self.revenue_system.global_levels_revenue[pc + '_combo'], default=2)
                )
                test_df[pc + '个体等级'] = test_df[pc].apply(
                    lambda x: revenue_model.get_indiv_level(x, train_levels_indiv[pc],
                                                            self.revenue_system.global_levels_revenue[pc + '_indiv'], default=2)
                )

            X_train = train_df[revenue_model.REVENUE_FEATURES].values
            y_train = train_df['总收入(元)'].values
            X_test = test_df[revenue_model.REVENUE_FEATURES].values

            rev_model = revenue_model.RevenuePredictionModel()
            rev_model.fit(X_train, y_train)

            y_revenue_pred[test_idx] = rev_model.predict(X_test)

        mae_revenue = mean_absolute_error(y_revenue_true, y_revenue_pred)
        r2_revenue = r2_score(y_revenue_true, y_revenue_pred)
        print(f"收入预测效果: MAE={mae_revenue/10000:.1f}万元, R²={r2_revenue:.3f}")

        # ============================================================
        # 第二步：准备渠道数据
        # ============================================================
        print("\n第二步：准备渠道数据...")

        df_original = pd.read_excel(data_path_channel)

        df_merged = self.revenue_system.dv[['项目名称']].copy()
        df_merged['总收入_预测'] = y_revenue_pred
        df_merged['总收入_真实'] = y_revenue_true

        df_channel = df_original.merge(df_merged, on='项目名称', how='inner')
        print(f"匹配项目: {len(df_channel)}个")

        # 编码器
        self.encoders['题材'] = LabelEncoder()
        self.encoders['受众'] = LabelEncoder()
        self.encoders['渠道分类'] = LabelEncoder()
        self.encoders['阶段'] = LabelEncoder()

        df_channel['题材_encoded'] = self.encoders['题材'].fit_transform(df_channel['题材'].astype(str))
        df_channel['受众_encoded'] = self.encoders['受众'].fit_transform(df_channel['受众'].astype(str))
        df_channel['渠道分类_encoded'] = self.encoders['渠道分类'].fit_transform(df_channel['渠道分类'].astype(str))
        df_channel['时长(分钟)'] = df_channel['时长(分钟)'].fillna(df_channel['时长(分钟)'].median())

        # 阶段特征（先计算阶段，再fit编码器）
        df_channel['上线月份'] = df_channel['上线月份'].astype(str)
        df_channel['阶段'] = df_channel['上线月份'].apply(self.get_stage)
        self.encoders['阶段'].fit(df_channel['阶段'])

        df_channel = self.prepare_features(df_channel)

        # ============================================================
        # 第三步：训练渠道模型
        # ============================================================
        print("\n第三步：训练渠道模型...")

        base_features = ['版权成本(元)', '集数', '题材_encoded', '受众_encoded',
                        '阶段_encoded', '月份序号', '是否2025-08后', '是否2026-02后']

        # 第1层：主力渠道
        print("\n  第1层：主力渠道")
        layer1_predictions = {}

        for channel in ['IAA自投_收入', 'IAP自投_收入', 'IAP分销_收入']:
            kf = KFold(n_splits=10, shuffle=True, random_state=42)
            y_pred_cv = np.zeros(len(df_channel))

            for fold, (train_idx, val_idx) in enumerate(kf.split(df_channel), 1):
                X_train = df_channel.iloc[train_idx][base_features].copy()
                X_train['总收入'] = df_channel.iloc[train_idx]['总收入(元)']
                y_train = df_channel.iloc[train_idx][channel].values

                X_val = df_channel.iloc[val_idx][base_features].copy()
                X_val['总收入'] = df_channel.iloc[val_idx]['总收入_预测']

                model = XGBRegressor(
                    n_estimators=200,
                    max_depth=6,
                    learning_rate=0.05,
                    subsample=0.85,
                    colsample_bytree=0.85,
                    min_child_weight=1,
                    gamma=0.1,
                    random_state=42,
                    n_jobs=-1
                )

                model.fit(X_train.values, y_train, verbose=False)
                y_pred_cv[val_idx] = model.predict(X_val.values)

            layer1_predictions[channel] = y_pred_cv

            # 训练最终模型（用全部数据）
            X_all = df_channel[base_features].copy()
            X_all['总收入'] = df_channel['总收入(元)']
            y_all = df_channel[channel].values

            final_model = XGBRegressor(
                n_estimators=200,
                max_depth=6,
                learning_rate=0.05,
                subsample=0.85,
                colsample_bytree=0.85,
                min_child_weight=1,
                gamma=0.1,
                random_state=42,
                n_jobs=-1
            )
            final_model.fit(X_all.values, y_all, verbose=False)
            self.channel_models[channel] = final_model

            mae = mean_absolute_error(y_all, y_pred_cv)
            r2 = r2_score(y_all, y_pred_cv)
            print(f"    {channel}: MAE={mae/10000:.1f}万, R²={r2:.3f}")

        # 第2层：关联渠道
        print("\n  第2层：关联渠道")
        df_channel['IAA自投_pred'] = layer1_predictions['IAA自投_收入']
        df_channel['IAP自投_pred'] = layer1_predictions['IAP自投_收入']
        df_channel['IAP分销_pred'] = layer1_predictions['IAP分销_收入']

        # 端原生
        channel = '端原生_收入'
        kf = KFold(n_splits=10, shuffle=True, random_state=42)
        y_pred_cv = np.zeros(len(df_channel))

        for fold, (train_idx, val_idx) in enumerate(kf.split(df_channel), 1):
            X_train = df_channel.iloc[train_idx][base_features + ['IAA自投_pred', 'IAP自投_pred', 'IAP分销_pred']].copy()
            X_train['总收入'] = df_channel.iloc[train_idx]['总收入(元)']
            y_train = df_channel.iloc[train_idx][channel].values

            X_val = df_channel.iloc[val_idx][base_features + ['IAA自投_pred', 'IAP自投_pred', 'IAP分销_pred']].copy()
            X_val['总收入'] = df_channel.iloc[val_idx]['总收入_预测']

            model = XGBRegressor(
                n_estimators=150,
                max_depth=5,
                learning_rate=0.08,
                subsample=0.85,
                colsample_bytree=0.85,
                min_child_weight=3,
                gamma=0.1,
                random_state=42,
                n_jobs=-1
            )

            model.fit(X_train.values, y_train, verbose=False)
            y_pred_cv[val_idx] = model.predict(X_val.values)

        # 训练最终模型
        X_all = df_channel[base_features + ['IAA自投_pred', 'IAP自投_pred', 'IAP分销_pred']].copy()
        X_all['总收入'] = df_channel['总收入(元)']
        y_all = df_channel[channel].values

        final_model = XGBRegressor(
            n_estimators=150,
            max_depth=5,
            learning_rate=0.08,
            subsample=0.85,
            colsample_bytree=0.85,
            min_child_weight=3,
            gamma=0.1,
            random_state=42,
            n_jobs=-1
        )
        final_model.fit(X_all.values, y_all, verbose=False)
        self.channel_models[channel] = final_model

        mae = mean_absolute_error(y_all, y_pred_cv)
        r2 = r2_score(y_all, y_pred_cv)
        print(f"    {channel}: MAE={mae/10000:.1f}万, R²={r2:.3f}")

        df_channel['端原生_pred'] = y_pred_cv

        # IAA分销
        channel = 'IAA分销_收入'
        kf = KFold(n_splits=10, shuffle=True, random_state=42)
        y_pred_cv = np.zeros(len(df_channel))

        for fold, (train_idx, val_idx) in enumerate(kf.split(df_channel), 1):
            X_train = df_channel.iloc[train_idx][base_features + ['IAA自投_pred', 'IAP自投_pred', 'IAP分销_pred', '端原生_pred']].copy()
            X_train['总收入'] = df_channel.iloc[train_idx]['总收入(元)']
            y_train = df_channel.iloc[train_idx][channel].values

            X_val = df_channel.iloc[val_idx][base_features + ['IAA自投_pred', 'IAP自投_pred', 'IAP分销_pred', '端原生_pred']].copy()
            X_val['总收入'] = df_channel.iloc[val_idx]['总收入_预测']

            model = XGBRegressor(
                n_estimators=150,
                max_depth=5,
                learning_rate=0.08,
                subsample=0.85,
                colsample_bytree=0.85,
                min_child_weight=3,
                gamma=0.1,
                random_state=42,
                n_jobs=-1
            )

            model.fit(X_train.values, y_train, verbose=False)
            y_pred_cv[val_idx] = model.predict(X_val.values)

        # 训练最终模型
        X_all = df_channel[base_features + ['IAA自投_pred', 'IAP自投_pred', 'IAP分销_pred', '端原生_pred']].copy()
        X_all['总收入'] = df_channel['总收入(元)']
        y_all = df_channel[channel].values

        final_model = XGBRegressor(
            n_estimators=150,
            max_depth=5,
            learning_rate=0.08,
            subsample=0.85,
            colsample_bytree=0.85,
            min_child_weight=3,
            gamma=0.1,
            random_state=42,
            n_jobs=-1
        )
        final_model.fit(X_all.values, y_all, verbose=False)
        self.channel_models[channel] = final_model

        mae = mean_absolute_error(y_all, y_pred_cv)
        r2 = r2_score(y_all, y_pred_cv)
        print(f"    {channel}: MAE={mae/10000:.1f}万, R²={r2:.3f}")

        df_channel['IAA分销_pred'] = y_pred_cv

        # 红果
        channel = '红果_收入'
        kf = KFold(n_splits=10, shuffle=True, random_state=42)
        y_pred_cv = np.zeros(len(df_channel))

        for fold, (train_idx, val_idx) in enumerate(kf.split(df_channel), 1):
            X_train = df_channel.iloc[train_idx][base_features + ['渠道分类_encoded', '时长(分钟)',
                                           'IAA自投_pred', 'IAP自投_pred', '端原生_pred']].copy()
            X_train['总收入'] = df_channel.iloc[train_idx]['总收入(元)']
            y_train = df_channel.iloc[train_idx][channel].values

            X_val = df_channel.iloc[val_idx][base_features + ['渠道分类_encoded', '时长(分钟)',
                                         'IAA自投_pred', 'IAP自投_pred', '端原生_pred']].copy()
            X_val['总收入'] = df_channel.iloc[val_idx]['总收入_预测']

            model = XGBRegressor(
                n_estimators=150,
                max_depth=5,
                learning_rate=0.08,
                subsample=0.85,
                colsample_bytree=0.85,
                min_child_weight=2,
                gamma=0.05,
                random_state=42,
                n_jobs=-1
            )

            model.fit(X_train.values, y_train, verbose=False)
            y_pred_cv[val_idx] = model.predict(X_val.values)

        # 训练最终模型
        X_all = df_channel[base_features + ['渠道分类_encoded', '时长(分钟)',
                                   'IAA自投_pred', 'IAP自投_pred', '端原生_pred']].copy()
        X_all['总收入'] = df_channel['总收入(元)']
        y_all = df_channel[channel].values

        final_model = XGBRegressor(
            n_estimators=150,
            max_depth=5,
            learning_rate=0.08,
            subsample=0.85,
            colsample_bytree=0.85,
            min_child_weight=2,
            gamma=0.05,
            random_state=42,
            n_jobs=-1
        )
        final_model.fit(X_all.values, y_all, verbose=False)
        self.channel_models[channel] = final_model

        mae = mean_absolute_error(y_all, y_pred_cv)
        r2 = r2_score(y_all, y_pred_cv)
        print(f"    {channel}: MAE={mae/10000:.1f}万, R²={r2:.3f}")

        # 第3层：小渠道（固定比例法）
        print("\n  第3层：小渠道（固定比例法）")
        print("    KOC_收入: 固定占比10%")
        print("    三方_收入: 固定占比2%")
        print("    其他6个渠道: 占比88%（按模型预测分配）")

        print("\n模型训练完成！")

        return self

    def predict(self, df_new):
        """
        预测新项目的渠道收入

        参数:
            df_new: DataFrame，包含新项目的特征
                必需列：项目名称, 版权成本(元), 集数, 题材, 受众, 渠道分类, 时长(分钟), 上线月份
                以及收入预测模型需要的所有特征

        返回:
            DataFrame，包含总收入预测和8个渠道的收入预测
        """
        df_new = df_new.copy()

        # 第一步：预测总收入
        # （这里需要调用收入预测模型，简化起见假设已有总收入_预测列）
        # 实际使用时需要先调用revenue_system.predict()

        if '总收入_预测' not in df_new.columns:
            raise ValueError("需要先预测总收入！请确保df_new中有'总收入_预测'列")

        # 准备特征
        df_new = self.prepare_features(df_new)

        # 第二步：预测渠道收入
        predictions = {}

        # 第1层
        base_features = ['版权成本(元)', '集数', '题材_encoded', '受众_encoded',
                        '阶段_encoded', '月份序号', '是否2025-08后', '是否2026-02后']

        for channel in ['IAA自投_收入', 'IAP自投_收入', 'IAP分销_收入']:
            X = df_new[base_features].copy()
            X['总收入'] = df_new['总收入_预测']
            predictions[channel] = self.channel_models[channel].predict(X.values)

        df_new['IAA自投_pred'] = predictions['IAA自投_收入']
        df_new['IAP自投_pred'] = predictions['IAP自投_收入']
        df_new['IAP分销_pred'] = predictions['IAP分销_收入']

        # 第2层
        # 端原生
        X = df_new[base_features + ['IAA自投_pred', 'IAP自投_pred', 'IAP分销_pred']].copy()
        X['总收入'] = df_new['总收入_预测']
        predictions['端原生_收入'] = self.channel_models['端原生_收入'].predict(X.values)

        df_new['端原生_pred'] = predictions['端原生_收入']

        # IAA分销
        X = df_new[base_features + ['IAA自投_pred', 'IAP自投_pred', 'IAP分销_pred', '端原生_pred']].copy()
        X['总收入'] = df_new['总收入_预测']
        predictions['IAA分销_收入'] = self.channel_models['IAA分销_收入'].predict(X.values)

        # 红果
        X = df_new[base_features + ['渠道分类_encoded', '时长(分钟)',
                           'IAA自投_pred', 'IAP自投_pred', '端原生_pred']].copy()
        X['总收入'] = df_new['总收入_预测']
        predictions['红果_收入'] = self.channel_models['红果_收入'].predict(X.values)

        # 第3层：小渠道（固定比例）
        # KOC固定10%，三方固定2%
        predictions['KOC_收入'] = df_new['总收入_预测'].values * 0.10
        predictions['三方_收入'] = df_new['总收入_预测'].values * 0.02

        # 归一化：其他6个渠道占88%
        # 先计算其他6个渠道的预测总和
        other_channels = ['IAA自投_收入', 'IAP自投_收入', 'IAP分销_收入',
                         '端原生_收入', 'IAA分销_收入', '红果_收入']
        other_sum = sum([predictions[ch] for ch in other_channels])

        # 将其他6个渠道归一化到88%
        target_sum = df_new['总收入_预测'].values * 0.88
        for channel in other_channels:
            predictions[channel] = predictions[channel] * (target_sum / other_sum)

        # 整理结果
        result = df_new[['项目名称', '总收入_预测']].copy()
        for channel in self.channels:
            result[channel] = predictions[channel]

        return result

    def save(self, filepath):
        """保存模型"""
        model_data = {
            'revenue_system': self.revenue_system,
            'channel_models': self.channel_models,
            'encoders': self.encoders,
            'segment_ratios': self.segment_ratios
        }
        with open(filepath, 'wb') as f:
            pickle.dump(model_data, f)
        print(f"模型已保存到: {filepath}")

    def load(self, filepath):
        """加载模型"""
        with open(filepath, 'rb') as f:
            model_data = pickle.load(f)
        self.revenue_system = model_data['revenue_system']
        self.channel_models = model_data['channel_models']
        self.encoders = model_data['encoders']
        self.segment_ratios = model_data['segment_ratios']
        print(f"模型已从 {filepath} 加载")
        return self


# ============================================================
# 主程序
# ============================================================

if __name__ == '__main__':
    from config import MODEL_CHANNEL

    # 训练模型
    predictor = ChannelRevenuePredictor()
    predictor.train(DATA_REVENUE, DATA_CHANNEL)

    # 保存模型
    predictor.save(MODEL_CHANNEL)

    print("\n" + "="*80)
    print("训练完成！模型已保存。")
    print("="*80)
