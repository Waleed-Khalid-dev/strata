"""Strata Core Stack: stateful data stores, queues, artifacts bucket, and config references."""

from aws_cdk import (
    CfnOutput,
    Duration,
    RemovalPolicy,
    Stack,
    aws_dynamodb as dynamodb,
    aws_iam as iam,
    aws_s3 as s3,
    aws_secretsmanager as secretsmanager,
    aws_sqs as sqs,
    aws_ssm as ssm,
)
from constructs import Construct


class StrataCoreStack(Stack):
    """Core persistent resources (DynamoDB, SQS, S3, SSM, Secrets refs)."""

    def __init__(self, scope: Construct, construct_id: str, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        # 1. DynamoDB tables (on-demand, DESTROY for clean course teardown)
        self.updates_table = dynamodb.Table(
            self,
            "UpdatesTable",
            table_name="strata-updates",
            partition_key=dynamodb.Attribute(
                name="update_id", type=dynamodb.AttributeType.STRING
            ),
            billing_mode=dynamodb.BillingMode.PAY_PER_REQUEST,
            time_to_live_attribute="ttl",
            removal_policy=RemovalPolicy.DESTROY,
        )

        self.tasks_table = dynamodb.Table(
            self,
            "TasksTable",
            table_name="strata-tasks",
            partition_key=dynamodb.Attribute(
                name="task_id", type=dynamodb.AttributeType.STRING
            ),
            billing_mode=dynamodb.BillingMode.PAY_PER_REQUEST,
            removal_policy=RemovalPolicy.DESTROY,
        )
        self.tasks_table.add_global_secondary_index(
            index_name="chat-created-index",
            partition_key=dynamodb.Attribute(
                name="chat_id", type=dynamodb.AttributeType.STRING
            ),
            sort_key=dynamodb.Attribute(
                name="created_at", type=dynamodb.AttributeType.STRING
            ),
        )

        self.conversations_table = dynamodb.Table(
            self,
            "ConversationsTable",
            table_name="strata-conversations",
            partition_key=dynamodb.Attribute(
                name="chat_id", type=dynamodb.AttributeType.STRING
            ),
            sort_key=dynamodb.Attribute(
                name="ts", type=dynamodb.AttributeType.STRING
            ),
            billing_mode=dynamodb.BillingMode.PAY_PER_REQUEST,
            time_to_live_attribute="ttl",
            removal_policy=RemovalPolicy.DESTROY,
        )

        self.schedules_table = dynamodb.Table(
            self,
            "SchedulesTable",
            table_name="strata-schedules",
            partition_key=dynamodb.Attribute(
                name="chat_id", type=dynamodb.AttributeType.STRING
            ),
            sort_key=dynamodb.Attribute(
                name="schedule_id", type=dynamodb.AttributeType.STRING
            ),
            billing_mode=dynamodb.BillingMode.PAY_PER_REQUEST,
            removal_policy=RemovalPolicy.DESTROY,
        )

        self.kv_table = dynamodb.Table(
            self,
            "KvTable",
            table_name="strata-kv",
            partition_key=dynamodb.Attribute(
                name="chat_id", type=dynamodb.AttributeType.STRING
            ),
            sort_key=dynamodb.Attribute(
                name="key", type=dynamodb.AttributeType.STRING
            ),
            billing_mode=dynamodb.BillingMode.PAY_PER_REQUEST,
            removal_policy=RemovalPolicy.DESTROY,
        )

        # 2. SQS queue + DLQ (visibility >= 6x temporary worker timeout)
        self.tasks_dlq = sqs.Queue(
            self,
            "TasksDlq",
            queue_name="strata-tasks-dlq",
            retention_period=Duration.days(14),
            removal_policy=RemovalPolicy.DESTROY,
        )

        self.tasks_queue = sqs.Queue(
            self,
            "TasksQueue",
            queue_name="strata-tasks",
            visibility_timeout=Duration.seconds(360),
            retention_period=Duration.days(4),
            dead_letter_queue=sqs.DeadLetterQueue(
                max_receive_count=3,
                queue=self.tasks_dlq,
            ),
            removal_policy=RemovalPolicy.DESTROY,
        )

        # 3. S3 artifacts bucket (private, encrypted, 7-day auto-expiry)
        self.artifacts_bucket = s3.Bucket(
            self,
            "ArtifactsBucket",
            bucket_name=f"strata-artifacts-{self.account}-{self.region}",
            block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
            encryption=s3.BucketEncryption.S3_MANAGED,
            enforce_ssl=True,
            lifecycle_rules=[
                s3.LifecycleRule(
                    id="expire-7-days",
                    expiration=Duration.days(7),
                )
            ],
            removal_policy=RemovalPolicy.DESTROY,
            auto_delete_objects=True,
        )

        # 4. SSM allowlist parameter + Secrets Manager reference
        self.allowed_chat_ids_param = ssm.StringParameter(
            self,
            "AllowedChatIdsParam",
            parameter_name="/strata/allowed_chat_ids",
            string_value="UNSET",
            description="Comma-separated Telegram chat IDs authorized to use Strata.",
        )

        self.telegram_secret = secretsmanager.Secret.from_secret_name_v2(
            self,
            "TelegramSecret",
            "strata/telegram",
        )

        self.llm_secret = secretsmanager.Secret.from_secret_name_v2(
            self,
            "LlmSecret",
            "strata/llm",
        )

        # 5. EventBridge Scheduler role allowed to enqueue scheduled tasks to SQS
        self.scheduler_role = iam.Role(
            self,
            "SchedulerRole",
            role_name="strata-scheduler-role",
            assumed_by=iam.ServicePrincipal("scheduler.amazonaws.com"),
        )
        self.tasks_queue.grant_send_messages(self.scheduler_role)

        CfnOutput(self, "ArtifactsBucketName", value=self.artifacts_bucket.bucket_name)
        CfnOutput(self, "TasksQueueUrl", value=self.tasks_queue.queue_url)
        CfnOutput(self, "TasksDlqUrl", value=self.tasks_dlq.queue_url)
        CfnOutput(
            self,
            "AllowedChatIdsParamName",
            value=self.allowed_chat_ids_param.parameter_name,
        )
