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

COPY . .

RUN python manage.py collectstatic --noinput

EXPOSE 8000

CMD ["bash", "-c", "python manage.py migrate && gunicorn --bind 0.0.0.0:8000 --workers 2 todo_project.wsgi:application"]
