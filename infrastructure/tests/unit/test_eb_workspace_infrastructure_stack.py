import aws_cdk as core
import aws_cdk.assertions as assertions

import json

from eb_workspace_infrastructure.eb_workspace_infrastructure_stack import EbWorkspaceInfrastructureStack

def test_cdk_template_snapshot(snapshot):
    app = core.App()
    stack = EbWorkspaceInfrastructureStack(app, "eb-workspace-infrastructure")
    template = assertions.Template.from_stack(stack)
    snapshot.assert_match(json.dumps(template.to_json(), indent=2), "cdk_template.json")
