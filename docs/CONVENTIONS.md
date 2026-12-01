# 코드베이스 구조 규칙 (Conventions)

> 리팩토링(2026-12) 시 정의된 규칙. 새 코드는 이 규칙을 따른다.
> **제1원칙: 외부에서 관찰 가능한 동작(URL·응답·렌더링)은 바꾸지 않는다.**

## 1. 최상위

| 경로 | 역할 |
|---|---|
| `backend/` | FastAPI API 서버 (Docker 이미지 단위, `COPY backend/app`) |
| `frontend/visitor/` | 공개 사이트 정적 파일 → nginx `/`, `/assets/visitor/` |
| `frontend/admin/` | 관리자 콘솔 정적 파일 → nginx `/admin/`, `/assets/admin/` |
| `infra/` | nginx 설정, 운영 스크립트 |
| `docs/` | 문서 |

`docker-compose.yml`이 `frontend/admin`, `frontend/visitor` **폴더 전체**를 nginx에 마운트하므로, 하위 폴더(`lib/`)를 만들어도 폴더 단위 배포라면 함께 올라간다.

## 2. 백엔드 (`backend/app/`)

```
app/
├── main.py            # 진입점(uvicorn backend.app.main:app) — 앱 조립만. 위치 고정
├── backup_cli.py      # 진입점(python -m backend.app.backup_cli) — infra/scripts가 호출. 위치 고정
├── models.py          # SQLAlchemy 모델 (DB 스키마)
├── schemas.py         # Pydantic 요청/응답 스키마 (API 계약)
├── routes/            # HTTP 계층: 요청 파싱 → 서비스 호출 → 응답
│   ├── public.py      #   /api/public/*
│   ├── cities.py      #   /api/public/cities
│   ├── pages.py       #   /health, /exhibitions/{slug} (API 외 HTML·헬스)
│   ├── media.py       #   /media/derived/{folder}/{filename}
│   └── admin/         #   /api/admin/*  (리소스별 1파일, __init__.py가 include 순서를 고정)
├── services/          # 도메인 로직 (도메인 명사 1개 = 1파일). HTTP Request/Depends에 의존하지 않음
├── middleware/        # HTTP 미들웨어 (main.py에서 등록)
├── core/              # 도메인 지식이 없는 공통 인프라 (설정·DB·보안·의존성·레이트리밋·유지보수 락)
└── assets/            # 백엔드가 직접 읽는 번들 파일 (워터마크 로고, 도시 데이터)
```

- **routes**: 라우트 함수 이름은 OpenAPI `operationId`에 쓰이므로 변경하지 않는다. **라우트 등록 순서도 매칭 우선순위에 영향**을 주므로 유지한다(예: `PATCH /exhibitions/reorder`는 `/exhibitions/{id}`보다 먼저, `main.py`의 include 순서는 admin → public → cities → pages → media).
- **services**: 의존 방향은 `routes → services → core/models`. 역방향 import 금지.
- **스크립트로 실행되는 파일**(`services/image_worker.py`)은 별도 프로세스로 돌기 때문에 패키지 import를 쓰지 않는다. 같은 폴더의 `storage.py`가 `Path(__file__).with_name(...)`로 찾으므로 **두 파일은 같은 폴더에 둔다**. 이 파일이 읽는 `assets/logo_white.png` 경로는 `__file__` 기준 상대 경로이므로 파일을 옮길 때 함께 확인한다.
- 모듈 이름은 `snake_case` 도메인 명사(`backup.py`, `scheduler.py`, `telegram.py`).

## 3. 프론트엔드 (`frontend/{visitor,admin}/`)

```
frontend/<app>/
├── <page>.html        # 페이지 마크업 — URL에 직접 매핑되므로 이동·개명 금지
├── <page>.js          # 페이지 진입 스크립트(type="module") — URL 고정
├── styles.css         # 앱 단일 스타일시트 — URL 고정
├── <shared>.js        # 이미 배포된 공유 모듈(request.js, masonry.js, shared.js …) — URL 고정(아래 참고)
├── lib/               # 새로 만드는 앱 내부 공유 모듈 (import 시 부수효과 없는 순수 함수/상수만)
└── *.png|jpg|ico      # 정적 에셋 — URL 고정
```

- **`?v=YYYYMMDD` 캐시버스터**: 이 프로젝트는 모든 스크립트·import URL에 `?v=`를 붙여 배포한다.
  - 새로 만드는 import도 같은 방식을 따른다.
  - **같은 모듈은 항상 같은 `?v=` 문자열로 import한다.** 다르면 브라우저가 모듈을 두 번 로드해 모듈 안의 상태(예: `masonry.js`의 대기열)가 갈라진다.
  - 이미 배포된 공유 모듈(`request.js`, `masonry.js` 등)에 export를 추가하지 않는다. `?v=`를 올리지 않은 채 추가하면, 캐시된 옛 파일에서 "does not provide an export" 오류가 난다. 새 기능은 새 파일(`lib/`)에 둔다.
- **visitor ↔ admin 공유**: 원칙은 공유하지 않는 것이지만, admin이 `/assets/visitor/request.js`, `storage.js`, `dialogs.js`, `countries.js`를 이미 import한다(리팩토링 이전부터). 이 URL은 동결하고 새 교차 import는 만들지 않는다.
- `lib/` 모듈은 import 시점에 DOM 조작·이벤트 등록·storage 읽기가 없어야 한다. 부수효과는 호출하는 쪽이 명시적으로 `bindXxx()` 같은 함수를 호출해 일으킨다.
- HTML `<head>`의 인라인 테마 초기화 스크립트와 `transitions.js`(classic script)는 화면 깜빡임(FOUC) 방지를 위해 인라인/동기 로드를 유지한다.
- 백엔드 `routes/pages.py`가 `/exhibition.js?v=…`, `/styles.css?v=…`, `/transitions.js?v=…` 주소를 HTML에 직접 넣는다. 이 파일들의 이름·위치를 바꾸면 백엔드도 같이 바꿔야 한다.

## 4. URL / API 네이밍 규칙

신규 엔드포인트에 적용:

```
/api/{audience}/{resource-복수형}[/{id}][/{sub-resource | action}]
audience ∈ { public, admin }     — 인증 경계와 일치
경로 세그먼트는 kebab-case       — 예: /system/reload-scheduler
쿼리 파라미터는 snake_case
```

**기존 URL은 외부 계약이므로 동결**한다. 규칙과 어긋나는 기존 경로는 `docs/REFACTOR_REPORT.md`의 "보류 항목"에 기록한다.
