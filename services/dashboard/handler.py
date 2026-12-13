"""Strata Live Control Plane & Muse-style Interactive Cloud Browser Viewer on API Gateway HTTP API."""

import base64
from decimal import Decimal
import json
import os
import time
from typing import Any
import boto3
from botocore.exceptions import ClientError

REGION = os.environ.get("AWS_REGION", "us-west-2")
TASKS_TABLE = os.environ.get("TASKS_TABLE", "strata-tasks")
SCHEDULES_TABLE = os.environ.get("SCHEDULES_TABLE", "strata-schedules")
KV_TABLE = os.environ.get("KV_TABLE", "strata-kv")
ARTIFACT_BUCKET = os.environ.get("ARTIFACT_BUCKET", "")

_ddb = None
_s3 = None


def _get_ddb():
    global _ddb
    if _ddb is None:
        _ddb = boto3.resource("dynamodb", region_name=REGION)
    return _ddb


def _get_s3():
    global _s3
    if _s3 is None:
        _s3 = boto3.client("s3", region_name=REGION)
    return _s3


def _clean(obj: Any) -> Any:
    if isinstance(obj, Decimal):
        return float(obj)
    if isinstance(obj, dict):
        return {k: _clean(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_clean(v) for v in obj]
    return obj


def _json_resp(status: int, body: dict[str, Any]) -> dict[str, Any]:
    return {
        "statusCode": status,
        "headers": {"Content-Type": "application/json", "Cache-Control": "no-store"},
        "body": json.dumps(_clean(body)),
    }


def _build_dashboard_data() -> dict[str, Any]:
    ddb = _get_ddb()
    tasks_raw = ddb.Table(TASKS_TABLE).scan().get("Items", [])
    schedules_raw = ddb.Table(SCHEDULES_TABLE).scan().get("Items", [])
    kv_raw = ddb.Table(KV_TABLE).scan().get("Items", [])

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


def _handle_live_state(task_id: str) -> dict[str, Any]:
    item = _get_ddb().Table(TASKS_TABLE).get_item(Key={"task_id": task_id}).get("Item")
    if not item:
        return _json_resp(404, {"error": "task_not_found"})
    return _json_resp(
        200,
        {
            "task_id": task_id,
            "status": item.get("status", "QUEUED"),
            "control_mode": item.get("control_mode", "AGENT"),
            "cancel_requested": bool(item.get("cancel_requested", False)),
            "prompt": str(item.get("prompt", "")),
            "live_url": str(item.get("live_url", "")),
            "live_step": str(item.get("live_step", "Waiting for sandbox...")),
            "live_log": item.get("live_log") or [],
            "live_frame_ts": item.get("live_frame_ts", 0),
            "live_has_frame": bool(item.get("live_has_frame", False)),
            "human_question": str(item.get("human_question", "")),
            "answer": str(item.get("answer", "")),
            "artifacts": item.get("artifacts") or [],
        },
    )


def _handle_live_frame(task_id: str) -> dict[str, Any]:
    if not ARTIFACT_BUCKET:
        return {"statusCode": 404, "headers": {"Content-Type": "text/plain"}, "body": "No bucket"}
    try:
        obj = _get_s3().get_object(Bucket=ARTIFACT_BUCKET, Key=f"live/{task_id}/frame.jpg")
        raw = obj["Body"].read()
    except ClientError:
        return {"statusCode": 404, "headers": {"Content-Type": "text/plain"}, "body": "No frame yet"}
    return {
        "statusCode": 200,
        "headers": {"Content-Type": "image/jpeg", "Cache-Control": "no-store"},
        "isBase64Encoded": True,
        "body": base64.b64encode(raw).decode("ascii"),
    }


def _handle_live_control(task_id: str, raw_body: str) -> dict[str, Any]:
    try:
        body = json.loads(raw_body or "{}")
    except json.JSONDecodeError:
        return _json_resp(400, {"error": "invalid_json"})

    mode = str(body.get("mode", "")).lower()
    tbl = _get_ddb().Table(TASKS_TABLE)

    if mode == "takeover":
        tbl.update_item(
            Key={"task_id": task_id},
            UpdateExpression="SET control_mode = :cm, #s = :s",
            ExpressionAttributeNames={"#s": "status"},
            ExpressionAttributeValues={":cm": "HUMAN", ":s": "WAITING_HUMAN"},
        )
        return _json_resp(200, {"ok": True, "control_mode": "HUMAN"})

    if mode == "resume":
        reply = str(body.get("reply", "")).strip()
        if reply:
            tbl.update_item(
                Key={"task_id": task_id},
                UpdateExpression="SET control_mode = :cm, human_reply = :r",
                ExpressionAttributeValues={":cm": "AGENT", ":r": reply},
            )
        else:
            tbl.update_item(
                Key={"task_id": task_id},
                UpdateExpression="SET control_mode = :cm",
                ExpressionAttributeValues={":cm": "AGENT"},
            )
        return _json_resp(200, {"ok": True, "control_mode": "AGENT"})

    if mode == "cancel":
        tbl.update_item(
            Key={"task_id": task_id},
            UpdateExpression="SET cancel_requested = :c",
            ExpressionAttributeValues={":c": True},
        )
        return _json_resp(200, {"ok": True, "cancel_requested": True})

    if mode == "action":
        action = str(body.get("action", "")).lower()
        if action not in {"click", "type", "press", "scroll", "goto", "back"}:
            return _json_resp(400, {"error": "invalid_action"})
        entry: dict[str, Any] = {"seq": int(time.time() * 1000), "action": action}
        for k in ("x", "y", "text", "key", "dy", "url"):
            if k in body:
                v = body[k]
                entry[k] = Decimal(str(v)) if isinstance(v, (int, float)) else str(v)
        tbl.update_item(
            Key={"task_id": task_id},
            UpdateExpression="SET control_mode = :cm, human_actions = list_append(if_not_exists(human_actions, :empty), :act)",
            ExpressionAttributeValues={":cm": "HUMAN", ":empty": [], ":act": [entry]},
        )
        return _json_resp(200, {"ok": True, "queued": entry["action"]})

    return _json_resp(400, {"error": "unknown_mode"})


_DASHBOARD_HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Strata — Control Plane</title>
<style>
  :root { --bg:#09090B; --card:#111114; --border:#232329; --text:#FAFAFA; --muted:#A1A1AA; --accent:#38bdf8; --green:#22c55e; --red:#ef4444; --amber:#f59e0b; }
  * { box-sizing:border-box; margin:0; padding:0; }
  body { font-family:Inter,system-ui,-apple-system,sans-serif; background:var(--bg); color:var(--text); padding:24px; line-height:1.5; }
  .wrap { max-width:1200px; margin:0 auto; }
  header { display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:12px; margin-bottom:24px; }
  .brand h1 { font-size:24px; font-weight:700; letter-spacing:-0.03em; }
  .brand p { color:var(--muted); font-size:13px; }
  .controls { display:flex; gap:10px; align-items:center; }
  button { background:#18181B; color:var(--text); border:1px solid var(--border); padding:8px 14px; border-radius:8px; cursor:pointer; font-size:13px; font-weight:600; }
  button:hover { border-color:#52525B; }
  .pill-live { font-size:12px; color:var(--green); background:rgba(34,197,94,.12); border:1px solid rgba(34,197,94,.3); padding:5px 10px; border-radius:999px; }
  .grid { display:grid; grid-template-columns:repeat(auto-fit,minmax(210px,1fr)); gap:14px; margin-bottom:24px; }
  .card { background:var(--card); border:1px solid var(--border); border-radius:12px; padding:18px; }
  .card .label { font-size:11px; color:var(--muted); text-transform:uppercase; letter-spacing:.07em; }
  .card .val { font-size:28px; font-weight:700; margin-top:6px; letter-spacing:-0.02em; }
  .card .sub { font-size:12px; color:var(--muted); margin-top:4px; }
  .section-title { font-size:14px; font-weight:600; margin:20px 0 10px; color:#E4E4E7; }
  .table-wrap { overflow-x:auto; background:var(--card); border:1px solid var(--border); border-radius:12px; }
  table { width:100%; border-collapse:collapse; font-size:13px; }
  th, td { text-align:left; padding:12px 14px; border-bottom:1px solid var(--border); vertical-align:top; }
  th { color:var(--muted); font-weight:600; font-size:11px; text-transform:uppercase; letter-spacing:.06em; background:#0D0D10; }
  tr:last-child td { border-bottom:none; }
  .status { display:inline-block; padding:2px 9px; border-radius:999px; font-size:11px; font-weight:700; }
  .DONE { background:rgba(34,197,94,.15); color:#4ade80; }
  .RUNNING, .QUEUED { background:rgba(56,189,248,.15); color:#38bdf8; }
  .WAITING_HUMAN { background:rgba(245,158,11,.18); color:#fbbf24; }
  .FAILED { background:rgba(239,68,68,.15); color:#f87171; }
  .art-link { display:inline-block; margin:2px 6px 2px 0; padding:3px 9px; border-radius:6px; background:#18181B; border:1px solid #27272A; color:#FAFAFA; text-decoration:none; font-size:12px; font-weight:600; }
  .art-link:hover { border-color:#71717A; }
  .live-btn { background:rgba(34,197,94,.15); border-color:rgba(34,197,94,.4); color:#4ade80; }
  .two-col { display:grid; grid-template-columns:repeat(auto-fit,minmax(320px,1fr)); gap:14px; margin-top:20px; }
  .mono { font-family:ui-monospace,SFMono-Regular,Menlo,monospace; font-size:12px; color:#D4D4D8; }
</style>
</head>
<body>
<div class="wrap">
  <header>
    <div class="brand">
      <h1>Strata Control Plane</h1>
      <p>Ephemeral AWS ECS Fargate · Step Functions · Playwright · Gemini 3.5 Flash-Lite ($0/hr idle)</p>
    </div>
    <div class="controls">
      <span class="pill-live" id="refreshBadge">Auto-refresh: 8s</span>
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
      <thead><tr><th>Status</th><th>Task ID</th><th>Prompt</th><th>Metrics</th><th>Live / Artifacts</th></tr></thead>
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
      const isActive = ['QUEUED','RUNNING','WAITING_HUMAN'].includes(t.status);
      const liveBtn = `<a class="art-link ${isActive ? 'live-btn' : ''}" href="/live/${encodeURIComponent(t.task_id)}">${isActive ? 'Watch Live' : 'Replay'}</a>`;
      const arts = (t.artifacts || []).map(a => {
        const label = a.type === 'site' ? 'Open Site' : (a.type === 'screenshot' ? 'Screenshot' : (a.name || 'File'));
        return `<a class="art-link" href="${esc(a.url)}" target="_blank" rel="noopener">${esc(label)}</a>`;
      }).join('');
      return `<tr>
        <td><span class="status ${esc(t.status)}">${esc(t.status)}</span></td>
        <td class="mono">${esc(t.task_id.slice(0, 14))}</td>
        <td>${esc(t.prompt)}</td>
        <td class="mono">${t.duration_s.toFixed(1)}s · ${t.tool_calls} tools<br>$${t.cost_usd.toFixed(5)}</td>
        <td>${liveBtn}${arts}</td>
      </tr>`;
    }).join('') || '<tr><td colspan="5">No tasks recorded yet.</td></tr>';

    document.getElementById('schedList').innerHTML = d.schedules.length
      ? d.schedules.map(x => `<div>[${esc(x.schedule_id)}] ${esc(x.time_pkt)} PKT — ${esc(x.prompt).slice(0, 80)}</div>`).join('')
      : '<span style="color:#71717A">No active schedules (create via /schedule HH:MM &lt;prompt&gt;)</span>';

    document.getElementById('kvList').innerHTML = d.kv.length
      ? d.kv.map(x => `<div>${esc(x.key)} = <b>${esc(x.value)}</b> <span style="color:#71717A">(${esc(x.updated_at)})</span></div>`).join('')
      : '<span style="color:#71717A">No KV keys saved yet.</span>';
  } catch (err) {
    document.getElementById('refreshBadge').textContent = 'Refresh error';
  }
}
loadData();
setInterval(loadData, 8000);
</script>
</body>
</html>
"""


def _render_live_html(task_id: str) -> str:
    safe_id = task_id.replace('"', "").replace("<", "").replace(">", "")
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Strata Live Browser — {safe_id[:8]}</title>
<style>
  :root {{ --bg:#09090B; --panel:#111114; --border:#232329; --text:#FAFAFA; --muted:#A1A1AA; --green:#22c55e; --amber:#f59e0b; --red:#ef4444; }}
  * {{ box-sizing:border-box; margin:0; padding:0; }}
  body {{ font-family:Inter,system-ui,-apple-system,sans-serif; background:var(--bg); color:var(--text); min-height:100vh; display:flex; flex-direction:column; }}
  .topbar {{ display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:10px; padding:14px 20px; border-bottom:1px solid var(--border); background:#0D0D10; }}
  .title-grp {{ display:flex; align-items:center; gap:12px; }}
  .title-grp a {{ color:var(--muted); text-decoration:none; font-size:13px; }}
  .title-grp h1 {{ font-size:16px; font-weight:700; letter-spacing:-0.02em; }}
  .badge {{ padding:3px 10px; border-radius:999px; font-size:11px; font-weight:700; font-family:ui-monospace,monospace; }}
  .b-AGENT {{ background:rgba(34,197,94,.15); color:#4ade80; border:1px solid rgba(34,197,94,.3); }}
  .b-HUMAN {{ background:rgba(245,158,11,.18); color:#fbbf24; border:1px solid rgba(245,158,11,.4); }}
  .b-DONE {{ background:#18181B; color:#A1A1AA; border:1px solid #27272A; }}
  .actions {{ display:flex; gap:8px; flex-wrap:wrap; }}
  button {{ background:#18181B; color:var(--text); border:1px solid var(--border); padding:7px 13px; border-radius:8px; cursor:pointer; font-size:12px; font-weight:600; }}
  button:hover {{ border-color:#71717A; }}
  .btn-takeover {{ background:#FAFAFA; color:#09090B; border-color:#FAFAFA; }}
  .btn-takeover:hover {{ background:#E4E4E7; }}
  .btn-resume {{ background:#16a34a; color:#fff; border-color:#16a34a; }}
  .btn-stop {{ background:rgba(239,68,68,.15); color:#f87171; border-color:rgba(239,68,68,.35); }}
  .question-bar {{ display:none; padding:14px 20px; background:rgba(245,158,11,.12); border-bottom:1px solid rgba(245,158,11,.35); gap:12px; align-items:center; flex-wrap:wrap; }}
  .question-bar.show {{ display:flex; }}
  .question-text {{ flex:1; font-size:13px; color:#FDE68A; }}
  .question-bar input {{ background:#09090B; color:#FAFAFA; border:1px solid #52525B; border-radius:8px; padding:8px 12px; min-width:240px; font-size:13px; }}
  .main {{ display:grid; grid-template-columns:1fr 330px; flex:1; min-height:0; }}
  @media (max-width:960px) {{ .main {{ grid-template-columns:1fr; }} }}
  .stage {{ padding:16px 20px; display:flex; flex-direction:column; gap:10px; }}
  .toolbar {{ display:flex; gap:8px; flex-wrap:wrap; align-items:center; }}
  .toolbar input {{ flex:1; min-width:160px; background:#111114; color:#FAFAFA; border:1px solid var(--border); border-radius:8px; padding:7px 11px; font-size:12px; font-family:ui-monospace,monospace; }}
  .viewport-box {{ position:relative; background:#000; border:1px solid var(--border); border-radius:10px; overflow:hidden; aspect-ratio:1280/900; display:flex; align-items:center; justify-content:center; }}
  .viewport-box.human-active {{ border-color:#f59e0b; cursor:crosshair; }}
  .viewport-box img {{ width:100%; height:100%; object-fit:contain; display:block; user-select:none; }}
  .empty-screen {{ color:var(--muted); font-size:13px; text-align:center; padding:24px; }}
  .click-dot {{ position:absolute; width:16px; height:16px; border-radius:50%; border:2px solid #f59e0b; background:rgba(245,158,11,.3); transform:translate(-50%,-50%); pointer-events:none; display:none; }}
  .sidebar {{ border-left:1px solid var(--border); background:var(--panel); padding:16px; display:flex; flex-direction:column; gap:14px; overflow-y:auto; }}
  .side-label {{ font-size:11px; text-transform:uppercase; letter-spacing:.07em; color:var(--muted); margin-bottom:6px; }}
  .prompt-box {{ font-size:13px; color:#E4E4E7; background:#09090B; border:1px solid var(--border); border-radius:8px; padding:10px; }}
  .log-box {{ font-family:ui-monospace,monospace; font-size:11.5px; color:#D4D4D8; background:#09090B; border:1px solid var(--border); border-radius:8px; padding:10px; max-height:360px; overflow-y:auto; display:flex; flex-direction:column; gap:6px; }}
  .hint {{ font-size:11.5px; color:var(--muted); }}
</style>
</head>
<body>
  <div class="topbar">
    <div class="title-grp">
      <a href="/dashboard">&larr; Dashboard</a>
      <h1>Live Browser · <span style="font-family:ui-monospace,monospace">{safe_id[:8]}</span></h1>
      <span class="badge b-AGENT" id="modeBadge">LOADING</span>
      <span class="badge b-DONE" id="statusBadge">-</span>
    </div>
    <div class="actions">
      <button class="btn-takeover" id="btnTakeover" onclick="setMode('takeover')">Take Over Browser</button>
      <button class="btn-resume" id="btnResume" onclick="setMode('resume')">Hand Back to Agent</button>
      <button class="btn-stop" id="btnStop" onclick="setMode('cancel')">Drop Task</button>
    </div>
  </div>

  <div class="question-bar" id="questionBar">
    <div class="question-text" id="questionText"></div>
    <input id="replyInput" placeholder="Type your decision / answer..." />
    <button class="btn-resume" onclick="sendReply()">Send Decision &amp; Resume</button>
  </div>

  <div class="main">
    <div class="stage">
      <div class="toolbar">
        <input id="urlInput" placeholder="https://... (navigate directly during takeover)" />
        <button onclick="sendAction({{action:'goto', url:document.getElementById('urlInput').value}})">Go</button>
        <button onclick="sendAction({{action:'back'}})">Back</button>
        <button onclick="sendAction({{action:'scroll', dy:-450}})">Scroll Up</button>
        <button onclick="sendAction({{action:'scroll', dy:450}})">Scroll Down</button>
      </div>
      <div class="toolbar">
        <input id="typeInput" placeholder="Type text into focused input (during takeover)..." />
        <button onclick="sendType()">Type</button>
        <button onclick="sendAction({{action:'press', key:'Enter'}})">Enter</button>
        <button onclick="sendAction({{action:'press', key:'Tab'}})">Tab</button>
        <button onclick="sendAction({{action:'press', key:'Backspace'}})">Backspace</button>
      </div>
      <div class="viewport-box" id="vpBox" onclick="onViewportClick(event)">
        <div class="empty-screen" id="emptyScreen">Waiting for Fargate Chromium sandbox to render its first frame...</div>
        <img id="screen" style="display:none" alt="Live cloud browser viewport" />
        <div class="click-dot" id="clickDot"></div>
      </div>
      <div class="hint" id="stepHint">Tip: Click <b>Take Over Browser</b> anytime to pause Strata and click/type directly inside the cloud browser (for logins, signups, CAPTCHAs, or choosing between options). Click <b>Hand Back to Agent</b> when done.</div>
    </div>

    <div class="sidebar">
      <div>
        <div class="side-label">Current Task</div>
        <div class="prompt-box" id="promptBox">Loading...</div>
      </div>
      <div>
        <div class="side-label">Live Action Stream</div>
        <div class="log-box" id="logBox">Waiting for agent steps...</div>
      </div>
      <div id="answerWrap" style="display:none">
        <div class="side-label">Final Result</div>
        <div class="prompt-box" id="answerBox"></div>
      </div>
    </div>
  </div>

<script>
const TASK_ID = "{safe_id}";
let controlMode = "AGENT";
let lastFrameTs = 0;

async function sendControl(payload) {{
  await fetch(`/api/live/${{TASK_ID}}/control`, {{
    method: 'POST',
    headers: {{'Content-Type': 'application/json'}},
    body: JSON.stringify(payload),
  }});
  await pollState();
}}

function setMode(mode) {{
  if (mode === 'cancel' && !confirm('Drop and stop this running task?')) return;
  sendControl({{mode}});
}}

function sendReply() {{
  const val = document.getElementById('replyInput').value.trim();
  if (!val) return;
  document.getElementById('replyInput').value = '';
  sendControl({{mode: 'resume', reply: val}});
}}

function sendAction(cmd) {{
  sendControl({{mode: 'action', ...cmd}});
}}

function sendType() {{
  const el = document.getElementById('typeInput');
  if (!el.value) return;
  const txt = el.value;
  el.value = '';
  sendAction({{action: 'type', text: txt}});
}}

function onViewportClick(ev) {{
  const img = document.getElementById('screen');
  if (img.style.display === 'none') return;
  const rect = img.getBoundingClientRect();
  const relX = (ev.clientX - rect.left) / rect.width;
  const relY = (ev.clientY - rect.top) / rect.height;
  if (relX < 0 || relX > 1 || relY < 0 || relY > 1) return;
  const x = Math.round(relX * 1280);
  const y = Math.round(relY * 900);

  const dot = document.getElementById('clickDot');
  dot.style.left = `${{ev.clientX - rect.left}}px`;
  dot.style.top = `${{ev.clientY - rect.top}}px`;
  dot.style.display = 'block';
  setTimeout(() => dot.style.display = 'none', 500);

  sendAction({{action: 'click', x, y}});
}}

async function pollState() {{
  try {{
    const r = await fetch(`/api/live/${{TASK_ID}}/state`);
    if (!r.ok) return;
    const d = await r.json();
    controlMode = d.control_mode || 'AGENT';

    const mb = document.getElementById('modeBadge');
    mb.textContent = controlMode === 'HUMAN' ? 'HUMAN TAKEOVER' : 'AGENT AUTOPILOT';
    mb.className = 'badge ' + (controlMode === 'HUMAN' ? 'b-HUMAN' : 'b-AGENT');
    document.getElementById('statusBadge').textContent = d.status;
    document.getElementById('vpBox').className = 'viewport-box' + (controlMode === 'HUMAN' ? ' human-active' : '');
    document.getElementById('promptBox').textContent = d.prompt || '-';
    if (d.live_url && document.activeElement !== document.getElementById('urlInput')) {{
      document.getElementById('urlInput').value = d.live_url;
    }}

    const qb = document.getElementById('questionBar');
    if (d.human_question) {{
      document.getElementById('questionText').textContent = 'Agent asks: ' + d.human_question;
      qb.classList.add('show');
    }} else {{
      qb.classList.remove('show');
    }}

    const lb = document.getElementById('logBox');
    lb.innerHTML = (d.live_log && d.live_log.length)
      ? d.live_log.map(line => `<div>${{line.replace(/</g,'&lt;')}}</div>`).join('')
      : `<div>${{(d.live_step || 'Waiting...').replace(/</g,'&lt;')}}</div>`;
    lb.scrollTop = lb.scrollHeight;

    if (d.answer) {{
      document.getElementById('answerWrap').style.display = 'block';
      const cleanAns = d.answer
        .replace(/https?:\/\/[^\s]*s3[^\s]*amazonaws\.com\/[^\s]+/g, '[Attachment saved in Telegram / Dashboard]')
        .replace(/\*\*/g, '');
      document.getElementById('answerBox').textContent = cleanAns;
    }}

    if (d.live_has_frame && d.live_frame_ts !== lastFrameTs) {{
      lastFrameTs = d.live_frame_ts;
      const nextImg = new Image();
      nextImg.onload = () => {{
        const screen = document.getElementById('screen');
        screen.src = nextImg.src;
        screen.style.display = 'block';
        document.getElementById('emptyScreen').style.display = 'none';
      }};
      nextImg.src = `/api/live/${{TASK_ID}}/frame?t=${{lastFrameTs}}`;
    }}
  }} catch (e) {{}}
}}

pollState();
setInterval(pollState, 900);
</script>
</body>
</html>"""


def lambda_handler(event: dict[str, Any], context: Any) -> dict[str, Any]:
    """Serve Strata Web Dashboard (/dashboard) and Live Browser Takeover Console (/live/{task_id})."""
    path = event.get("rawPath") or event.get("path") or "/dashboard"
    method = ((event.get("requestContext") or {}).get("http") or {}).get("method") or event.get("httpMethod") or "GET"
    params = event.get("pathParameters") or {}
    task_id = str(params.get("task_id") or "").strip()

    if path == "/api/dashboard":
        return _json_resp(200, _build_dashboard_data())

    if path.startswith("/api/live/") and task_id:
        if path.endswith("/state"):
            return _handle_live_state(task_id)
        if path.endswith("/frame"):
            return _handle_live_frame(task_id)
        if path.endswith("/control") and method.upper() == "POST":
            return _handle_live_control(task_id, event.get("body") or "{}")
        return _json_resp(404, {"error": "not_found"})

    if path.startswith("/live/") and task_id:
        return {
            "statusCode": 200,
            "headers": {"Content-Type": "text/html; charset=utf-8", "Cache-Control": "no-store"},
            "body": _render_live_html(task_id),
        }

    return {
        "statusCode": 200,
        "headers": {"Content-Type": "text/html; charset=utf-8", "Cache-Control": "no-store"},
        "body": _DASHBOARD_HTML,
    }
