# 5-4.py
import csv
import json
import os
from collections import Counter, defaultdict

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
CSV_FILE = os.path.join(SCRIPT_DIR, "..", "data_source", "(cleaned)NYC_restaurant_insp_result.csv")
OUT_FILE = os.path.join(SCRIPT_DIR, "..", "page", "5-4.html")

CUISINE_ZH = {
    "American": "美餐",
    "Chinese": "中餐",
    "Coffee/Tea": "咖啡/茶饮",
    "Cafe/Coffee/Tea": "咖啡/茶饮",
    "Pizza": "披萨",
    "Italian": "意餐",
    "Mexican": "墨西哥餐",
    "Japanese": "日料",
    "Latin American": "拉美餐",
    "Caribbean": "加勒比餐",
    "Bakery Products/Desserts": "烘焙/甜点",
    "Bakery": "烘焙",
    "Indian": "印度餐",
    "Korean": "韩餐",
    "Thai": "泰餐",
    "Spanish": "西班牙餐",
    "Hamburgers": "汉堡",
    "Donuts": "甜甜圈",
    "Sandwiches": "三明治",
    "Chicken": "炸鸡",
    "Seafood": "海鲜",
    "Asian/Asian Fusion": "亚洲融合菜",
}

CORE_VIOLS = [
    ("04L", "鼠患"),
    ("04M", "蟑螂"),
    ("04N", "苍蝇"),
    ("08A", "防虫缺失"),
    ("02G", "冷藏温控"),
    ("02B", "热藏温控"),
    ("06D", "接触面消毒"),
    ("06C", "交叉污染"),
]


def main():
    cuisine_total = Counter()
    code_total = Counter()
    matrix_cnt = defaultdict(Counter)
    total_all = 0

    with open(CSV_FILE, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            cuisine = (row.get("CUISINE DESCRIPTION") or "").strip()
            code = (row.get("VIOLATION CODE") or "").strip()
            if not cuisine or not code:
                continue
            total_all += 1
            cuisine_total[cuisine] += 1
            code_total[code] += 1
            matrix_cnt[cuisine][code] += 1

    top_cuisines = [c for c, _ in cuisine_total.most_common(15)]
    c_labels = [CUISINE_ZH.get(c, c) for c in top_cuisines]
    v_codes = [v[0] for v in CORE_VIOLS]
    v_labels = [f"{v[1]}<br><span style='font-size:10px;color:#78716C'>{v[0]}</span>" for v in CORE_VIOLS]
    v_plain = [f"{v[0]} {v[1]}" for v in CORE_VIOLS]

    z_lift, z_pct, z_cnt = [], [], []
    for c in top_cuisines:
        c_tot = cuisine_total[c]
        row_lift, row_pct, row_cnt = [], [], []
        for code in v_codes:
            cnt = matrix_cnt[c][code]
            pct = cnt / c_tot * 100 if c_tot else 0.0
            base_pct = code_total[code] / total_all * 100 if total_all else 1.0
            lift = pct / base_pct if base_pct else 0.0
            row_cnt.append(cnt)
            row_pct.append(round(pct, 2))
            row_lift.append(round(lift, 2))
        z_cnt.append(row_cnt)
        z_pct.append(row_pct)
        z_lift.append(row_lift)

    payload = {
        "c_labels": c_labels,
        "v_labels": v_labels,
        "v_plain": v_plain,
        "c_totals": [cuisine_total[c] for c in top_cuisines],
        "z_lift": z_lift,
        "z_pct": z_pct,
        "z_cnt": z_cnt,
    }

    html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>5-4 菜系 × 核心违规交叉矩阵</title>
  <script charset="utf-8" src="../assets/plotly.min.js"></script>
  <style>
    * {{ box-sizing: border-box; }}
    body {{
      background: #FFFBEB;
      margin: 0;
      padding: 16px 26px 18px;
      font-family: -apple-system, 'PingFang SC', 'Noto Sans SC', 'Inter', sans-serif;
      color: #1C1917;
      font-variant-numeric: tabular-nums;
    }}
    .wrap {{ max-width: 1060px; margin: 0 auto; }}
    .header-bar {{
      display: flex;
      flex-wrap: wrap;
      justify-content: space-between;
      align-items: center;
      gap: 10px;
      margin-bottom: 10px;
      padding-bottom: 10px;
      border-bottom: 1px solid #EAE2D6;
    }}
    .scale-hint {{
      display: flex;
      align-items: center;
      gap: 8px;
      font-size: 11.5px;
      color: #78716C;
    }}
    .grad-bar {{
      width: 110px;
      height: 8px;
      border-radius: 999px;
      background: linear-gradient(90deg, #CCFBF1 0%, #FAF5EC 45%, #FDBA74 75%, #BE123C 100%);
    }}
    .tabs {{ display: flex; gap: 16px; }}
    .tab {{
      background: none;
      border: none;
      padding: 4px 2px;
      font-size: 12.5px;
      font-weight: 600;
      color: #78716C;
      cursor: pointer;
      position: relative;
    }}
    .tab.active {{ color: #9A3412; }}
    .tab.active::after {{
      content: "";
      position: absolute;
      left: 0; right: 0; bottom: -11px;
      height: 2px;
      background: #9A3412;
    }}
    #chart {{ width: 100%; height: 520px; }}
  </style>
</head>
<body>
  <div class="wrap">
    <div class="header-bar">
      <div class="scale-hint" id="scaleHint">
        <span>低于均值</span><span class="grad-bar" id="gradBar"></span><span>显著高于均值</span>
      </div>
      <div class="tabs">
        <button class="tab active" data-mode="lift">超额风险 (Lift)</button>
        <button class="tab" data-mode="pct">菜系内占比 (%)</button>
        <button class="tab" data-mode="cnt">绝对条数</button>
      </div>
    </div>
    <div id="chart"></div>
  </div>
  <script>
    const DATA = {json.dumps(payload, ensure_ascii=False)};
    const FONT = "-apple-system, PingFang SC, Noto Sans SC, sans-serif";
    let mode = "lift";

    document.querySelectorAll(".tab").forEach(b => {{
      b.addEventListener("click", () => {{
        mode = b.dataset.mode;
        document.querySelectorAll(".tab").forEach(x => x.classList.toggle("active", x.dataset.mode === mode));
        render();
      }});
    }});

    function render() {{
      const hint = document.getElementById("scaleHint");
      let z, text, colorscale, zmid = null;
      if (mode === "lift") {{
        z = DATA.z_lift;
        text = z.map(r => r.map(v => v >= 1.35 ? `<b>${{v.toFixed(2)}}x</b>` : `${{v.toFixed(2)}}x`));
        colorscale = [[0, "#CCFBF1"], [0.42, "#FAF5EC"], [0.72, "#FDBA74"], [0.9, "#E11D48"], [1, "#9F1239"]];
        zmid = 1.0;
        hint.innerHTML = '<span>低于大盘</span><span class="grad-bar"></span><span>高于大盘 (>1.0x)</span>';
      }} else if (mode === "pct") {{
        z = DATA.z_pct;
        text = z.map(r => r.map(v => v.toFixed(1) + "%"));
        colorscale = [[0, "#FAF5EC"], [0.45, "#FDE6C4"], [0.78, "#EA580C"], [1, "#9F1239"]];
        hint.innerHTML = '<span>低占比</span><span class="grad-bar" style="background:linear-gradient(90deg,#FAF5EC,#FDE6C4,#EA580C,#9F1239)"></span><span>高占比</span>';
      }} else {{
        z = DATA.z_cnt;
        text = z.map(r => r.map(v => v.toLocaleString()));
        colorscale = [[0, "#FAF5EC"], [0.45, "#FDE6C4"], [0.78, "#EA580C"], [1, "#9F1239"]];
        hint.innerHTML = '<span>低频</span><span class="grad-bar" style="background:linear-gradient(90deg,#FAF5EC,#FDE6C4,#EA580C,#9F1239)"></span><span>高频</span>';
      }}

      const customdata = DATA.c_labels.map((_, i) =>
        DATA.v_plain.map((vp, j) => [vp, DATA.z_lift[i][j], DATA.z_pct[i][j], DATA.z_cnt[i][j], DATA.c_totals[i]])
      );

      const trace = {{
        x: DATA.v_labels,
        y: DATA.c_labels,
        z: z,
        zmid: zmid,
        text: text,
        texttemplate: "%{{text}}",
        textfont: {{ size: 11, family: FONT }},
        customdata: customdata,
        type: "heatmap",
        colorscale: colorscale,
        showscale: false,
        xgap: 5,
        ygap: 5,
        hovertemplate:
          "<b>%{{y}}</b> × <b>%{{customdata[0]}}</b><br>" +
          "超额风险 <b>%{{customdata[1]:.2f}}x</b> · 占比 <b>%{{customdata[2]:.1f}}%</b><br>" +
          "违规 <b>%{{customdata[3]:,}}</b> / %{{customdata[4]:,}} 条<extra></extra>"
      }};

      Plotly.newPlot("chart", [trace], {{
        paper_bgcolor: "rgba(0,0,0,0)",
        plot_bgcolor: "rgba(0,0,0,0)",
        margin: {{ l: 96, r: 12, t: 10, b: 64 }},
        font: {{ family: FONT, color: "#1C1917", size: 12 }},
        xaxis: {{ side: "bottom", showgrid: false, tickfont: {{ size: 12, color: "#1C1917" }} }},
        yaxis: {{ autorange: "reversed", showgrid: false, tickfont: {{ size: 12, color: "#1C1917" }} }},
        hoverlabel: {{ bgcolor: "#1C1917", bordercolor: "#1C1917", font: {{ color: "#FFFDF9", size: 12.5, family: FONT }} }}
      }}, {{ displayModeBar: false, responsive: true }});
    }}
    render();
  </script>
</body>
</html>
"""
    with open(OUT_FILE, "w", encoding="utf-8") as f:
        f.write(html)
    print("Generated:", OUT_FILE)


if __name__ == "__main__":
    main()
