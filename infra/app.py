"""Strata AWS CDK application entrypoint (region: us-west-2)."""

import os
import aws_cdk as cdk
from stacks.core_stack import StrataCoreStack
from stacks.api_stack import StrataApiStack
from stacks.compute_stack import StrataComputeStack


REGION = "us-west-2"

app = cdk.App()

env = cdk.Environment(
    account=os.environ.get("CDK_DEFAULT_ACCOUNT"),
    region=REGION,
)

core_stack = StrataCoreStack(app, "StrataCoreStack", env=env)

api_stack = StrataApiStack(app, "StrataApiStack", core=core_stack, env=env)
api_stack.add_stack_dependency(core_stack)

compute_stack = StrataComputeStack(
    app,
    "StrataComputeStack",
    core=core_stack,
    site_base_url=api_stack.site_base_url,
    env=env,
)
compute_stack.add_stack_dependency(core_stack)
compute_stack.add_stack_dependency(api_stack)

cdk.Tags.of(app).add("Project", "Strata")
cdk.Tags.of(app).add("Course", "CS471")

app.synth()
