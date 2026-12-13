"""Strata API Stack: HTTP API Gateway, ingest Lambda, and temporary worker_v0."""

from pathlib import Path
from aws_cdk import (
    CfnOutput,
    Duration,
    Stack,
    aws_apigatewayv2 as apigwv2,
    aws_apigatewayv2_integrations as apigwv2_int,
    aws_lambda as _lambda,
    aws_lambda_event_sources as lambda_events,
)
from constructs import Construct
from stacks.core_stack import StrataCoreStack

SERVICES_DIR = str(Path(__file__).resolve().parents[2] / "services")


class StrataApiStack(Stack):
    """API Gateway HTTP API and Lambda handlers."""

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
                "UPDATES_TABLE": core.updates_table.table_name,
                "TASKS_TABLE": core.tasks_table.table_name,
                "TELEGRAM_SECRET_NAME": "strata/telegram",
                "ALLOWED_CHAT_IDS_PARAM": core.allowed_chat_ids_param.parameter_name,
            },
        )

        core.updates_table.grant_read_write_data(self.ingest_fn)
        core.tasks_table.grant_read_write_data(self.ingest_fn)
        core.tasks_queue.grant_send_messages(self.ingest_fn)
        core.allowed_chat_ids_param.grant_read(self.ingest_fn)
        core.telegram_secret.grant_read(self.ingest_fn)

        self.worker_v0_fn = _lambda.Function(
            self,
            "WorkerV0Function",
            function_name="strata-worker-v0",
            runtime=_lambda.Runtime.PYTHON_3_12,
            handler="worker_v0.handler.lambda_handler",
            code=services_code,
            memory_size=256,
            timeout=Duration.seconds(60),
            environment={
                "TASKS_TABLE": core.tasks_table.table_name,
                "CONVERSATIONS_TABLE": core.conversations_table.table_name,
                "TELEGRAM_SECRET_NAME": "strata/telegram",
                "LLM_SECRET_NAME": "strata/llm",
                "LLM_MODEL": "gemini-3.5-flash-lite",
            },
        )

        core.tasks_table.grant_read_write_data(self.worker_v0_fn)
        core.conversations_table.grant_read_write_data(self.worker_v0_fn)
        core.telegram_secret.grant_read(self.worker_v0_fn)
        core.llm_secret.grant_read(self.worker_v0_fn)
        self.worker_v0_fn.add_event_source(
            lambda_events.SqsEventSource(
                core.tasks_queue,
                batch_size=1,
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

        self.site_base_url = f"{self.http_api.api_endpoint}/sites"

        CfnOutput(self, "ApiUrl", value=self.http_api.api_endpoint)
        CfnOutput(self, "SiteBaseUrl", value=self.site_base_url)
