# 3-2.py
import os
import pandas as pd
import plotly.graph_objects as go
import plotly.io as pio

# ===== 1. 路径配置 =====
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
FILE = os.path.join(SCRIPT_DIR, "..", "data_source", "restaurant.xlsx")
OUT_FILE = os.path.join(SCRIPT_DIR, "..", "page", "3-2.html")

df = pd.read_excel(FILE, sheet_name=0)

# ===== 2. 数据处理 =====
df_valid = df[["INSPECTION DATE", "SCORE"]].copy()
df_valid["INSPECTION DATE"] = pd.to_datetime(df_valid["INSPECTION DATE"], errors="coerce")
df_valid["SCORE"] = pd.to_numeric(df_valid["SCORE"], errors="coerce")
df_valid = df_valid.dropna(subset=["INSPECTION DATE", "SCORE"])

df_valid["YEAR"] = df_valid["INSPECTION DATE"].dt.year
df_valid["MONTH"] = df_valid["INSPECTION DATE"].dt.month

valid_years = sorted(df_valid["YEAR"].dropna().unique().tolist())
valid_years = [int(y) for y in valid_years if y >= 2016]

monthly_stats = df_valid.groupby(["YEAR", "MONTH"]).agg(
    median_score=("SCORE", "median"),
    mean_score=("SCORE", "mean"),
    count=("SCORE", "count")
).reset_index()
monthly_stats = monthly_stats[monthly_stats["count"] >= 3]

def is_pandemic_pause(y, m):
    if y == 2020 and m >= 4: return True
    if y == 2021 and m <= 6: return True
    return False

BG = "#FFFBEB"

# 准备矩阵数据
z_med, z_mea = [], []
t_med, t_mea = [], []
h_med, h_mea = [], []

for y in valid_years:
    r_z_med, r_z_mea, r_t_med, r_t_mea, r_h_med, r_h_mea = [], [], [], [], [], []
    for m in range(1, 13):
        match = monthly_stats[(monthly_stats["YEAR"] == y) & (monthly_stats["MONTH"] == m)]
        
        if not match.empty:
            med = match.iloc[0]["median_score"]
            mea = match.iloc[0]["mean_score"]
            cnt = match.iloc[0]["count"]
            
            r_z_med.append(med); r_t_med.append(f"{med:.1f}")
            r_h_med.append(f"<b>{y} 年 {m} 月 (中位数)</b><br>得分: <b>{med:.1f}</b><br>违规记录数: {cnt:,}<extra></extra>")
            
            r_z_mea.append(mea); r_t_mea.append(f"{mea:.1f}")
            r_h_mea.append(f"<b>{y} 年 {m} 月 (平均数)</b><br>得分: <b>{mea:.1f}</b><br>违规记录数: {cnt:,}<extra></extra>")
        else:
            r_z_med.append(None); r_z_mea.append(None)
            if is_pandemic_pause(y, m):
                r_t_med.append("—"); r_t_mea.append("—")
                r_h_med.append(f"<b>{y} 年 {m} 月</b><br>疫情期检查量下降，本时段记录不足 3 条，未达显示阈值<extra></extra>")
                r_h_mea.append(f"<b>{y} 年 {m} 月</b><br>疫情期检查量下降，本时段记录不足 3 条，未达显示阈值<extra></extra>")
            else:
                r_t_med.append(""); r_t_mea.append("")
                r_h_med.append(f"<b>{y} 年 {m} 月</b><br>无数据<extra></extra>")
                r_h_mea.append(f"<b>{y} 年 {m} 月</b><br>无数据<extra></extra>")
            
    z_med.append(r_z_med); z_mea.append(r_z_mea)
    t_med.append(r_t_med); t_mea.append(r_t_mea)
    h_med.append(r_h_med); h_mea.append(r_h_mea)

# ===== 3. 构建热力图 =====
fig = go.Figure()

# 自定义色带（优化了视觉效果，从深绿到深红）
colorscale = [
    [0.0, "#10B981"], [0.3, "#6EE7B7"], [0.5, "#FDE68A"], [0.7, "#FDA4AF"], [1.0, "#EF4444"]
]

# 中位数图层（默认）
fig.add_trace(go.Heatmap(
    z=z_med, x=[f"{m}月" for m in range(1, 13)], y=[f"{y}年" for y in valid_years],
    colorscale=colorscale, zmin=5, zmax=25, 
    text=t_med, texttemplate="%{text}", textfont=dict(size=13, family="Inter"),
    hovertext=h_med, hovertemplate="%{hovertext}",
    xgap=2, ygap=2, showscale=False, hoverongaps=False, visible=True,
    # 针对白色空白（停检区）设置特殊的颜色
    zauto=False
))

# 平均数图层（隐藏）
fig.add_trace(go.Heatmap(
    z=z_mea, x=[f"{m}月" for m in range(1, 13)], y=[f"{y}年" for y in valid_years],
    colorscale=colorscale, zmin=5, zmax=25, 
    text=t_mea, texttemplate="%{text}", textfont=dict(size=13, family="Inter"),
    hovertext=h_mea, hovertemplate="%{hovertext}",
    xgap=2, ygap=2, showscale=False, hoverongaps=False, visible=False,
    zauto=False
))

# ===== 4. 布局设置 =====
fig.update_layout(
    title=dict(text="卫生得分的月度与季节规律", font=dict(family="Playfair Display, serif", size=24, color="#1F2937"), x=0.5, xanchor="center", y=0.95),
    paper_bgcolor=BG,
    plot_bgcolor="rgba(0,0,0,0)", 
    # 解决空白格子的底色问题：给整个坐标区铺一层极淡的灰色，这样 None 的位置就显示为灰色
    xaxis=dict(side="top", tickfont=dict(size=14, color="#4B5563", family="Inter"), showgrid=False),
    yaxis=dict(autorange="reversed", tickfont=dict(size=14, color="#4B5563", family="Inter"), showgrid=False),
    margin=dict(l=60, r=40, t=100, b=60),
    height=650,
    hoverlabel=dict(bgcolor="white", bordercolor="#E5E7EB", font=dict(family="Inter", size=15, color="#1F2937"))
)

# 底层加暖米色底 (让 None 显示为柔和暖灰)
fig.add_shape(type="rect", x0=-0.5, y0=-0.5, x1=11.5, y1=len(valid_years)-0.5, fillcolor="rgba(243, 237, 226, 0.65)", line_width=0, layer="below")

# 疫情停检期统一居中标签，避免多格重复文字拥挤
for x_pos, y_pos in [(7, 4), (2.5, 5)]:
    fig.add_annotation(
        x=x_pos, y=y_pos, text="疫情期停检 · 记录稀少", showarrow=False,
        font=dict(size=12, color="#8a6a4f", family="Noto Sans SC, Inter, sans-serif"),
        bgcolor="rgba(255,251,235,0.88)", bordercolor="#E7DCCB", borderwidth=1, borderpad=5
    )

html_content = pio.to_html(fig, include_plotlyjs="../assets/plotly.min.js", full_html=False, config={"displayModeBar": False, "responsive": True})

# ===== 5. 悬浮控制面板 =====
controls_html = """
<div style="position: absolute; bottom: 30px; left: 30px; background: rgba(255, 255, 255, 0.9); padding: 8px 12px; border-radius: 8px; box-shadow: 0 4px 12px rgba(0,0,0,0.08); font-size: 13px; z-index: 100; font-family: 'Inter'; display: flex; gap: 15px; align-items: center; backdrop-filter: blur(4px);">
    <label style="cursor: pointer; display: flex; align-items: center; gap: 4px; color: #1F2937; font-weight: 600;">
        <input type="radio" name="stat_mode" value="median" checked onclick="switchStatMode('median')"> 中位数
    </label>
    <label style="cursor: pointer; display: flex; align-items: center; gap: 4px; color: #1F2937; font-weight: 600;">
        <input type="radio" name="stat_mode" value="mean" onclick="switchStatMode('mean')"> 平均数
    </label>
</div>
"""

scale_html = """
<div style="position: absolute; bottom: 30px; right: 30px; background: rgba(255,255,255,0.9); padding: 8px 12px; border-radius: 8px; box-shadow: 0 4px 12px rgba(0,0,0,0.08); font-size: 12px; z-index: 100; font-family: 'Inter'; color: #4B5563;">
    <div style="margin-bottom: 5px; color: #1F2937; font-weight: 600;">扣分高低</div>
    <div style="width: 150px; height: 8px; border-radius: 4px; background: linear-gradient(90deg, #10B981 0%, #6EE7B7 30%, #FDE68A 50%, #FDA4AF 70%, #EF4444 100%);"></div>
    <div style="display: flex; justify-content: space-between; margin-top: 3px;"><span>5 分</span><span>15 分</span><span>25 分</span></div>
</div>
"""

js_script = """
<script>
    var plotly_div = document.querySelector('.plotly-graph-div');
    function switchStatMode(mode) {
        var update = { 'visible': [] };
        if (mode === 'median') {
            update.visible = [true, false]; // 显示中位数层，隐藏平均数层
        } else {
            update.visible = [false, true];
        }
        Plotly.update(plotly_div, update);
    }
</script>
"""

final_html = f"""
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>3-2 季节性热力分布</title>
    <style>
        body {{ background-color: {BG}; margin: 0; padding: 30px; display: flex; justify-content: center; font-family: 'Inter', -apple-system, sans-serif; }}
        .dashboard-card {{ background: #FFFFFF; width: 100%; max-width: 1100px; border-radius: 24px; padding: 10px; box-shadow: 0 12px 40px rgba(0, 0, 0, 0.04); border: 1px solid rgba(255, 255, 255, 0.8); position: relative; overflow: hidden; }}
        input[type="radio"] {{ accent-color: #1F2937; width: 13px; height: 13px; }}
    </style>
</head>
<body>
    <div class="dashboard-card">
        {html_content}
        {controls_html}
        {scale_html}
    </div>
    {js_script}
</body>
</html>
"""

with open(OUT_FILE, "w", encoding="utf-8") as f:
    f.write(final_html)

print(f"✅ 3-2 完美排版复刻版生成成功: {OUT_FILE}")