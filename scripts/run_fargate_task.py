"""Launch one ephemeral Strata Fargate task, wait for exit, and print its DynamoDB result."""

import argparse
import json
import os
import time
import uuid
import boto3


def _stack_outputs(cfn, stack_name: str) -> dict[str, str]:
    resp = cfn.describe_stacks(StackName=stack_name)
    return {o["OutputKey"]: o["OutputValue"] for o in resp["Stacks"][0].get("Outputs", [])}


def main() -> None:
    parser = argparse.ArgumentParser(description="Run one ephemeral Strata Fargate agent task.")
    parser.add_argument("--prompt", required=True, help="Task prompt for the Strata agent.")
    parser.add_argument("--task-id", default=f"manual-{uuid.uuid4().hex[:8]}")
    args = parser.parse_args()

    profile = os.environ.get("AWS_PROFILE", "strata")
    region = os.environ.get("AWS_REGION", "us-west-2")
    session = boto3.Session(profile_name=profile, region_name=region)

    cfn = session.client("cloudformation")
    compute = _stack_outputs(cfn, "StrataComputeStack")

    cluster = compute["ClusterName"]
    task_def = compute["TaskDefinitionArn"]
    subnets = compute["PublicSubnetIds"].split(",")
    sg = compute["SecurityGroupId"]

    ecs = session.client("ecs")
    ddb = session.resource("dynamodb").Table("strata-tasks")
    ddb.put_item(
        Item={
            "task_id": args.task_id,
            "chat_id": "manual",
            "created_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
            "status": "RUNNING",
            "prompt": args.prompt,
        }
    )

    resp = ecs.run_task(
        cluster=cluster,
        taskDefinition=task_def,
        launchType="FARGATE",
        networkConfiguration={
            "awsvpcConfiguration": {
                "subnets": subnets,
                "securityGroups": [sg],
                "assignPublicIp": "ENABLED",
            }
        },
        overrides={
            "containerOverrides": [
                {
                    "name": "agent",
                    "environment": [
                        {"name": "TASK_ID", "value": args.task_id},
                        {"name": "CHAT_ID", "value": "manual"},
                        {"name": "PROMPT", "value": args.prompt},
                    ],
                }
            ]
        },
    )
    if resp.get("failures"):
        raise RuntimeError(f"ECS RunTask failures: {resp['failures']}")

    task_arn = resp["tasks"][0]["taskArn"]
    print(f"Started Fargate task: {task_arn} (task_id={args.task_id})")

    while True:
        desc = ecs.describe_tasks(cluster=cluster, tasks=[task_arn])["tasks"][0]
        status = desc["lastStatus"]
        print(f"  status={status}")
        if status == "STOPPED":
            exit_code = desc["containers"][0].get("exitCode")
            reason = desc.get("stoppedReason", "")
            print(f"Stopped: exitCode={exit_code} reason={reason}")
            break
        time.sleep(5)

    item = ddb.get_item(Key={"task_id": args.task_id}).get("Item", {})
    print("--- DynamoDB strata-tasks result ---")
    print(json.dumps(item, default=str, indent=2))

    running = ecs.list_tasks(cluster=cluster, desiredStatus="RUNNING")["taskArns"]
    print(f"Remaining RUNNING tasks in {cluster}: {len(running)}")


if __name__ == "__main__":
    main()
