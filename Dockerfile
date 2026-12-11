# SPDX-License-Identifier: AGPL-3.0-or-later
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    EQOA_DB=/data/eqoa_hive.db \
    BACKUP_DIR=/data/backups \
    KB_DIR=/app/kb

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY *.py ./
COPY kb ./kb

RUN useradd --uid 10001 --create-home hive && mkdir -p /data && chown hive /data
USER hive
VOLUME /data

CMD ["python", "bot.py"]
