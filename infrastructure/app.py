#!/usr/bin/env python3
import os

import aws_cdk as cdk

from eb_workspace_infrastructure.eb_workspace_infrastructure_stack import EbWorkspaceInfrastructureStack


app = cdk.App()

# 環境設定 (AWSアカウントIDとリージョン)
# VPC lookupを使用するため、環境を指定する必要があります
env = cdk.Environment(
    account=os.environ.get("CDK_DEFAULT_ACCOUNT"),
    region=os.environ.get("CDK_DEFAULT_REGION", "ap-northeast-1"),
)

EbWorkspaceInfrastructureStack(
    app,
    "EbWorkspaceInfrastructureStack",
    env=env,
    description="Aurora MySQL cluster for Django application on Elastic Beanstalk",
)

app.synth()
