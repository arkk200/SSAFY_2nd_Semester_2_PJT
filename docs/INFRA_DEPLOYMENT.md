# 인프라 운영 가이드 (Docker Compose)

## 왜 필요한가

AutoFit은 백엔드 API, 대시보드, DB, 캐시, 모니터링이 분리된 다중 서비스 구조다.
따라서 **개발/배포 모두에서 컨테이너 오케스트레이션 계층이 필수**다.

- 개발: 팀원 환경 편차를 줄이고 재현 가능한 로컬 실행을 보장
- 배포: 앱/DB/관측 스택을 동일 네트워크로 묶어 운영 복잡도 감소
- 관측: Prometheus + Grafana를 동일한 방법으로 즉시 기동 가능

## 파일 구조

- 공통: `infra/docker-compose.yml`
- 개발 오버레이: `infra/docker-compose.dev.yml`
- 배포 오버레이: `infra/docker-compose.prod.yml`
- 게이트웨이(Nginx): `infra/nginx/dev.gateway.conf`, `infra/nginx/prod.gateway.conf`
- 모니터링: `infra/prometheus/prometheus.yml`, `infra/grafana/provisioning/*`

## 사전 준비

1. Docker Desktop 또는 Docker Engine + Compose Plugin 설치
2. 루트 `.env` 파일 준비
   - `.env.example`를 복사해 `.env` 생성
   - 배포 환경에서는 `JWT_SECRET_KEY`, `GRAFANA_ADMIN_PASSWORD`를 반드시 강한 값으로 변경

## 개발 환경 실행

```bash
make dev-up
```

접속 주소:

- 게이트웨이: `http://localhost`
- 백엔드 직통: `http://localhost:8000`
- 대시보드 dev server 직통: `http://localhost:5173`
- Prometheus: `http://localhost:9090`
- Grafana: `http://localhost:3001`

종료:

```bash
make dev-down
```

## 배포 환경 실행

```bash
make prod-up
```

접속 주소:

- 게이트웨이: `http://localhost`
- Prometheus(로컬 바인딩): `http://127.0.0.1:9090`
- Grafana(로컬 바인딩): `http://127.0.0.1:3001`

종료:

```bash
make prod-down
```

## 운영 체크리스트

- `backend-migrate`가 성공 종료되었는지 확인
- `backend` 헬스체크(`GET /api/v1/health`)가 green인지 확인
- `prometheus`에서 `backend` 타깃이 UP인지 확인
- Grafana의 `AutoFit 개요` 대시보드가 자동 로드되는지 확인

## 셀프테스트

```bash
./infra/scripts/self-test.sh
```

환경별 URL이 다르면 아래 환경변수로 덮어쓸 수 있다.

- `AUTOFIT_BASE_URL`
- `AUTOFIT_PROMETHEUS_URL`
- `AUTOFIT_GRAFANA_URL`
