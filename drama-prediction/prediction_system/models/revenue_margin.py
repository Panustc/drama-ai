"""
短剧盈亏预测模型 - 完整收入版本
版本: v2.0.1
日期: 2026-04-22

改进点:
1. 收入预测使用完整26特征（含热力值、log_版权、IP改编等）
2. 收入预测使用四区间双特征策略
3. 毛利预测保持GradientBoosting + 约束

v2.0.1 更新:
- 默认策略调整: 演员组合A级(3) + 其他B级(2)
- 原因: 演员组合等级占模型权重29.8%，几乎等于其他所有人员特征之和(35.7%)
- 适用场景: 经过筛选的投资项目（不是随机新人）

预期效果:
- 收入预测: MAE=59.8万, R²=0.80
- 毛利预测: MAE=12.4万, R²=0.90
- 盈亏准确率: 92.3%

注意:
- 本文件主要用于10折交叉验证（评估模型性能）
- 预测新项目请使用: predict_with_strategy.py（支持三档策略）
"""

import pandas as pd
import numpy as np
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.model_selection import KFold, StratifiedKFold
from sklearn.metrics import accuracy_score, mean_absolute_error, r2_score, confusion_matrix
from sklearn.preprocessing import LabelEncoder
import xgboost as xgb
import sys
import os
import warnings
warnings.filterwarnings('ignore')

# 从发布包根目录导入全局配置
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from config import (
    HEAT_DATA, LOW_THRESHOLD, MID_LOW_THRESHOLD, HIGH_THRESHOLD,
    DATA_REVENUE
)

# 配置输出编码
try:
    sys.stdout.reconfigure(encoding='utf-8')
except:
    pass

# ============================================================================
# 全局配置
# ============================================================================

# 人员特征列表
PERSON_FEATURES = ['演员', '导演', '编剧', '主编', '责编']

# 类别特征
CATEGORY_FEATURES = ['生产团队', '题材', '受众', '渠道分类']

# 收入区间划分（从 config 导入，此处仅保留 REVENUE_BINS 供代码使用）
REVENUE_BINS = [0, LOW_THRESHOLD, MID_LOW_THRESHOLD, HIGH_THRESHOLD, 100000000]

# 收入预测特征列表（26个完整特征）
REVENUE_FEATURES = [
    '版权成本(元)', '集数', '剧本质量分_clean', '单集成本', 'IP改编_bin', 'log_版权',
    '热力值', '热力值_3月均', '热力值_偏离年均', '热力值_每项目', '热力值_趋势',
    '是618双11',
    '生产团队_le', '题材_le', '受众_le', '渠道分类_le',
    '演员组合等级', '演员个体等级',
    '导演组合等级', '导演个体等级',
    '编剧组合等级', '编剧个体等级',
    '主编组合等级', '主编个体等级',
    '责编组合等级', '责编个体等级'
]

# 毛利预测特征列表（已删除收入成本比，避免版权成本对毛利的非线性影响）
MARGIN_FEATURES = [
    '总收入(元)', '版权成本(元)', '集数', '渠道分类_le', '题材_le', '受众_le',
    '单集成本',
    '演员组合等级_margin', '演员个体等级_margin',
    '导演组合等级_margin', '导演个体等级_margin',
    '编剧组合等级_margin', '编剧个体等级_margin',
    '主编组合等级_margin', '主编个体等级_margin',
    '责编组合等级_margin', '责编个体等级_margin'
]

# 收入模型参数（四区间策略）
CLASSIFIER_PARAMS = {
    'n_estimators': 200,
    'max_depth': 6,
    'learning_rate': 0.05,
    'subsample': 0.8,
    'colsample_bytree': 0.8,
    'random_state': 42,
    'eval_metric': 'mlogloss',
    'verbosity': 0
}

LOW_REVENUE_PARAMS = {
    'n_estimators': 150, 'max_depth': 4, 'learning_rate': 0.05,
    'subsample': 0.8, 'colsample_bytree': 0.8, 'random_state': 42, 'verbosity': 0
}

MID_LOW_REVENUE_PARAMS = {
    'n_estimators': 200, 'max_depth': 5, 'learning_rate': 0.05,
    'subsample': 0.8, 'colsample_bytree': 0.8, 'random_state': 42, 'verbosity': 0
}

MID_HIGH_REVENUE_PARAMS = {
    'n_estimators': 200, 'max_depth': 6, 'learning_rate': 0.05,
    'subsample': 0.8, 'colsample_bytree': 0.8, 'random_state': 42, 'verbosity': 0
}

HIGH_REVENUE_PARAMS = {
    'n_estimators': 150, 'max_depth': 5, 'learning_rate': 0.05,
    'subsample': 0.8, 'colsample_bytree': 0.8, 'random_state': 42, 'verbosity': 0
}

# 毛利模型参数
MARGIN_MODEL_PARAMS = {
    'n_estimators': 50,
    'max_depth': 3,
    'learning_rate': 0.1,
    'subsample': 0.8,
    'random_state': 42
}


# ============================================================================
# 辅助函数：热力值计算
# ============================================================================

def calc_3month_avg(month_str, heat_data):
    """计算3月移动平均"""
    if pd.isna(month_str) or month_str not in heat_data:
        return np.mean(list(heat_data.values()))

    months = sorted(heat_data.keys())
    idx = months.index(month_str)

    if idx == 0:
        return heat_data[month_str]
    elif idx == 1:
        return np.mean([heat_data[months[idx-1]], heat_data[months[idx]]])
    else:
        return np.mean([heat_data[months[idx-2]], heat_data[months[idx-1]], heat_data[months[idx]]])


def calc_heat_trend(month_str, heat_data):
    """计算热力值趋势"""
    if pd.isna(month_str) or month_str not in heat_data:
        return 0

    months = sorted(heat_data.keys())
    idx = months.index(month_str)

    if idx == 0:
        return 0

    return heat_data[months[idx]] - heat_data[months[idx-1]]


# ============================================================================
# 人员等级计算函数
# ============================================================================

def calc_person_level(df_subset, person_col, target_col):
    """
    计算人员组合等级（不拆分）

    参数:
        df_subset: 数据子集
        person_col: 人员列名
        target_col: 目标列名（总收入或总毛利）

    返回:
        dict: {人员组合: 等级}
    """
    pt = df_subset.groupby(person_col)[target_col].mean()
    if len(pt) == 0:
        return {}

    q = pt.quantile([0.1, 0.3, 0.6, 0.9, 0.98])

    def level_func(v):
        if v < q[0.1]: return 0      # D级
        elif v < q[0.3]: return 1    # C级
        elif v < q[0.6]: return 2    # B级
        elif v < q[0.9]: return 3    # A级
        elif v < q[0.98]: return 4   # S级
        else: return 5               # SS级

    return {p: level_func(v) for p, v in pt.items()}


def calc_individual_levels(df_subset, person_col, target_col):
    """
    计算人员个体等级（拆分组合后单独计算）

    参数:
        df_subset: 数据子集
        person_col: 人员列名
        target_col: 目标列名（总收入或总毛利）

    返回:
        dict: {人员: 等级}
    """
    # 拆分组合，收集每个人的所有项目表现
    person_targets = {}
    for _, row in df_subset.iterrows():
        persons = str(row[person_col]).split(',')
        for p in persons:
            p = p.strip()
            if p not in person_targets:
                person_targets[p] = []
            person_targets[p].append(row[target_col])

    # 计算每个人的平均表现
    person_avg = {p: np.mean(targets) for p, targets in person_targets.items()}

    if not person_avg:
        return {}

    # 计算分位数
    all_avgs = list(person_avg.values())
    q = np.quantile(all_avgs, [0.1, 0.3, 0.6, 0.9, 0.98])

    def level_func(v):
        if v < q[0]: return 0
        elif v < q[1]: return 1
        elif v < q[2]: return 2
        elif v < q[3]: return 3
        elif v < q[4]: return 4
        else: return 5

    return {p: level_func(v) for p, v in person_avg.items()}


def get_combo_level(person_str, train_levels, global_levels, default=2):
    """
    获取人员组合等级（三层查找）

    参数:
        person_str: 人员字符串
        train_levels: 训练集等级字典
        global_levels: 全局等级字典
        default: 默认等级（B级=2）
                 注: 对于新项目预测，建议演员组合用A级(3)，其他用B级(2)
                     详见 predict_with_strategy.py

    返回:
        int: 等级（0-5）
    """
    if pd.isna(person_str) or person_str == '未知':
        return default

    # 三层查找：训练集 → 全局 → 默认
    if person_str in train_levels:
        return train_levels[person_str]
    elif person_str in global_levels:
        return global_levels[person_str]
    else:
        return default


def get_indiv_level(person_str, train_levels, global_levels, default=2):
    """
    获取人员个体等级（取最高等级）

    参数:
        person_str: 人员字符串（可能包含多个人，逗号分隔）
        train_levels: 训练集等级字典
        global_levels: 全局等级字典
        default: 默认等级（B级=2）
                 注: 个体等级通常保持B级(2)即可

    返回:
        int: 等级（0-5）
    """
    if pd.isna(person_str) or person_str == '未知':
        return default

    persons = [p.strip() for p in str(person_str).split(',')]
    levels = []

    for p in persons:
        # 三层查找
        if p in train_levels:
            levels.append(train_levels[p])
        elif p in global_levels:
            levels.append(global_levels[p])
        else:
            levels.append(default)

    return max(levels) if levels else default


# ============================================================================
# 数据加载和预处理
# ============================================================================

def load_and_preprocess_data(data_path):
    """
    加载和预处理数据

    参数:
        data_path: 数据文件路径

    返回:
        df: 预处理后的DataFrame
    """
    print('加载数据...')
    df = pd.read_excel(data_path)

    # 筛选有收入的项目
    dv = df[df['总收入(元)'] > 0].copy()
    print(f'有效样本数: {len(dv)}')

    # 填充缺失值
    dv['版权成本(元)'] = dv['版权成本(元)'].fillna(dv['版权成本(元)'].median())
    dv['集数'] = dv['集数'].fillna(dv['集数'].median())

    # 清洗剧本质量分
    dv['剧本质量分_clean'] = pd.to_numeric(dv['剧本质量分'], errors='coerce')
    dv['剧本质量分_clean'] = dv['剧本质量分_clean'].fillna(dv['剧本质量分_clean'].median())

    for col in PERSON_FEATURES:
        dv[col] = dv[col].fillna('未知')

    for col in CATEGORY_FEATURES:
        dv[col] = dv[col].fillna('未知')

    return dv


def build_revenue_features(df):
    """
    构建收入预测所需的所有特征

    参数:
        df: 原始DataFrame

    返回:
        df: 添加特征后的DataFrame
    """
    # 基础特征
    df['单集成本'] = df['版权成本(元)'] / df['集数']
    df['IP改编_bin'] = df['IP改编'].apply(lambda x: 1 if x == '是' else 0)
    df['log_版权'] = np.log1p(df['版权成本(元)'])

    # 热力值特征
    df['热力值'] = df['上线月份'].map(HEAT_DATA).fillna(HEAT_DATA['2025-01'])
    df['热力值_3月均'] = df['上线月份'].apply(lambda x: calc_3month_avg(x, HEAT_DATA))

    year_avg = np.mean(list(HEAT_DATA.values()))
    df['热力值_偏离年均'] = df['热力值'] - year_avg

    team_heat = df.groupby('生产团队')['热力值'].transform('mean')
    df['热力值_每项目'] = team_heat

    df['热力值_趋势'] = df['上线月份'].apply(lambda x: calc_heat_trend(x, HEAT_DATA))

    # 618/双11标记
    df['是618双11'] = df['上线月份'].apply(
        lambda x: 1 if x in ['2025-06', '2025-11', '2026-06', '2026-11'] else 0
    )

    # 类别特征编码
    for col in CATEGORY_FEATURES:
        le = LabelEncoder()
        df[col + '_le'] = le.fit_transform(df[col])

    return df


# ============================================================================
# 收入预测模型（四区间双特征策略）
# ============================================================================

class RevenuePredictionModel:
    """收入预测模型（四区间混合策略 + 双特征）"""

    def __init__(self):
        self.classifier = None
        self.regressors = []

    def fit(self, X, y):
        """训练模型"""
        # 训练分类器（判断收入区间）
        y_class = np.zeros(len(y), dtype=int)
        y_class[y >= LOW_THRESHOLD] = 1
        y_class[y >= MID_LOW_THRESHOLD] = 2
        y_class[y >= HIGH_THRESHOLD] = 3

        self.classifier = xgb.XGBClassifier(**CLASSIFIER_PARAMS)
        self.classifier.fit(X, y_class)

        # 训练每个区间的回归器
        self.regressors = []

        mask_low = y < LOW_THRESHOLD
        if mask_low.sum() > 10:
            reg = xgb.XGBRegressor(**LOW_REVENUE_PARAMS)
            reg.fit(X[mask_low], y[mask_low])
            self.regressors.append(reg)
        else:
            self.regressors.append(None)

        mask_mid_low = (y >= LOW_THRESHOLD) & (y < MID_LOW_THRESHOLD)
        if mask_mid_low.sum() > 10:
            reg = xgb.XGBRegressor(**MID_LOW_REVENUE_PARAMS)
            reg.fit(X[mask_mid_low], y[mask_mid_low])
            self.regressors.append(reg)
        else:
            self.regressors.append(None)

        mask_mid_high = (y >= MID_LOW_THRESHOLD) & (y < HIGH_THRESHOLD)
        if mask_mid_high.sum() > 10:
            reg = xgb.XGBRegressor(**MID_HIGH_REVENUE_PARAMS)
            reg.fit(X[mask_mid_high], y[mask_mid_high])
            self.regressors.append(reg)
        else:
            self.regressors.append(None)

        mask_high = y >= HIGH_THRESHOLD
        if mask_high.sum() > 10:
            reg = xgb.XGBRegressor(**HIGH_REVENUE_PARAMS)
            reg.fit(X[mask_high], y[mask_high])
            self.regressors.append(reg)
        else:
            self.regressors.append(None)

    def predict(self, X):
        """预测收入"""
        # 预测区间概率
        probs = self.classifier.predict_proba(X)

        # 每个区间的预测值
        interval_preds = []
        for i in range(4):
            if self.regressors[i] is not None:
                interval_preds.append(self.regressors[i].predict(X))
            else:
                # 使用区间中点
                mid_points = [LOW_THRESHOLD/2, (LOW_THRESHOLD+MID_LOW_THRESHOLD)/2,
                             (MID_LOW_THRESHOLD+HIGH_THRESHOLD)/2, HIGH_THRESHOLD*1.5]
                interval_preds.append(np.full(len(X), mid_points[i]))

        # 加权融合
        final_pred = sum(probs[:, i] * interval_preds[i] for i in range(4))
        return final_pred


# ============================================================================
# 毛利预测模型
# ============================================================================

class MarginPredictionModel:
    """毛利预测模型"""

    def __init__(self):
        self.model = None

    def fit(self, X, y):
        """训练模型"""
        self.model = GradientBoostingRegressor(**MARGIN_MODEL_PARAMS)
        self.model.fit(X, y)

    def predict(self, X, revenue_pred):
        """
        预测毛利（带约束）

        参数:
            X: 特征矩阵
            revenue_pred: 预测的收入

        返回:
            预测的毛利（带约束）
        """
        pred = self.model.predict(X)

        # 约束1: 毛利不能超过收入的95%
        pred = np.minimum(pred, revenue_pred * 0.95)

        # 约束2: 毛利不能低于-收入（亏损不能超过收入）
        pred = np.maximum(pred, -revenue_pred)

        return pred


# ============================================================================
# 端到端预测系统
# ============================================================================

class EndToEndPredictionSystem:
    """端到端预测系统（完整收入模型 + 毛利预测）"""

    def __init__(self, data_path):
        self.data_path = data_path
        self.dv = None
        self.global_levels_revenue = {}
        self.global_levels_margin = {}

    def load_data(self):
        """加载数据"""
        self.dv = load_and_preprocess_data(self.data_path)

        # 构建收入预测特征
        print('构建收入预测特征...')
        self.dv = build_revenue_features(self.dv)

        # 计算全局人员等级
        print('计算全局人员等级...')
        for pc in PERSON_FEATURES:
            self.global_levels_revenue[pc + '_combo'] = calc_person_level(self.dv, pc, '总收入(元)')
            self.global_levels_revenue[pc + '_indiv'] = calc_individual_levels(self.dv, pc, '总收入(元)')
            self.global_levels_margin[pc + '_combo'] = calc_person_level(self.dv, pc, '总毛利(元)')
            self.global_levels_margin[pc + '_indiv'] = calc_individual_levels(self.dv, pc, '总毛利(元)')

    def cross_validate(self, n_folds=10):
        """
        10折交叉验证

        返回:
            results: 评估结果字典
        """
        print(f'\n开始{n_folds}折交叉验证...')

        y_revenue_true = self.dv['总收入(元)'].values
        y_margin_true = self.dv['总毛利(元)'].values
        y_profit_true = (self.dv['总毛利(元)'] > self.dv['版权成本(元)']).astype(int).values
        copyright_cost = self.dv['版权成本(元)'].values

        # 存储预测结果
        y_revenue_pred = np.zeros(len(y_revenue_true))
        y_margin_pred = np.zeros(len(y_margin_true))

        # ========== 步骤1: 收入预测（完整26特征） ==========
        print('\n步骤1: 收入预测（完整26特征，四区间双特征策略）')

        # 用于分层的类别标签
        y_class = np.zeros(len(y_revenue_true), dtype=int)
        y_class[y_revenue_true >= LOW_THRESHOLD] = 1
        y_class[y_revenue_true >= MID_LOW_THRESHOLD] = 2
        y_class[y_revenue_true >= HIGH_THRESHOLD] = 3

        skf = StratifiedKFold(n_splits=n_folds, shuffle=True, random_state=42)

        for fold_idx, (train_idx, test_idx) in enumerate(skf.split(self.dv, y_class)):
            print(f'  Fold {fold_idx+1}/{n_folds}...', end=' ')

            train_df = self.dv.iloc[train_idx].copy()
            test_df = self.dv.iloc[test_idx].copy()

            # 计算训练集人员等级（基于收入）
            train_levels_combo = {}
            train_levels_indiv = {}
            for pc in PERSON_FEATURES:
                train_levels_combo[pc] = calc_person_level(train_df, pc, '总收入(元)')
                train_levels_indiv[pc] = calc_individual_levels(train_df, pc, '总收入(元)')

            # 分配人员等级特征
            for pc in PERSON_FEATURES:
                train_df[pc+'组合等级'] = train_df[pc].apply(
                    lambda x: get_combo_level(x, train_levels_combo[pc], {}, 2)
                )
                test_df[pc+'组合等级'] = test_df[pc].apply(
                    lambda x: get_combo_level(x, train_levels_combo[pc],
                                             self.global_levels_revenue[pc+'_combo'], 2)
                )
                train_df[pc+'个体等级'] = train_df[pc].apply(
                    lambda x: get_indiv_level(x, train_levels_indiv[pc], {}, 2)
                )
                test_df[pc+'个体等级'] = test_df[pc].apply(
                    lambda x: get_indiv_level(x, train_levels_indiv[pc],
                                            self.global_levels_revenue[pc+'_indiv'], 2)
                )

            # 准备特征
            X_train = train_df[REVENUE_FEATURES].fillna(0).values
            X_test = test_df[REVENUE_FEATURES].fillna(0).values
            y_train = y_revenue_true[train_idx]

            # 训练并预测
            model = RevenuePredictionModel()
            model.fit(X_train, y_train)
            y_revenue_pred[test_idx] = model.predict(X_test)

            print('done')

        # 评估收入预测
        mae_rev = mean_absolute_error(y_revenue_true, y_revenue_pred)
        r2_rev = r2_score(y_revenue_true, y_revenue_pred)
        errors_rev = np.abs(y_revenue_pred - y_revenue_true) / y_revenue_true
        hit30_rev = (errors_rev <= 0.3).mean() * 100
        hit50_rev = (errors_rev <= 0.5).mean() * 100
        print(f'\n收入预测结果: MAE={mae_rev/10000:.1f}万, R²={r2_rev:.4f}, ±30%={hit30_rev:.1f}%, ±50%={hit50_rev:.1f}%')

        # ========== 步骤2: 毛利预测 ==========
        print('\n步骤2: 毛利预测（使用预测收入）')

        skf2 = StratifiedKFold(n_splits=n_folds, shuffle=True, random_state=42)

        for fold_idx, (train_idx, test_idx) in enumerate(skf2.split(self.dv, y_profit_true)):
            print(f'  Fold {fold_idx+1}/{n_folds}...', end=' ')

            train_df = self.dv.iloc[train_idx].copy()
            test_df = self.dv.iloc[test_idx].copy()

            # 计算训练集人员等级（基于毛利）
            train_levels_combo = {}
            train_levels_indiv = {}
            for pc in PERSON_FEATURES:
                train_levels_combo[pc] = calc_person_level(train_df, pc, '总毛利(元)')
                train_levels_indiv[pc] = calc_individual_levels(train_df, pc, '总毛利(元)')

            # 分配人员等级特征
            for pc in PERSON_FEATURES:
                train_df[pc+'组合等级_margin'] = train_df[pc].apply(
                    lambda x: get_combo_level(x, train_levels_combo[pc], {}, 2)
                )
                test_df[pc+'组合等级_margin'] = test_df[pc].apply(
                    lambda x: get_combo_level(x, train_levels_combo[pc],
                                             self.global_levels_margin[pc+'_combo'], 2)
                )
                train_df[pc+'个体等级_margin'] = train_df[pc].apply(
                    lambda x: get_indiv_level(x, train_levels_indiv[pc], {}, 2)
                )
                test_df[pc+'个体等级_margin'] = test_df[pc].apply(
                    lambda x: get_indiv_level(x, train_levels_indiv[pc],
                                            self.global_levels_margin[pc+'_indiv'], 2)
                )

            # 准备特征（训练用真实收入，测试用预测收入）
            train_df['总收入(元)'] = y_revenue_true[train_idx]
            train_df['收入成本比'] = train_df['总收入(元)'] / train_df['版权成本(元)']

            test_df['总收入(元)'] = y_revenue_pred[test_idx]
            test_df['收入成本比'] = test_df['总收入(元)'] / test_df['版权成本(元)']

            X_train = train_df[MARGIN_FEATURES].fillna(0).values
            X_test = test_df[MARGIN_FEATURES].fillna(0).values
            y_train = y_margin_true[train_idx]

            # 训练并预测
            model = MarginPredictionModel()
            model.fit(X_train, y_train)
            y_margin_pred[test_idx] = model.predict(X_test, y_revenue_pred[test_idx])

            print('done')

        # ========== 评估 ==========
        print('\n' + '=' * 100)
        print('评估结果')
        print('=' * 100)

        # 收入预测指标
        print(f'\n收入预测:')
        print(f'  MAE: {mae_rev/10000:.1f}万')
        print(f'  R²: {r2_rev:.4f}')
        print(f'  ±30%命中率: {hit30_rev:.1f}%')
        print(f'  ±50%命中率: {hit50_rev:.1f}%')

        # 毛利预测指标
        mae_margin = mean_absolute_error(y_margin_true, y_margin_pred)
        r2_margin = r2_score(y_margin_true, y_margin_pred)

        # ±30% ±50% 命中率（只看毛利>0的项目）
        mask_pos = y_margin_true > 0
        rel_err = np.abs(y_margin_pred[mask_pos] - y_margin_true[mask_pos]) / y_margin_true[mask_pos]
        hit30 = (rel_err <= 0.3).mean() * 100
        hit50 = (rel_err <= 0.5).mean() * 100

        print(f'\n毛利预测:')
        print(f'  MAE: {mae_margin/10000:.1f}万')
        print(f'  R²: {r2_margin:.4f}')
        print(f'  ±30%命中率: {hit30:.1f}% (毛利>0的{mask_pos.sum()}个项目)')
        print(f'  ±50%命中率: {hit50:.1f}%')

        # 盈亏判断
        y_pred_profit = (y_margin_pred > copyright_cost).astype(int)
        acc = accuracy_score(y_profit_true, y_pred_profit) * 100

        cm = confusion_matrix(y_profit_true, y_pred_profit)
        tn, fp, fn, tp = cm.ravel()
        precision = tp / (tp + fp) * 100 if (tp + fp) > 0 else 0
        recall = tp / (tp + fn) * 100 if (tp + fn) > 0 else 0

        print(f'\n盈亏判断:')
        print(f'  准确率: {acc:.1f}%')
        print(f'  盈利精确率: {precision:.1f}%')
        print(f'  盈利召回率: {recall:.1f}%')
        print(f'  混淆矩阵:')
        print(f'              预测亏损  预测盈利')
        print(f'    实际亏损      {tn:>4}      {fp:>4}')
        print(f'    实际盈利      {fn:>4}      {tp:>4}')

        # 各区间毛利预测表现
        print(f'\n各收入区间毛利预测表现:')
        bins = [0, LOW_THRESHOLD, MID_LOW_THRESHOLD, HIGH_THRESHOLD, 100000000]
        bin_labels = ['<80万', '80-300万', '300-1500万', '>1500万']

        print(f'{"收入区间":<12} {"样本数":<8} {"毛利MAE":<12} {"盈亏准确率":<12}')
        print('-' * 50)

        for i in range(len(bins) - 1):
            mask = (y_revenue_true >= bins[i]) & (y_revenue_true < bins[i+1])
            if mask.sum() > 0:
                seg_mae = mean_absolute_error(y_margin_true[mask], y_margin_pred[mask])
                seg_acc = accuracy_score(y_profit_true[mask], y_pred_profit[mask]) * 100
                print(f'{bin_labels[i]:<12} {mask.sum():<8} {seg_mae/10000:>8.1f}万   {seg_acc:>8.1f}%')

        return {
            'revenue_mae': mae_rev,
            'revenue_r2': r2_rev,
            'revenue_hit30': hit30_rev,
            'revenue_hit50': hit50_rev,
            'margin_mae': mae_margin,
            'margin_r2': r2_margin,
            'margin_hit30': hit30,
            'margin_hit50': hit50,
            'profit_acc': acc,
            'precision': precision,
            'recall': recall,
            'confusion_matrix': cm
        }


# ============================================================================
# 主函数
# ============================================================================

def main():
    """主函数"""
    print('=' * 100)
    print('短剧盈亏预测模型 - 完整收入版 v2.0')
    print('=' * 100)

    # 数据路径（从 config 导入）
    data_path = DATA_REVENUE

    # 创建预测系统
    system = EndToEndPredictionSystem(data_path)

    # 加载数据
    system.load_data()

    # 统计各区间项目数
    y = system.dv['总收入(元)'].values
    print(f'\n数据集分布:')
    print(f'  总样本: {len(y)}个项目')
    print(f'  低收入项目(<80万): {(y < LOW_THRESHOLD).sum()}个 ({(y < LOW_THRESHOLD).mean()*100:.1f}%)')
    print(f'  中低收入项目(80-300万): {((y >= LOW_THRESHOLD) & (y < MID_LOW_THRESHOLD)).sum()}个')
    print(f'  中高收入项目(300-1500万): {((y >= MID_LOW_THRESHOLD) & (y < HIGH_THRESHOLD)).sum()}个')
    print(f'  高收入项目(>1500万): {(y >= HIGH_THRESHOLD).sum()}个')

    # 交叉验证
    results = system.cross_validate(n_folds=10)

    print('\n' + '=' * 100)
    print('评估完成')
    print('=' * 100)


if __name__ == '__main__':
    main()

def extract_feature_importance():
    """提取并输出特征重要性"""
    print("\n" + "="*100)
    print("提取特征重要性")
    print("="*100)

    # 加载数据
    system = EndToEndPredictionSystem(DATA_REVENUE)
    system.load_data()

    # 计算人员等级特征
    print("计算人员等级特征...")
    for pc in PERSON_FEATURES:
        combo_levels = calc_person_level(system.dv, pc, '总收入(元)')
        indiv_levels = calc_individual_levels(system.dv, pc, '总收入(元)')
        system.dv[pc+'组合等级'] = system.dv[pc].apply(
            lambda x: get_combo_level(x, combo_levels, system.global_levels_revenue[pc+'_combo'], 2)
        )
        system.dv[pc+'个体等级'] = system.dv[pc].apply(
            lambda x: get_indiv_level(x, indiv_levels, system.global_levels_revenue[pc+'_indiv'], 2)
        )

    # 准备特征
    X = system.dv[REVENUE_FEATURES].fillna(0).values
    y = system.dv['总收入(元)'].values

    # 训练四区间混合模型（与实际使用的模型一致）
    print("\n训练四区间混合模型...")

    # 创建区间标签
    y_class = np.zeros(len(y), dtype=int)
    y_class[y >= LOW_THRESHOLD] = 1
    y_class[y >= MID_LOW_THRESHOLD] = 2
    y_class[y >= HIGH_THRESHOLD] = 3

    # 训练分类器
    classifier = xgb.XGBClassifier(**CLASSIFIER_PARAMS)
    classifier.fit(X, y_class)
    classifier_importance = classifier.feature_importances_

    # 训练各区间回归器
    regressors_importance = []
    segment_names = ['低收入(<80万)', '中低收入(80-300万)', '中高收入(300-1500万)', '高收入(>1500万)']
    segment_params = [LOW_REVENUE_PARAMS, MID_LOW_REVENUE_PARAMS, MID_HIGH_REVENUE_PARAMS, HIGH_REVENUE_PARAMS]

    for seg_idx in range(4):
        mask = y_class == seg_idx
        if mask.sum() > 10:
            print(f"  训练{segment_names[seg_idx]}模型（样本数: {mask.sum()}）...")
            model = xgb.XGBRegressor(**segment_params[seg_idx])
            model.fit(X[mask], y[mask])
            regressors_importance.append(model.feature_importances_)
        else:
            regressors_importance.append(np.zeros(len(REVENUE_FEATURES)))

    # 综合特征重要性：分类器 + 4个回归器的平均
    importance = classifier_importance.copy()
    for reg_imp in regressors_importance:
        importance += reg_imp
    importance /= (len(regressors_importance) + 1)  # 平均

    # 获取特征重要性
    feature_importance = pd.DataFrame({
        '特征': REVENUE_FEATURES,
        '重要性': importance
    }).sort_values('重要性', ascending=False)
    
    total = feature_importance['重要性'].sum()
    feature_importance['重要性%'] = feature_importance['重要性'] / total * 100
    feature_importance['累计%'] = feature_importance['重要性%'].cumsum()
    
    # 输出全部26个特征
    print("\n特征重要性排序（全部26个特征）：")
    print(f"{'排名':<6} {'特征':<30} {'重要性%':<10} {'累计%':<10}")
    print("-"*80)
    for idx, (i, row) in enumerate(feature_importance.iterrows(), 1):
        print(f"{idx:<6} {row['特征']:<30} {row['重要性%']:>8.2f}% {row['累计%']:>8.2f}%")
    
    # 分类汇总
    print("\n" + "="*100)
    print("特征分类汇总")
    print("="*100)
    
    # 热力值
    heat = feature_importance[feature_importance['特征'].str.contains('热力值')]
    print("\n热力值特征：")
    for i, row in heat.iterrows():
        print(f"  {row['特征']:<25} {row['重要性%']:>6.2f}%")
    print(f"  合计: {heat['重要性%'].sum():>6.2f}%")
    
    # 版权成本
    cost = feature_importance[feature_importance['特征'].str.contains('版权|成本')]
    print("\n版权成本相关：")
    for i, row in cost.iterrows():
        print(f"  {row['特征']:<25} {row['重要性%']:>6.2f}%")
    print(f"  合计: {cost['重要性%'].sum():>6.2f}%")
    
    # 人员特征
    person = feature_importance[feature_importance['特征'].str.contains('组合等级|个体等级')]
    print("\n人员特征：")
    for i, row in person.iterrows():
        print(f"  {row['特征']:<25} {row['重要性%']:>6.2f}%")
    print(f"  合计: {person['重要性%'].sum():>6.2f}%")

    # 按角色分组统计
    print("\n人员特征按角色分组：")
    print(f"{'角色':<10} {'组合等级':<10} {'个体等级':<10} {'合计':<10}")
    print("-"*50)
    for role in ['演员', '导演', '编剧', '主编', '责编']:
        combo = feature_importance[feature_importance['特征'] == f'{role}组合等级']['重要性%'].values
        indiv = feature_importance[feature_importance['特征'] == f'{role}个体等级']['重要性%'].values
        combo_val = combo[0] if len(combo) > 0 else 0
        indiv_val = indiv[0] if len(indiv) > 0 else 0
        total_val = combo_val + indiv_val
        print(f"{role:<10} {combo_val:>8.2f}% {indiv_val:>8.2f}% {total_val:>8.2f}%")

    # 类别特征
    category = feature_importance[feature_importance['特征'].str.contains('_le')]
    print("\n类别特征：")
    for i, row in category.iterrows():
        print(f"  {row['特征']:<25} {row['重要性%']:>6.2f}%")
    print(f"  合计: {category['重要性%'].sum():>6.2f}%")

    # 其他特征
    other = feature_importance[~feature_importance['特征'].str.contains('热力值|版权|成本|log_版权|组合等级|个体等级|_le')]
    print("\n其他特征：")
    for i, row in other.iterrows():
        print(f"  {row['特征']:<25} {row['重要性%']:>6.2f}%")
    print(f"  合计: {other['重要性%'].sum():>6.2f}%")

    return feature_importance

if __name__ == '__main__' and len(sys.argv) > 1 and sys.argv[1] == '--feature-importance':
    extract_feature_importance()
