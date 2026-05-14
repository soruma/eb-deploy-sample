# Django + Elastic Beanstalk + Aurora MySQL デプロイガイド

このガイドでは、DjangoアプリケーションをElastic Beanstalk上にデプロイし、Aurora MySQLと接続する手順を説明します。

## 前提条件

- AWS CLIがインストールされ、設定されていること
- uv (高速Pythonパッケージマネージャー)
  ```bash
  curl -LsSf https://astral.sh/uv/install.sh | sh
  ```
- EB CLIがインストールされていること
  ```bash
  uv tool install awsebcli
  # または
  pipx install awsebcli
  ```
- Node.js (CDK CLIに必要)
- Python 3.13+

### AWS 認証情報の設定

CDK や EB CLI を使用する前に、AWS の認証情報を設定する必要があります。

**方法1: AWS CLI で設定（推奨）**

```bash
aws configure
```

以下を入力します:
- AWS Access Key ID
- AWS Secret Access Key
- Default region name: `ap-northeast-1`
- Default output format: `json`

**方法2: 環境変数で設定**

```bash
export AWS_ACCESS_KEY_ID=<your-access-key-id>
export AWS_SECRET_ACCESS_KEY=<your-secret-access-key>
export AWS_DEFAULT_REGION=ap-northeast-1
```

**設定確認**

```bash
# 認証情報が正しく設定されているか確認
aws sts get-caller-identity

# 出力例:
# {
#     "UserId": "AIDXXXXXXXXXXXXXXXXXX",
#     "Account": "123456789012",
#     "Arn": "arn:aws:iam::123456789012:user/your-username"
# }
```

## デプロイ手順

### ステップ1: CDKで インフラストラクチャをデプロイ

CDK を使用して、VPC、サブネット、Aurora MySQL、セキュリティグループを自動的に作成します。

#### 1. CDKのセットアップ

```bash
# CDK CLIのインストール
npm install -g aws-cdk

# uv を使った Python 環境のセットアップ
cd infrastructure
uv sync

# CDK コマンドは uv run 経由で実行
uv run cdk --version
```

#### 2. CDKブートストラップ（初回のみ）

```bash
export CDK_DEFAULT_ACCOUNT=$(aws sts get-caller-identity --query Account --output text)
export CDK_DEFAULT_REGION=ap-northeast-1
uv run cdk bootstrap
```

#### 3. インフラストラクチャスタックのデプロイ

```bash
uv run cdk deploy
```

デプロイ完了後、CloudFormation の出力から以下の情報が取得できます:
- **VPCId**: VPC ID
- **PublicSubnetIds**: ELB 用パブリックサブネット ID（カンマ区切り）
- **PrivateSubnetIds**: EC2 インスタンス用プライベートサブネット ID（カンマ区切り）
- **WebServerSecurityGroupId**: EB インスタンス用セキュリティグループ ID
- **DatabaseSecurityGroupId**: Aurora MySQL 用セキュリティグループ ID
- **DatabaseClusterEndpoint**: Aurora MySQL Writer エンドポイント（書き込み用）
- **DatabaseReaderEndpoint**: Aurora MySQL Reader エンドポイント（読み取り用）
- **DatabaseName**: データベース名（ebworkspace）
- **DatabaseSecretArn**: 認証情報を含む Secrets Manager の ARN

**データベース認証情報について**

データベースのユーザー名とパスワードは **AWS Secrets Manager** に自動保存されます。

CDK で Aurora を作成すると、以下の情報が Secrets Manager に JSON 形式で保存されます:

```json
{
  "username": "admin",
  "password": "<自動生成されたランダムパスワード>",
  "engine": "mysql",
  "host": "<クラスターエンドポイント>",
  "port": 3306,
  "dbClusterIdentifier": "<クラスターID>"
}
```

### ステップ2: Elastic Beanstalk 環境の作成と設定

#### マルチAZ構成について

このプロジェクトは**マルチAZ（アベイラビリティゾーン）構成**で動作するように設定されています。

**構成の詳細**:
- **VPC**: 2つのAZにパブリックサブネットとプライベートサブネットを配置
- **Aurora MySQL**: PrimaryとReplicaインスタンスが異なるAZに自動配置
  - Primary（Writer）: 書き込み・読み取りを処理
  - Replica（Reader）: 読み取りを処理、Primary障害時に自動昇格
  - Djangoの Database Router により読み取り負荷を自動分散
- **Elastic Beanstalk**:
  - ELB（ロードバランサー）: 2つのAZのパブリックサブネットに配置
  - EC2インスタンス: 2つのAZのプライベートサブネットに配置
  - 最小インスタンス数: 1（コスト最適化）
  - 最大インスタンス数: 2（負荷に応じて自動スケーリング）
  - 配置: 2つのAZに分散

**メリット**:
- 1つのAZに障害が発生しても、サービスは継続稼働
- トラフィックは自動的に正常なAZに振り分けられる
- データベースの読み取り負荷がReplicaに分散され、パフォーマンスが向上
- 高可用性とフォールトトレランスを実現

**設定ファイル**: `.ebextensions/01_multi_az.config`でマルチAZ設定が定義されています。

#### 1. EB 環境の作成（VPC とサブネット指定）

CDK で作成した VPC とサブネットを使用して EB 環境を作成:

スタック名を設定:

```bash
export STACK_NAME="EbWorkspaceInfrastructureStack"
```

CloudFormation から VPC 情報を取得:

```bash
export VPC_ID=$(aws cloudformation describe-stacks \
  --stack-name $STACK_NAME \
  --query 'Stacks[0].Outputs[?OutputKey==`VPCId`].OutputValue' \
  --output text)

export PUBLIC_SUBNETS=$(aws cloudformation describe-stacks \
  --stack-name $STACK_NAME \
  --query 'Stacks[0].Outputs[?OutputKey==`PublicSubnetIds`].OutputValue' \
  --output text)

export PRIVATE_SUBNETS=$(aws cloudformation describe-stacks \
  --stack-name $STACK_NAME \
  --query 'Stacks[0].Outputs[?OutputKey==`PrivateSubnetIds`].OutputValue' \
  --output text)

export WEB_SG=$(aws cloudformation describe-stacks \
  --stack-name $STACK_NAME \
  --query 'Stacks[0].Outputs[?OutputKey==`WebServerSecurityGroupId`].OutputValue' \
  --output text)
```

EB 環境を作成:

```bash
eb create eb-tutorial-dev \
  --vpc.id $VPC_ID \
  --vpc.elbsubnets $PUBLIC_SUBNETS \
  --vpc.ec2subnets $PRIVATE_SUBNETS \
  --vpc.securitygroups $WEB_SG \
  --elb-type application
```

または、`.elasticbeanstalk/config.yml` に直接記載することもできます。

**注**: CDK で作成したセキュリティグループは既に DB への接続を許可しているため、追加のセキュリティグループ設定は不要です。

#### 2. データベース接続情報を EB に設定

**重要**: EB環境を作成した後に、データベース接続情報を設定します。

**リードレプリカ対応**：このプロジェクトは、読み取り負荷を分散するためにAurora Read Replicaを使用します。

```bash
# CloudFormation の出力から情報を取得
export DB_HOST=$(aws cloudformation describe-stacks \
  --stack-name $STACK_NAME \
  --query 'Stacks[0].Outputs[?OutputKey==`DatabaseClusterEndpoint`].OutputValue' \
  --output text)

export DB_READER_HOST=$(aws cloudformation describe-stacks \
  --stack-name $STACK_NAME \
  --query 'Stacks[0].Outputs[?OutputKey==`DatabaseReaderEndpoint`].OutputValue' \
  --output text)

export SECRET_ARN=$(aws cloudformation describe-stacks \
  --stack-name $STACK_NAME \
  --query 'Stacks[0].Outputs[?OutputKey==`DatabaseSecretArn`].OutputValue' \
  --output text)

# Secrets Manager から認証情報を取得
export DB_CREDENTIALS=$(aws secretsmanager get-secret-value \
  --secret-id $SECRET_ARN \
  --query 'SecretString' \
  --output text)

export DB_USERNAME=$(echo $DB_CREDENTIALS | jq -r '.username')
export DB_PASSWORD=$(echo $DB_CREDENTIALS | jq -r '.password')

# Elastic Beanstalk に設定
# RDS_HOSTNAME: Writer エンドポイント（書き込み用）
# RDS_READER_HOSTNAME: Reader エンドポイント（読み取り用）
eb setenv \
  RDS_DB_NAME=ebworkspace \
  RDS_USERNAME=$DB_USERNAME \
  RDS_PASSWORD=$DB_PASSWORD \
  RDS_HOSTNAME=$DB_HOST \
  RDS_READER_HOSTNAME=$DB_READER_HOST \
  RDS_PORT=3306
```

**リードレプリカの動作**:
- **書き込み操作**（INSERT, UPDATE, DELETE）: `RDS_HOSTNAME`（Writer）に送信
- **読み取り操作**（SELECT）: `RDS_READER_HOSTNAME`（Reader）に送信
- Database Routerが自動的に振り分けを行うため、アプリケーションコードの変更は不要

**認証情報を直接確認したい場合**:

```bash
# Secrets Manager の内容を表示
aws secretsmanager get-secret-value \
  --secret-id $SECRET_ARN \
  --query 'SecretString' \
  --output text | jq .
```

### ステップ3: Django アプリケーションのデプロイ

#### uvを使ったデプロイについて

このプロジェクトでは、Elastic Beanstalk上でも**uv**を使用して依存関係をインストールします。

**メリット**:
- 従来のpipより高速（最大10-100倍）
- `pyproject.toml` + `uv.lock` でバージョン固定
- ビルドの再現性が向上

#### 1. 変更をコミット

```bash
git add .
git commit -m "Configure Aurora MySQL integration"
```

#### 2. Elastic Beanstalkにデプロイ

```bash
eb deploy
```

**注**: データベースマイグレーションは `.ebextensions/03_db_migrate.config` により自動実行されます。

#### 3. 管理者ユーザーの作成

初回デプロイ後、管理者ユーザーを作成します:

```bash
eb ssh

# インスタンス内で実行
cd /var/app/current
source /var/app/venv/*/bin/activate

# 管理者ユーザーの作成
python src/manage.py createsuperuser

exit
```

## トラブルシューティング

### 依存関係のインストールエラー

uvでの依存関係インストールに失敗する場合:

1. `pyproject.toml` と `uv.lock` が正しくコミットされているか確認
2. ログで以下を確認:
   ```bash
   eb logs | grep "uv"
   ```

### 接続エラー

1. **セキュリティグループを確認**: EB環境からAuroraへの3306ポートが許可されているか
2. **VPCを確認**: AuroraとEB環境が同じVPCにあるか
3. **環境変数を確認**: `eb printenv` で環境変数が正しく設定されているか確認

### ログの確認

```bash
# Elastic Beanstalkログ
eb logs

# 特定のログファイルを確認
eb ssh
sudo tail -f /var/log/eb-engine.log
sudo tail -f /var/log/eb-activity.log
```

## ローカル開発環境のセットアップ（uv使用）

ローカルでuvを使って開発する場合:

```bash
# プロジェクトルートで依存関係をインストール
uv sync

# Django開発サーバーを起動
uv run python src/manage.py runserver

# マイグレーションを実行
uv run python src/manage.py migrate

# 管理者ユーザーを作成
uv run python src/manage.py createsuperuser

# テストを実行
uv run python src/manage.py test
```

## コスト最適化

### マルチAZ構成のコスト

**主なコスト要素**:
- **NAT Gateway**: 1つ（コスト削減のため）
- **Aurora MySQL Serverless v2**: ACUに応じて変動
- **EC2インスタンス**: t3.micro × 最小1、最大2
- **Application Load Balancer**: 固定コスト

**注**: 具体的な料金は[AWS料金計算ツール](https://calculator.aws/)で見積もることをお勧めします。

### 環境別の推奨設定

**開発環境（現在の設定）**:
- Aurora Serverless v2: 0.5-1 ACU
- EC2インスタンス: MinSize=1, MaxSize=2
- マルチAZ配置でコストと可用性のバランスを取る
- 不要な時間帯は環境を停止してコスト削減

**本番環境（高トラフィック想定）**:
- Aurora Serverless v2: 1-4 ACU（自動スケーリング）
- EC2インスタンス: MinSize=2, MaxSize=4（各AZに最低1つ保証）
- NAT Gatewayを2つに増やす（各AZに1つ、高可用性最優先）

**スケールアップ方法**:
`.ebextensions/01_multi_az.config` で以下を変更:
```yaml
MinSize: 2  # 1 → 2に変更
MaxSize: 4  # 2 → 4に変更
```

## オプション: 既存データの移行

既存のSQLiteデータをAuroraに移行する場合は、以下の手順を実行します:

```bash
# ローカルでデータをエクスポート
uv run python src/manage.py dumpdata > data.json

# 本番環境にアップロードしてインポート
eb ssh
cd /var/app/current
source /var/app/venv/*/bin/activate

# データをロード
python src/manage.py loaddata /tmp/data.json

exit
```

## インフラストラクチャの削除

デプロイしたリソースを削除する場合は、以下の手順に従ってください。

### 重要な注意事項

- **データが完全に削除されます**: Aurora MySQLに保存されているすべてのデータが削除されます
- **バックアップを推奨**: 重要なデータがある場合は、削除前に必ずバックアップを取得してください
- **削除順序が重要**: 依存関係があるため、以下の順序で削除する必要があります

### データのバックアップ（オプション）

削除前にデータをバックアップする場合:

```bash
# EB環境からデータをエクスポート
eb ssh

cd /var/app/current
source /var/app/venv/*/bin/activate
python src/manage.py dumpdata > /tmp/backup.json

exit

# ローカルにダウンロード
eb ssh --command "cat /tmp/backup.json" > backup-$(date +%Y%m%d).json
```

### ステップ1: Elastic Beanstalk 環境の削除

CDKスタックを削除する前に、まずElastic Beanstalk環境を削除します。

```bash
# 現在の環境を確認
eb status

# EB環境を削除（環境名を確認してから実行）
eb terminate eb-tutorial-dev

# 確認プロンプトで 'eb-tutorial-dev' を入力して削除を確定
```

**注**: 環境の削除には5〜10分程度かかります。

### ステップ2: CDK スタックの削除

EB環境の削除が完了したら、CDKで作成したインフラストラクチャを削除します。

```bash
cd infrastructure

# スタックの削除
uv run cdk destroy

# 確認プロンプトで 'y' を入力して削除を確定
```

削除される主なリソース:
- VPC（パブリック/プライベートサブネット、NAT Gateway含む）
- Aurora MySQL Serverless v2 クラスター
- セキュリティグループ
- Secrets Manager（データベース認証情報）

**注**: スタックの削除には5〜15分程度かかります。

### ステップ3: 削除の確認

```bash
# CloudFormationスタックが削除されたことを確認
aws cloudformation describe-stacks --stack-name EbWorkspaceInfrastructureStack

# エラーメッセージ（スタックが存在しない）が表示されればOK:
# An error occurred (ValidationError) when calling the DescribeStacks operation:
# Stack with id EbWorkspaceInfrastructureStack does not exist

# EB環境が削除されたことを確認
eb status

# エラーメッセージ（環境が存在しない）が表示されればOK
```

### トラブルシューティング

#### スタック削除がFAILEDになる場合

CDKスタックの削除が失敗する場合、以下を確認してください:

1. **EB環境が完全に削除されているか確認**
   ```bash
   aws elasticbeanstalk describe-environments \
     --query 'Environments[?Status!=`Terminated`]'
   ```

2. **手動で作成したリソースがVPCに残っていないか確認**
   - EC2インスタンス
   - ENI（Elastic Network Interface）
   - Lambda関数

   これらが残っている場合、手動で削除してから再度 `cdk destroy` を実行

3. **CloudFormationコンソールでエラー詳細を確認**
   ```bash
   # エラーの詳細を確認
   aws cloudformation describe-stack-events \
     --stack-name EbWorkspaceInfrastructureStack \
     --max-items 20
   ```

#### 強制削除（最終手段）

通常の削除方法で解決しない場合、CloudFormationコンソールから手動で削除:

1. AWS マネジメントコンソールにログイン
2. CloudFormation サービスに移動
3. スタック `EbWorkspaceInfrastructureStack` を選択
4. 「削除」ボタンをクリック
5. 削除に失敗したリソースをスキップするオプションを使用

## 参考資料

- [uv - 高速Pythonパッケージマネージャー](https://docs.astral.sh/uv/)
- [Django Deployment Checklist](https://docs.djangoproject.com/en/5.2/howto/deployment/checklist/)
- [Elastic Beanstalk Python Platform](https://docs.aws.amazon.com/elasticbeanstalk/latest/dg/create-deploy-python-apps.html)
- [Amazon Aurora Serverless v2](https://docs.aws.amazon.com/AmazonRDS/latest/AuroraUserGuide/aurora-serverless-v2.html)
