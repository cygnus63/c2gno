# 코드베이스 구조 규칙 (Conventions)

> 리팩토링(2026-12) 시 정의된 규칙. 새 코드는 이 규칙을 따른다.
> **제1원칙: 외부에서 관찰 가능한 동작(URL·응답·렌더링)은 바꾸지 않는다.**

## 1. 최상위

| 경로 | 역할 |
|---|---|
| `backend/` | FastAPI API 서버 (Docker 이미지 단위) |
| `frontend/visitor/` | 공개 사이트 정적 파일 → nginx `/`, `/assets/visitor/` |
| `frontend/admin/` | 관리자 콘솔 정적 파일 → nginx `/admin/`, `/assets/admin/` |
| `infra/` | nginx 설정, 운영 스크립트 |
| `docs/` | 문서 |

## 2. 백엔드 (`backend/app/`)

```
app/
├── main.py            # 진입점(uvicorn backend.app.main:app) — 앱 조립만. 위치 고정
├── models.py          # SQLAlchemy 모델 (DB 스키마)
├── schemas.py         # Pydantic 요청/응답 스키마 (API 계약)
├── routes/            # HTTP 계층: 요청 파싱 → 서비스 호출 → 응답
│   ├── public.py      #   /api/public/*
│   ├── pages.py       #   /health, /exhibitions/{slug} (API 외 HTML·헬스)
│   └── admin/         #   /api/admin/*  (리소스별 1파일)
├── services/          # 도메인 로직 (도메인 명사 1개 = 1파일)
├── middleware/        # HTTP 미들웨어 (main.py에서 등록)
├── core/              # 프레임워크 공통 인프라 (설정·DB·보안·의존성·HTTP 유틸)
└── assets/            # 백엔드가 직접 읽는 번들 파일 (워터마크 로고 등)
```

- **routes**: 라우트 함수 이름은 OpenAPI `operationId`에 쓰이므로 변경하지 않는다. 라우트 등록 순서도 매칭 우선순위에 영향을 주므로 유지한다(예: `/exhibitions/reorder`는 `/exhibitions/{id}`보다 먼저).
- **services**: FastAPI `Request`/`Depends`에 의존하지 않는 순수 도메인 로직을 둔다.
- **core**: 도메인 지식이 없는 공통 인프라만 둔다.
- 모듈 이름은 `snake_case` 도메인 명사(`backup.py`, `scheduler.py`, `telegram.py`).

## 3. 프론트엔드 (`frontend/{visitor,admin}/`)

```
frontend/<app>/
├── <page>.html        # 페이지 마크업 — URL에 직접 매핑되므로 이동·개명 금지
├── <page>.js          # 페이지 진입 스크립트(type="module") — URL 고정
├── styles.css         # 앱 단일 스타일시트 — URL 고정
├── lib/               # 앱 내부 공유 모듈 (부수효과 없는 순수 함수/상수만)
└── *.png|jpg|ico      # 정적 에셋 — URL 고정
```

- 같은 앱 안의 중복 로직은 `lib/`로 단일화한다. **visitor ↔ admin 간 공유는 하지 않는다**(서로 다른 nginx 루트로 배포됨).
- `lib/` 모듈은 import 시점에 DOM 조작·이벤트 등록 등 부수효과가 없어야 한다(평가 순서 무관성 보장).
- HTML `<head>`의 인라인 테마 초기화 스크립트는 FOUC 방지를 위해 인라인 유지(외부 파일로 빼지 않음).

## 4. URL / API 네이밍 규칙

신규 엔드포인트에 적용:

```
/api/{audience}/{resource-복수형}[/{id}][/{sub-resource | action}]
audience ∈ { public, admin }     — 인증 경계와 일치
경로 세그먼트는 kebab-case       — 예: /system/reload-scheduler
쿼리 파라미터는 snake_case
```

**기존 URL은 외부 계약이므로 동결**한다. 규칙과 어긋나는 기존 경로는 `docs/REFACTOR_REPORT.md`의 "보류 항목"에 기록한다.
