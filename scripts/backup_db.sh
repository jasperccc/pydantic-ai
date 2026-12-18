#!/usr/bin/env bash
# PostgreSQL 备份：用 pg_dump 自定义格式导出到 backups/workbench-<时间>.dump，默认保留最近 14 份。
# 用法：scripts/backup_db.sh [保留份数]
# 建议加进宿主机 crontab，例如每天 03:00：0 3 * * * cd /path/to/pydantic-ai && scripts/backup_db.sh >> data/backup.log 2>&1
set -euo pipefail

cd "$(dirname "$0")/.."

KEEP="${1:-${BACKUP_KEEP:-14}}"
BACKUP_DIR="${BACKUP_DIR:-backups}"

if [[ -f .env ]]; then
  set -a
  # shellcheck disable=SC1091
  source .env
  set +a
fi

PG_USER="${POSTGRES_USER:-app}"
PG_DB="${POSTGRES_DB:-workbench}"

mkdir -p "$BACKUP_DIR"
STAMP="$(date +%Y%m%d-%H%M%S)"
TARGET="$BACKUP_DIR/workbench-${STAMP}.dump"
TMP="$TARGET.tmp"

# 先写临时文件，成功后再改名，避免中断留下半截备份
if ! docker compose exec -T postgres pg_dump -U "$PG_USER" -d "$PG_DB" --format=custom --no-owner > "$TMP"; then
  rm -f "$TMP"
  echo "备份失败：pg_dump 执行出错（postgres 容器是否在运行？）" >&2
  exit 1
fi

mv "$TMP" "$TARGET"
echo "备份完成：${TARGET}（$(du -h "$TARGET" | cut -f1)）"

# 只清理本脚本生成的 workbench-*.dump，保留最近 $KEEP 份
if [[ "$KEEP" =~ ^[0-9]+$ ]] && (( KEEP > 0 )); then
  ls -1t "$BACKUP_DIR"/workbench-*.dump 2>/dev/null | tail -n +$((KEEP + 1)) | while read -r old; do
    rm -f -- "$old"
    echo "已清理旧备份：$old"
  done
fi
