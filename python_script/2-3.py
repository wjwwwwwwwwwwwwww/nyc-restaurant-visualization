# 2-3.py
import csv
import json
import os
from collections import defaultdict

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
CSV_FILE = os.path.join(SCRIPT_DIR, "..", "data_source", "(cleaned)NYC_restaurant_insp_result.csv")
OUT_FILE = os.path.join(SCRIPT_DIR, "..", "page", "2-3.html")


def main():
    nta_stats = defaultdict(lambda: {
        "boro": "",
        "viol_cnt": 0,
        "crit_cnt": 0,
        "events": set(),
        "closed_events": set(),
        "scores": [],
        "seen_score_ev": set(),
        "restaurants": set(),
    })

    with open(CSV_FILE, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            nta = (row.get("NTA") or "").strip()
            boro = (row.get("BORO") or "").strip()
            if not nta or not boro or nta == "0":
                continue

            st = nta_stats[nta]
            st["boro"] = boro
            st["viol_cnt"] += 1
            if (row.get("CRITICAL FLAG") or "").strip() == "Critical":
                st["crit_cnt"] += 1

            camis = row.get("CAMIS", "")
            st["restaurants"].add(camis)
            ev_key = (camis, row.get("INSPECTION DATE", ""), row.get("INSPECTION TYPE", ""))
            st["events"].add(ev_key)
            if (row.get("GRADE") or "").strip().upper() == "CLOSED":
                st["closed_events"].add(ev_key)

            if ev_key not in st["seen_score_ev"]:
                s_raw = (row.get("SCORE") or "").strip()
                if s_raw:
                    try:
                        sc = float(s_raw)
                        if 0 <= sc <= 150:
                            st["scores"].append(sc)
                            st["seen_score_ev"].add(ev_key)
                    except ValueError:
                        pass

    items = []
    for nta, st in nta_stats.items():
        ev_n = len(st["events"])
        if ev_n < 50 or not st["scores"]:
            continue
        items.append({
            "nta": nta,
            "boro": st["boro"],
            "ev_n": ev_n,
            "rest_n": len(st["restaurants"]),
            "crit_pct": round(st["crit_cnt"] / st["viol_cnt"] * 100, 2),
            "closed_pct": round(len(st["closed_events"]) / ev_n * 100, 2),
            "mean_score": round(sum(st["scores"]) / len(st["scores"]), 2),
        })

    crit_med = round(sorted(x["crit_pct"] for x in items)[len(items) // 2], 2)
    closed_med = round(sorted(x["closed_pct"] for x in items)[len(items) // 2], 2)
    score_med = round(sorted(x["mean_score"] for x in items)[len(items) // 2], 2)

    payload = {
        "items": items,
        "medians": {"crit": crit_med, "closed": closed_med, "score": score_med},
        "boros": ["全部", "Manhattan", "Brooklyn", "Queens", "Bronx", "Staten Island"],
    }

    html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>2-3 街区（NTA）高风险餐饮雷达</title>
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
    .pills {{ display: flex; flex-wrap: wrap; gap: 6px; }}
    .pill {{
      border: 1px solid transparent;
      background: transparent;
      color: #78716C;
      border-radius: 999px;
      padding: 4px 11px;
      font-size: 12px;
      font-weight: 600;
      cursor: pointer;
      transition: all .15s;
    }}
    .pill:hover {{ color: #1C1917; background: rgba(28, 25, 23, 0.04); }}
    .pill.active {{ background: #1C1917; color: #FFFDF9; }}
    .right-ctrl {{ display: flex; flex-wrap: wrap; gap: 10px; align-items: center; }}
    .search {{
      border: 1px solid #E5DDD0;
      border-radius: 999px;
      padding: 5px 12px;
      font-size: 12px;
      width: 148px;
      background: #FFFDF9;
      color: #1C1917;
      outline: none;
    }}
    .search:focus {{ border-color: #9A3412; }}
    .tabs {{ display: flex; gap: 14px; }}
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
    #chart {{ width: 100%; height: 485px; }}
  </style>
</head>
<body>
  <div class="wrap">
    <div class="header-bar">
      <div class="pills" id="boroChips"></div>
      <div class="right-ctrl">
        <input type="text" id="ntaSearch" class="search" placeholder="定位街区 (如 MN17)">
        <div class="tabs">
          <button class="tab active" data-y="closed_pct">关停率</button>
          <button class="tab" data-y="mean_score">平均扣分</button>
        </div>
      </div>
    </div>
    <div id="chart"></div>
  </div>
  <script>
    const DATA = {json.dumps(payload, ensure_ascii=False)};
    const FONT = "-apple-system, PingFang SC, Noto Sans SC, sans-serif";
    const BORO_COLORS = {{
      "Manhattan": "#9A3412",
      "Brooklyn": "#0F766E",
      "Queens": "#D97706",
      "Bronx": "#BE123C",
      "Staten Island": "#78716C"
    }};
    let selectedBoro = "全部";
    let yMetric = "closed_pct";
    let searchKw = "";

    const boroChips = document.getElementById("boroChips");
    DATA.boros.forEach(b => {{
      const btn = document.createElement("button");
      btn.className = "pill" + (b === "全部" ? " active" : "");
      btn.textContent = b;
      btn.addEventListener("click", () => {{
        selectedBoro = b;
        boroChips.querySelectorAll(".pill").forEach(c => c.classList.toggle("active", c.textContent === b));
        render();
      }});
      boroChips.appendChild(btn);
    }});

    document.querySelectorAll("[data-y]").forEach(btn => {{
      btn.addEventListener("click", () => {{
        yMetric = btn.dataset.y;
        document.querySelectorAll("[data-y]").forEach(b => b.classList.toggle("active", b.dataset.y === yMetric));
        render();
      }});
    }});

    document.getElementById("ntaSearch").addEventListener("input", e => {{
      searchKw = e.target.value.trim().toUpperCase();
      render();
    }});

    function render() {{
      const filtered = selectedBoro === "全部" ? DATA.items : DATA.items.filter(d => d.boro === selectedBoro);
      // 自动标注当前视图中 Y 轴最高的 4 个极值街区，提升信息密度
      const topSet = new Set([...filtered].sort((a, b) => b[yMetric] - a[yMetric]).slice(0, 4).map(d => d.nta));

      const byBoro = {{}};
      filtered.forEach(d => {{
        if (!byBoro[d.boro]) byBoro[d.boro] = [];
        byBoro[d.boro].push(d);
      }});

      const traces = Object.keys(byBoro).map(boro => {{
        const list = byBoro[boro];
        return {{
          name: boro,
          x: list.map(d => d.crit_pct),
          y: list.map(d => d[yMetric]),
          text: list.map(d => {{
            if (searchKw) return d.nta.toUpperCase().includes(searchKw) ? d.nta : "";
            return topSet.has(d.nta) ? d.nta : "";
          }}),
          textposition: "top center",
          textfont: {{ size: 10.5, color: "#1C1917", family: FONT }},
          mode: "markers+text",
          customdata: list.map(d => [d.nta, d.boro, d.ev_n, d.rest_n, d.crit_pct, d.closed_pct, d.mean_score]),
          marker: {{
            size: list.map(d => Math.max(8, Math.sqrt(d.ev_n) * 1.05)),
            color: BORO_COLORS[boro] || "#78716C",
            opacity: list.map(d => !searchKw || d.nta.toUpperCase().includes(searchKw) ? 0.72 : 0.12),
            line: {{ color: "#FFFBEB", width: 1.5 }}
          }},
          hovertemplate:
            "<b>%{{customdata[0]}}</b> · %{{customdata[1]}}<br>" +
            "检查 %{{customdata[2]:,}} 次（%{{customdata[3]:,}} 家店）<br>" +
            "Critical 占比 <b>%{{customdata[4]:.1f}}%</b><br>" +
            "关停率 <b>%{{customdata[5]:.2f}}%</b> · 均分 <b>%{{customdata[6]:.1f}}</b><extra></extra>"
        }};
      }});

      const yMed = yMetric === "closed_pct" ? DATA.medians.closed : DATA.medians.score;
      const yTitle = yMetric === "closed_pct" ? "检查关停率 (%)" : "检查平均扣分";
      const maxX = Math.max(...DATA.items.map(d => d.crit_pct)) * 1.03;
      const maxY = Math.max(...DATA.items.map(d => d[yMetric])) * 1.08;

      Plotly.newPlot("chart", traces, {{
        paper_bgcolor: "rgba(0,0,0,0)",
        plot_bgcolor: "rgba(0,0,0,0)",
        margin: {{ l: 54, r: 20, t: 24, b: 46 }},
        font: {{ family: FONT, color: "#57534E", size: 12 }},
        xaxis: {{ title: "Critical 严重违规占比 (%)", showgrid: true, gridcolor: "#EFE9DF", zeroline: false }},
        yaxis: {{ title: yTitle, showgrid: true, gridcolor: "#EFE9DF", zeroline: false }},
        hoverlabel: {{ bgcolor: "#1C1917", bordercolor: "#1C1917", font: {{ color: "#FFFDF9", size: 12.5, family: FONT }} }},
        legend: {{ orientation: "h", x: 0, y: 1.08, font: {{ size: 11.5 }} }},
        shapes: [
          {{ type: "rect", x0: DATA.medians.crit, x1: maxX, y0: yMed, y1: maxY, fillcolor: "rgba(190, 18, 60, 0.05)", line: {{ width: 0 }}, layer: "below" }},
          {{ type: "line", x0: DATA.medians.crit, x1: DATA.medians.crit, y0: 0, y1: 1, yref: "paper", line: {{ color: "#D6D3D1", width: 1.2, dash: "dot" }} }},
          {{ type: "line", x0: 0, x1: 1, xref: "paper", y0: yMed, y1: yMed, line: {{ color: "#D6D3D1", width: 1.2, dash: "dot" }} }}
        ],
        annotations: [
          {{ x: 0.99, y: 0.98, xref: "paper", yref: "paper", xanchor: "right", showarrow: false,
             text: "高风险象限", font: {{ size: 11, color: "#BE123C" }} }}
        ]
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
