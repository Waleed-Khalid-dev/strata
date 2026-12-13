"""Strata Workflow Stack: Step Functions Standard state machine, starter, and notify Lambdas."""

from pathlib import Path
from aws_cdk import (
    CfnOutput,
    Duration,
    Stack,
    aws_ec2 as ec2,
    aws_ecs as ecs,
    aws_lambda as _lambda,
    aws_lambda_event_sources as lambda_events,
    aws_stepfunctions as sfn,
    aws_stepfunctions_tasks as tasks,
)
from constructs import Construct
from stacks.compute_stack import StrataComputeStack
from stacks.core_stack import StrataCoreStack

SERVICES_DIR = str(Path(__file__).resolve().parents[2] / "services")


class StrataWorkflowStack(Stack):
    """Step Functions Standard workflow orchestrating ephemeral Fargate agent runs."""

    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        core: StrataCoreStack,
        compute: StrataComputeStack,
        dashboard_url: str = "",
        **kwargs,
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)
        self.core = core
        self.compute = compute

        services_code = _lambda.Code.from_asset(
            SERVICES_DIR,
            exclude=["**/__pycache__", "**/*.pyc"],
        )

        # 1. Notify Lambda
        self.notify_fn = _lambda.Function(
            self,
            "NotifyFunction",
            function_name="strata-notify",
            runtime=_lambda.Runtime.PYTHON_3_12,
            handler="notify.handler.lambda_handler",
            code=services_code,
            memory_size=256,
            timeout=Duration.seconds(30),
            environment={
                "TASKS_TABLE": core.tasks_table.table_name,
                "CONVERSATIONS_TABLE": core.conversations_table.table_name,
                "TELEGRAM_SECRET_NAME": "strata/telegram",
                "DASHBOARD_URL": dashboard_url,
            },
        )
        core.tasks_table.grant_read_write_data(self.notify_fn)
        core.conversations_table.grant_read_write_data(self.notify_fn)
        core.telegram_secret.grant_read(self.notify_fn)

        # 2. Step Functions Standard states
        mark_running = tasks.DynamoUpdateItem(
            self,
            "MarkRunning",
            table=core.tasks_table,
            key={"task_id": tasks.DynamoAttributeValue.from_string(sfn.JsonPath.string_at("$.task_id"))},
            update_expression="SET #s = :s, started_at = :t",
            expression_attribute_names={"#s": "status"},
            expression_attribute_values={
                ":s": tasks.DynamoAttributeValue.from_string("RUNNING"),
                ":t": tasks.DynamoAttributeValue.from_string(sfn.JsonPath.string_at("$$.State.EnteredTime")),
            },
            result_path=sfn.JsonPath.DISCARD,
        )

        run_agent = tasks.EcsRunTask(
            self,
            "RunAgent",
            integration_pattern=sfn.IntegrationPattern.RUN_JOB,
            cluster=compute.cluster,
            task_definition=compute.task_def,
            launch_target=tasks.EcsFargateLaunchTarget(
                platform_version=ecs.FargatePlatformVersion.LATEST
            ),
            assign_public_ip=True,
            subnets=ec2.SubnetSelection(subnet_type=ec2.SubnetType.PUBLIC),
            security_groups=[compute.agent_sg],
            container_overrides=[
                tasks.ContainerOverride(
                    container_definition=compute.agent_container,
                    environment=[
                        tasks.TaskEnvironmentVariable(
                            name="TASK_ID",
                            value=sfn.JsonPath.string_at("$.task_id"),
                        ),
                        tasks.TaskEnvironmentVariable(
                            name="CHAT_ID",
                            value=sfn.JsonPath.string_at("$.chat_id"),
                        ),
                        tasks.TaskEnvironmentVariable(
                            name="PROMPT",
                            value=sfn.JsonPath.string_at("$.prompt"),
                        ),
                        tasks.TaskEnvironmentVariable(
                            name="HISTORY_JSON",
                            value=sfn.JsonPath.string_at("$.history_json"),
                        ),
                    ],
                )
            ],
            task_timeout=sfn.Timeout.duration(Duration.seconds(720)),
            result_path="$.ecs_result",
        )
        run_agent.add_retry(
            errors=["ECS.AmazonECSException", "ECS.ServerException"],
            interval=Duration.seconds(5),
            max_attempts=2,
            backoff_rate=2.0,
        )

        notify_success = tasks.LambdaInvoke(
            self,
            "NotifySuccess",
            lambda_function=self.notify_fn,
            payload=sfn.TaskInput.from_object(
                {
                    "task_id": sfn.JsonPath.string_at("$.task_id"),
                    "chat_id": sfn.JsonPath.string_at("$.chat_id"),
                    "prompt": sfn.JsonPath.string_at("$.prompt"),
                    "ok": True,
                }
            ),
            payload_response_only=True,
            task_timeout=sfn.Timeout.duration(Duration.seconds(35)),
            result_path="$.notify_result",
        )

        mark_done = tasks.DynamoUpdateItem(
            self,
            "MarkDone",
            table=core.tasks_table,
            key={"task_id": tasks.DynamoAttributeValue.from_string(sfn.JsonPath.string_at("$.task_id"))},
            update_expression="SET #s = :s, finished_at = :t",
            expression_attribute_names={"#s": "status"},
            expression_attribute_values={
                ":s": tasks.DynamoAttributeValue.from_string("DONE"),
                ":t": tasks.DynamoAttributeValue.from_string(sfn.JsonPath.string_at("$$.State.EnteredTime")),
            },
            result_path=sfn.JsonPath.DISCARD,
        )

        mark_failed = tasks.DynamoUpdateItem(
            self,
            "MarkFailed",
            table=core.tasks_table,
            key={"task_id": tasks.DynamoAttributeValue.from_string(sfn.JsonPath.string_at("$.task_id"))},
            update_expression="SET #s = :s, finished_at = :t",
            expression_attribute_names={"#s": "status"},
            expression_attribute_values={
                ":s": tasks.DynamoAttributeValue.from_string("FAILED"),
                ":t": tasks.DynamoAttributeValue.from_string(sfn.JsonPath.string_at("$$.State.EnteredTime")),
            },
            result_path=sfn.JsonPath.DISCARD,
        )

        notify_failed = tasks.LambdaInvoke(
            self,
            "NotifyFailed",
            lambda_function=self.notify_fn,
            payload=sfn.TaskInput.from_object(
                {
                    "task_id": sfn.JsonPath.string_at("$.task_id"),
                    "chat_id": sfn.JsonPath.string_at("$.chat_id"),
                    "ok": False,
                }
            ),
            payload_response_only=True,
            task_timeout=sfn.Timeout.duration(Duration.seconds(35)),
            result_path=sfn.JsonPath.DISCARD,
        )

        fail_chain = mark_failed.next(notify_failed)
        run_agent.add_catch(fail_chain, errors=["States.ALL"], result_path="$.error")
        notify_success.add_catch(fail_chain, errors=["States.ALL"], result_path="$.error")

        definition = mark_running.next(run_agent).next(notify_success).next(mark_done)

        self.state_machine = sfn.StateMachine(
            self,
            "TaskWorkflow",
            state_machine_name="strata-task-workflow",
            state_machine_type=sfn.StateMachineType.STANDARD,
            definition_body=sfn.DefinitionBody.from_chainable(definition),
            timeout=Duration.seconds(720),
        )

        # 3. Starter Lambda (SQS -> StartExecution, batch=1, max_concurrency=3)
        self.starter_fn = _lambda.Function(
            self,
            "StarterFunction",
            function_name="strata-starter",
            runtime=_lambda.Runtime.PYTHON_3_12,
            handler="starter.handler.lambda_handler",
            code=services_code,
            memory_size=256,
            timeout=Duration.seconds(30),
            environment={
                "STATE_MACHINE_ARN": self.state_machine.state_machine_arn,
                "TASKS_TABLE": core.tasks_table.table_name,
                "CONVERSATIONS_TABLE": core.conversations_table.table_name,
            },
        )
        self.state_machine.grant_start_execution(self.starter_fn)
        core.tasks_table.grant_read_write_data(self.starter_fn)
        core.conversations_table.grant_read_data(self.starter_fn)
        self.starter_fn.add_event_source(
            lambda_events.SqsEventSource(
                core.tasks_queue,
                batch_size=1,
                max_concurrency=3,
            )
        )

        CfnOutput(self, "StateMachineArn", value=self.state_machine.state_machine_arn)
