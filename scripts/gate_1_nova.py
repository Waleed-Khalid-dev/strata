"""Phase 1 Gate G1: Verify Amazon Nova 2 Lite tool calling via Bedrock Converse API."""

import json
import os
import time
import boto3


def main() -> None:
    profile = os.environ.get("AWS_PROFILE", "strata")
    region = os.environ.get("AWS_REGION", "us-east-1")
    session = boto3.Session(profile_name=profile, region_name=region)
    client = session.client("bedrock-runtime")

    tool_config = {
        "tools": [
            {
                "toolSpec": {
                    "name": "get_time",
                    "description": "Return the current local time for an IANA timezone name.",
                    "inputSchema": {
                        "json": {
                            "type": "object",
                            "properties": {
                                "timezone": {
                                    "type": "string",
                                    "description": "IANA timezone such as Asia/Karachi or UTC.",
                                }
                            },
                            "required": ["timezone"],
                        }
                    },
                }
            }
        ],
        "toolChoice": {"auto": {}},
    }

    messages = [
        {
            "role": "user",
            "content": [{"text": "What time is it right now in Asia/Karachi? Use the get_time tool."}],
        }
    ]

    t0 = time.perf_counter()
    response = client.converse(
        modelId="us.amazon.nova-2-lite-v1:0",
        messages=messages,
        toolConfig=tool_config,
        inferenceConfig={"temperature": 0, "maxTokens": 3000},
    )
    elapsed = time.perf_counter() - t0

    content = response.get("output", {}).get("message", {}).get("content", [])
    tool_uses = [block["toolUse"] for block in content if "toolUse" in block]
    usage = response.get("usage", {})

    assert tool_uses, f"Expected toolUse block in response, got: {json.dumps(response, default=str)}"

    print(f"stopReason: {response.get('stopReason')}")
    print(f"latency_s:  {elapsed:.2f}")
    print(f"usage:      {json.dumps(usage)}")
    print(f"toolUse:    {json.dumps(tool_uses)}")
    print("GATE_1_NOVA: PASS")


if __name__ == "__main__":
    main()
