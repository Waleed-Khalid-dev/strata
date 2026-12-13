"""Strata Compute Stack: public-only VPC (no NAT), ECS Fargate cluster, ECR, and CodeBuild."""

from aws_cdk import (
    CfnOutput,
    Fn,
    RemovalPolicy,
    Stack,
    aws_codebuild as codebuild,
    aws_ec2 as ec2,
    aws_ecr as ecr,
    aws_ecs as ecs,
    aws_logs as logs,
)
from constructs import Construct
from stacks.core_stack import StrataCoreStack


class StrataComputeStack(Stack):
    """Ephemeral per-task ECS Fargate sandbox infrastructure (zero idle servers, zero NAT)."""

    def __init__(
        self,
        scope: Construct,
        construct_id: str,
        core: StrataCoreStack,
        site_base_url: str,
        **kwargs,
    ) -> None:
        super().__init__(scope, construct_id, **kwargs)
        self.core = core
        self.site_base_url = site_base_url

        # Public-only VPC with 0 NAT Gateways ($0/hr idle)
        self.vpc = ec2.Vpc(
            self,
            "StrataVpc",
            vpc_name="strata-vpc",
            max_azs=2,
            nat_gateways=0,
            subnet_configuration=[
                ec2.SubnetConfiguration(
                    name="Public",
                    subnet_type=ec2.SubnetType.PUBLIC,
                    cidr_mask=24,
                )
            ],
        )

        self.agent_sg = ec2.SecurityGroup(
            self,
            "AgentSecurityGroup",
            vpc=self.vpc,
            security_group_name="strata-agent-sg",
            description="Outbound-only security group for ephemeral Strata Fargate tasks",
            allow_all_outbound=True,
        )

        self.cluster = ecs.Cluster(
            self,
            "StrataCluster",
            cluster_name="strata-cluster",
            vpc=self.vpc,
        )

        self.agent_repo = ecr.Repository(
            self,
            "AgentRepo",
            repository_name="strata-agent",
            removal_policy=RemovalPolicy.DESTROY,
            empty_on_delete=True,
            lifecycle_rules=[
                ecr.LifecycleRule(
                    description="Keep latest 3 images",
                    max_image_count=3,
                )
            ],
        )

        self.agent_log_group = logs.LogGroup(
            self,
            "AgentLogGroup",
            log_group_name="/ecs/strata-agent",
            retention=logs.RetentionDays.ONE_WEEK,
            removal_policy=RemovalPolicy.DESTROY,
        )

        self.task_def = ecs.FargateTaskDefinition(
            self,
            "AgentTaskDefinition",
            family="strata-agent-task",
            cpu=1024,
            memory_limit_mib=2048,
        )

        self.agent_container = self.task_def.add_container(
            "agent",
            image=ecs.ContainerImage.from_ecr_repository(self.agent_repo, tag="latest"),
            logging=ecs.LogDrivers.aws_logs(
                stream_prefix="strata-agent",
                log_group=self.agent_log_group,
            ),
            environment={
                "AWS_REGION": self.region,
                "ARTIFACT_BUCKET": core.artifacts_bucket.bucket_name,
                "SITE_BASE_URL": self.site_base_url,
                "TASKS_TABLE": core.tasks_table.table_name,
                "KV_TABLE": core.kv_table.table_name,
                "LLM_SECRET_NAME": "strata/llm",
                "TELEGRAM_SECRET_NAME": "strata/telegram",
                "LLM_MODEL": "gemini-3.5-flash-lite",
            },
        )

        core.artifacts_bucket.grant_read_write(self.task_def.task_role)
        core.tasks_table.grant_read_write_data(self.task_def.task_role)
        core.kv_table.grant_read_write_data(self.task_def.task_role)
        core.llm_secret.grant_read(self.task_def.task_role)
        core.telegram_secret.grant_read(self.task_def.task_role)

        # CodeBuild builds agent/Dockerfile -> pushes to ECR (zero local Docker required)
        self.build_project = codebuild.Project(
            self,
            "AgentImageBuild",
            project_name="strata-agent-build",
            source=codebuild.Source.git_hub(
                owner="Waleed-Khalid-dev",
                repo="strata",
                branch_or_ref="main",
                webhook=False,
            ),
            build_spec=codebuild.BuildSpec.from_source_filename("agent/buildspec.yml"),
            environment=codebuild.BuildEnvironment(
                build_image=codebuild.LinuxBuildImage.STANDARD_7_0,
                compute_type=codebuild.ComputeType.SMALL,
                privileged=True,
            ),
            environment_variables={
                "ECR_REPO_URI": codebuild.BuildEnvironmentVariable(
                    value=self.agent_repo.repository_uri
                ),
            },
        )
        self.agent_repo.grant_pull_push(self.build_project)

        public_subnet_ids = [subnet.subnet_id for subnet in self.vpc.public_subnets]

        CfnOutput(self, "ClusterName", value=self.cluster.cluster_name)
        CfnOutput(self, "TaskDefinitionArn", value=self.task_def.task_definition_arn)
        CfnOutput(self, "PublicSubnetIds", value=Fn.join(",", public_subnet_ids))
        CfnOutput(self, "SecurityGroupId", value=self.agent_sg.security_group_id)
        CfnOutput(self, "EcrRepoUri", value=self.agent_repo.repository_uri)
        CfnOutput(self, "CodeBuildProjectName", value=self.build_project.project_name)
