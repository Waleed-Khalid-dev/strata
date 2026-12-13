"""Strata AWS CDK application entrypoint (region: us-west-2)."""

import os
import aws_cdk as cdk
from stacks.api_stack import StrataApiStack
from stacks.compute_stack import StrataComputeStack
from stacks.core_stack import StrataCoreStack
from stacks.obs_stack import StrataObsStack
from stacks.workflow_stack import StrataWorkflowStack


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

workflow_stack = StrataWorkflowStack(
    app,
    "StrataWorkflowStack",
    core=core_stack,
    compute=compute_stack,
    dashboard_url=api_stack.dashboard_url,
    env=env,
)
workflow_stack.add_stack_dependency(core_stack)
workflow_stack.add_stack_dependency(api_stack)
workflow_stack.add_stack_dependency(compute_stack)

obs_stack = StrataObsStack(
    app,
    "StrataObsStack",
    core=core_stack,
    api=api_stack,
    workflow=workflow_stack,
    env=env,
)
obs_stack.add_stack_dependency(core_stack)
obs_stack.add_stack_dependency(api_stack)
obs_stack.add_stack_dependency(workflow_stack)

cdk.Tags.of(app).add("Project", "Strata")
cdk.Tags.of(app).add("Course", "CS471")

app.synth()
