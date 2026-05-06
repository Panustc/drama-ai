# -*- coding: utf-8 -*-
import pandas as pd
import sys

# 修改这两个路径
# 修改这两个路径（打包后需手动改为实际文件名）
NEW_IN  = r'../../真人剧项目资料库_清洗后.xlsx'
NEW_OUT = r'./data/drama_revenue_YYYYMMDD.xlsx'

NUM_COLS = [
    '总收入(元)', '总毛利(元)', '版权成本(元)', '集数',
    '三方_收入', '三方_毛利', '端原生_收入', '端原生_毛利',
    '红果_收入', '红果_毛利',
    'IAP分销_收入', 'IAP分销_毛利', 'IAP分销_分成',
    'IAA分销_收入', 'IAA分销_毛利', 'IAA分销_分成',
    'IAP自投_收入', 'IAP自投_毛利', 'IAP自投_消耗',
    'IAA自投_收入', 'IAA自投_毛利', 'IAA自投_消耗',
    'KOC_收入', 'KOC_分成', 'KOC_利润',
]

HEX_TEAM = {
    '4b': 'skit_center',
    '4c': 'l_skit_group',
    '51': 'q_team',
    'e58685': 'content_center',
    'e5bc95': 'import_project_team',
    '69': 'i_team',
    'e6989f': 'star_team',
    'e6838a': 'q_skit_group',
}
ENGLISH = {
    'l_skit_group', 'skit_center', 'q_team', 'star_team', 'q_skit_group',
    's_team', 'm_team', 'a_team', 'r_team', 'y_team', 'i_team', 'C_team',
    'content_center', 'import_project_team',
}

def map_team(v):
    if pd.isna(v):
        return 'unknown'
    s = str(v).strip()
    # ENGLISH 检查：大小写不敏感比较，但返回值保留原始大小写
    if s.lower() in {x.lower() for x in ENGLISH}:
        return s
    h = s.encode('utf-8', errors='replace').hex()
    for k, val in HEX_TEAM.items():
        if h.startswith(k):
            return val
    # 单字母：优先大写查 HEX_TEAM（如 'k'→'6b' 查不到则小写兜底）
    if len(s) == 1 and s.isalpha():
        h_up = s.upper().encode('utf-8').hex()
        for k, val in HEX_TEAM.items():
            if h_up.startswith(k):
                return val
        return s.lower() + '_team'
    return 'unknown'

def out(msg):
    sys.stdout.buffer.write((str(msg) + '\n').encode('utf-8', 'replace'))

def clean_data(df):
    orig_n = len(df)
    df = df.copy()
    df = df.replace('\\N', pd.NA)
    for col in NUM_COLS:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors='coerce')
    df['生产团队'] = df['生产团队'].apply(map_team)
    b = len(df); df = df[df['总收入(元)'] > 0]
    out('总收入>0: %d -> %d' % (b, len(df)))
    b = len(df); df = df[df['版权成本(元)'] > 0]
    out('版权>0:   %d -> %d' % (b, len(df)))
    b = len(df); df = df[df['集数'] > 0]
    out('集数>0:   %d -> %d' % (b, len(df)))
    df['上线月份'] = df['上线月份'].fillna('2025-08')
    df['集数'] = df['集数'].fillna(int(df['集数'].median()))
    df['版权成本(元)'] = df['版权成本(元)'].fillna(df['版权成本(元)'].median())
    df['剧本质量分'] = df['剧本质量分'].fillna(df['剧本质量分'].median())
    for col in ['演员', '题材', '受众', '编剧', '导演', '主编', '责编']:
        if col in df.columns:
            df[col] = df[col].fillna('未知')
    df['IP改编'] = df['IP改编'].fillna('否').map(
        lambda x: '是' if '是' in str(x) else '否')
    df = df.reset_index(drop=True)
    out('\n清洗完成: %d -> %d 行（去掉 %d 条）' % (orig_n, len(df), orig_n - len(df)))
    return df

def verify(df):
    out('\n===== 验证 =====')
    for col in ['总收入(元)', '总毛利(元)', '版权成本(元)', '集数']:
        n = df[col].isna().sum()
        tag = 'OK' if n == 0 else 'FAIL'
        out('  %s NaN数: %d  [%s]' % (col, n, tag))
    unk = df[df['生产团队'] == 'unknown']
    if len(unk):
        out('  WARN 未知生产团队: %d 条' % len(unk))
    else:
        out('  OK   生产团队全部映射成功')
    out('  剧本质量分: %.1f ~ %.1f' % (df['剧本质量分'].min(), df['剧本质量分'].max()))
    out('  集数:       %.0f ~ %.0f' % (df['集数'].min(), df['集数'].max()))
    out('\n  生产团队分布 Top5:')
    for t, c in df['生产团队'].value_counts().head(5).items():
        out('    %s: %d' % (t, c))

if __name__ == '__main__':
    out('=' * 50)
    out('新数据清洗工具')
    out('=' * 50)
    out('输入: %s' % NEW_IN)
    out('输出: %s' % NEW_OUT)
    out('')
    df_raw = pd.read_excel(NEW_IN)
    out('原始: %d 行 x %d 列' % (len(df_raw), len(df_raw.columns)))
    df_clean = clean_data(df_raw)
    verify(df_clean)
    df_clean.to_excel(NEW_OUT, index=False, engine='openpyxl')
    out('\n已保存: %s' % NEW_OUT)
