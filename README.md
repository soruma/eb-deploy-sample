# ministack-1st

Django + MySQL + Redis + ministack で構成したタスク管理アプリです。

## 構成

| サービス | 説明 |
| --- | --- |
| `django-todo` | Django 4.2 製の TODO アプリ（ポート 8000） |
| `mysql` | MySQL 8.0 — タスクデータの永続化 |
| `redis` | Redis 7 — ministack のバックエンド |
| `ministack` | AWS 互換のローカルクラウド環境（ポート 4566） |

## 機能

- タスクの作成 / 一覧 / 更新 / 削除
- ステータス管理（未着手 / 処理中 / 完了）
- カテゴリ・期限の設定
- DB は環境変数で MySQL / SQLite を切り替え可能

## API エンドポイント

| メソッド | パス | 説明 |
| --- | --- | --- |
| GET | `/tasks/` | タスク一覧取得 |
| POST | `/tasks/create/` | タスク作成 |
| PUT | `/tasks/<id>/update/` | タスク更新 |
| PATCH | `/tasks/<id>/status/` | ステータス変更 |
| DELETE | `/tasks/<id>/delete/` | タスク削除 |

## 起動方法

### Docker Compose（推奨）

```bash
docker compose up -d
```

起動後、<http://localhost:8000> でアクセスできます。

初回起動時は MySQL の準備が整うまで少し時間がかかります。

### ローカル起動（SQLite）

```bash
# 仮想環境を作成・有効化
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate

# 依存パッケージのインストール
pip install -r requirements.txt

# DB マイグレーション
python manage.py migrate

# 開発サーバー起動
python manage.py runserver
```

起動後、<http://localhost:8000> でアクセスできます。

## 停止

```bash
docker compose down
```

データを含めて完全に削除する場合:

```bash
docker compose down -v
```
