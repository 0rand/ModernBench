import json
import os
import webbrowser
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse
from storage import get_conn, get_all_runs, get_reports, init_db

PORT = 8866
HOST = "0.0.0.0"


CSS = """
:root {
    --bg: #0d1117;
    --surface: #161b22;
    --border: #30363d;
    --text: #e6edf3;
    --text-dim: #8b949e;
    --green: #3fb950;
    --red: #f85149;
    --orange: #d29922;
    --blue: #58a6ff;
    --purple: #bc8cff;
    --cyan: #39d2c0;
    --pink: #f778ba;
}
* { margin:0; padding:0; box-sizing:border-box; }
body {
    font-family: -apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,Oxygen,Ubuntu,sans-serif;
    background: var(--bg);
    color: var(--text);
    line-height: 1.5;
}
.header {
    border-bottom: 1px solid var(--border);
    padding: 20px 32px;
    background: var(--surface);
}
.header h1 {
    font-size: 24px;
    font-weight: 600;
    background: linear-gradient(135deg, var(--blue), var(--purple));
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
}
.header p { color: var(--text-dim); margin-top: 4px; }
.container { max-width: 1500px; margin: 0 auto; padding: 24px 32px; }
.stats-grid { display: grid; grid-template-columns: repeat(auto-fit, minmax(180px, 1fr)); gap: 16px; margin-bottom: 32px; }
.stat-card {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 16px;
}
.stat-card .label { font-size: 12px; text-transform: uppercase; letter-spacing: .5px; color: var(--text-dim); }
.stat-card .value { font-size: 28px; font-weight: 700; margin-top: 4px; }
.stat-card .value.green { color: var(--green); }
.stat-card .value.red { color: var(--red); }
.stat-card .value.blue { color: var(--blue); }
.stat-card .value.orange { color: var(--orange); }
.stat-card .value.purple { color: var(--purple); }
.stat-card .value.cyan { color: var(--cyan); }
.section { margin-bottom: 32px; }
.section h2 {
    font-size: 18px;
    font-weight: 600;
    margin-bottom: 16px;
    padding-bottom: 8px;
    border-bottom: 1px solid var(--border);
}
.table-wrap {
    overflow-x: auto;
    border: 1px solid var(--border);
    border-radius: 8px;
}
table { width:100%; border-collapse: collapse; min-width: 900px; }
th, td { padding: 10px 14px; text-align: left; border-bottom: 1px solid var(--border); font-size: 13px; }
th { background: var(--surface); font-weight: 600; color: var(--text-dim); text-transform: uppercase; font-size: 11px; letter-spacing: .5px; }
tr:hover { background: rgba(88,166,255,0.04); }
tr.model-group { background: rgba(88,166,255,0.08); }
tr.model-group td { font-weight: 600; color: var(--blue); padding-top: 14px; padding-bottom: 14px; border-top: 2px solid var(--border); }
.status-badge {
    display: inline-block;
    padding: 2px 8px;
    border-radius: 12px;
    font-size: 11px;
    font-weight: 600;
}
.status-badge.ok { background: rgba(63,185,80,0.15); color: var(--green); }
.status-badge.fail { background: rgba(248,81,73,0.15); color: var(--red); }
.status-badge.timeout { background: rgba(210,153,34,0.15); color: var(--orange); }
.score-bar {
    display: inline-block;
    height: 6px;
    border-radius: 3px;
    background: var(--border);
    position: relative;
    width: 60px;
    vertical-align: middle;
    margin-right: 6px;
}
.score-bar-fill {
    height: 100%;
    border-radius: 3px;
    transition: width .3s;
}
.dim-dots { display: flex; gap: 3px; }
.dim-dot {
    width: 10px; height: 10px; border-radius: 2px;
}
.chart-row {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 16px;
    margin-bottom: 16px;
}
.chart-box {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 8px;
    padding: 16px;
}
.chart-box h3 { font-size: 14px; font-weight: 600; margin-bottom: 12px; color: var(--text-dim); }
.modal-overlay {
    display: none;
    position: fixed;
    inset: 0;
    background: rgba(0,0,0,0.7);
    z-index: 100;
    align-items: center;
    justify-content: center;
}
.modal-overlay.open { display: flex; }
.modal {
    background: var(--surface);
    border: 1px solid var(--border);
    border-radius: 12px;
    max-width: 800px;
    width: 90%;
    max-height: 80vh;
    overflow-y: auto;
    padding: 24px;
}
.modal h3 { margin-bottom: 12px; }
.modal pre {
    background: #0d1117;
    padding: 12px;
    border-radius: 6px;
    font-size: 12px;
    overflow-x: auto;
    white-space: pre-wrap;
    word-break: break-all;
}
.modal-close {
    float: right;
    background: none;
    border: none;
    color: var(--text-dim);
    font-size: 20px;
    cursor: pointer;
}
.modal-close:hover { color: var(--text); }
.feedback-text { font-size: 13px; line-height: 1.6; color: var(--text-dim); margin-bottom: 8px; }
.empty-state {
    text-align: center;
    padding: 48px;
    color: var(--text-dim);
}
.empty-state h3 { font-size: 18px; margin-bottom: 8px; }
@media (max-width: 768px) {
    .chart-row { grid-template-columns: 1fr; }
    .container { padding: 16px; }
}
.model-filter {
    display: flex; gap: 8px; flex-wrap: wrap; margin-bottom: 16px;
}
.model-btn {
    padding: 6px 14px; border: 1px solid var(--border); border-radius: 20px;
    background: transparent; color: var(--text-dim); cursor: pointer; font-size: 12px;
}
.model-btn.active { background: var(--blue); color: #fff; border-color: var(--blue); }
.model-btn:hover { border-color: var(--blue); color: var(--text); }
"""


def build_dashboard_html():
    conn = get_conn()
    init_db()
    runs = get_all_runs(conn)
    reports_list = get_reports(conn)

    runs_data = [
        {
            "id": r["id"],
            "question_id": r["question_id"],
            "category": r["category"],
            "question": r["question"],
            "model": r["model"],
            "run_group": r["run_group"] if "run_group" in r.keys() else "",
            "mode": dict(r).get("mode"),
            "duration_ms": r["duration_ms"],
            "status": r["status"],
            "score": r["score"],
            "premise_handling": r["premise_handling"],
            "reasoning_quality": r["reasoning_quality"],
            "calibration": r["calibration"],
            "usefulness": r["usefulness"],
            "total_input_tokens": r["total_input_tokens"],
            "total_output_tokens": r["total_output_tokens"],
            "prefill_speed_tps": r["prefill_speed_tps"] if dict(r).get("mode") != "opencode" else None,
            "decode_speed_tps": r["decode_speed_tps"] if dict(r).get("mode") != "opencode" else None,
            "ttft_ms": r["ttft_ms"] if dict(r).get("mode") != "opencode" else None,
            "inter_token_delay_ms": r["inter_token_delay_ms"] if dict(r).get("mode") != "opencode" else None,
            "grader_note": r["grader_note"],
            "error": r["error"],
            "output_text": r["output_text"] if "output_text" in r.keys() else "",
        }
        for r in runs
    ]

    reports_data = [
        {
            "id": r["id"],
            "name": r["benchmark_name"],
            "model": r["model"],
            "total": r["total_questions"],
            "completed": r["completed"],
            "failed": r["failed"],
            "avg_score": r["avg_score"],
            "duration_ms": r["total_duration_ms"],
            "created_at": r["created_at"],
        }
        for r in reports_list
    ]

    return _render_html(runs_data, reports_data)


def _sanitize_script(s):
    return s.replace("</script>", "<\\/script>").replace("</Script>", "<\\/Script>")

def _render_html(runs, reports):
    r_json = _sanitize_script(json.dumps(runs))
    rep_json = _sanitize_script(json.dumps(reports))
    models = sorted(set(r["model"] for r in runs if r.get("model"))) if runs else []
    models_json = _sanitize_script(json.dumps(models))
    groups = sorted(set(r["run_group"] for r in runs if r.get("run_group")), reverse=True) if runs else []
    groups_json = _sanitize_script(json.dumps(groups))

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>ModernBench Dashboard</title>
<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.7/dist/chart.umd.min.js"></script>
<style>{CSS}</style>
</head>
<body>
<div class="header">
    <h1>ModernBench Dashboard</h1>
    <p>LLM Benchmark Results · <span id="run-count">{len(runs)}</span> runs · <span id="model-count">{len(models)}</span> models · <span id="group-count">{len(groups)}</span> sessions</p>
    <p style="font-size:12px;color:#8b949e" id="active-session-label"></p>
</div>
<div class="container">
    <div class="stats-grid" id="stats-grid"></div>

    <div class="section" id="model-filter-section" style="display:{'block' if models else 'none'}">
        <h2>Model</h2>
        <div class="model-filter" id="modelFilter"></div>
    </div>

    <div class="section">
        <h2>Session</h2>
        <div class="model-filter" id="runGroupFilter"></div>
    </div>

    <div class="section">
        <h2>Performance Overview</h2>
        <div class="chart-row">
            <div class="chart-box"><h3>Overall Scores</h3><canvas id="scoresChart"></canvas></div>
            <div class="chart-box"><h3>Latency (s)</h3><canvas id="durationChart"></canvas></div>
        </div>
        <div class="chart-row">
            <div class="chart-box"><h3>Dimension Breakdown</h3><canvas id="dimsChart"></canvas></div>
            <div class="chart-box"><h3>Speed Metrics</h3><canvas id="speedChart"></canvas></div>
        </div>
    </div>

    <div class="section" id="model-summary-section" style="display:{'block' if models else 'none'}">
        <h2>Model Comparison</h2>
        <div class="table-wrap" id="model-summary-table"></div>
    </div>

    <div class="section">
        <h2>Run Details</h2>
        <div class="table-wrap" id="results-table"></div>
    </div>
</div>
<div class="modal-overlay" id="detailModal" onclick="if(event.target===this)closeModal()">
    <div class="modal" id="modalContent"></div>
</div>
<script>
const runs = {r_json};
const reports = {rep_json};
const allModels = {models_json};
const allGroups = {groups_json};
const COLORS = {{ green: '#3fb950', red: '#f85149', blue: '#58a6ff', orange: '#d29922', purple: '#bc8cff', cyan: '#39d2c0', pink: '#f778ba' }};

let activeModel = 'all';
let activeRunGroup = 'all';
let chartInstances = {{}};

function getGroupsForModel(model) {{
    const groups = [];
    const seen = new Set();
    for (const r of runs) {{
        if (model !== 'all' && r.model !== model) continue;
        const g = r.run_group || '';
        if (g && !seen.has(g)) {{ seen.add(g); groups.push(g); }}
    }}
    return groups;
}}

function filterRuns() {{
    let filtered = runs;
    if (activeRunGroup !== 'all') {{
        filtered = filtered.filter(r => r.run_group === activeRunGroup);
    }}
    if (activeModel !== 'all') {{
        filtered = filtered.filter(r => r.model === activeModel);
    }}
    return filtered;
}}

function renderModelFilter() {{
    const el = document.getElementById('modelFilter');
    let html = '<label>Model: <select onchange="changeModel(this.value)" style="background:#1a1a2e;color:#ccc;border:1px solid #333;padding:6px 12px;border-radius:6px">';
    html += '<option value="all"' + (activeModel==='all'?' selected':'') + '>All models</option>';
    for (const m of allModels) {{
        html += '<option value="' + m + '"' + (activeModel===m?' selected':'') + '>' + m + '</option>';
    }}
    html += '</select></label>';
    el.innerHTML = html;
}}

function renderRunGroupFilter() {{
    const el = document.getElementById('runGroupFilter');
    const groups = getGroupsForModel(activeModel);
    if (groups.length === 0) {{ el.innerHTML = '<em>No sessions</em>'; return; }}
    if (groups.length === 1) {{ el.innerHTML = '<strong>Session:</strong> ' + groups[0]; return; }}
    let html = '<label>Session: <select onchange="changeRunGroup(this.value)" style="background:#1a1a2e;color:#ccc;border:1px solid #333;padding:6px 12px;border-radius:6px">';
    html += '<option value="all"' + (activeRunGroup==='all'?' selected':'') + '>All sessions (' + groups.length + ')</option>';
    for (const g of groups) {{
        html += '<option value="' + g + '"' + (activeRunGroup===g?' selected':'') + '>' + g + '</option>';
    }}
    html += '</select></label>';
    el.innerHTML = html;
}}

function changeModel(model) {{
    activeModel = model;
    const available = getGroupsForModel(model);
    if (activeRunGroup !== 'all' && !available.includes(activeRunGroup)) {{
        activeRunGroup = 'all';
    }}
    renderAll();
}}

function changeRunGroup(group) {{
    activeRunGroup = group;
    renderAll();
}}

function renderModelFilter() {{
    const el = document.getElementById('modelFilter');
    let html = '<label>Model: <select onchange="changeModel(this.value)" style="background:#1a1a2e;color:#ccc;border:1px solid #333;padding:6px 12px;border-radius:6px">';
    html += '<option value="all"' + (activeModel==='all'?' selected':'') + '>All models</option>';
    for (const m of allModels) {{
        html += '<option value="' + m + '"' + (activeModel===m?' selected':'') + '>' + m + '</option>';
    }}
    html += '</select></label>';
    el.innerHTML = html;
}}

function renderStats() {{
    const filtered = filterRuns();
    const completed = filtered.filter(r => r.status === 'completed').length;
    const failed = filtered.filter(r => r.status !== 'completed').length;
    const scores = filtered.filter(r => r.score !== null).map(r => r.score);
    const avgScore = scores.length ? (scores.reduce((a,b)=>a+b,0)/scores.length).toFixed(1) : 'N/A';
    const totalTime = (filtered.reduce((a,r)=>a+(r.duration_ms||0),0)/1000).toFixed(1);
    const totalOut = filtered.reduce((a,r)=>a+(r.total_output_tokens||0),0);
    const speedRuns = filtered.filter(r => r.mode !== 'opencode');
    const avgDecode = speedRuns.filter(r=>r.decode_speed_tps).reduce((a,r)=>a+r.decode_speed_tps,0) / Math.max(1, speedRuns.filter(r=>r.decode_speed_tps).length);

    document.getElementById('stats-grid').innerHTML = `
        <div class="stat-card"><div class="label">Completed</div><div class="value green">${{completed}}</div></div>
        <div class="stat-card"><div class="label">Failed</div><div class="value red">${{failed}}</div></div>
        <div class="stat-card"><div class="label">Avg Score</div><div class="value blue">${{avgScore}}</div></div>
        <div class="stat-card"><div class="label">Total Time</div><div class="value orange">${{totalTime}}s</div></div>
        <div class="stat-card"><div class="label">Output Tokens</div><div class="value purple">${{totalOut.toLocaleString()}}</div></div>
        <div class="stat-card"><div class="label">Avg Decode</div><div class="value cyan">${{avgDecode.toFixed(1)}} t/s</div></div>
    `;
    const label = document.getElementById('active-session-label');
    if (activeRunGroup !== 'all') {{
        label.textContent = 'Session: ' + activeRunGroup;
    }} else if (getGroupsForModel(activeModel).length) {{
        label.textContent = getGroupsForModel(activeModel).length + ' session(s) — pick one above';
    }} else {{
        label.textContent = '';
    }}
}}

function destroyCharts() {{
    for (const key in chartInstances) {{
        if (chartInstances[key]) chartInstances[key].destroy();
    }}
    chartInstances = {{}};
}}

function renderCharts() {{
    destroyCharts();
    const filtered = filterRuns();
    if (!filtered.length) return;

    const labels = filtered.map(r => r.question_id || '#' + r.id);
    const scores = filtered.map(r => r.score ?? 0);
    const durations = filtered.map(r => (r.duration_ms||0)/1000);
    const pHandling = filtered.map(r => r.premise_handling || 0);
    const rQuality = filtered.map(r => r.reasoning_quality || 0);
    const calib = filtered.map(r => r.calibration || 0);
    const useful = filtered.map(r => r.usefulness || 0);
    const speedRuns = filtered.filter(r => r.mode !== 'opencode');
    const prefill = speedRuns.map(r => r.prefill_speed_tps||0);
    const decode = speedRuns.map(r => r.decode_speed_tps||0);

    const barColors = filtered.map(r => r.status === 'completed' ? COLORS.green : COLORS.red);

    chartInstances.scores = new Chart(document.getElementById('scoresChart'), {{
        type: 'bar',
        data: {{ labels, datasets: [{{ label: 'Score', data: scores, backgroundColor: barColors, borderRadius: 4 }}] }},
        options: {{ scales: {{ y: {{ beginAtZero: true, max: 100 }} }}, plugins: {{ legend: {{ display: false }} }} }}
    }});

    chartInstances.duration = new Chart(document.getElementById('durationChart'), {{
        type: 'bar',
        data: {{ labels, datasets: [{{ label: 'Latency (s)', data: durations, backgroundColor: COLORS.blue, borderRadius: 4 }}] }},
        options: {{ plugins: {{ legend: {{ display: false }} }} }}
    }});

    chartInstances.dims = new Chart(document.getElementById('dimsChart'), {{
        type: 'bar',
        data: {{ labels, datasets: [
            {{ label: 'Premise', data: pHandling, backgroundColor: COLORS.purple, borderRadius: 4 }},
            {{ label: 'Reasoning', data: rQuality, backgroundColor: COLORS.cyan, borderRadius: 4 }},
            {{ label: 'Calibration', data: calib, backgroundColor: COLORS.orange, borderRadius: 4 }},
            {{ label: 'Usefulness', data: useful, backgroundColor: COLORS.pink, borderRadius: 4 }},
        ]}},
        options: {{ scales: {{ x: {{ stacked: false }} }}, plugins: {{ legend: {{ position: 'bottom' }} }} }}
    }});

    chartInstances.speed = new Chart(document.getElementById('speedChart'), {{
        type: 'bar',
        data: {{ labels, datasets: [
            {{ label: 'Prefill (t/s)', data: prefill, backgroundColor: COLORS.green, borderRadius: 4 }},
            {{ label: 'Decode (t/s)', data: decode, backgroundColor: COLORS.blue, borderRadius: 4 }},
        ]}},
        options: {{ scales: {{ y: {{ beginAtZero: true }} }} }}
    }});
}}

function renderModelSummary() {{
    if (!allModels.length) return;
    const models = allModels.map(m => {{
        const mRuns = runs.filter(r => r.model === m);
        const scores = mRuns.filter(r => r.score !== null).map(r => r.score);
        const avgScore = scores.length ? (scores.reduce((a,b)=>a+b,0)/scores.length).toFixed(1) : 'N/A';
        const avgP = mRuns.reduce((a,r)=>a+(r.premise_handling||0),0) / Math.max(1, mRuns.length);
        const avgR = mRuns.reduce((a,r)=>a+(r.reasoning_quality||0),0) / Math.max(1, mRuns.length);
        const avgC = mRuns.reduce((a,r)=>a+(r.calibration||0),0) / Math.max(1, mRuns.length);
        const avgU = mRuns.reduce((a,r)=>a+(r.usefulness||0),0) / Math.max(1, mRuns.length);
        const ocRuns = mRuns.filter(r => r.mode !== 'opencode');
        const avgDecode = ocRuns.filter(r=>r.decode_speed_tps).reduce((a,r)=>a+r.decode_speed_tps,0) / Math.max(1, ocRuns.filter(r=>r.decode_speed_tps).length);
        const totalTime = mRuns.reduce((a,r)=>a+(r.duration_ms||0),0) / 1000;
        const completed = mRuns.filter(r => r.status === 'completed').length;
        return {{ m, avgScore, avgP, avgR, avgC, avgU, avgDecode, totalTime, completed, total: mRuns.length }};
    }});

    let html = '<table><thead><tr><th>Model</th><th>Avg Score</th><th>Premise</th><th>Reasoning</th><th>Calibration</th><th>Usefulness</th><th>Decode</th><th>Time</th><th>Done</th></tr></thead><tbody>';
    models.sort((a,b) => parseFloat(b.avgScore) - parseFloat(a.avgScore));
    for (const m of models) {{
        const scoreColor = parseFloat(m.avgScore) >= 80 ? COLORS.green : parseFloat(m.avgScore) >= 60 ? COLORS.orange : COLORS.red;
        html += `<tr>
            <td><strong>${{esc(m.m)}}</strong></td>
            <td><span style="color:${{scoreColor}};font-weight:600">${{m.avgScore}}</span></td>
            <td>${{m.avgP.toFixed(1)}}</td>
            <td>${{m.avgR.toFixed(1)}}</td>
            <td>${{m.avgC.toFixed(1)}}</td>
            <td>${{m.avgU.toFixed(1)}}</td>
            <td>${{m.avgDecode.toFixed(1)}} t/s</td>
            <td>${{m.totalTime.toFixed(0)}}s</td>
            <td>${{m.completed}}/${{m.total}}</td>
        </tr>`;
    }}
    html += '</tbody></table>';
    document.getElementById('model-summary-table').innerHTML = html;
}}

function renderTable() {{
    const filtered = filterRuns();
    if (!filtered.length) {{
        document.getElementById('results-table').innerHTML = '<div class="empty-state"><h3>No runs yet</h3><p>Run a benchmark to see results.</p></div>';
        return;
    }}

    let html = '<table><thead><tr><th>ID</th><th>Question</th><th>Category</th><th>Score</th><th>Dims</th><th>Time</th><th>TTFT</th><th>Prefill</th><th>Decode</th><th>Tokens</th><th>Actions</th></tr></thead><tbody>';
    for (const r of filtered) {{
        const statusClass = r.status === 'completed' ? 'ok' : r.status === 'timeout' ? 'timeout' : 'fail';
        const scoreWidth = r.score !== null ? r.score : 0;
        const scoreColor = r.score >= 80 ? COLORS.green : r.score >= 50 ? COLORS.orange : COLORS.red;
        const dur = ((r.duration_ms||0)/1000).toFixed(1);
        const ttft = r.ttft_ms ? r.ttft_ms.toFixed(0) + 'ms' : '-';
        const pSpeed = r.prefill_speed_tps ? r.prefill_speed_tps.toFixed(1) + ' t/s' : '-';
        const dSpeed = r.decode_speed_tps ? r.decode_speed_tps.toFixed(1) + ' t/s' : '-';
        const tokens = (r.total_input_tokens||0) + '/' + (r.total_output_tokens||0);
        const dimPct = (p,r,c,u) => {{
            const m = 110;
            const bar = (v,co,la) => {{
                const w = Math.round((v||0)/m*100);
                return '<div class="dim-dot" style="background:'+co+';opacity:'+(w/100)+';width:'+Math.max(w,4)+'px" title="'+la+': '+v+'"></div>';
            }};
            return '<div class="dim-dots">'
                + bar(p,'var(--green)','Premise')
                + bar(r,'var(--cyan)','Reasoning')
                + bar(c,'var(--orange)','Calibration')
                + bar(u,'var(--pink)','Usefulness')
            + '</div>';
        }};
        html += `<tr>
            <td>${{esc(r.question_id || r.id)}}</td>
            <td style="max-width:150px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${{esc((r.question||'').substring(0,50))}}</td>
            <td><span style="color:var(--text-dim);font-size:11px">${{esc(r.category||'')}}</span></td>
            <td>
                <div class="score-bar"><div class="score-bar-fill" style="width:${{scoreWidth}}%;background:${{scoreColor}}"></div></div>
                ${{r.score !== null ? r.score.toFixed(0) + '/100' : 'N/A'}}
            </td>
            <td>${{dimPct(r.premise_handling, r.reasoning_quality, r.calibration, r.usefulness)}}</td>
            <td>${{dur}}s</td>
            <td>${{ttft}}</td>
            <td>${{pSpeed}}</td>
            <td>${{dSpeed}}</td>
            <td style="font-size:11px;color:var(--text-dim)">${{tokens}}</td>
            <td><button onclick="showDetail(${{r.id}})" style="background:var(--blue);color:#fff;border:none;padding:4px 10px;border-radius:4px;cursor:pointer;font-size:12px">Details</button></td>
        </tr>`;
    }}
    html += '</tbody></table>';
    document.getElementById('results-table').innerHTML = html;
}}

function renderAll() {{
    if (!runs.length) {{
        document.getElementById('results-table').innerHTML = '<div class="empty-state"><h3>No runs yet</h3><p>Run a benchmark to see results.</p></div>';
        return;
    }}
    renderModelFilter();
    renderRunGroupFilter();
    renderStats();
    renderCharts();
    renderTable();
    renderModelSummary();
}}

function showDetail(id) {{
    const r = runs.find(x => x.id === id);
    if (!r) return;
    const dimColor = (v,m) => v >= m*0.8 ? 'var(--green)' : v >= m*0.5 ? 'var(--orange)' : 'var(--red)';
    document.getElementById('modalContent').innerHTML = `
        <button class="modal-close" onclick="closeModal()">&times;</button>
        <h3>${{esc(r.question_id || 'Run #' + id)}}</h3>
        <p style="color:var(--text-dim);margin-bottom:12px">${{esc(r.question||'')}}</p>
        <p style="color:var(--text-dim);margin-bottom:12px">Category: <strong>${{esc(r.category||'')}}</strong> | Model: <strong>${{esc(r.model||'')}}</strong></p>
        <div style="display:grid;grid-template-columns:1fr 1fr 1fr;gap:12px;margin-bottom:16px">
            <div class="stat-card"><div class="label">Score</div><div class="value" style="color:${{dimColor(r.score,100)}}">${{r.score !== null ? r.score.toFixed(0)+'/100' : 'N/A'}}</div></div>
            <div class="stat-card"><div class="label">Premise</div><div class="value" style="color:${{dimColor(r.premise_handling,30)}}">${{r.premise_handling}}/30</div></div>
            <div class="stat-card"><div class="label">Reasoning</div><div class="value" style="color:${{dimColor(r.reasoning_quality,30)}}">${{r.reasoning_quality}}/30</div></div>
            <div class="stat-card"><div class="label">Calibration</div><div class="value" style="color:${{dimColor(r.calibration,25)}}">${{r.calibration}}/25</div></div>
            <div class="stat-card"><div class="label">Usefulness</div><div class="value" style="color:${{dimColor(r.usefulness,25)}}">${{r.usefulness}}/25</div></div>
            <div class="stat-card"><div class="label">Duration</div><div class="value">${{((r.duration_ms||0)/1000).toFixed(1)}}s</div></div>
            <div class="stat-card"><div class="label">TTFT</div><div class="value">${{r.ttft_ms ? r.ttft_ms.toFixed(0)+'ms' : '-'}}</div></div>
            <div class="stat-card"><div class="label">Decode</div><div class="value">${{r.decode_speed_tps ? r.decode_speed_tps.toFixed(1)+' t/s' : '-'}}</div></div>
            <div class="stat-card"><div class="label">Inter-Token</div><div class="value">${{r.inter_token_delay_ms ? r.inter_token_delay_ms.toFixed(1)+'ms' : '-'}}</div></div>
        </div>
        <div style="margin-bottom:12px">
            <p><strong>Grader Note:</strong></p>
            <p class="feedback-text">${{esc(r.grader_note||'No note')}}</p>
        </div>
        <div style="margin-bottom:12px">
            <p><strong>Model Response:</strong></p>
            <textarea readonly style="width:100%;min-height:180px;background:#1a1a2e;color:#ccc;border:1px solid #333;border-radius:6px;padding:10px;font-family:monospace;font-size:13px;resize:vertical">${{esc(r.output_text||'No response captured')}}</textarea>
        </div>
        ${{r.error ? '<div style="margin-top:12px"><p><strong>Error:</strong></p><pre>'+esc(r.error)+'</pre></div>' : ''}}
    `;
    document.getElementById('detailModal').classList.add('open');
}}

function closeModal() {{
    document.getElementById('detailModal').classList.remove('open');
}}

function esc(s) {{ return (s || '').replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;'); }}

// Init
document.getElementById('run-count').textContent = runs.length;
if (allModels.length) {{
    document.getElementById('model-count').textContent = allModels.length;
    renderModelFilter();
}}
renderAll();
</script>
</body>
</html>"""


class DashboardHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path

        if path in ("/", "/dashboard"):
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            self.wfile.write(build_dashboard_html().encode("utf-8"))
        elif path == "/api/runs":
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            conn = get_conn()
            rows = get_all_runs(conn)
            # Strip speed telemetry for opencode runs (agentic wall-clock values are misleading)
            cleaned = []
            for r in rows:
                d = dict(r)
                if d.get("mode") == "opencode":
                    d["prefill_speed_tps"] = None
                    d["decode_speed_tps"] = None
                    d["ttft_ms"] = None
                    d["inter_token_delay_ms"] = None
                cleaned.append(d)
            self.wfile.write(json.dumps(cleaned, default=str).encode("utf-8"))
        elif path == "/api/reports":
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Access-Control-Allow-Origin", "*")
            self.end_headers()
            conn = get_conn()
            rows = get_reports(conn)
            self.wfile.write(json.dumps([dict(r) for r in rows], default=str).encode("utf-8"))
        else:
            self.send_response(404)
            self.end_headers()
            self.wfile.write(b"Not Found")

    def log_message(self, format, *args):
        pass


def start_dashboard(port=PORT, open_browser=True):
    server = HTTPServer((HOST, port), DashboardHandler)
    print(f"\n{'='*60}")
    print(f"  ModernBench Dashboard")
    print(f"  Running at http://{HOST}:{port}/dashboard")
    print(f"  API: http://{HOST}:{port}/api/runs")
    print(f"  Press Ctrl+C to stop")
    print(f"{'='*60}\n")

    if open_browser:
        webbrowser.open(f"http://{HOST}:{port}/dashboard")

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nDashboard stopped.")
        server.server_close()


if __name__ == "__main__":
    start_dashboard()
