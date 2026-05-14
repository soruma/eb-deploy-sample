from aws_cdk import (
    Stack,
    aws_ec2 as ec2,
    aws_rds as rds,
    aws_elasticloadbalancingv2 as elbv2,
    CfnOutput,
    RemovalPolicy,
)
from constructs import Construct

class EbWorkspaceInfrastructureStack(Stack):

    def __init__(self, scope: Construct, construct_id: str, **kwargs) -> None:
        super().__init__(scope, construct_id, **kwargs)

        # VPC の作成
        # マルチAZ構成: 2つのアベイラビリティゾーンにリソースを配置
        # 各AZにパブリックサブネットとプライベートサブネットを作成
        #
        # 高可用性の考慮事項:
        # - ELB: パブリックサブネット（両方のAZ）に配置
        # - EC2インスタンス: パブリックサブネット（両方のAZ）に配置
        # - Aurora: プライベートサブネット（両方のAZ）に配置
        vpc = ec2.Vpc(
            self,
            "EbWorkspaceVPC",
            vpc_name="eb-workspace-vpc",
            max_azs=2,  # 2つのAZを使用
            ip_addresses=ec2.IpAddresses.cidr("10.0.0.0/16"),
            subnet_configuration=[
                ec2.SubnetConfiguration(
                    name="Public",
                    subnet_type=ec2.SubnetType.PUBLIC,
                    cidr_mask=24,
                ),
                ec2.SubnetConfiguration(
                    name="PrivateApplication",
                    subnet_type=ec2.SubnetType.PRIVATE_WITH_EGRESS,
                    cidr_mask=24,
                ),
                ec2.SubnetConfiguration(
                    name="PrivateDatabase",
                    subnet_type=ec2.SubnetType.PRIVATE_ISOLATED,
                    cidr_mask=24,
                ),
            ],
            # NAT Gateway: コスト削減のため1つのみ
            # 高可用性を最優先する場合は nat_gateways=2 に変更
            # （各AZに1つずつ配置、コストは約2倍）
            nat_gateways=1,
        )

        # VPC ID を出力
        CfnOutput(
            self,
            "VPCId",
            value=vpc.vpc_id,
            description="VPC ID",
        )

        # セキュリティグループの作成
        # WebServer 用セキュリティグループ
        web_server_sg = ec2.SecurityGroup(
            self,
            "WebServerSecurityGroup",
            security_group_name="eb-workspace-web-sg",
            vpc=vpc,
            description="Security group for Web Server",
            allow_all_outbound=True,
        )

        # HTTP (80) と HTTPS (443) を許可
        web_server_sg.add_ingress_rule(
            peer=ec2.Peer.any_ipv4(),
            connection=ec2.Port.tcp(80),
            description="Allow HTTP from anywhere",
        )
        web_server_sg.add_ingress_rule(
            peer=ec2.Peer.any_ipv4(),
            connection=ec2.Port.tcp(443),
            description="Allow HTTPS from anywhere",
        )

        # Aurora データベース用セキュリティグループ
        db_sg = ec2.SecurityGroup(
            self,
            "DatabaseSecurityGroup",
            security_group_name="eb-workspace-db-sg",
            vpc=vpc,
            description="Security group for Aurora MySQL",
            allow_all_outbound=False,
        )

        # WebServer からの MySQL 接続を許可
        db_sg.add_ingress_rule(
            peer=web_server_sg,
            connection=ec2.Port.tcp(3306),
            description="Allow MySQL from Web Server",
        )

        # Aurora MySQL Serverless v2 クラスターの作成
        # マルチAZ構成: PrimaryとReplicaインスタンスが異なるAZに自動配置される
        #
        # 高可用性の仕組み:
        # - Primary: プライマリAZに配置（書き込み・読み取り）
        # - Replica: セカンダリAZに配置（読み取り負荷分散とフェイルオーバー用）
        # - Primaryに障害が発生した場合、Replicaが自動的にPrimaryに昇格
        #
        # スケーリング:
        # - serverless_v2_min_capacity: 0.5 ACU (最小容量)
        # - serverless_v2_max_capacity: 1 ACU (最大容量)
        # - 負荷に応じて自動的にスケールアップ/ダウン
        db_cluster = rds.DatabaseCluster(
            self,
            "AuroraMySQLCluster",
            cluster_identifier="ebworkspace",
            engine=rds.DatabaseClusterEngine.aurora_mysql(
                version=rds.AuroraMysqlEngineVersion.VER_3_08_0
            ),
            writer=rds.ClusterInstance.serverless_v2(
                "Primary",
                instance_identifier="ebworkspace-primary",
                scale_with_writer=True,
            ),
            readers=[
                rds.ClusterInstance.serverless_v2(
                    "Replica",
                    instance_identifier="ebworkspace-replica",
                    scale_with_writer=True,
                ),
            ],
            serverless_v2_min_capacity=0.5,
            serverless_v2_max_capacity=1,
            vpc=vpc,
            vpc_subnets=ec2.SubnetSelection(
                subnet_type=ec2.SubnetType.PRIVATE_ISOLATED
            ),
            security_groups=[db_sg],
            default_database_name="ebworkspace",
            removal_policy=RemovalPolicy.SNAPSHOT,
        )

        # VPC Endpoint for RDS
        rds_vpc_endpoint = vpc.add_interface_endpoint(
            "RdsVpcEndpoint",
            service=ec2.InterfaceVpcEndpointAwsService.RDS,
            private_dns_enabled=True,
            subnets=ec2.SubnetSelection(
                subnet_type=ec2.SubnetType.PRIVATE_WITH_EGRESS,
            )
        )

        # データベース接続情報を出力
        CfnOutput(
            self,
            "DatabaseClusterEndpoint",
            value=db_cluster.cluster_endpoint.hostname,
            description="Aurora MySQL Cluster Endpoint (Writer)",
        )
        CfnOutput(
            self,
            "DatabaseReaderEndpoint",
            value=db_cluster.cluster_read_endpoint.hostname,
            description="Aurora MySQL Reader Endpoint (Read Replica)",
        )
        CfnOutput(
            self,
            "DatabaseName",
            value="ebworkspace",
            description="Database Name",
        )
        CfnOutput(
            self,
            "DatabaseSecretArn",
            value=db_cluster.secret.secret_arn if db_cluster.secret else "N/A",
            description="Database Secret ARN (contains credentials)",
        )

        # Elastic Beanstalk 用の出力情報
        # サブネット情報の出力
        public_subnets = vpc.select_subnets(
            subnet_type=ec2.SubnetType.PUBLIC
        )
        private_subnets = vpc.select_subnets(
            subnet_type=ec2.SubnetType.PRIVATE_WITH_EGRESS
        )

        CfnOutput(
            self,
            "PublicSubnetIds",
            value=",".join(public_subnets.subnet_ids),
            description="Public Subnet IDs (for ELB) - comma separated",
        )
        CfnOutput(
            self,
            "WebServerSubnetIds",
            value=",".join(private_subnets.subnet_ids),
            description="Private Application Subnet IDs (for EC2 instances) - comma separated",
        )

        # セキュリティグループ ID の出力
        CfnOutput(
            self,
            "WebServerSecurityGroupId",
            value=web_server_sg.security_group_id,
            description="Security Group ID for EB Web Server instances",
        )
        CfnOutput(
            self,
            "DatabaseSecurityGroupId",
            value=db_sg.security_group_id,
            description="Security Group ID for Aurora MySQL",
        )
