# 리팩토링 보고서 (2026-12-02, main 머지 반영)

규칙: [`docs/CONVENTIONS.md`](./CONVENTIONS.md) · 원칙: 외부에서 관찰 가능한 동작·UI 완전 보존

## 0. 머지 방식 요약

이 브랜치는 v0.1.0(`8b21af1`)에서 갈라졌고, `main`은 그 뒤로 커밋 17개(지도·지구본, 다중 위치, 백업 유지보수 모드, 이미지 워커 격리, 보안·접근성 강화 등)가 쌓여 있었다. 그래서 **동작(내용)은 main을 기준**으로 하고, **구조(위치)는 이 리팩토링 규칙**으로 다시 적용했다.

- 백엔드: main의 코드 본문을 **바이트 단위로 그대로** 새 위치로 옮기고 import 경로만 갱신했다(스크립트로 기계적으로 처리).
- 프론트: 충돌한 JS 4개를 main 버전으로 시작해, main이 이미 합쳐 둔 것은 그대로 두고 **남은 중복만** 다시 통합했다.
- 이 브랜치에서 한 통합 중 main이 같은 목적으로 먼저 해낸 것(스케줄러 설정 읽기, 클라이언트 IP, 업로드 큐, 콘텐츠 응답 등)은 **main의 구현을 채택**하고 내 구현은 버렸다.

## 1. 검증 방법 (실행 기반 검증 없음)

| 대상 | 수단 | 결과 |
|---|---|---|
| 백엔드 본문 | main의 최상위 블록 219개가 새 트리에 import 줄을 제외하고 바이트 동일한지 대조(AST) | **불일치 0건** (의도한 경로 수정 3곳만 허용) |
| 백엔드 라우트 | 라우트 표(메서드·경로·함수명·status·response_model·인자·**등록 순서**) 추출 후 main과 diff | **동일** (라우트 39개) |
| 백엔드 | 구문 컴파일 · pyflakes · 상대 import 이름 해석(AST) | 통과. pyflakes 3건은 main에도 있던 것(`noqa` import 1, 미사용 `global` 2) |
| 프론트 | 모든 ES import의 대상 파일 존재 + 이름 export 여부 + HTML `<script src>` 존재 (`?v=` 제거 후) | **47개 import, 문제 0건** |
| 프론트 | `tsc --noEmit --allowJs --checkJs` (main 기준선 대비) | `TS2304`(이름 없음) 23 → 23, `TS2322`·`TS2345` 동일. `TS2307` 24 → 40은 tsc가 `?v=` 쿼리 import를 못 읽는 노이즈(위 import 검사로 실제 문제 없음을 확인) |
| 프론트 | `node --check` (ESM 모드) | 전체 통과 |

pytest, 빌드, 브라우저 실행은 지시에 따라 하지 않았다. `main`이 `backend/tests/`를 추적에서 제외(.gitignore)했으므로 이 머지에서도 추적하지 않는다.

## 2. 변경 요약

### 백엔드: 이동 (본문 동일)
| Before | After |
|---|---|
| `config.py` · `database.py` · `deps.py` | `core/config.py` · `core/database.py` · `core/deps.py` |
| `auth.py` | `core/security.py` |
| `limiter.py` · `maintenance.py` | `core/limiter.py` · `core/maintenance.py` |
| `monitoring.py` (LogBudget) | `middleware/monitoring.py` |
| `backup_service.py` | `services/backup.py` |
| `media.py` | `services/photo_metadata.py` |
| `storage.py` · `image_worker.py` | `services/storage.py` · `services/image_worker.py` (같은 폴더 유지) |
| `scheduler.py` · `telegram.py` · `ua_parser.py` | `services/…` |
| `logo_white.png` · `cities_grouped.json` | `assets/…` |
| `backup_cli.py` | 위치 유지 (infra 스크립트의 `python -m backend.app.backup_cli` 진입점), import만 갱신 |

경로를 직접 계산하는 두 곳은 같이 고쳤다. `image_worker.py`의 로고 경로(로고가 없으면 오류 없이 워터마크를 생략하므로 확인이 중요)와 `routes/cities.py`의 JSON 경로.

### 백엔드: 분할
- `services.py` → `services/{site_content, accounts, serializers, photos, exhibitions, geocoding}.py`
- `routes/admin.py`(738줄) → `routes/admin/{auth, exhibitions, photos, content, backups, system}.py` — 원래 등록 순서 그대로 `__init__.py`에서 include
- `routes/public.py`에서 `render_exhibition_html` 분리 → `routes/pages.py`
- `main.py`(246줄 → 103줄): 트래픽 미들웨어 → `middleware/traffic.py`, `/health`·`/exhibitions/{slug}` → `routes/pages.py`, `/media/derived/…` → `routes/media.py`

### 백엔드: 중복 통합
| 통합 결과 | 대체한 중복 |
|---|---|
| `services/exhibitions.get_exhibition_with_photos` | 동일한 "전시+사진 id 조회" 쿼리 4곳 |
| `models.utcnow_naive()` 사용 | `datetime.now(UTC).replace(tzinfo=None)` 직접 호출 7곳 (함수 정의가 똑같음) |

main이 이미 해 둔 통합(스케줄러 설정, 클라이언트 IP + 신뢰 프록시 검사, 업로드 큐, 콘텐츠 응답, 공개 전시 조회)은 그대로 두었다.

### 프론트 admin
- 이 브랜치가 만들었던 `lib/{api,auth,html,theme,toast}.js` **5개를 삭제**했다. main의 `shared.js`가 같은 역할을 하며 인증 방식(Bearer → HttpOnly 쿠키)이 달라져 옛 코드는 쓸 수 없다.
- `app.js`·`settings.js`에 글자 그대로 복사돼 있던 3개 블록(옛 토큰 삭제, 로그아웃 버튼, 테마 토글)을 `shared.js`의 `purgeLegacyAdminToken`, `bindLogoutButton`, `bindThemeToggle`로 합쳤다. 호출 위치는 원래 코드 위치와 같다.

### 프론트 visitor (`lib/` 재구성)
| 모듈 | 내용 | 대체한 중복 |
|---|---|---|
| `lib/dom.js` · `html.js` | `qs`, `escapeHtml` | app.js · exhibition.js |
| `lib/http.js` | `requestJson` | 두 파일의 동일 래퍼 |
| `lib/media.js` | `createMasonryObserver` | 두 파일의 동일 옵저버 |
| `lib/ui.js` | `setupHamburger(getCopy)`, `bindFooterLoginTrigger`, `bindUploadPreview`, `submitOnce` | 두 파일의 동일 블록 |
| `lib/location.js` | `formatPlace` | "도시, 국가" 문자열 4곳 |
| `lib/admin.js` | `loginFormHtml` | 로그인 폼 마크업(치환 후 바이트 동일 확인) |

이 브랜치가 만들었던 `lib/storage.js`와 mock 코드는 삭제했다(main의 `storage.js`와 `masonry.js`/`reveal.js`가 대체).

### 가시성 (선택 항목)
`app.js`, `exhibition.js`, admin `app.js`·`settings.js`, 두 `styles.css`, `main.py` 상단에 "자주 수정하는 UI vs 고정 셸" 섹션 인덱스 주석을 달았다. CSS 규칙과 실행 순서가 있는 문장은 옮기지 않았다.

## 3. 구조 Before / After

```
Before (v0.1.0)                          After (main 머지 후)
backend/app/                             backend/app/
├── 15개 모듈이 한 폴더                   ├── main.py (103줄, 조립만) · backup_cli.py · models.py · schemas.py
│   (auth, config, database, deps,       ├── routes/   public · cities · pages · media · admin/{auth,exhibitions,photos,
│    media, storage, telegram, …)        │             content,backups,system}
├── routes/admin.py (510→738줄)          ├── services/ site_content · accounts · serializers · photos · exhibitions ·
└── services.py                          │             geocoding · storage · image_worker · photo_metadata · backup ·
                                         │             scheduler · telegram · ua_parser
(main에서 추가: limiter, monitoring,     ├── middleware/ traffic · monitoring
 maintenance, image_worker, ua_parser,   ├── core/     config · database · security · deps · limiter · maintenance
 backup_cli, routes/cities …)            └── assets/   logo_white.png · cities_grouped.json

frontend/admin/                          frontend/admin/
├── app.js · settings.js (복사 중복)      ├── app.js · settings.js · shared.js (공통 블록 3개 추가) · countries.js
└── html · css                           └── html · css (주석만)

frontend/visitor/                        frontend/visitor/
├── app.js · exhibition.js (복사 중복)    ├── app.js · exhibition.js · map.js · exhibition-entry.js · html · css
├── (main) request/masonry/reveal/        ├── request/masonry/reveal/status/storage/dialogs/transitions/countries.js  (main 것, 이동 안 함)
│   status/storage/dialogs …             └── lib/ admin · dom · html · http · location · media · ui
```

공개 URL(HTML·JS·CSS·이미지 경로, API 경로)과 `?v=` 값은 하나도 바꾸지 않았다.

## 4. 최적화 권장사항 (미수행)

### 백엔드
1. 텔레그램 전송마다 DB 세션을 열어 토글을 확인하고 `httpx.AsyncClient`도 새로 만든다. 클라이언트 재사용과 설정 캐시가 가능하다.
2. 관리자 `GET /api/admin/exhibitions`는 모든 전시의 모든 사진을 직렬화한다(공개 목록은 main이 요약 응답으로 이미 줄였다).
3. `_validate_image_uploads`는 `file.size`만 확인하고, 이후 `await file.read()`로 전체를 메모리에 올린다(상한 20MB는 있음).
4. `delete_backup`, `download_backup`이 같은 파일명 검증식을 각자 갖고 있다(`restore_backup`은 더 엄격한 별도 검증). 한 함수로 합칠 수 있으나 검증 강도가 달라 보류.
5. `_cookie_secure()`가 매 요청 `get_settings()`를 호출한다(캐시되어 있어 영향은 작음).

### 프론트
6. **모듈 요청 증가**: 이번 `lib/` 분리로 페이지마다 모듈 요청이 늘었다(visitor 7개). `<link rel="modulepreload">`나 릴리즈 시 번들링을 권장. visitor `/` 위치에는 Cache-Control 헤더가 없다.
7. **GA 중복 로드 가능성**: HTML에 하드코딩된 gtag와 `bootAnalytics`의 동적 로드가 겹칠 수 있다.
8. **리스너 누적**: `exhibition.js`는 관리자 새로고침마다 `loadExhibition`이 document·window 리스너를 다시 등록하고, 햄버거 버튼에는 click 핸들러가 두 개 붙는다(`bindPageActions` + `setupHamburger`).
9. **masonry**: 카드마다 강제 reflow가 발생하고 resize 핸들러에 디바운스가 없다(ResizeObserver와 중복).
10. `URL.createObjectURL` 미리보기를 해제하지 않는다.
11. `map.js`가 `app.js`와 1,252줄짜리 `countries.js`를 함께 로드하고 d3/topojson을 CDN에서 가져온다. `getCitiesData`는 실패를 `[]`로 영구 캐시해 재시도하지 않는다(`app.js`는 재시도 가능).
12. admin: 로그인 화면이 대시보드 코드와 `COUNTRY_DATA`(22KB)까지 모두 로드한다. `populateCountrySelect`는 위치 행을 추가할 때마다 전체를 다시 정렬한다. 백업 폴링이 겹칠 수 있고 페이지가 숨겨져도 계속된다.
13. admin 행 렌더링은 버튼마다 리스너를 붙이고(이벤트 위임 가능), `pollPhoto`는 사진마다 폴링한다.
14. 에셋: `profile_dark.jpg`(822KB), `profile.jpg`(396KB), `logo_black.png`(110KB)를 압축/WebP 변환할 수 있다.

## 5. 보류 항목 (동작 보존이 불확실하거나 동작 변경이 필요한 지점)

### URL·API 네이밍 (외부 계약이라 동결)
- `GET /api/admin/content/public`: admin 접두사 아래에 있으나 인증이 필요 없는 공개 API. 규칙상 `/api/public/content`가 맞다.
- `GET /api/admin/me`는 규칙상 `/api/admin/auth/me`가 `auth/login`·`auth/logout`과 맞다.
- `PATCH /exhibitions/{id}/status`, `/order`는 `PATCH /exhibitions/{id}`와 기능이 겹친다.
- 라우트 함수 이름(`ended_feed` 등)은 OpenAPI operationId이고 `_PhotoAssign`은 OpenAPI 스키마 이름이라 바꾸거나 옮기지 않았다.
- 전시 상세가 두 갈래: `/exhibitions/{slug}`(백엔드가 렌더한 HTML + `exhibition.js`)와 `exhibition.html`(목록 + `app.js`). 파일명과 역할이 어긋나지만 URL이라 유지했다.

### 통합하지 않은 중복 (출력·동작이 실제로 다름)
- **visitor app.js ↔ exhibition.js**: `photoForExhibition`(`cover_photo` 우선 여부), `setupRevealHeader`(스크롤 임계값 +4/−10 vs +6/−6, `app.js`는 하단 컨트롤·홈 예외 처리 추가), `open/closeAdminModal`(aria-hidden, 셸 생성, 닫기 라벨), 전시/업로드 폼(기본값·`data-exhibition-id`·위치 섹션), XHR 업로드(없을 때 reject vs `alert()`), `bootAnalytics`·`applyPreferences`·`statusLabel`(언어 fallback)·제목 언어 선택식(`ko` 기준 vs `en` 기준), 카피 사전 키 이름, 라이트박스 확대/스와이프(모듈 상태 공유).
- **`verifyAdminSession`**: 글자는 같지만 옮기면 "세션 없음" 결과가 마이크로태스크 하나 늦게 도착해 보류.
- **`map.js`**: 자체 `escapeHtml`(`0`/`false`를 빈 문자열로 만듦)과 `getCitiesData`(실패 캐시)가 `app.js`와 동작이 다르다.
- **admin app.js ↔ settings.js**: `ensureSession`(리다이렉트 동작), 탭 전환, `renderListState`/`showSettingsState`, 백업 다운로드(직접 `fetch`), `pageshow` 핸들러.
- **HTML `<head>` 인라인 스크립트**(테마 초기화, GA)는 FOUC 방지를 위해 인라인이어야 해서 반복을 유지했다.
- **`logo_white.png`**: `backend/app/assets`와 `frontend/visitor`에 같은 파일이 있지만 Docker 빌드 컨텍스트와 nginx 루트가 달라 합칠 수 없다.
- **`published_at` 채우기 조건**(전시 수정, 상태 변경, 사진 처리)은 비슷하지만 비교 기준이 달라 하나의 함수로 합치지 않았다.

### 발견했지만 고치지 않은 기존 문제 (수정하면 동작이 바뀜)
- visitor `app.js`의 `openAdminModal`이 정의되지 않은 `setupLocationDropdownsVisitor`를 호출한다(main에도 동일). 해당 폼에 `name="country_id"`가 없어 실행되지 않지만, 도달하면 예외가 난다.
- admin의 도시 옵션 마크업이 `c.name`을 `escapeHtml` 없이 넣는다(서버 데이터).
- admin `settings.js`가 Escape 키로 `#create-modal`을 두 번 닫을 가능성(클래스 중복 시).
- `mock_dashboard.html`은 참조하는 곳이 없다. 서빙되는 URL이라 삭제하지 않았다.
- visitor `/assets/visitor/dialogs.js`는 `?v=` 없이 import돼서 캐시 갱신이 1시간 지연될 수 있다(admin 경유).

### 배포 시 확인할 것
- 새 `frontend/visitor/lib/`을 폴더째 배포해야 한다. 빠지면 visitor는 404, admin은 `try_files` 때문에 index.html이 대신 내려와 조용히 깨진다.
- HTML과 `routes/pages.py`는 여전히 `app.js?v=20261005`, `exhibition.js?v=20261005`를 가리킨다. 새 JS를 확실히 받게 하려면 배포할 때 `?v=` 값을 올려야 한다(이 리팩토링에서는 HTML을 바꾸지 않았다). 안 올려도 옛 캐시본이 그대로 동작하므로 깨지지는 않는다.
- 새 `lib/` import는 `?v=20261201`로 통일했다. 같은 모듈에 다른 `?v=`를 섞지 말 것(모듈이 두 번 로드됨).
- 로거 이름이 모듈 경로 변경으로 바뀐다(`app.services` → `app.services.photos` 등). 기본 설정에서는 출력되지 않는다.
