# 4-3.py
import csv
import json
import os
from collections import Counter

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
CSV_FILE = os.path.join(SCRIPT_DIR, "..", "data_source", "(cleaned)NYC_restaurant_insp_result.csv")
OUT_FILE = os.path.join(SCRIPT_DIR, "..", "page", "4-3.html")

CODE_ZH = {
    "10F": "10F 非食品接触面维护不当",
    "08A": "08A 设施未防虫防鼠",
    "06D": "06D 食品接触面未消毒",
    "04L": "04L 发现老鼠/鼠迹",
    "10B": "10B 防回流/排污故障",
    "06C": "06C 食品未防交叉污染",
    "02G": "02G 冷藏温度不达标",
    "02B": "02B 热藏温度不达标",
    "04N": "04N 发现污蝇/苍蝇",
    "04A": "04A 经理无食品保护证",
    "08C": "08C 农药/诱饵使用不当",
    "04H": "04H 变质食品未丢弃",
    "09C": "09C 接触面不易清洁",
    "04M": "04M 发现活体蟑螂",
    "06A": "06A 个人卫生不足",
}


def main():
    pre_cnt = Counter()
    post_cnt = Counter()
    code_crit = {}

    with open(CSV_FILE, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            code = (row.get("VIOLATION CODE") or "").strip()
            dt = (row.get("INSPECTION DATE") or "").strip()
            if not code or "/" not in dt:
                continue
            try:
                year = int(dt.split("/")[-1])
            except ValueError:
                continue

            if code not in code_crit:
                code_crit[code] = (row.get("CRITICAL FLAG") or "").strip()

            if year == 2019:
                pre_cnt[code] += 1
            elif year in (2022, 2023):
                post_cnt[code] += 1

    pre_total = sum(pre_cnt.values())
    post_total = sum(post_cnt.values())

    pre_rank = {c: i + 1 for i, (c, _) in enumerate(pre_cnt.most_common())}
    post_rank = {c: i + 1 for i, (c, _) in enumerate(post_cnt.most_common())}

    combined = Counter()
    for c in set(pre_cnt) | set(post_cnt):
        combined[c] = pre_cnt[c] + post_cnt[c]
    top_codes = [c for c, _ in combined.most_common(12)]

    items = []
    for c in top_codes:
        p1 = round(pre_cnt[c] / pre_total * 100, 2)
        p2 = round(post_cnt[c] / post_total * 100, 2)
        items.append({
            "code": c,
            "label": CODE_ZH.get(c, c),
            "crit": code_crit.get(c, "Not Critical"),
            "pre_cnt": pre_cnt[c],
            "post_cnt": post_cnt[c],
            "pre_pct": p1,
            "post_pct": p2,
            "diff_pct": round(p2 - p1, 2),
            "pre_rank": pre_rank.get(c, 99),
            "post_rank": post_rank.get(c, 99),
        })

    payload = {"items": items, "pre_total": pre_total, "post_total": post_total}

    html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>4-3 疫情前后高频违规结构演变</title>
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
      margin-bottom: 12px;
      padding-bottom: 10px;
      border-bottom: 1px solid #EAE2D6;
    }}
    .pills {{ display: flex; gap: 6px; flex-wrap: wrap; }}
    .pill {{
      border: none;
      background: transparent;
      color: #78716C;
      border-radius: 999px;
      padding: 4px 11px;
      font-size: 12px;
      font-weight: 600;
      cursor: pointer;
    }}
    .pill:hover {{ color: #1C1917; background: rgba(28, 25, 23, 0.04); }}
    .pill.active {{ background: #1C1917; color: #FFFDF9; }}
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
    #chart {{ width: 100%; height: 490px; }}
  </style>
</head>
<body>
  <div class="wrap">
    <div class="header-bar">
      <div class="pills">
        <button class="pill active" data-crit="ALL">全部 Top 12</button>
        <button class="pill" data-crit="Critical">仅 Critical</button>
        <button class="pill" data-crit="Not Critical">仅一般违规</button>
      </div>
      <div class="tabs">
        <button class="tab active" data-metric="pct">占比变化</button>
        <button class="tab" data-metric="rank">排名升降</button>
      </div>
    </div>
    <div id="chart"></div>
  </div>
  <script>
    const DATA = {json.dumps(payload, ensure_ascii=False)};
    const FONT = "-apple-system, PingFang SC, Noto Sans SC, sans-serif";
    const HOVER = {{ bgcolor: "#1C1917", bordercolor: "#1C1917", font: {{ color: "#FFFDF9", size: 12.5, family: FONT }} }};
    let critFilter = "ALL";
    let metric = "pct";

    document.querySelectorAll("[data-crit]").forEach(b => {{
      b.addEventListener("click", () => {{
        critFilter = b.dataset.crit;
        document.querySelectorAll("[data-crit]").forEach(x => x.classList.toggle("active", x.dataset.crit === critFilter));
        render();
      }});
    }});

    document.querySelectorAll("[data-metric]").forEach(b => {{
      b.addEventListener("click", () => {{
        metric = b.dataset.metric;
        document.querySelectorAll("[data-metric]").forEach(x => x.classList.toggle("active", x.dataset.metric === metric));
        render();
      }});
    }});

    function render() {{
      let list = DATA.items.filter(d => critFilter === "ALL" || d.crit === critFilter);

      if (metric === "pct") {{
        list = [...list].sort((a, b) => a.post_pct - b.post_pct);
        const traces = [];
        list.forEach(d => {{
          const up = d.diff_pct > 0;
          traces.push({{
            x: [d.pre_pct, d.post_pct],
            y: [d.label, d.label],
            mode: "lines",
            line: {{ color: up ? "rgba(190, 18, 60, 0.35)" : "rgba(15, 118, 110, 0.35)", width: 5 }},
            hoverinfo: "skip",
            showlegend: false
          }});
        }});
        traces.push({{
          name: "2019",
          x: list.map(d => d.pre_pct),
          y: list.map(d => d.label),
          customdata: list.map(d => [d.pre_cnt]),
          mode: "markers",
          marker: {{ size: 10, color: "#A8A29E", line: {{ color: "#FFFBEB", width: 1.8 }} }},
          hovertemplate: "<b>%{{y}}</b><br>2019 占比 <b>%{{x:.2f}}%</b>（%{{customdata[0]:,}} 条）<extra></extra>"
        }});
        traces.push({{
          name: "2022–2023",
          x: list.map(d => d.post_pct),
          y: list.map(d => d.label),
          customdata: list.map(d => [d.post_cnt, d.diff_pct >= 0 ? "+" + d.diff_pct.toFixed(2) : d.diff_pct.toFixed(2)]),
          mode: "markers",
          marker: {{ size: 11, color: "#9A3412", line: {{ color: "#FFFBEB", width: 1.8 }} }},
          hovertemplate: "<b>%{{y}}</b><br>2022–23 占比 <b>%{{x:.2f}}%</b>（%{{customdata[0]:,}} 条）<br>变化 <b>%{{customdata[1]}}pp</b><extra></extra>"
        }});

        const maxVal = Math.max(...list.map(d => Math.max(d.pre_pct, d.post_pct))) + 2.8;
        const annos = list.map(d => {{
          const sign = d.diff_pct >= 0 ? "+" : "";
          const xPos = Math.max(d.pre_pct, d.post_pct) + 0.45;
          return {{
            x: xPos, y: d.label, xanchor: "left", showarrow: false,
            text: `<b>${{sign}}${{d.diff_pct.toFixed(1)}}</b>`,
            font: {{ size: 11, color: d.diff_pct > 0 ? "#BE123C" : "#0F766E", family: FONT }}
          }};
        }});

        Plotly.newPlot("chart", traces, {{
          paper_bgcolor: "rgba(0,0,0,0)",
          plot_bgcolor: "rgba(0,0,0,0)",
          margin: {{ l: 196, r: 44, t: 24, b: 44 }},
          font: {{ family: FONT, color: "#57534E", size: 12 }},
          xaxis: {{ title: "占当年总违规比例 (%)", showgrid: true, gridcolor: "#EFE9DF", zeroline: false, range: [0, maxVal] }},
          yaxis: {{ showgrid: false, tickfont: {{ size: 12, color: "#1C1917" }} }},
          legend: {{ orientation: "h", x: 0, y: 1.07 }},
          annotations: annos,
          hoverlabel: HOVER
        }}, {{ displayModeBar: false, responsive: true }});
      }} else {{
        const traces = list.map(d => {{
          const better = d.post_rank > d.pre_rank;
          const color = d.post_rank === d.pre_rank ? "#A8A29E" : (better ? "#0F766E" : "#BE123C");
          return {{
            name: d.code,
            x: ["2019", "2022–2023"],
            y: [d.pre_rank, d.post_rank],
            mode: "lines+markers+text",
            text: [`#${{d.pre_rank}} ${{d.label}}`, `#${{d.post_rank}} ${{d.code}}`],
            textposition: ["middle left", "middle right"],
            textfont: {{ size: 11, color: "#1C1917", family: FONT }},
            line: {{ color: color, width: 2.5 }},
            marker: {{ size: 8, color: color, line: {{ color: "#FFFBEB", width: 1.5 }} }},
            customdata: [[d.label, d.pre_pct, d.post_pct], [d.label, d.pre_pct, d.post_pct]],
            hovertemplate: "<b>%{{customdata[0]}}</b><br>%{{x}} 排名 <b>#%{{y}}</b>（%{{customdata[1]:.2f}}% → %{{customdata[2]:.2f}}%）<extra></extra>",
            showlegend: false
          }};
        }});
        Plotly.newPlot("chart", traces, {{
          paper_bgcolor: "rgba(0,0,0,0)",
          plot_bgcolor: "rgba(0,0,0,0)",
          margin: {{ l: 190, r: 74, t: 24, b: 36 }},
          font: {{ family: FONT, color: "#57534E", size: 12 }},
          xaxis: {{ range: [-0.25, 1.25], showgrid: false, tickfont: {{ size: 13, color: "#1C1917" }} }},
          yaxis: {{ autorange: "reversed", dtick: 1, showgrid: false, showticklabels: false }},
          hoverlabel: HOVER
        }}, {{ displayModeBar: false, responsive: true }});
      }}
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
