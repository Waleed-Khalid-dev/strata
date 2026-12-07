"""Strata API Stack: HTTP API Gateway and intake/worker Lambdas."""

from aws_cdk import Stack
from constructs import Construct
from stacks.core_stack import StrataCoreStack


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
        # API routes and Lambdas populated in steps 2.5 and 2.8.
