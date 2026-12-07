"""Strata Core Stack: stateful data stores, queues, artifacts, and config references."""

from aws_cdk import Stack
from constructs import Construct


class StrataCoreStack(Stack):
    """Core persistent resources (DynamoDB, SQS, S3, SSM, Secrets refs)."""

    def __init__(self, scope: Construct, construct_id: str, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)
        # Resources populated in step 2.4.
