# -*- coding: utf-8 -*-
"""
真人自制剧生产资料库刷新 - 完整脚本
对应Skill: refresh_drama_data
SOP文档: https://q7w8vltyes.feishu.cn/docx/DturdOg6woJbidxBZu2cW9Yvnfh
"""

import json, time, datetime, sys, os, subprocess, concurrent.futures
import requests
import pandas as pd
import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)  # 抑制 verify=False 警告


# ============== 配置（执行前需填写） ==============
# ★ 必填：观阅 x-token（浏览器 F12 → Network → 任意请求 Headers 中找 x-token）
GUANYUE_X_TOKEN = os.environ.get("GUANYUE_X_TOKEN", "YOUR_X_TOKEN")
# ★ 必填：Gaia Bearer token（Headers 中找 Authorization: Bearer xxx，含Bearer前缀）
GAIA_TOKEN = os.environ.get("GAIA_TOKEN", "YOUR_BEARER_TOKEN")
# ★ 必填：Gaia cookie（Headers → cookie 中找 token_key=xxx 的值）
GAIA_COOKIE = os.environ.get("GAIA_COOKIE", "YOUR_COOKIE")

# 输出目录（默认桌面短剧文件夹，支持 Windows/Mac）
DESKTOP = os.environ.get("DRAMA_DESKTOP", os.path.join(os.path.expanduser("~"), "Desktop", "短剧"))
os.makedirs(DESKTOP, exist_ok=True)

# 飞书表格配置
FEISHU_BASIC_TOKEN = "UIFbsLMBEhU6bltobgrcIadinwf"
FEISHU_BASIC_SHEET = "XcSCbn"
FEISHU_COST_TOKEN = "IMCVssdIMhgQ6Sth1OlcQp1Rnsg"
FEISHU_COST_SHEET = "I13XfK"

# ============== 辅助函数 ==============
def gheaders():
    return {"x-token": GUANYUE_X_TOKEN, "Content-Type": "application/json"}

def gheaders_gaia():
    return {
        "Authorization": GAIA_TOKEN,
        "cookie": f"token_key={GAIA_COOKIE}",
        "Content-Type": "application/json",
        "origin": "https://gaia.zhangyue-inc.com",
        "referer": "https://gaia.zhangyue-inc.com/effect-analysis/shortPlay"
    }

def ts2month(ts):
    if ts and ts > 0:
        return datetime.datetime.fromtimestamp(ts/1000).strftime("%Y-%m")
    return ""

# ============== 题材/受众/生产团队映射 ==============
GENRE_MAP = {
    'TG0001': '男频', 'TG0008': '男频-后悔', 'TG0009': '男频-暧昧', 'TG0010': '男频-逆袭',
    'TG0011': '男频-悬疑', 'TG0012': '男频-打脸', 'TG0013': '男频-复仇', 'TG0014': '男频-其他',
    'TG0002': '女频', 'TG0015': '女频-萌宝', 'TG0016': '女频-甜宠', 'TG0017': '女频-后悔',
    'TG0018': '女频-虐恋', 'TG0019': '女频-复仇', 'TG0020': '女频-悬疑', 'TG0021': '女频-打脸',
    'TG0022': '女频-逆袭', 'TG0023': '女频-其他', 'TG0156': '女频-暧昧',
    'TG0003': '世情', 'TG0024': '世情-其他',
}

MALE_TAGS = ['t3332','t3333','t3334','t3335','t3336','t3337','t3338','t3339','t3340','t3341',
             't3342','t3343','t3344','t3345','t3346','t3347','t3348','t3349','t3350','t3351',
             't3352','t3353','t3354','t3355','t3356','t3357','t3358','t3359','t3360','t3361',
             't3362','t3363','t3364','t3365','t3366','t3367']
FEMALE_TAGS = ['t3368','t3369','t3370','t3371','t3372','t3373','t3374','t3375','t3376','t3377','t3457']

FEISHU_LETTER_MAP = {
    'L': 'L团队', 'K': 'K团队', 'Q': 'Q团队', 'S': 'S', 'M': 'M',
    'A': 'A', 'R': 'R', 'Y': 'Y', 'I': 'i团队',
    'content_center': '内容中台',
    'import_project_team': '引入项目',
}
GUANYUE_CODE_MAP = {
    'l_skit_group': 'L团队', 'skit_center': 'K团队', 'q_team': 'Q团队',
    'star_team': '星辰工作室', 'q_skit_group': '惊雷工作室',
    's_team': 'S', 'm_team': 'M', 'a_team': 'A', 'r_team': 'R',
    'y_team': 'Y', 'i_team': 'i团队', 'c_team': 'C',
    'content_center': '内容中台',
    'import_project_team': '引入项目',
}

def map_audience(tag):
    if not tag: return ''
    if tag in MALE_TAGS: return '男频'
    elif tag in FEMALE_TAGS: return '女频'
    else: return '世情'

def map_team(team_val, pid, feishu_data):
    if pid in feishu_data.get('team', {}) and feishu_data['team'][pid]:
        val = feishu_data['team'][pid]
        if val in FEISHU_LETTER_MAP:
            return FEISHU_LETTER_MAP[val]
        return GUANYUE_CODE_MAP.get(val, val)
    return GUANYUE_CODE_MAP.get(team_val, team_val)

# ============== P1-2 空值标准化 ==============
NULL_VALS = {'\\N', '/', '', None}
def clean(val):
    """统一过滤 \\N 和 / 等占位符"""
    if val is None or val == '' or str(val).strip() in NULL_VALS:
        return None
    return str(val).strip()

def clean_score(val):
    """处理剧本质量分: /或\\N→None, >=50→除以10"""
    if val is None or val == '' or str(val).strip() in NULL_VALS:
        return None
    try:
        n = float(val)
        return n / 10 if n >= 50 else n
    except (TypeError, ValueError):
        return None

# ============== Step 1: 排期日历 ==============
def step1_calendar():
    print("\n[Step 1] 观阅排期日历...")
    now = datetime.datetime.now()
    start_ts = int(datetime.datetime(now.year-1, 1, 1).timestamp() * 1000)
    end_ts = int(time.time() * 1000)

    all_items = []
    seen_pids = set()
    page = 1
    page_size = 100
    while True:
        url = "https://guanyue.zhangyue-inc.com/guanyue/shortplay/calendar/list"
        params = {"start_time": start_ts, "end_time": end_ts, "type": "ad_serving",
                  "is_new": 1, "production_format": 1, "production_method": "self_made",
                  "page": page, "page_size": page_size}
        try:
            resp = requests.get(url, headers=gheaders(), params=params, timeout=120, verify=False)
            resp.raise_for_status()
            items = resp.json().get("body", [])
        except Exception as e:
            raise RuntimeError(f"Step 1 获取排期数据失败 (第{page}页): {e}")

        if not items:
            print(f"  p{page}: 返回为空，终止")
            break

        page_pids = set(item.get("id") for item in items)
        new_pids = page_pids - seen_pids

        if page == 1:
            print(f"  p{page}: {len(items)} 条，已去重后约 {len(new_pids)} 个新项目")

        if not new_pids:
            # 本页所有 PID 都已见过：说明 API 不支持分页（重复返回全量），安全退出
            print(f"  p{page}: 无新项目（API 忽略分页），终止")
            break

        seen_pids |= new_pids
        for item in items:
            all_items.append({
                "project_id": item.get("id"),
                "actual_time": item.get("actual_time"),
                "name": item.get("operation_item", {}).get("short_play_name", "")
            })

        # 分页有效：本页数据少于页宽，说明已到最后一页
        if len(items) < page_size:
            break

        page += 1
        time.sleep(0.1)

    df = pd.DataFrame(all_items)
    if df.empty:
        raise RuntimeError("Step 1: 未拉到任何数据，请检查网络和 token")
    if "actual_time" not in df.columns:
        raise RuntimeError("Step 1: actual_time 字段缺失，请检查 API 返回")

    df["_at"] = df["actual_time"].fillna(0)  # NaN→0，避免比较报错

    # 去重逻辑：同一 project_id 取最早就绪的非零排期时间
    df_nonzero = df[df["_at"] > 0].sort_values("_at", ascending=True)  # 有时间→升序
    df_nonzero = df_nonzero.drop_duplicates("project_id", keep="first")   # 取最早一条
    df_zero = df[df["_at"] == 0].drop_duplicates("project_id", keep="first")  # 无时间→保留第一条
    df = pd.concat([df_nonzero, df_zero]).sort_values("actual_time", ascending=True)

    # ts2month 已内置 NaN 保护，但显式写更清晰
    df["cohort"] = df["actual_time"].apply(lambda x: ts2month(x) if pd.notna(x) else "")
    df.drop(columns=["_at"], inplace=True)
    df.to_json(f"{DESKTOP}/step1_calendar.json", orient="records", force_ascii=False, indent=2)
    print(f"  合计: {len(df)} 个去重项目")
    return df

# ============== Step 2: 观阅生产资料 ==============
def step2_gy_list():
    print("\n[Step 2] 观阅生产资料列表...")
    all_items = []
    page = 1
    while True:
        url = "https://guanyue.zhangyue-inc.com/guanyue/shortplay/list"
        params = {"page": page, "page_size": 100}
        try:
            resp = requests.get(url, headers=gheaders(), params=params, timeout=120, verify=False)
            body = resp.json().get("body", {})
            items = body.get("list", [])
        except Exception as e:
            print(f"  错误: {e}"); break
        if not items: break
        for item in items:
            if item.get("production_method") == "self_made" and item.get("production_format") == 1:
                all_items.append({
                    "id": item.get("id"),
                    "name": item.get("name"),
                    "short_play_id": item.get("short_play_id"),
                    "production_team": item.get("production_team"),
                    "tag_genre": item.get("tag_genre"),
                    "category_tag": item.get("category_tag"),
                    "is_ip_source": item.get("is_ip_source"),
                    "dramatist": item.get("initial_config", {}).get("dramatist"),
                    "dramatize_owner": item.get("initial_config", {}).get("dramatize_owner"),
                    "master_editor": item.get("initial_config", {}).get("master_editor"),
                    "score": item.get("script_preparation", {}).get("score"),
                    "is_hongguo_full_copyright": item.get("operation_info", {}).get("is_hongguo_full_copyright"),
                })
        page_info = body.get("page_info", {})
        total = page_info.get("total_record", 0)
        print(f"  p{page}: 累计{len(all_items)}/总{total}")
        if page >= page_info.get("total_page", 1): break
        page += 1
        time.sleep(0.1)
    df = pd.DataFrame(all_items)
    df.to_json(f"{DESKTOP}/step2_gy_list.json", orient="records", force_ascii=False, indent=2)
    print(f"  合计: {len(df)} 个自制真人剧")
    return df

# ============== Step 3: 飞书基础表 ==============
def step3_feishu():
    print("\n[Step 3] 飞书基础信息表...")
    result = subprocess.run(
        ['lark-cli', 'sheets', '+read', '--spreadsheet-token', FEISHU_BASIC_TOKEN,
         '--range', f'{FEISHU_BASIC_SHEET}!A1:S500', '--as', 'user'],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60
    )
    try:
        data = json.loads(result.stdout)
        rows = data['data']['valueRange']['values']
    except:
        print("  读取失败"); return {}

    feishu_data = {'title': {}, 'team': {}, 'editor': {}, 'director': {}, 'writer': {},
                    'episodes': {}, 'channel': {}, 'genre': {}, 'audience': {},
                    'ip': {}, 'duration': {}, 'score': {}, 'cp': {}}
    for row in rows[1:]:
        if not row or len(row) < 2: continue
        pid = str(row[0]) if row[0] else ''
        if not pid.startswith('sp_'): continue
        feishu_data['team'][pid]     = row[10] if len(row) > 10 and row[10] else None
        feishu_data['editor'][pid]   = row[11] if len(row) > 11 and row[11] else None
        feishu_data['director'][pid] = row[12] if len(row) > 12 and row[12] else None
        feishu_data['writer'][pid]   = row[13] if len(row) > 13 and row[13] else None
        feishu_data['episodes'][pid]  = row[15] if len(row) > 15 and row[15] else None
        feishu_data['channel'][pid]  = row[5]  if len(row) > 5  and row[5]  else None
        feishu_data['genre'][pid]    = row[6]  if len(row) > 6  and row[6]  else None
        feishu_data['audience'][pid] = row[7]  if len(row) > 7  and row[7]  else None
        feishu_data['ip'][pid]       = row[9]  if len(row) > 9  and row[9]  else None
        feishu_data['cp'][pid]       = row[14] if len(row) > 14 and row[14] else None
        feishu_data['duration'][pid]  = row[16] if len(row) > 16 and row[16] else None
        feishu_data['score'][pid]     = row[18] if len(row) > 18 and row[18] else None

    with open(f"{DESKTOP}/step3_feishu.json", "w", encoding="utf-8") as f:
        json.dump(feishu_data, f, ensure_ascii=False, indent=2)
    print(f"  合计: {len(rows)-1} 行")
    return feishu_data

# ============== Step 4: Gaia收入 ==============
def step4_gaia(project_ids):
    print("\n[Step 4] Gaia收入数据...")
    now = datetime.datetime.now()
    start_date = f"{now.year-1}-01-01"
    end_date = now.strftime("%Y-%m-%d")

    # 计算上上月末（Gaia历史截止日，用于端原生/红果）
    _two_months_ago = (datetime.date(now.year, now.month, 1) - datetime.timedelta(days=1)).replace(day=1)
    end_date_history = _two_months_ago.strftime("%Y-%m-%d")

    all_rev = {}
    batch_size = 100

    def process_item(item, all_rev, channels):
        pid = (item.get("project_id") or "").strip()
        if not pid: return
        bc_name = item.get("business_classify_field_name", "")
        at = item.get("app_type", "")
        income = float(item.get("business_total_income_with_subsidy") or 0)
        profit = float(item.get("gross_profit") or 0)
        cost   = float(item.get("cost") or 0)
        reseller = float(item.get("total_reseller_recharge_addiaa_amount") or 0)

        if pid not in all_rev:
            all_rev[pid] = {"三方": [0,0], "端原生": [0,0], "红果": [0,0],
                           "IAP分销": [0,0,0], "IAA分销": [0,0,0],
                           "IAP自投": [0,0,0], "IAA自投": [0,0,0]}

        if channels == "dy_hg_only":
            if "端原生" in bc_name:
                all_rev[pid]["端原生"][0] += income; all_rev[pid]["端原生"][1] += profit
            elif at == "hongguo" and "商务版权" in bc_name:
                all_rev[pid]["红果"][0] += income; all_rev[pid]["红果"][1] += profit
            return

        if "商务版权" in bc_name:
            if at == "hongguo":
                pass  # 红果由第二次调用处理
            else:
                all_rev[pid]["三方"][0] += income; all_rev[pid]["三方"][1] += profit
        elif "端原生" in bc_name:
            pass  # 端原生由第二次调用处理
        elif "付费短剧分销" in bc_name:
            all_rev[pid]["IAP分销"][0] += income; all_rev[pid]["IAP分销"][1] += profit; all_rev[pid]["IAP分销"][2] += reseller
        elif "免费分销" in bc_name:
            all_rev[pid]["IAA分销"][0] += income; all_rev[pid]["IAA分销"][1] += profit; all_rev[pid]["IAA分销"][2] += reseller
        elif "付费短剧自投" in bc_name:
            all_rev[pid]["IAP自投"][0] += income; all_rev[pid]["IAP自投"][1] += profit; all_rev[pid]["IAP自投"][2] += cost
        elif "IAA" in bc_name and "短剧" in bc_name:
            all_rev[pid]["IAA自投"][0] += income; all_rev[pid]["IAA自投"][1] += profit; all_rev[pid]["IAA自投"][2] += cost

    def gaia_batch_call(batch, start_date, end_date, channels_filter):
        payload = {
            "project_id": batch, "date_type": "all",
            "group_fields": "project_id,business_classify_field,app_type",
            "start_date": start_date, "end_date": end_date,
            "ep_number": {},
            "props": ["cost","business_total_income_with_subsidy","gross_profit","total_reseller_recharge_addiaa_amount"],
            "total": 0, "page": 1, "size": 5000, "sort": "-business_total_income_with_subsidy"
        }
        resp = requests.post(
            "https://gaia.zhangyue-inc.com/gaia/v1/open_api/real_report/play/let/data",
            headers=gheaders_gaia(), json=payload, timeout=180, verify=False)
        raw_items = resp.json().get("body", {}).get("items", [])
        for item in raw_items:
            if isinstance(item, list):
                for sub in item: process_item(sub, all_rev, channels_filter)
            else:
                process_item(item, all_rev, channels_filter)

    print(f"  第一次调用（5条渠道，end_date={end_date}）...")
    for i in range(0, len(project_ids), batch_size):
        batch = project_ids[i:i+batch_size]
        gaia_batch_call(batch, start_date, end_date, "other")
        print(f"    批次{i//batch_size+1}: 已处理 {len(all_rev)} 个项目")
        time.sleep(0.5)

    print(f"  第二次调用（端原生/红果，end_date={end_date_history}）...")
    for i in range(0, len(project_ids), batch_size):
        batch = project_ids[i:i+batch_size]
        gaia_batch_call(batch, start_date, end_date_history, "dy_hg_only")
        print(f"    批次{i//batch_size+1}: 已处理 {len(all_rev)} 个项目")
        time.sleep(0.5)

    with open(f"{DESKTOP}/step4_gaia.json", "w", encoding="utf-8") as f:
        json.dump(all_rev, f, ensure_ascii=False, indent=2)
    print(f"  合计: {len(all_rev)} 个项目有收入数据")
    return all_rev

# ============== Step 5: 版权成本 ==============
def step5_cost():
    print("\n[Step 5] 版权成本...")
    result = subprocess.run(
        ['lark-cli', 'sheets', '+read', '--spreadsheet-token', FEISHU_COST_TOKEN,
         '--range', f'{FEISHU_COST_SHEET}!A2:R2000', '--as', 'user'],
        capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=60
    )
    try:
        data = json.loads(result.stdout)
        rows = data['data']['valueRange']['values']
    except:
        print("  读取失败"); return {}

    cost_dict = {}
    for row in rows:
        if not row or len(row) < 2: continue
        pid = str(row[0]) if row[0] else ''
        if not pid.startswith('sp_'): continue
        total = sum(row[j] if j < len(row) and isinstance(row[j], (int, float)) else 0 for j in range(10, 17))
        if total > 0: cost_dict[pid] = total

    with open(f"{DESKTOP}/step5_cost.json", "w", encoding="utf-8") as f:
        json.dump(cost_dict, f, ensure_ascii=False, indent=2)
    print(f"  合计: {len(cost_dict)} 个项目")
    return cost_dict

# ============== Step 5.5: Detail API ==============
def step5_5_detail(gy_df, max_workers=10):
    print("\n[Step 5.5] 观阅Detail API...")
    results = {}
    total = len(gy_df)

    def fetch_one(pid, sp_id):
        result = {"master_editor": "", "actors": "", "director": "", "episode_count": "", "channel_type": "投流剧"}
        try:
            url1 = f"https://guanyue.zhangyue-inc.com/guanyue/shortplay/one?id={pid}"
            r1 = requests.get(url1, headers=gheaders(), timeout=15, verify=False)
            body = r1.json().get("body", {})
            result["short_play_id"] = body.get("short_play_id", sp_id)
            me = body.get("initial_config", {}).get("master_editor", [])
            if isinstance(me, list) and me:
                names = [m.get("name","") for m in me if m.get("name")]
                result["master_editor"] = ",".join(names)
        except:
            result["short_play_id"] = sp_id

        dig_id = result.get("short_play_id") or sp_id
        if dig_id:
            try:
                url2 = f"https://guanyue.zhangyue-inc.com/athnapi/serial/short_play/one?id={dig_id}"
                r2 = requests.get(url2, headers=gheaders(), timeout=15, verify=False)
                data = r2.json().get("data", {})
                actors = data.get("short_play_actors", [])
                if actors:
                    names = [a.get("actor_name","") for a in actors if a.get("actor_name")]
                    result["actors"] = ",".join(names)
                result["director"] = data.get("episode_directors", "") or ""
                result["episode_count"] = data.get("current_count") or ""
                hg = data.get("is_hongguo_full_copyright", 2)
                result["channel_type"] = "红果剧" if hg == 1 else "投流剧"
            except: pass
        return pid, result

    with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {executor.submit(fetch_one, row["id"], row.get("short_play_id","")): i
                   for i, (_, row) in enumerate(gy_df.iterrows())}
        done = 0
        for f in concurrent.futures.as_completed(futures):
            pid, res = f.result()
            results[pid] = res
            done += 1
            if done % 100 == 0: print(f"  进度: {done}/{total}")

    with open(f"{DESKTOP}/step5_5_detail.json", "w", encoding="utf-8") as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    print(f"  合计: {len(results)} 个项目")
    return results

# ============== Step 6: 风神 datawind (KOC + 端原生/红果) ==============
# 依赖: mcp_client.py（同目录下）
import sys as _sys
_sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mcp_client import MCPClient, get_api_key

_mcp_client = None

def _get_mcp():
    global _mcp_client
    if _mcp_client is None:
        _mcp_client = MCPClient(get_api_key())
        _mcp_client.initialize()
    return _mcp_client

def _query_fengshen(client, dims, metrics, filters, limit=50000):
    """通用列式查询，返回 {col_name: [values...]} 列结构。"""
    payload = {
        "name": "prod_datawind_query_report",
        "arguments": {
            "dashboard_url": "https://datawind.zhangyue-inc.com/bi/#/dashboard/37531?appId=3&sheetId=2363",
            "report_name": "国内短剧非投放核心指标",
            "dimensions": dims,
            "metrics": metrics,
            "filters": filters,
            "limit": limit
        }
    }
    resp = client.rpc("tools/call", payload, request_id=11)
    body = resp.get("body", "")
    try:
        payload_obj = json.loads(body)
    except Exception:
        return {}
    if payload_obj.get("error"):
        print(f"    API错误: {payload_obj['error']}")
        return {}
    content = payload_obj.get("result", {}).get("content", [])
    raw_text = "".join(item.get("text", "") for item in content if item.get("type") == "text")
    if not raw_text:
        return {}
    try:
        data = json.loads(raw_text)
    except Exception:
        return {}
    cols = data.get("columns", [])
    recs = data.get("records", [])
    result = {}
    for r in recs:
        for j, c in enumerate(cols):
            if c not in result:
                result[c] = []
            result[c].append(r[j] if j < len(r) else None)
    return result

def step6_fengshen():
    """
    两步过滤法（经实际API验证）：
    Step 1: API Filter = 自制+真人剧（风神看板内置的 isReportFilter 上线时间/ds 过滤已默认生效）
    Step 2: 将上线时间加入 dimensions，客户端按上线时间>=2025-01-01筛选项目
    Step 3: 按一级业务分类分层聚合（koc/字节系 → KOC；字节系按二级分类 → 端原生/红果）
    """
    print("\n[Step 6] 风神 datawind 数据...")
    import datetime as _dt
    now = datetime.datetime.now()
    cutoff = _dt.date(2025, 1, 1)  # 上线时间截止点

    client = _get_mcp()

    print("  Step 1: 查询自制+真人剧项目（含上线时间）...")
    col_data = _query_fengshen(client,
        dims=["一级业务分类", "二级业务分类", "项目id", "上线时间"],
        metrics=["收入", "分成", "利润"],
        filters={"自制or引入": ["自制"], "真人or漫剧": ["真人剧"]}
    )

    if not col_data or not col_data.get("项目id"):
        print("  查询失败，返回空")
        return {"koc": {}, "duanyuan_redfruit": {"端原生": {}, "红果": {}}}

    pids = col_data.get("项目id", [])
    b1s  = col_data.get("一级业务分类", [])
    b2s  = col_data.get("二级业务分类", [])
    sxs  = col_data.get("上线时间", [])
    incs = col_data.get("收入", [])
    divs = col_data.get("分成", [])
    prfs = col_data.get("利润", [])
    n = len(pids)

    # Step 2: 按项目聚合，客户端过滤上线时间
    projects = {}  # {pid: {biz_type, b2_set, income, divide, profit, 上线时间}}
    for i in range(n):
        pid = str(pids[i]).strip()
        b1  = str(b1s[i]).strip()  if i < len(b1s) else ""
        b2  = str(b2s[i]).strip()  if i < len(b2s) else ""
        sx  = str(sxs[i]).strip()  if i < len(sxs) else ""
        inc = float(incs[i]) if i < len(incs) and incs[i] else 0
        div = float(divs[i]) if i < len(divs) and divs[i] else 0
        prf = float(prfs[i]) if i < len(prfs) and prfs[i] else 0
        if not pid.startswith("sp_"): continue

        # 客户端过滤：上线时间 >= 2025-01-01
        if sx:
            try:
                d = _dt.datetime.strptime(sx, "%Y-%m-%d").date()
                if d < cutoff:
                    continue
            except Exception:
                pass

        if pid not in projects:
            projects[pid] = {"biz_type": b1, "b2_set": set(),
                             "income": 0, "divide": 0, "profit": 0, "上线时间": sx}
        projects[pid]["income"] += inc
        projects[pid]["divide"] += div
        projects[pid]["profit"] += prf
        if b2:
            projects[pid]["b2_set"].add(b2)

    total_projects = len(projects)
    koc_raw = sum(1 for v in projects.values() if v["biz_type"] == "koc")
    zjs_raw = sum(1 for v in projects.values() if v["biz_type"] == "字节系")
    print(f"  自制+真人剧项目（上线时间>=2025-01-01）: {total_projects} 个（KOC={koc_raw}, 字节系={zjs_raw}）")

    # Step 3: 按一级分类拆分
    koc_dict  = {}
    duanyuan  = {}
    hongguo   = {}
    for pid, v in projects.items():
        b1     = v["biz_type"]
        b2_set = v["b2_set"]
        entry  = {"收入": v["income"], "分成": v["divide"], "利润": v["profit"]}
        if b1 in ("koc", "字节系"):
            if pid not in koc_dict:
                koc_dict[pid] = {"收入": 0, "分成": 0, "利润": 0}
            koc_dict[pid]["收入"] += v["income"]
            koc_dict[pid]["分成"] += v["divide"]
            koc_dict[pid]["利润"] += v["profit"]
        if b1 == "字节系":
            if "红果" in b2_set:
                hongguo[pid] = entry
            else:
                duanyuan[pid] = entry

    total_inc = sum(v["收入"] for v in koc_dict.values())
    print(f"  KOC: {len(koc_dict)} 个项目，{total_inc/1e4:.0f}万元")
    print(f"  端原生: {len(duanyuan)} 个项目, 红果: {len(hongguo)} 个项目")

    result = {"koc": koc_dict, "duanyuan_redfruit": {"端原生": duanyuan, "红果": hongguo}}
    with open(f"{DESKTOP}/step6_fengshen.json", "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    return result

# ============== 合并导出（Step 7） ==============
def merge_export():
    print("\n[Step 7] 合并数据并导出...")
    cal = pd.read_json(f"{DESKTOP}/step1_calendar.json")
    gy  = pd.read_json(f"{DESKTOP}/step2_gy_list.json")
    cal_ids = set(cal["project_id"]); gy_ids = set(gy["id"]); common = cal_ids & gy_ids
    print(f"  排期日历: {len(cal_ids)}, 观阅列表: {len(gy_ids)}, 交集: {len(common)}")

    with open(f"{DESKTOP}/step3_feishu.json",    encoding="utf-8") as f: feishu_data = json.load(f)
    with open(f"{DESKTOP}/step4_gaia.json",        encoding="utf-8") as f: gaia_data   = json.load(f)
    with open(f"{DESKTOP}/step5_cost.json",       encoding="utf-8") as f: cost_data   = json.load(f)
    with open(f"{DESKTOP}/step5_5_detail.json",  encoding="utf-8") as f: detail_data = json.load(f)

    koc_data = {}
    dr_duanyuan, dr_hongguo = {}, {}
    try:
        with open(f"{DESKTOP}/step6_fengshen.json", encoding="utf-8") as f:
            feng = json.load(f)
            koc_data = feng.get("koc",{})
            dr_nested = feng.get("duanyuan_redfruit", {})
            dr_duanyuan = dr_nested.get("端原生", dr_nested) if isinstance(dr_nested, dict) else {}
            dr_hongguo  = dr_nested.get("红果", {}) if isinstance(dr_nested, dict) else {}
            print(f"  KOC: {len(koc_data)} 条, 端原生: {len(dr_duanyuan)} 条, 红果: {len(dr_hongguo)} 条")
    except: print("  step6_fengshen.json 不存在，跳过")

    rows = []
    for pid in common:
        gy_row  = gy[gy["id"] == pid].iloc[0]
        cal_row = cal[cal["project_id"] == pid].iloc[0]
        det     = detail_data.get(pid, {})
        rev     = gaia_data.get(pid, {})
        koc     = koc_data.get(pid, {})
        dr_duanyuan_entry = dr_duanyuan.get(pid, {})
        dr_hongguo_entry  = dr_hongguo.get(pid, {})

        # 主编（三优先级）
        if pid in feishu_data.get('editor',{}) and feishu_data['editor'].get(pid):
            editor = clean(feishu_data['editor'][pid])
        elif det.get('master_editor'):
            editor = clean(det['master_editor'])
        else:
            me = gy_row.get('master_editor', [])
            if isinstance(me, list) and me:
                names = [m.get('name','') for m in me if m.get('name')]
                editor = ','.join(names) if names else ''
            else: editor = ''

        # 渠道分类（"拼多多"非标准值映射为"投流剧"）
        if pid in feishu_data.get('channel',{}) and feishu_data['channel'].get(pid):
            channel = clean(feishu_data['channel'][pid])
        elif det.get('channel_type'):
            channel = clean(det['channel_type'])
        else:
            channel = '投流剧'
        if channel in ('拼多多', '其他'):
            channel = '投流剧'

        # 集数：飞书P列优先，Detail兜底
        ep_fs = feishu_data.get('episodes',{}).get(pid)
        episodes = ep_fs if ep_fs not in (None,'') else det.get('episode_count','')

        # 题材/受众
        genre_raw = feishu_data.get('genre',{}).get(pid)
        aud_raw   = feishu_data.get('audience',{}).get(pid)
        genre    = genre_raw or GENRE_MAP.get(gy_row.get('tag_genre',''), gy_row.get('tag_genre',''))
        audience = aud_raw   or map_audience(gy_row.get('category_tag',''))

        # 总收入/毛利
        koc_inc    = koc.get('收入', 0) if koc else 0
        koc_profit = koc.get('利润', 0) if koc else 0
        dr_profit  = dr_duanyuan_entry.get('利润', 0) + dr_hongguo_entry.get('利润', 0)
        total_income = (sum(v[0] for v in rev.values()) + koc_inc
                        + dr_duanyuan_entry.get('收入', 0) + dr_hongguo_entry.get('收入', 0)) if rev else (koc_inc + dr_duanyuan_entry.get('收入', 0) + dr_hongguo_entry.get('收入', 0))
        total_profit = sum(v[1] for v in rev.values()) + koc_profit + dr_profit if rev else (koc_profit + dr_profit)

        # IP改编
        ip_v = feishu_data.get('ip',{}).get(pid)
        if ip_v is not None:
            ip_tag = '是' if str(ip_v).strip() in ('1','是','yes','true') else '否'
        else:
            ip_tag = '是' if gy_row.get('is_ip_source') else '否'

        # 项目名称
        title = gy_row.get('name', '')

        # 责编
        _do = gy_row.get('dramatize_owner','')
        zekan = (_do[0].get('name','') if isinstance(_do, list) and _do else '') if not isinstance(_do, str) else ''

        # Gaia端原生/红果 + DR近两月
        dy_rev = rev.get('端原生',[0,0])
        hg_rev = rev.get('红果',  [0,0])
        dy_inc = dy_rev[0] + dr_duanyuan_entry.get('收入', 0)
        hg_inc = hg_rev[0] + dr_hongguo_entry.get('收入', 0)
        dy_profit = dy_rev[1] + dr_duanyuan_entry.get('利润', 0)
        hg_profit = hg_rev[1] + dr_hongguo_entry.get('利润', 0)

        row = {
            '项目ID':         pid,
            '项目名称':       title,
            '体裁':           '真人剧',
            '渠道分类':       channel,
            '剧本质量分':     clean_score(feishu_data.get('score',{}).get(pid)) or clean_score(gy_row.get('score','')),
            '演员':           det.get('actors',''),
            '题材':           genre,
            '受众':           audience,
            '编剧':           clean(feishu_data.get('writer',{}).get(pid)) or gy_row.get('dramatist',''),
            '导演':           clean(feishu_data.get('director',{}).get(pid)) or clean(det.get('director','')),
            '主编':           editor,
            '集数':           episodes,
            'IP改编':         ip_tag,
            '生产团队':       map_team(gy_row.get('production_team',''), pid, feishu_data),
            'CP方':           clean(feishu_data.get('cp',{}).get(pid,'')),
            '时长(分钟)':     clean(feishu_data.get('duration',{}).get(pid,'')),
            '责编':           zekan,
            '上线月份':        cal_row.get('cohort',''),
            '总收入(元)':      total_income,
            '总毛利(元)':      total_profit,
            '版权成本(元)':    cost_data.get(pid, 0),
            '三方_收入':       rev.get('三方',    [0,0])[0],
            '三方_毛利':       rev.get('三方',    [0,0])[1],
            '端原生_收入':     dy_inc,
            '端原生_毛利':     dy_profit,
            '红果_收入':       hg_inc,
            '红果_毛利':       hg_profit,
            'IAP分销_收入':    rev.get('IAP分销',[0,0,0])[0],
            'IAP分销_毛利':    rev.get('IAP分销',[0,0,0])[1],
            'IAP分销_分成':    rev.get('IAP分销',[0,0,0])[2],
            'IAA分销_收入':    rev.get('IAA分销',[0,0,0])[0],
            'IAA分销_毛利':    rev.get('IAA分销',[0,0,0])[1],
            'IAA分销_分成':    rev.get('IAA分销',[0,0,0])[2],
            'IAP自投_收入':   rev.get('IAP自投',[0,0,0])[0],
            'IAP自投_毛利':   rev.get('IAP自投',[0,0,0])[1],
            'IAP自投_消耗':   rev.get('IAP自投',[0,0,0])[2],
            'IAA自投_收入':   rev.get('IAA自投',[0,0,0])[0],
            'IAA自投_毛利':   rev.get('IAA自投',[0,0,0])[1],
            'IAA自投_消耗':   rev.get('IAA自投',[0,0,0])[2],
            'KOC_收入':       koc.get('收入', 0),
            'KOC_分成':       koc.get('分成', 0),
            'KOC_利润':       koc.get('利润', 0),
        }
        rows.append(row)

    df = pd.DataFrame(rows)
    df = df.sort_values('总收入(元)', ascending=False).reset_index(drop=True)
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    path = f"{DESKTOP}/真人剧项目资料库_{ts}.xlsx"
    df.to_excel(path, index=False, engine='openpyxl')
    print(f"  导出: {path}")
    print(f"  行数: {len(df)}, 列数: {len(df.columns)}")
    return path

# ============== 主入口 ==============
if __name__ == "__main__":
    action = sys.argv[1] if len(sys.argv) > 1 else "all"
    if action == "1":   step1_calendar()
    elif action == "2": step2_gy_list()
    elif action == "3": step3_feishu()
    elif action == "4":
        gy = pd.read_json(f"{DESKTOP}/step2_gy_list.json")
        step4_gaia(gy["id"].tolist())
    elif action == "5":  step5_cost()
    elif action == "55":
        gy = pd.read_json(f"{DESKTOP}/step2_gy_list.json")
        step5_5_detail(gy)
    elif action == "6": step6_fengshen()
    elif action == "merge": merge_export()
    elif action == "all":
        ts0 = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        print(f"=== 真人剧资料库刷新 [{ts0}] ===")
        step1_calendar(); step2_gy_list(); step3_feishu()
        gy = pd.read_json(f"{DESKTOP}/step2_gy_list.json")
        step4_gaia(gy["id"].tolist())
        step5_cost(); step5_5_detail(gy); step6_fengshen(); merge_export()
        print("\n=== 完成 ===")
    else:
        print(f"未知 action: {action}", file=sys.stderr)
        print("有效: all / 1 / 2 / 3 / 4 / 5 / 55 / 6 / merge", file=sys.stderr)
        sys.exit(1)
