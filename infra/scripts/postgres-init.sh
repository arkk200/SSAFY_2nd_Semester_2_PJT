#!/bin/sh
set -eu

# PostgreSQL 최초 초기화 시 테스트 DB를 함께 생성한다.
# 이미 존재하는 경우에는 아무 작업도 하지 않는다.

if [ -z "${POSTGRES_TEST_DB:-}" ]; then
  echo "POSTGRES_TEST_DB가 비어 있어 테스트 DB 생성을 건너뜁니다."
  exit 0
fi

psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<-EOSQL
SELECT 'CREATE DATABASE "${POSTGRES_TEST_DB}"'
WHERE NOT EXISTS (
  SELECT 1 FROM pg_database WHERE datname = '${POSTGRES_TEST_DB}'
)\gexec
EOSQL

echo "테스트 DB 준비 완료: ${POSTGRES_TEST_DB}"
