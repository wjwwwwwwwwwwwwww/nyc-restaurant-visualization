# 1-4.py
import csv
import json
import os
from collections import Counter, defaultdict

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
CSV_FILE = os.path.join(SCRIPT_DIR, "..", "data_source", "(cleaned)NYC_restaurant_insp_result.csv")
OUT_FILE = os.path.join(SCRIPT_DIR, "..", "page", "1-4.html")


def simplify_grade(g):
    g = (g or "").strip().upper()
    if g in ("A", "B", "C"):
        return g
    if g == "CLOSED":
        return "Closed"
    return "待评级"


def main():
    grade_order = ["A", "B", "C", "Closed", "待评级"]
    viol_grade = Counter()
    viol_scores = []
    viol_year_scores = defaultdict(list)

    events = {}
    event_viol_counts = Counter()

    with open(CSV_FILE, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            g = simplify_grade(row.get("GRADE"))
            viol_grade[g] += 1

            dt = (row.get("INSPECTION DATE") or "").strip()
            year = None
            if "/" in dt:
                try:
                    year = int(dt.split("/")[-1])
                except ValueError:
                    year = None

            score = None
            s_raw = (row.get("SCORE") or "").strip()
            if s_raw:
                try:
                    score = float(s_raw)
                except ValueError:
                    score = None

            if score is not None and 0 <= score <= 150:
                viol_scores.append(score)
                if year and 2016 <= year <= 2023:
                    viol_year_scores[year].append(score)

            ev_key = (row.get("CAMIS", ""), dt, row.get("INSPECTION TYPE", ""))
            event_viol_counts[ev_key] += 1
            if ev_key not in events:
                events[ev_key] = (g, year, score)

    ev_grade = Counter()
    ev_scores = []
    ev_year_scores = defaultdict(list)
    for g, year, score in events.values():
        ev_grade[g] += 1
        if score is not None and 0 <= score <= 150:
            ev_scores.append(score)
            if year and 2016 <= year <= 2023:
                ev_year_scores[year].append(score)

    viol_total = sum(viol_grade.values())
    ev_total = sum(ev_grade.values())

    bucket_labels = ["1条", "2条", "3条", "4条", "5条", "6条", "7条", "8条+"]
    bucket_counts = [0] * 8
    for cnt in event_viol_counts.values():
        bucket_counts[min(cnt, 8) - 1] += 1

    years = list(range(2016, 2024))
    payload = {
        "kpi": {
            "viol_total": viol_total,
            "ev_total": ev_total,
            "avg_viol": round(viol_total / ev_total, 2) if ev_total else 0,
            "viol_mean": round(sum(viol_scores) / len(viol_scores), 1),
            "ev_mean": round(sum(ev_scores) / len(ev_scores), 1),
        },
        "grades": {
            "labels": grade_order,
            "viol_pct": [round(viol_grade[g] / viol_total * 100, 2) for g in grade_order],
            "ev_pct": [round(ev_grade[g] / ev_total * 100, 2) for g in grade_order],
            "viol_cnt": [viol_grade[g] for g in grade_order],
            "ev_cnt": [ev_grade[g] for g in grade_order],
        },
        "yearly": {
            "years": years,
            "viol_mean": [round(sum(viol_year_scores[y]) / len(viol_year_scores[y]), 2) for y in years],
            "ev_mean": [round(sum(ev_year_scores[y]) / len(ev_year_scores[y]), 2) for y in years],
            "viol_n": [len(viol_year_scores[y]) for y in years],
            "ev_n": [len(ev_year_scores[y]) for y in years],
        },
        "buckets": {
            "labels": bucket_labels,
            "counts": bucket_counts,
            "pcts": [round(c / ev_total * 100, 1) for c in bucket_counts],
        },
    }

    html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>1-4 统计口径对比</title>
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
      align-items: flex-end;
      gap: 14px;
      margin-bottom: 14px;
      padding-bottom: 12px;
      border-bottom: 1px solid #EAE2D6;
    }}
    .metrics {{ display: flex; gap: 26px; flex-wrap: wrap; }}
    .m-item {{ display: flex; flex-direction: column; gap: 2px; }}
    .m-label {{ font-size: 11px; color: #78716C; letter-spacing: .04em; }}
    .m-val {{ font-size: 20px; font-weight: 700; color: #1C1917; line-height: 1.15; }}
    .m-val small {{ font-size: 12px; font-weight: 500; color: #78716C; margin-left: 4px; }}
    .m-val.teal {{ color: #0F766E; }}
    .tabs {{ display: flex; gap: 18px; }}
    .tab {{
      background: none;
      border: none;
      padding: 6px 2px;
      font-size: 13px;
      font-weight: 600;
      color: #78716C;
      cursor: pointer;
      position: relative;
      transition: color .15s;
    }}
    .tab:hover {{ color: #1C1917; }}
    .tab.active {{ color: #9A3412; }}
    .tab.active::after {{
      content: "";
      position: absolute;
      left: 0; right: 0; bottom: -13px;
      height: 2px;
      background: #9A3412;
      border-radius: 2px;
    }}
    #chart {{ width: 100%; height: 470px; }}
  </style>
</head>
<body>
  <div class="wrap">
    <div class="header-bar">
      <div class="metrics">
        <div class="m-item">
          <span class="m-label">违规记录级</span>
          <span class="m-val">{payload['kpi']['viol_total']:,}<small>均分 {payload['kpi']['viol_mean']}</small></span>
        </div>
        <div class="m-item">
          <span class="m-label">检查事件级（去重）</span>
          <span class="m-val teal">{payload['kpi']['ev_total']:,}<small>均分 {payload['kpi']['ev_mean']}</small></span>
        </div>
        <div class="m-item">
          <span class="m-label">单次检查平均违规</span>
          <span class="m-val">{payload['kpi']['avg_viol']}<small>条 / 次</small></span>
        </div>
      </div>
      <div class="tabs">
        <button class="tab active" data-mode="grades">评级占比差</button>
        <button class="tab" data-mode="yearly">历年均分差</button>
        <button class="tab" data-mode="buckets">单次违规条数</button>
      </div>
    </div>
    <div id="chart"></div>
  </div>
  <script>
    const DATA = {json.dumps(payload, ensure_ascii=False)};
    const FONT = "-apple-system, PingFang SC, Noto Sans SC, sans-serif";
    const HOVER = {{ bgcolor: "#1C1917", bordercolor: "#1C1917", font: {{ color: "#FFFDF9", size: 12.5, family: FONT }} }};

    function render(mode) {{
      if (mode === "grades") {{
        const labels = [...DATA.grades.labels].reverse();
        const vPct = [...DATA.grades.viol_pct].reverse();
        const ePct = [...DATA.grades.ev_pct].reverse();
        const vCnt = [...DATA.grades.viol_cnt].reverse();
        const eCnt = [...DATA.grades.ev_cnt].reverse();

        const traces = [];
        labels.forEach((lab, i) => {{
          const diff = ePct[i] - vPct[i];
          traces.push({{
            x: [vPct[i], ePct[i]],
            y: [lab, lab],
            mode: "lines",
            line: {{ color: diff >= 0 ? "rgba(15, 118, 110, 0.35)" : "rgba(190, 18, 60, 0.30)", width: 6 }},
            hoverinfo: "skip",
            showlegend: false
          }});
        }});
        traces.push({{
          name: "违规记录级",
          x: vPct, y: labels, customdata: vCnt,
          mode: "markers",
          marker: {{ size: 12, color: "#A8A29E", line: {{ color: "#FFFBEB", width: 2 }} }},
          hovertemplate: "<b>%{{y}}</b> · 违规记录级<br>占比 <b>%{{x:.1f}}%</b>（%{{customdata:,}} 条）<extra></extra>"
        }});
        traces.push({{
          name: "检查事件级",
          x: ePct, y: labels, customdata: eCnt,
          mode: "markers",
          marker: {{ size: 13, color: "#0F766E", line: {{ color: "#FFFBEB", width: 2 }} }},
          hovertemplate: "<b>%{{y}}</b> · 检查事件级<br>占比 <b>%{{x:.1f}}%</b>（%{{customdata:,}} 次）<extra></extra>"
        }});

        const annos = labels.map((lab, i) => {{
          const diff = ePct[i] - vPct[i];
          const sign = diff >= 0 ? "+" : "";
          const maxX = Math.max(vPct[i], ePct[i]);
          return {{
            x: maxX + 1.8, y: lab, xanchor: "left", showarrow: false,
            text: `<b>${{sign}}${{diff.toFixed(1)}}pp</b>`,
            font: {{ size: 12, color: diff >= 0 ? "#0F766E" : "#BE123C", family: FONT }}
          }};
        }});

        Plotly.newPlot("chart", traces, {{
          paper_bgcolor: "rgba(0,0,0,0)",
          plot_bgcolor: "rgba(0,0,0,0)",
          margin: {{ l: 64, r: 70, t: 24, b: 44 }},
          font: {{ family: FONT, color: "#57534E", size: 12 }},
          xaxis: {{ title: "占比 (%)", showgrid: true, gridcolor: "#EFE9DF", zeroline: false, range: [0, 86] }},
          yaxis: {{ showgrid: false, tickfont: {{ size: 13, color: "#1C1917" }} }},
          legend: {{ orientation: "h", x: 0, y: 1.08, font: {{ size: 12 }} }},
          annotations: annos,
          hoverlabel: HOVER
        }}, {{ displayModeBar: false, responsive: true }});
      }} else if (mode === "yearly") {{
        const yrs = DATA.yearly.years;
        const lastY = yrs[yrs.length - 1];
        const lastV = DATA.yearly.viol_mean[yrs.length - 1];
        const lastE = DATA.yearly.ev_mean[yrs.length - 1];
        const traces = [
          {{
            name: "违规记录级",
            x: yrs, y: DATA.yearly.viol_mean, customdata: DATA.yearly.viol_n,
            mode: "lines+markers",
            line: {{ color: "#C2410C", width: 3, shape: "spline" }},
            marker: {{ size: 7, color: "#C2410C", line: {{ color: "#FFFBEB", width: 2 }} }},
            hovertemplate: "<b>%{{x}}年</b> · 违规记录级<br>均分 <b>%{{y:.2f}}</b>（%{{customdata:,}} 条）<extra></extra>"
          }},
          {{
            name: "检查事件级",
            x: yrs, y: DATA.yearly.ev_mean, customdata: DATA.yearly.ev_n,
            mode: "lines+markers",
            fill: "tonexty",
            fillcolor: "rgba(194, 65, 12, 0.08)",
            line: {{ color: "#0F766E", width: 3, shape: "spline" }},
            marker: {{ size: 7, color: "#0F766E", line: {{ color: "#FFFBEB", width: 2 }} }},
            hovertemplate: "<b>%{{x}}年</b> · 检查事件级<br>均分 <b>%{{y:.2f}}</b>（%{{customdata:,}} 次）<extra></extra>"
          }}
        ];
        Plotly.newPlot("chart", traces, {{
          paper_bgcolor: "rgba(0,0,0,0)",
          plot_bgcolor: "rgba(0,0,0,0)",
          margin: {{ l: 52, r: 96, t: 24, b: 44 }},
          font: {{ family: FONT, color: "#57534E", size: 12 }},
          xaxis: {{ dtick: 1, showgrid: false, range: [2015.7, 2023.4] }},
          yaxis: {{ title: "平均扣分", showgrid: true, gridcolor: "#EFE9DF", zeroline: false, rangemode: "tozero" }},
          showlegend: false,
          annotations: [
            {{ x: lastY + 0.12, y: lastV, xanchor: "left", showarrow: false, text: "<b>违规级 " + lastV.toFixed(1) + "</b>", font: {{ size: 12, color: "#C2410C" }} }},
            {{ x: lastY + 0.12, y: lastE, xanchor: "left", showarrow: false, text: "<b>事件级 " + lastE.toFixed(1) + "</b>", font: {{ size: 12, color: "#0F766E" }} }}
          ],
          hoverlabel: HOVER
        }}, {{ displayModeBar: false, responsive: true }});
      }} else {{
        const traces = [{{
          x: DATA.buckets.labels,
          y: DATA.buckets.counts,
          customdata: DATA.buckets.pcts,
          type: "bar",
          width: 0.52,
          marker: {{
            color: ["#0F766E", "#14B8A6", "#D97706", "#EA580C", "#DC2626", "#BE123C", "#9F1239", "#881337"],
            opacity: 0.88
          }},
          text: DATA.buckets.pcts.map(p => p + "%"),
          textposition: "outside",
          textfont: {{ size: 11.5, color: "#57534E" }},
          hovertemplate: "<b>单次 %{{x}}</b><br>%{{y:,}} 次检查（%{{customdata}}%）<extra></extra>"
        }}];
        Plotly.newPlot("chart", traces, {{
          paper_bgcolor: "rgba(0,0,0,0)",
          plot_bgcolor: "rgba(0,0,0,0)",
          margin: {{ l: 58, r: 20, t: 26, b: 44 }},
          font: {{ family: FONT, color: "#57534E", size: 12 }},
          xaxis: {{ showgrid: false, tickfont: {{ size: 12.5, color: "#1C1917" }} }},
          yaxis: {{ title: "检查次数", showgrid: true, gridcolor: "#EFE9DF", zeroline: false, range: [0, Math.max(...DATA.buckets.counts) * 1.16] }},
          hoverlabel: HOVER
        }}, {{ displayModeBar: false, responsive: true }});
      }}
    }}

    document.querySelectorAll(".tab").forEach(btn => {{
      btn.addEventListener("click", () => {{
        document.querySelectorAll(".tab").forEach(b => b.classList.remove("active"));
        btn.classList.add("active");
        render(btn.dataset.mode);
      }});
    }});
    render("grades");
  </script>
</body>
</html>
"""
    with open(OUT_FILE, "w", encoding="utf-8") as f:
        f.write(html)
    print("Generated:", OUT_FILE)


if __name__ == "__main__":
    main()
