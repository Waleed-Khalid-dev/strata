"""Phase 1 Gate G2: Verify AgentCore Code Interpreter capabilities and cleanup."""

import json
import os
import boto3

CODE_INTERPRETER_ID = "aws.codeinterpreter.v1"


def call_tool(client, session_id: str, name: str, arguments: dict) -> list[dict]:
    resp = client.invoke_code_interpreter(
        codeInterpreterIdentifier=CODE_INTERPRETER_ID,
        sessionId=session_id,
        name=name,
        arguments=arguments,
    )
    events = []
    for event in resp.get("stream", []):
        if "result" in event:
            events.append(event["result"])
    return events


def extract_text(events: list[dict]) -> str:
    parts = []
    for ev in events:
        sc = ev.get("structuredContent", {})
        if sc.get("stdout"):
            parts.append(sc["stdout"])
        if sc.get("stderr"):
            parts.append(f"[stderr] {sc['stderr']}")
        for item in ev.get("content", []):
            if item.get("text"):
                parts.append(item["text"])
            if item.get("resource", {}).get("text"):
                parts.append(item["resource"]["text"])
    return "\n".join(parts).strip()


def main() -> None:
    profile = os.environ.get("AWS_PROFILE", "strata")
    region = os.environ.get("AWS_REGION", "us-east-1")
    session = boto3.Session(profile_name=profile, region_name=region)
    client = session.client("bedrock-agentcore")

    session_id = None
    try:
        started = client.start_code_interpreter_session(
            codeInterpreterIdentifier=CODE_INTERPRETER_ID,
            name="strata-gate-2",
            sessionTimeoutSeconds=300,
        )
        session_id = started["sessionId"]
        print(f"Started session: {session_id}")

        # 1. executeCommand
        ev1 = call_tool(client, session_id, "executeCommand", {"command": "echo hi && python3 --version"})
        print("--- executeCommand ---")
        print(extract_text(ev1))

        # 2. executeCode: check Python libraries
        lib_check = (
            "import importlib\n"
            "for pkg in ['openpyxl', 'pandas', 'xlsxwriter', 'matplotlib', 'requests']:\n"
            "    try:\n"
            "        m = importlib.import_module(pkg)\n"
            "        print(pkg, getattr(m, '__version__', 'ok'))\n"
            "    except Exception as e:\n"
            "        print(pkg, 'MISSING:', e)\n"
        )
        ev2 = call_tool(client, session_id, "executeCode", {"language": "python", "code": lib_check})
        print("--- executeCode (libraries) ---")
        print(extract_text(ev2))

        # 3. writeFiles -> readFiles round trip
        expected = "strata-gate2-roundtrip"
        call_tool(
            client,
            session_id,
            "writeFiles",
            {"content": [{"path": "gate2_test.txt", "text": expected}]},
        )
        ev3 = call_tool(client, session_id, "readFiles", {"paths": ["gate2_test.txt"]})
        read_out = extract_text(ev3)
        print("--- writeFiles/readFiles ---")
        print(read_out)
        assert expected in read_out, f"Round-trip mismatch: {json.dumps(ev3, default=str)}"

        # 4. Outbound internet check
        net_cmd = (
            "python3 -c \"import urllib.request; print('HTTP', urllib.request.urlopen('https://pypi.org', timeout=5).status)\" "
            "|| echo NO_INTERNET"
        )
        ev4 = call_tool(client, session_id, "executeCommand", {"command": net_cmd})
        print("--- internet check ---")
        print(extract_text(ev4))

        print("GATE_2_CODE_INTERPRETER: PASS")
    finally:
        if session_id:
            client.stop_code_interpreter_session(
                codeInterpreterIdentifier=CODE_INTERPRETER_ID,
                sessionId=session_id,
            )
            print(f"Stopped session: {session_id}")


if __name__ == "__main__":
    main()
