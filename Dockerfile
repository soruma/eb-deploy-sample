FROM python:3.11-slim

WORKDIR /app

# システムパッケージをインストール
RUN apt-get update && apt-get install -y \
    gcc \
    libssl-dev \
    libffi-dev \
    mariadb-client \
    && rm -rf /var/lib/apt/lists/*

# Python 依存パッケージをインストール
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# アプリケーションコードをコピー
COPY . .

# 静的ファイルを収集
RUN python manage.py collectstatic --noinput || true

# マイグレーション実行
RUN python manage.py migrate || true

# 開発サーバーを起動
EXPOSE 8000

CMD ["python", "manage.py", "runserver", "0.0.0.0:8000"]
