"""Strata Live Web Dashboard (GET /dashboard & GET /api/dashboard) on API Gateway HTTP API."""

from decimal import Decimal
import json
import os
from typing import Any
import boto3

REGION = os.environ.get("AWS_REGION", "us-west-2")
TASKS_TABLE = os.environ.get("TASKS_TABLE", "strata-tasks")
SCHEDULES_TABLE = os.environ.get("SCHEDULES_TABLE", "strata-schedules")
KV_TABLE = os.environ.get("KV_TABLE", "strata-kv")

_ddb = None


def _get_ddb():
    global _ddb
    if _ddb is None:
        _ddb = boto3.resource("dynamodb", region_name=REGION)
    return _ddb


def _clean(obj: Any) -> Any:
    if isinstance(obj, Decimal):
        return float(obj)
    if isinstance(obj, dict):
        return {k: _clean(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_clean(v) for v in obj]
    return obj


def _build_dashboard_data() -> dict[str, Any]:
    ddb = _get_ddb()
    tasks_raw = ddb.Table(TASKS_TABLE).scan().get("Items", [])
    schedules_raw = ddb.Table(SCHEDULES_TABLE).scan().get("Items", [])
    kv_raw = ddb.Table(KV_TABLE).scan().get("Items", [])

    # Exclude internal daily counter rows
    tasks = [
        _clean(t)
        for t in tasks_raw
        if not str(t.get("task_id", "")).startswith("DAILY#")
    ]
    tasks.sort(key=lambda x: str(x.get("created_at", "")), reverse=True)

    done = [t for t in tasks if t.get("status") == "DONE"]
    failed = [t for t in tasks if t.get("status") == "FAILED"]
    finished = len(done) + len(failed)
    success_rate = round(100.0 * len(done) / finished, 1) if finished else 0.0

    durations = [
        float((t.get("metrics") or {}).get("duration_s", 0) or 0)
        for t in done
        if (t.get("metrics") or {}).get("duration_s")
    ]
    avg_duration = round(sum(durations) / len(durations), 1) if durations else 0.0
    total_cost = round(sum(float(t.get("estimated_cost_usd", 0) or 0) for t in tasks), 5)

    slim_tasks = []
    for t in tasks[:30]:
        m = t.get("metrics") or {}
        slim_tasks.append(
            {
                "task_id": t.get("task_id", ""),
                "status": t.get("status", ""),
                "created_at": t.get("created_at", ""),
                "prompt": str(t.get("prompt", ""))[:140],
                "duration_s": float(m.get("duration_s", 0) or 0),
                "tool_calls": int(m.get("tool_calls", 0) or 0),
                "total_tokens": int(m.get("total_tokens", 0) or 0),
                "cost_usd": float(t.get("estimated_cost_usd", 0) or 0),
                "artifacts": t.get("artifacts") or [],
            }
        )

    return {
        "summary": {
            "total_tasks": len(tasks),
            "done_tasks": len(done),
            "failed_tasks": len(failed),
            "success_rate": success_rate,
            "avg_duration_s": avg_duration,
            "total_cost_usd": total_cost,
            "active_schedules": len(schedules_raw),
            "kv_entries": len(kv_raw),
        },
        "tasks": slim_tasks,
        "schedules": [_clean(s) for s in schedules_raw],
        "kv": [_clean(k) for k in kv_raw],
    }


_DASHBOARD_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Strata — Autonomous Cloud Agent Dashboard</title>
<style>
  :root { --bg:#090d16; --card:#111827; --border:#1f2937; --text:#f3f4f6; --muted:#9ca3af; --accent:#38bdf8; --green:#22c55e; --red:#ef4444; --amber:#f59e0b; }
  * { box-sizing:border-box; margin:0; padding:0; }
  body { font-family:Inter,system-ui,-apple-system,sans-serif; background:var(--bg); color:var(--text); padding:24px; line-height:1.5; }
  .wrap { max-width:1200px; margin:0 auto; }
  header { display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:12px; margin-bottom:24px; }
  .brand h1 { font-size:24px; font-weight:700; letter-spacing:-0.02em; }
  .brand span { color:var(--accent); }
  .brand p { color:var(--muted); font-size:13px; }
  .controls { display:flex; gap:10px; align-items:center; }
  button { background:#1e293b; color:var(--text); border:1px solid var(--border); padding:8px 14px; border-radius:8px; cursor:pointer; font-size:13px; font-weight:600; }
  button:hover { border-color:var(--accent); }
  .pill-live { font-size:12px; color:var(--green); background:rgba(34,197,94,.12); border:1px solid rgba(34,197,94,.3); padding:5px 10px; border-radius:999px; }
  .grid { display:grid; grid-template-columns:repeat(auto-fit,minmax(210px,1fr)); gap:14px; margin-bottom:24px; }
  .card { background:var(--card); border:1px solid var(--border); border-radius:12px; padding:18px; }
  .card .label { font-size:12px; color:var(--muted); text-transform:uppercase; letter-spacing:.05em; }
  .card .val { font-size:28px; font-weight:700; margin-top:6px; }
  .card .sub { font-size:12px; color:var(--muted); margin-top:4px; }
  .section-title { font-size:15px; font-weight:600; margin:20px 0 10px; color:#e5e7eb; }
  .table-wrap { overflow-x:auto; background:var(--card); border:1px solid var(--border); border-radius:12px; }
  table { width:100%; border-collapse:collapse; font-size:13px; }
  th, td { text-align:left; padding:12px 14px; border-bottom:1px solid var(--border); vertical-align:top; }
  th { color:var(--muted); font-weight:600; font-size:11px; text-transform:uppercase; letter-spacing:.05em; background:#0d1320; }
  tr:last-child td { border-bottom:none; }
  .status { display:inline-block; padding:2px 9px; border-radius:999px; font-size:11px; font-weight:700; }
  .DONE { background:rgba(34,197,94,.15); color:#4ade80; }
  .RUNNING, .QUEUED { background:rgba(56,189,248,.15); color:#38bdf8; }
  .WAITING_HUMAN { background:rgba(245,158,11,.18); color:#fbbf24; }
  .FAILED { background:rgba(239,68,68,.15); color:#f87171; }
  .art-link { display:inline-block; margin:2px 6px 2px 0; padding:3px 8px; border-radius:6px; background:rgba(56,189,248,.12); color:var(--accent); text-decoration:none; font-size:12px; font-weight:600; }
  .art-link:hover { background:rgba(56,189,248,.24); }
  .two-col { display:grid; grid-template-columns:repeat(auto-fit,minmax(320px,1fr)); gap:14px; margin-top:20px; }
  .mono { font-family:ui-monospace,SFMono-Regular,Menlo,monospace; font-size:12px; color:#cbd5e1; }
</style>
</head>
<body>
<div class="wrap">
  <header>
    <div class="brand">
      <h1><span>Strata</span> Control Plane</h1>
      <p>Ephemeral AWS ECS Fargate + Step Functions + Gemini 3.5 Flash-Lite (us-west-2 · $0/hr idle)</p>
    </div>
    <div class="controls">
      <span class="pill-live" id="refreshBadge">Auto-refresh: 10s</span>
      <button onclick="loadData()">Refresh Now</button>
    </div>
  </header>

  <div class="grid">
    <div class="card"><div class="label">Total Tasks</div><div class="val" id="mTotal">-</div><div class="sub" id="mSplit">-</div></div>
    <div class="card"><div class="label">Success Rate</div><div class="val" id="mRate">-</div><div class="sub">Completed vs failed runs</div></div>
    <div class="card"><div class="label">Avg Agent Time</div><div class="val" id="mDur">-</div><div class="sub">Inside Fargate sandbox</div></div>
    <div class="card"><div class="label">Est. Fargate Cost</div><div class="val" id="mCost">-</div><div class="sub" id="mSched">-</div></div>
  </div>

  <div class="section-title">Recent Autonomous Tasks</div>
  <div class="table-wrap">
    <table>
      <thead><tr><th>Status</th><th>Task ID</th><th>Prompt</th><th>Metrics</th><th>Artifacts</th></tr></thead>
      <tbody id="tasksBody"><tr><td colspan="5" style="color:#9ca3af">Loading live DynamoDB telemetry...</td></tr></tbody>
    </table>
  </div>

  <div class="two-col">
    <div class="card">
      <div class="section-title" style="margin-top:0">EventBridge Schedules (Asia/Karachi)</div>
      <div id="schedList" class="mono">Loading...</div>
    </div>
    <div class="card">
      <div class="section-title" style="margin-top:0">Persistent KV Memory (strata-kv)</div>
      <div id="kvList" class="mono">Loading...</div>
    </div>
  </div>
</div>

<script>
function esc(s) {
  return String(s || '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
}
async function loadData() {
  try {
    const r = await fetch('/api/dashboard');
    const d = await r.json();
    const s = d.summary;
    document.getElementById('mTotal').textContent = s.total_tasks;
    document.getElementById('mSplit').textContent = `${s.done_tasks} done · ${s.failed_tasks} failed`;
    document.getElementById('mRate').textContent = `${s.success_rate}%`;
    document.getElementById('mDur').textContent = `${s.avg_duration_s}s`;
    document.getElementById('mCost').textContent = `$${s.total_cost_usd.toFixed(5)}`;
    document.getElementById('mSched').textContent = `${s.active_schedules} schedule(s) · ${s.kv_entries} KV key(s)`;

    const tbody = document.getElementById('tasksBody');
    tbody.innerHTML = d.tasks.map(t => {
      const arts = (t.artifacts || []).map(a => {
        const label = a.type === 'site' ? 'Open Site' : (a.type === 'screenshot' ? 'Screenshot' : (a.name || 'File'));
        return `<a class="art-link" href="${esc(a.url)}" target="_blank" rel="noopener">${esc(label)}</a>`;
      }).join('') || '<span style="color:#6b7280">-</span>';
      return `<tr>
        <td><span class="status ${esc(t.status)}">${esc(t.status)}</span></td>
        <td class="mono">${esc(t.task_id.slice(0, 14))}</td>
        <td>${esc(t.prompt)}</td>
        <td class="mono">${t.duration_s.toFixed(1)}s · ${t.tool_calls} tools<br>$${t.cost_usd.toFixed(5)}</td>
        <td>${arts}</td>
      </tr>`;
    }).join('') || '<tr><td colspan="5">No tasks recorded yet.</td></tr>';

    document.getElementById('schedList').innerHTML = d.schedules.length
      ? d.schedules.map(x => `<div>[${esc(x.schedule_id)}] ${esc(x.time_pkt)} PKT — ${esc(x.prompt).slice(0, 80)}</div>`).join('')
      : '<span style="color:#6b7280">No active schedules (create via /schedule HH:MM &lt;prompt&gt;)</span>';

    document.getElementById('kvList').innerHTML = d.kv.length
      ? d.kv.map(x => `<div>${esc(x.key)} = <b>${esc(x.value)}</b> <span style="color:#6b7280">(${esc(x.updated_at)})</span></div>`).join('')
      : '<span style="color:#6b7280">No KV keys saved yet.</span>';
  } catch (err) {
    document.getElementById('refreshBadge').textContent = 'Refresh error';
  }
}
loadData();
setInterval(loadData, 10000);
</script>
</body>
</html>
"""


def lambda_handler(event: dict[str, Any], context: Any) -> dict[str, Any]:
    """Serve the Strata Web Dashboard HTML or JSON telemetry API."""
    path = event.get("rawPath") or event.get("path") or "/dashboard"
    if path.startswith("/api/"):
        return {
            "statusCode": 200,
            "headers": {"Content-Type": "application/json", "Cache-Control": "no-store"},
            "body": json.dumps(_build_dashboard_data()),
        }
    return {
        "statusCode": 200,
        "headers": {"Content-Type": "text/html; charset=utf-8", "Cache-Control": "no-store"},
        "body": _DASHBOARD_HTML,
    }
