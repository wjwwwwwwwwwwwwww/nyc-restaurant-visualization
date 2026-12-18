# 6-4.py
import csv
import json
import os
from collections import Counter, defaultdict
from datetime import datetime

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
CSV_FILE = os.path.join(SCRIPT_DIR, "..", "data_source", "(cleaned)NYC_restaurant_insp_result.csv")
OUT_FILE = os.path.join(SCRIPT_DIR, "..", "page", "6-4.html")


def parse_dt(s):
    try:
        return datetime.strptime(s.strip(), "%m/%d/%Y")
    except Exception:
        return None


def main():
    rest_meta = {}
    rest_events = defaultdict(dict)

    with open(CSV_FILE, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            camis = (row.get("CAMIS") or "").strip()
            dt_str = (row.get("INSPECTION DATE") or "").strip()
            itype = (row.get("INSPECTION TYPE") or "").strip()
            dt = parse_dt(dt_str)
            if not camis or not dt:
                continue

            if camis not in rest_meta:
                rest_meta[camis] = {
                    "dba": (row.get("DBA") or "").strip() or camis,
                    "boro": (row.get("BORO") or "").strip(),
                    "cuisine": (row.get("CUISINE DESCRIPTION") or "").strip(),
                }

            ev_key = (dt_str, itype)
            if ev_key not in rest_events[camis]:
                score = None
                s_raw = (row.get("SCORE") or "").strip()
                if s_raw:
                    try:
                        score = float(s_raw)
                    except ValueError:
                        score = None
                rest_events[camis][ev_key] = {
                    "dt": dt,
                    "date": dt.strftime("%Y-%m-%d"),
                    "type": itype,
                    "grade": (row.get("GRADE") or "").strip().upper(),
                    "action": (row.get("ACTION") or "").strip(),
                    "score": score,
                    "viol_cnt": 0,
                }
            rest_events[camis][ev_key]["viol_cnt"] += 1

    closed_times_dist = Counter()
    total_rest = len(rest_events)
    ever_closed_rest = 0
    repeat_closed_rest = 0
    repeat_candidates = []

    for camis, ev_map in rest_events.items():
        evs = sorted(ev_map.values(), key=lambda x: x["dt"])
        closed_dates = set()
        for e in evs:
            if e["grade"] == "CLOSED" or "Closed by DOHMH" in e["action"]:
                closed_dates.add(e["date"])
        c_cnt = len(closed_dates)
        if c_cnt > 0:
            ever_closed_rest += 1
        if c_cnt >= 2:
            repeat_closed_rest += 1

        bucket = "0次" if c_cnt == 0 else ("1次" if c_cnt == 1 else ("2次" if c_cnt == 2 else "3次及以上"))
        closed_times_dist[bucket] += 1

        if c_cnt >= 2 and len(evs) >= 4:
            timeline = [
                {
                    "date": e["date"],
                    "score": e["score"] if e["score"] is not None else 0,
                    "grade": e["grade"] or "-",
                    "viol_cnt": e["viol_cnt"],
                    "is_closed": (e["grade"] == "CLOSED" or "Closed by DOHMH" in e["action"]),
                    "type": e["type"],
                }
                for e in evs
            ]
            repeat_candidates.append({
                "camis": camis,
                "label": f"{rest_meta[camis]['dba']} · {rest_meta[camis]['boro']}",
                "cuisine": rest_meta[camis]["cuisine"],
                "closed_cnt": c_cnt,
                "ev_cnt": len(evs),
                "max_score": max(e["score"] or 0 for e in evs),
                "timeline": timeline,
            })

    repeat_candidates.sort(key=lambda x: (-x["closed_cnt"], -x["ev_cnt"], -x["max_score"]))
    top_repeats = repeat_candidates[:12]

    buckets = ["0次", "1次", "2次", "3次及以上"]
    payload = {
        "kpi": {
            "total_rest": total_rest,
            "ever_closed": ever_closed_rest,
            "ever_closed_pct": round(ever_closed_rest / total_rest * 100, 1) if total_rest else 0,
            "repeat_closed": repeat_closed_rest,
            "repeat_of_closed_pct": round(repeat_closed_rest / ever_closed_rest * 100, 1) if ever_closed_rest else 0,
        },
        "dist": {
            "labels": buckets,
            "counts": [closed_times_dist[b] for b in buckets],
            "pcts": [round(closed_times_dist[b] / total_rest * 100, 2) for b in buckets],
        },
        "top_repeats": top_repeats,
    }

    html = f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>6-4 累犯餐厅与执法关停闭环</title>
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
      gap: 12px;
      margin-bottom: 12px;
      padding-bottom: 12px;
      border-bottom: 1px solid #EAE2D6;
    }}
    .metrics {{ display: flex; gap: 24px; flex-wrap: wrap; }}
    .m-item {{ display: flex; flex-direction: column; gap: 2px; }}
    .m-label {{ font-size: 11px; color: #78716C; }}
    .m-val {{ font-size: 19px; font-weight: 700; color: #1C1917; line-height: 1.15; }}
    .m-val small {{ font-size: 12px; font-weight: 500; color: #78716C; margin-left: 4px; }}
    .m-val.crimson {{ color: #BE123C; }}
    .right-ctrl {{ display: flex; flex-wrap: wrap; gap: 14px; align-items: center; }}
    select {{
      border: 1px solid #E5DDD0;
      border-radius: 999px;
      padding: 5px 12px;
      font-size: 12px;
      background: #FFFDF9;
      color: #1C1917;
      max-width: 270px;
      outline: none;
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
      left: 0; right: 0; bottom: -13px;
      height: 2px;
      background: #9A3412;
    }}
    #chart {{ width: 100%; height: 465px; }}
  </style>
</head>
<body>
  <div class="wrap">
    <div class="header-bar">
      <div class="metrics">
        <div class="m-item">
          <span class="m-label">全市餐厅</span>
          <span class="m-val">{payload['kpi']['total_rest']:,}<small>家</small></span>
        </div>
        <div class="m-item">
          <span class="m-label">曾被勒令关停</span>
          <span class="m-val">{payload['kpi']['ever_closed']:,}<small>{payload['kpi']['ever_closed_pct']}%</small></span>
        </div>
        <div class="m-item">
          <span class="m-label">多次关停累犯</span>
          <span class="m-val crimson">{payload['kpi']['repeat_closed']:,}<small>占关停店 {payload['kpi']['repeat_of_closed_pct']}%</small></span>
        </div>
      </div>
      <div class="right-ctrl">
        <select id="restSelect"></select>
        <div class="tabs">
          <button class="tab active" data-view="timeline">个案轨迹</button>
          <button class="tab" data-view="dist">关停频次分布</button>
        </div>
      </div>
    </div>
    <div id="chart"></div>
  </div>
  <script>
    const DATA = {json.dumps(payload, ensure_ascii=False)};
    const FONT = "-apple-system, PingFang SC, Noto Sans SC, sans-serif";
    const HOVER = {{ bgcolor: "#1C1917", bordercolor: "#1C1917", font: {{ color: "#FFFDF9", size: 12.5, family: FONT }} }};
    let view = "timeline";
    const sel = document.getElementById("restSelect");
    DATA.top_repeats.forEach((r, idx) => {{
      const opt = document.createElement("option");
      opt.value = idx;
      opt.textContent = `关停${{r.closed_cnt}}次 · ${{r.label}}`;
      sel.appendChild(opt);
    }});

    document.querySelectorAll(".tab").forEach(b => {{
      b.addEventListener("click", () => {{
        view = b.dataset.view;
        document.querySelectorAll(".tab").forEach(x => x.classList.toggle("active", x.dataset.view === view));
        sel.style.display = view === "timeline" ? "inline-block" : "none";
        render();
      }});
    }});
    sel.addEventListener("change", render);

    function render() {{
      if (view === "timeline") {{
        const item = DATA.top_repeats[Number(sel.value) || 0];
        const tl = item.timeline;
        const maxY = Math.max(42, ...tl.map(e => e.score)) * 1.14;
        const traceLine = {{
          x: tl.map(e => e.date),
          y: tl.map(e => e.score),
          mode: "lines+markers+text",
          text: tl.map(e => e.is_closed ? "Closed" : ""),
          textposition: "top center",
          textfont: {{ size: 11, color: "#BE123C", family: FONT }},
          line: {{ color: "#44403C", width: 2.5, shape: "spline" }},
          marker: {{
            size: tl.map(e => e.is_closed ? 13 : 9),
            symbol: tl.map(e => e.is_closed ? "diamond" : "circle"),
            color: tl.map(e => e.is_closed ? "#BE123C" : (e.grade === "A" ? "#0F766E" : "#D97706")),
            line: {{ color: "#FFFBEB", width: 2 }}
          }},
          customdata: tl.map(e => [e.grade, e.viol_cnt, e.type, e.is_closed ? "勒令关停" : "常规"]),
          hovertemplate:
            "<b>%{{x}}</b> · %{{customdata[3]}}<br>" +
            "扣分 <b>%{{y}}</b>（评级 %{{customdata[0]}} · %{{customdata[1]}} 条违规）<br>" +
            "%{{customdata[2]}}<extra></extra>"
        }};
        Plotly.newPlot("chart", [traceLine], {{
          paper_bgcolor: "rgba(0,0,0,0)",
          plot_bgcolor: "rgba(0,0,0,0)",
          margin: {{ l: 52, r: 24, t: 22, b: 44 }},
          font: {{ family: FONT, color: "#57534E", size: 12 }},
          xaxis: {{ showgrid: false }},
          yaxis: {{ title: "检查扣分", showgrid: true, gridcolor: "#EFE9DF", zeroline: false, range: [0, maxY] }},
          shapes: [
            {{ type: "line", x0: 0, x1: 1, xref: "paper", y0: 13, y1: 13, line: {{ color: "#0F766E", width: 1.2, dash: "dot" }} }},
            {{ type: "line", x0: 0, x1: 1, xref: "paper", y0: 27, y1: 27, line: {{ color: "#BE123C", width: 1.2, dash: "dot" }} }}
          ],
          annotations: [
            {{ x: 0.99, y: 13, xref: "paper", xanchor: "right", yanchor: "bottom", showarrow: false, text: "A 级线 (13)", font: {{ size: 11, color: "#0F766E" }} }},
            {{ x: 0.99, y: 27, xref: "paper", xanchor: "right", yanchor: "bottom", showarrow: false, text: "C 级线 (27)", font: {{ size: 11, color: "#BE123C" }} }}
          ],
          hoverlabel: HOVER
        }}, {{ displayModeBar: false, responsive: true }});
      }} else {{
        const labels = [...DATA.dist.labels].reverse();
        const counts = [...DATA.dist.counts].reverse();
        const pcts = [...DATA.dist.pcts].reverse();
        const trace = {{
          y: labels,
          x: counts,
          customdata: pcts,
          orientation: "h",
          type: "bar",
          width: 0.48,
          marker: {{ color: ["#9F1239", "#BE123C", "#D97706", "#0F766E"], opacity: 0.88 }},
          text: counts.map((c, i) => ` ${{c.toLocaleString()}} 家 (${{pcts[i]}}%)`),
          textposition: "outside",
          textfont: {{ size: 12, color: "#1C1917" }},
          hovertemplate: "<b>累计关停 %{{y}}</b><br>%{{x:,}} 家（%{{customdata:.2f}}%）<extra></extra>"
        }};
        Plotly.newPlot("chart", [trace], {{
          paper_bgcolor: "rgba(0,0,0,0)",
          plot_bgcolor: "rgba(0,0,0,0)",
          margin: {{ l: 74, r: 96, t: 20, b: 44 }},
          font: {{ family: FONT, color: "#57534E", size: 12 }},
          xaxis: {{ title: "餐厅数量 (家)", showgrid: true, gridcolor: "#EFE9DF", zeroline: false, range: [0, Math.max(...counts) * 1.22] }},
          yaxis: {{ showgrid: false, tickfont: {{ size: 13, color: "#1C1917" }} }},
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
