"""Strata Observability Stack: CloudWatch dashboard, SNS alert topic, and operational alarms."""

from aws_cdk import (
    CfnOutput,
    Duration,
    Stack,
    aws_cloudwatch as cw,
    aws_cloudwatch_actions as cw_actions,
    aws_sns as sns,
)
from constructs import Construct
from stacks.api_stack import StrataApiStack
from stacks.core_stack import StrataCoreStack
from stacks.workflow_stack import StrataWorkflowStack


class StrataObsStack(Stack):
    """CloudWatch Dashboard and Alarms for Strata queues, Step Functions, Lambdas, and EMF metrics."""

    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        core: StrataCoreStack,
        api: StrataApiStack,
        workflow: StrataWorkflowStack,
        **kwargs,
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)

        self.alerts_topic = sns.Topic(
            self,
            "AlertsTopic",
            topic_name="strata-alerts",
            display_name="Strata Operational Alerts",
        )
        alarm_action = cw_actions.SnsAction(self.alerts_topic)

        # Alarms: DLQ depth > 0, SFN failed > 0, Ingest Lambda errors > 0
        dlq_alarm = cw.Alarm(
            self,
            "DlqDepthAlarm",
            alarm_name="strata-dlq-not-empty",
            metric=core.tasks_dlq.metric_approximate_number_of_messages_visible(
                period=Duration.minutes(1)
            ),
            threshold=0,
            comparison_operator=cw.ComparisonOperator.GREATER_THAN_THRESHOLD,
            evaluation_periods=1,
            treat_missing_data=cw.TreatMissingData.NOT_BREACHING,
        )
        dlq_alarm.add_alarm_action(alarm_action)

        sfn_failed_alarm = cw.Alarm(
            self,
            "SfnFailedAlarm",
            alarm_name="strata-workflow-failed",
            metric=workflow.state_machine.metric_failed(period=Duration.minutes(5)),
            threshold=0,
            comparison_operator=cw.ComparisonOperator.GREATER_THAN_THRESHOLD,
            evaluation_periods=1,
            treat_missing_data=cw.TreatMissingData.NOT_BREACHING,
        )
        sfn_failed_alarm.add_alarm_action(alarm_action)

        ingest_err_alarm = cw.Alarm(
            self,
            "IngestErrorsAlarm",
            alarm_name="strata-ingest-errors",
            metric=api.ingest_fn.metric_errors(period=Duration.minutes(5)),
            threshold=0,
            comparison_operator=cw.ComparisonOperator.GREATER_THAN_THRESHOLD,
            evaluation_periods=1,
            treat_missing_data=cw.TreatMissingData.NOT_BREACHING,
        )
        ingest_err_alarm.add_alarm_action(alarm_action)

        # Custom EMF metrics emitted by strata-notify
        emf_dims = {"Service": "StrataAgent"}
        m_duration = cw.Metric(namespace="Strata", metric_name="TaskDuration", dimensions_map=emf_dims, statistic="p50")
        m_duration_p95 = cw.Metric(namespace="Strata", metric_name="TaskDuration", dimensions_map=emf_dims, statistic="p95")
        m_success = cw.Metric(namespace="Strata", metric_name="TaskSuccess", dimensions_map=emf_dims, statistic="Average")
        m_cost = cw.Metric(namespace="Strata", metric_name="TaskCostUSD", dimensions_map=emf_dims, statistic="Sum")
        m_tools = cw.Metric(namespace="Strata", metric_name="ToolCalls", dimensions_map=emf_dims, statistic="Average")

        self.dashboard = cw.Dashboard(
            self,
            "StrataDashboard",
            dashboard_name="strata-dashboard",
        )
        self.dashboard.add_widgets(
            cw.GraphWidget(
                title="SQS Queue Depth & DLQ",
                left=[
                    core.tasks_queue.metric_approximate_number_of_messages_visible(),
                    core.tasks_dlq.metric_approximate_number_of_messages_visible(),
                ],
                right=[core.tasks_queue.metric_approximate_age_of_oldest_message()],
            ),
            cw.GraphWidget(
                title="Step Functions Executions",
                left=[
                    workflow.state_machine.metric_started(),
                    workflow.state_machine.metric_succeeded(),
                    workflow.state_machine.metric_failed(),
                ],
            ),
        )
        self.dashboard.add_widgets(
            cw.GraphWidget(
                title="Lambda Errors & Duration",
                left=[
                    api.ingest_fn.metric_errors(),
                    workflow.starter_fn.metric_errors(),
                    workflow.notify_fn.metric_errors(),
                ],
                right=[
                    api.ingest_fn.metric_duration(),
                    workflow.notify_fn.metric_duration(),
                ],
            ),
            cw.GraphWidget(
                title="Strata Agent Metrics (EMF)",
                left=[m_duration, m_duration_p95, m_tools],
                right=[m_success, m_cost],
            ),
        )

        CfnOutput(self, "DashboardName", value=self.dashboard.dashboard_name)
        CfnOutput(self, "AlertsTopicArn", value=self.alerts_topic.topic_arn)
