import sqlite3
from pathlib import Path
from datetime import datetime
import pandas as pd
import streamlit as st

APP_DIR = Path(__file__).parent
DB_PATH = APP_DIR / "data" / "football_ai.sqlite3"
DB_PATH.parent.mkdir(parents=True, exist_ok=True)

LEAGUES = {
    "英超": "E0",
    "西甲": "SP1",
    "德甲": "D1",
    "意甲": "I1",
    "法甲": "F1",
}

st.set_page_config(page_title="AI Football Intelligence", page_icon="⚽", layout="wide")

def connect():
    return sqlite3.connect(DB_PATH, check_same_thread=False)

def init_db():
    with connect() as con:
        con.execute("""
        CREATE TABLE IF NOT EXISTS matches (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            league TEXT NOT NULL,
            season TEXT,
            match_date TEXT,
            home_team TEXT,
            away_team TEXT,
            home_goals REAL,
            away_goals REAL,
            home_odds REAL,
            draw_odds REAL,
            away_odds REAL,
            source_file TEXT,
            imported_at TEXT,
            UNIQUE(league, season, match_date, home_team, away_team)
        )
        """)
init_db()

def find_col(df, candidates):
    normalized = {str(c).strip().lower(): c for c in df.columns}
    for candidate in candidates:
        if candidate.lower() in normalized:
            return normalized[candidate.lower()]
    return None

def parse_csv(file):
    try:
        df = pd.read_csv(file)
    except UnicodeDecodeError:
        file.seek(0)
        df = pd.read_csv(file, encoding="latin1")
    return df

def normalize_upload(df, league, season, filename):
    mapping = {
        "date": find_col(df, ["Date", "date"]),
        "home": find_col(df, ["HomeTeam", "Home", "home_team"]),
        "away": find_col(df, ["AwayTeam", "Away", "away_team"]),
        "hg": find_col(df, ["FTHG", "home_goals", "HG"]),
        "ag": find_col(df, ["FTAG", "away_goals", "AG"]),
        "ho": find_col(df, ["B365H", "AvgH", "MaxH", "home_odds", "BbAvH"]),
        "do": find_col(df, ["B365D", "AvgD", "MaxD", "draw_odds", "BbAvD"]),
        "ao": find_col(df, ["B365A", "AvgA", "MaxA", "away_odds", "BbAvA"]),
    }
    required = ["date", "home", "away", "hg", "ag"]
    missing = [k for k in required if mapping[k] is None]
    if missing:
        raise ValueError("CSV 缺少必要列。至少需要 Date、HomeTeam、AwayTeam、FTHG、FTAG。")
    out = pd.DataFrame({
        "league": league,
        "season": str(season),
        "match_date": pd.to_datetime(df[mapping["date"]], dayfirst=True, errors="coerce").dt.strftime("%Y-%m-%d"),
        "home_team": df[mapping["home"]].astype(str).str.strip(),
        "away_team": df[mapping["away"]].astype(str).str.strip(),
        "home_goals": pd.to_numeric(df[mapping["hg"]], errors="coerce"),
        "away_goals": pd.to_numeric(df[mapping["ag"]], errors="coerce"),
        "home_odds": pd.to_numeric(df[mapping["ho"]], errors="coerce") if mapping["ho"] else None,
        "draw_odds": pd.to_numeric(df[mapping["do"]], errors="coerce") if mapping["do"] else None,
        "away_odds": pd.to_numeric(df[mapping["ao"]], errors="coerce") if mapping["ao"] else None,
        "source_file": filename,
        "imported_at": datetime.utcnow().isoformat(timespec="seconds")
    })
    out = out.dropna(subset=["match_date", "home_goals", "away_goals"])
    out = out[(out.home_team != "") & (out.away_team != "")]
    return out

def save_matches(df):
    rows = df[["league","season","match_date","home_team","away_team","home_goals","away_goals","home_odds","draw_odds","away_odds","source_file","imported_at"]]
    with connect() as con:
        before = con.execute("SELECT COUNT(*) FROM matches").fetchone()[0]
        rows.to_sql("_incoming", con, if_exists="replace", index=False)
        con.execute("""
            INSERT OR IGNORE INTO matches
            (league,season,match_date,home_team,away_team,home_goals,away_goals,
             home_odds,draw_odds,away_odds,source_file,imported_at)
            SELECT league,season,match_date,home_team,away_team,home_goals,away_goals,
             home_odds,draw_odds,away_odds,source_file,imported_at FROM _incoming
        """)
        con.execute("DROP TABLE _incoming")
        after = con.execute("SELECT COUNT(*) FROM matches").fetchone()[0]
    return after - before

def load_matches(league=None):
    with connect() as con:
        if league and league != "全部":
            return pd.read_sql_query("SELECT * FROM matches WHERE league=? ORDER BY match_date DESC", con, params=(league,))
        return pd.read_sql_query("SELECT * FROM matches ORDER BY match_date DESC", con)

def elo_table(df, k=25, home_adv=60):
    ratings = {}
    if df.empty:
        return pd.DataFrame(columns=["球队","Elo评分","比赛数"])
    ordered = df.sort_values("match_date")
    played = {}
    for r in ordered.itertuples():
        h, a = r.home_team, r.away_team
        rh, ra = ratings.get(h, 1500.0), ratings.get(a, 1500.0)
        expected_h = 1 / (1 + 10 ** ((ra - (rh + home_adv)) / 400))
        if r.home_goals > r.away_goals:
            actual_h = 1.0
        elif r.home_goals == r.away_goals:
            actual_h = 0.5
        else:
            actual_h = 0.0
        margin = abs(r.home_goals - r.away_goals)
        multiplier = 1.0 if margin <= 1 else (1.15 if margin == 2 else 1.25)
        change = k * multiplier * (actual_h - expected_h)
        ratings[h] = rh + change
        ratings[a] = ra - change
        played[h] = played.get(h, 0) + 1
        played[a] = played.get(a, 0) + 1
    result = pd.DataFrame([{"球队": t, "Elo评分": round(v,1), "比赛数": played.get(t,0)} for t,v in ratings.items()])
    return result.sort_values("Elo评分", ascending=False).reset_index(drop=True)

st.title("⚽ AI Football Intelligence")
st.caption("第一阶段 · 数据中心 MVP | 历史数据导入、基础统计与 Elo 评分")

with st.sidebar:
    st.header("导航")
    page = st.radio("选择模块", ["项目总览", "导入历史数据", "比赛数据库", "球队 Elo 排名", "数据说明"])
    st.divider()
    st.caption("本地数据库：data/football_ai.sqlite3")
    st.caption("当前版本：0.1.0")

all_df = load_matches()
total = len(all_df)
league_count = all_df["league"].nunique() if total else 0
teams_count = pd.unique(pd.concat([all_df["home_team"], all_df["away_team"]])).size if total else 0

if page == "项目总览":
    st.subheader("项目总览")
    c1,c2,c3 = st.columns(3)
    c1.metric("已导入比赛", f"{total:,}")
    c2.metric("已覆盖联赛", league_count)
    c3.metric("球队数量", teams_count)
    st.info("当前是数据基础设施版本。尚未接入实时伤停、实时赔率或正式比赛预测；不会把空数据伪装成预测结果。")
    if total:
        st.markdown("#### 各联赛数据量")
        st.bar_chart(all_df.groupby("league").size().sort_values(ascending=False))
        st.markdown("#### 最近导入的比赛")
        st.dataframe(all_df.head(15), use_container_width=True, hide_index=True)
    else:
        st.warning("数据库目前为空。请进入「导入历史数据」，上传 CSV 文件开始建立自己的比赛数据库。")
        st.markdown("**推荐先导入一个完整赛季的英超 CSV，确认流程无误后再导入其他联赛。**")

elif page == "导入历史数据":
    st.subheader("导入历史比赛 CSV")
    st.write("支持常见 Football-Data 格式。每次上传一个联赛、一个赛季的 CSV。")
    league = st.selectbox("联赛", list(LEAGUES.keys()))
    season = st.text_input("赛季标识", value="2025/26", help="例如 2025/26")
    uploaded = st.file_uploader("选择 CSV 文件", type=["csv"])
    if uploaded:
        try:
            raw = parse_csv(uploaded)
            st.write("文件预览")
            st.dataframe(raw.head(8), use_container_width=True)
            normalized = normalize_upload(raw, league, season, uploaded.name)
            st.success(f"识别到 {len(normalized)} 场有效比赛。")
            st.write("标准化预览")
            st.dataframe(normalized.head(8), use_container_width=True)
            if st.button("确认导入数据库", type="primary"):
                inserted = save_matches(normalized)
                st.success(f"导入完成：新增 {inserted} 场；重复记录已自动跳过。")
                st.rerun()
        except Exception as e:
            st.error(f"无法处理该文件：{e}")
    st.caption("注意：本版本只导入最终比分和可识别的 1X2 赔率列；不同供应商的字段会在后续版本扩展。")

elif page == "比赛数据库":
    st.subheader("比赛数据库")
    choices = ["全部"] + sorted(all_df["league"].dropna().unique().tolist()) if total else ["全部"]
    selected = st.selectbox("联赛筛选", choices)
    view = load_matches(selected)
    st.metric("当前筛选比赛数", len(view))
    st.dataframe(view, use_container_width=True, hide_index=True)
    if total:
        csv = view.to_csv(index=False).encode("utf-8-sig")
        st.download_button("下载当前筛选 CSV", csv, "football_matches_export.csv", "text/csv")

elif page == "球队 Elo 排名":
    st.subheader("球队实力初始评分（Elo）")
    choices = ["全部"] + sorted(all_df["league"].dropna().unique().tolist()) if total else ["全部"]
    selected = st.selectbox("联赛筛选", choices)
    subset = load_matches(selected)
    table = elo_table(subset)
    st.caption("Elo 是基础实力指标，不是胜率，也不是本场比赛预测。当前采用统一初始分 1500、主场优势 60、K=25 的简化版本。")
    st.dataframe(table, use_container_width=True, hide_index=True)
    if len(table):
        st.bar_chart(table.set_index("球队")["Elo评分"])

else:
    st.subheader("数据与使用说明")
    st.markdown("""
    **当前版本已实现**
    - SQLite 本地比赛数据库
    - Football-Data 风格 CSV 导入
    - 重复比赛记录去重
    - 比赛查询与 CSV 导出
    - 基于已导入历史比赛的简化 Elo 评分

    **当前版本尚未实现**
    - 自动在线抓取或定时同步
    - xG / 球员伤停数据接入
    - Poisson / XGBoost 预测
    - 赔率去水、EV、CLV 和回测
    - 用户登录与云端持久化

    **数据使用提醒**
    请在使用任何第三方数据前核对其许可、归属和自动化使用限制。数据可免费浏览或下载，不代表允许将其用于 AI 训练、自动抓取或公开商业产品。
    """)
    st.markdown("**下一阶段建议：** 增加可审计的历史赔率导入、时间切分回测，以及 Poisson 进球概率模型。")
