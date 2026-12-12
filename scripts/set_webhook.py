"""Register the Telegram webhook URL and secret token, then inspect webhook info."""

import argparse
import json
import os
import boto3
import requests


def resolve_api_url(cfn_client) -> str:
    resp = cfn_client.describe_stacks(StackName="StrataApiStack")
    outputs = resp["Stacks"][0].get("Outputs", [])
    for item in outputs:
        if item["OutputKey"] == "ApiUrl":
            return item["OutputValue"].rstrip("/")
    raise RuntimeError("ApiUrl output not found on StrataApiStack")


def main() -> None:
    parser = argparse.ArgumentParser(description="Set Strata Telegram webhook.")
    parser.add_argument("--api-url", help="Base HTTP API URL (defaults to StrataApiStack ApiUrl output).")
    args = parser.parse_args()

    profile = os.environ.get("AWS_PROFILE", "strata")
    region = os.environ.get("AWS_REGION", "us-west-2")
    session = boto3.Session(profile_name=profile, region_name=region)

    api_url = (args.api_url or resolve_api_url(session.client("cloudformation"))).rstrip("/")
    webhook_url = f"{api_url}/telegram"

    sm = session.client("secretsmanager")
    secret = json.loads(sm.get_secret_value(SecretId="strata/telegram")["SecretString"])
    bot_token = secret["bot_token"]
    webhook_secret = secret["webhook_secret"]

    base = f"https://api.telegram.org/bot{bot_token}"
    set_resp = requests.post(
        f"{base}/setWebhook",
        json={
            "url": webhook_url,
            "secret_token": webhook_secret,
            "allowed_updates": ["message"],
            "drop_pending_updates": True,
        },
        timeout=15,
    )
    set_resp.raise_for_status()
    print("setWebhook:", json.dumps(set_resp.json()))

    info_resp = requests.get(f"{base}/getWebhookInfo", timeout=15)
    info_resp.raise_for_status()
    print("getWebhookInfo:", json.dumps(info_resp.json()))


if __name__ == "__main__":
    main()
