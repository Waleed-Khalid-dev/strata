"""Strata API Stack: HTTP API Gateway, ingest Lambda, and HTTPS static-site proxy."""

from pathlib import Path
from aws_cdk import (
    CfnOutput,
    Duration,
    Stack,
    aws_apigatewayv2 as apigwv2,
    aws_apigatewayv2_integrations as apigwv2_int,
    aws_iam as iam,
    aws_lambda as _lambda,
)
from constructs import Construct
from stacks.core_stack import StrataCoreStack

SERVICES_DIR = str(Path(__file__).resolve().parents[2] / "services")


class StrataApiStack(Stack):
    """API Gateway HTTP API, Telegram ingest handler, and /sites static proxy."""

    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        core: StrataCoreStack,
        **kwargs,
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)
        self.core = core

        services_code = _lambda.Code.from_asset(
            SERVICES_DIR,
            exclude=["**/__pycache__", "**/*.pyc"],
        )

        self.ingest_fn = _lambda.Function(
            self,
            "IngestFunction",
            function_name="strata-ingest",
            runtime=_lambda.Runtime.PYTHON_3_12,
            handler="ingest.handler.lambda_handler",
            code=services_code,
            memory_size=256,
            timeout=Duration.seconds(10),
            environment={
                "TASKS_QUEUE_URL": core.tasks_queue.queue_url,
                "TASKS_QUEUE_ARN": core.tasks_queue.queue_arn,
                "SCHEDULER_ROLE_ARN": core.scheduler_role.role_arn,
                "UPDATES_TABLE": core.updates_table.table_name,
                "TASKS_TABLE": core.tasks_table.table_name,
                "SCHEDULES_TABLE": core.schedules_table.table_name,
                "TELEGRAM_SECRET_NAME": "strata/telegram",
                "ALLOWED_CHAT_IDS_PARAM": core.allowed_chat_ids_param.parameter_name,
                "MAX_DAILY_TASKS": "30",
            },
        )

        core.updates_table.grant_read_write_data(self.ingest_fn)
        core.tasks_table.grant_read_write_data(self.ingest_fn)
        core.schedules_table.grant_read_write_data(self.ingest_fn)
        core.tasks_queue.grant_send_messages(self.ingest_fn)
        core.allowed_chat_ids_param.grant_read(self.ingest_fn)
        core.telegram_secret.grant_read(self.ingest_fn)
        self.ingest_fn.add_to_role_policy(
            iam.PolicyStatement(
                actions=[
                    "scheduler:CreateSchedule",
                    "scheduler:DeleteSchedule",
                    "scheduler:GetSchedule",
                ],
                resources=[f"arn:aws:scheduler:{self.region}:{self.account}:schedule/default/strata-sched-*"],
            )
        )
        self.ingest_fn.add_to_role_policy(
            iam.PolicyStatement(
                actions=["iam:PassRole"],
                resources=[core.scheduler_role.role_arn],
            )
        )

        self.sites_fn = _lambda.Function(
            self,
            "SitesFunction",
            function_name="strata-sites",
            runtime=_lambda.Runtime.PYTHON_3_12,
            handler="sites.handler.lambda_handler",
            code=services_code,
            memory_size=256,
            timeout=Duration.seconds(10),
            environment={
                "ARTIFACT_BUCKET": core.artifacts_bucket.bucket_name,
            },
        )
        core.artifacts_bucket.grant_read(self.sites_fn, "sites/*")

        self.dashboard_fn = _lambda.Function(
            self,
            "DashboardFunction",
            function_name="strata-dashboard",
            runtime=_lambda.Runtime.PYTHON_3_12,
            handler="dashboard.handler.lambda_handler",
            code=services_code,
            memory_size=256,
            timeout=Duration.seconds(10),
            environment={
                "TASKS_TABLE": core.tasks_table.table_name,
                "SCHEDULES_TABLE": core.schedules_table.table_name,
                "KV_TABLE": core.kv_table.table_name,
                "ARTIFACT_BUCKET": core.artifacts_bucket.bucket_name,
            },
        )
        core.tasks_table.grant_read_write_data(self.dashboard_fn)
        core.schedules_table.grant_read_data(self.dashboard_fn)
        core.kv_table.grant_read_data(self.dashboard_fn)
        core.artifacts_bucket.grant_read(self.dashboard_fn, "live/*")

        self.http_api = apigwv2.HttpApi(
            self,
            "HttpApi",
            api_name="strata-http-api",
        )
        self.http_api.add_routes(
            path="/telegram",
            methods=[apigwv2.HttpMethod.POST],
            integration=apigwv2_int.HttpLambdaIntegration(
                "IngestIntegration",
                self.ingest_fn,
            ),
        )
        self.http_api.add_routes(
            path="/sites/{proxy+}",
            methods=[apigwv2.HttpMethod.GET],
            integration=apigwv2_int.HttpLambdaIntegration(
                "SitesIntegration",
                self.sites_fn,
            ),
        )
        dashboard_integration = apigwv2_int.HttpLambdaIntegration(
            "DashboardIntegration",
            self.dashboard_fn,
        )
        self.http_api.add_routes(
            path="/dashboard",
            methods=[apigwv2.HttpMethod.GET],
            integration=dashboard_integration,
        )
        self.http_api.add_routes(
            path="/api/dashboard",
            methods=[apigwv2.HttpMethod.GET],
            integration=dashboard_integration,
        )
        self.http_api.add_routes(
            path="/live/{task_id}",
            methods=[apigwv2.HttpMethod.GET],
            integration=dashboard_integration,
        )
        self.http_api.add_routes(
            path="/api/live/{task_id}/state",
            methods=[apigwv2.HttpMethod.GET],
            integration=dashboard_integration,
        )
        self.http_api.add_routes(
            path="/api/live/{task_id}/frame",
            methods=[apigwv2.HttpMethod.GET],
            integration=dashboard_integration,
        )
        self.http_api.add_routes(
            path="/api/live/{task_id}/control",
            methods=[apigwv2.HttpMethod.POST],
            integration=dashboard_integration,
        )

        self.site_base_url = f"{self.http_api.api_endpoint}/sites"
        self.dashboard_url = f"{self.http_api.api_endpoint}/dashboard"

        CfnOutput(self, "ApiUrl", value=self.http_api.api_endpoint)
        CfnOutput(self, "SiteBaseUrl", value=self.site_base_url)
        CfnOutput(self, "DashboardUrl", value=self.dashboard_url)
