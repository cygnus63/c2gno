# 리팩토링 보고서 (2026-12-01)

규칙: [`docs/CONVENTIONS.md`](./CONVENTIONS.md) · 원칙: 외부에서 관찰 가능한 동작·UI 완전 보존

## 0. 검증 방법 (실행 기반 검증 없음)

| 대상 | 수단 | 결과 |
|---|---|---|
| 프론트 JS | `tsc --noEmit --allowJs --checkJs` (TS 5.6, 기준선 대비 diff) | 115 → 94건. **새로운 오류 유형 0건**. 줄어든 것은 전역 스코프 중복 선언·중복 키 오류이고, 나머지는 원래 있던 DOM 타입 경고가 lib로 옮겨간 것 |
| 프론트 JS | `node --check` (전체 JS) · import 경로가 실제 파일을 가리키는지 확인 | 전부 통과 |
| 백엔드 | `compile()` 구문 검사 · pyflakes · 상대 import 이름 해석 검사(AST) | 통과. pyflakes 1건은 의도된 `noqa` import |
| 백엔드 라우트 | AST로 라우트 테이블 추출(메서드·경로·함수명·status·response_model·인자·**등록 순서**) 후 전후 diff | **diff 0** |

pytest, 빌드, 브라우저 실행은 지시에 따라 하지 않았습니다.

## 1. 변경 요약

### 백엔드: 이동 (git rename, 함수 본문 동일)
| Before | After |
|---|---|
| `app/config.py` | `app/core/config.py` |
| `app/database.py` | `app/core/database.py` |
| `app/auth.py` | `app/core/security.py` |
| `app/deps.py` | `app/core/deps.py` |
| `app/backup_service.py` | `app/services/backup.py` |
| `app/media.py` | `app/services/photo_metadata.py` |
| `app/storage.py` | `app/services/storage.py` (로고 경로를 `assets/`로 수정) |
| `app/scheduler.py` | `app/services/scheduler.py` |
| `app/telegram.py` | `app/services/telegram.py` |
| `app/logo_white.png` | `app/assets/logo_white.png` |

### 백엔드: 분할
- `app/services.py`를 다섯 파일로 나눔:
  - `services/site_content.py`: 기본 문구 `_DEFAULT_CONTENT`, `seed_content`
  - `services/accounts.py`: `seed_admin`
  - `services/serializers.py`: 직렬화
  - `services/photos.py`: 처리 파이프라인
  - `services/exhibitions.py`: 커버 복구
- `app/routes/admin.py`(510줄)를 `routes/admin/` 아래 리소스별 파일로 나눔: `auth`, `exhibitions`, `photos`, `content`, `backups`, `system`. 원래 등록 순서대로 include합니다.
- `main.py`에서 두 가지를 분리:
  - `/health`, `/exhibitions/{slug}`, `render_exhibition_html` → `routes/pages.py`
  - 트래픽 미들웨어 → `middleware/traffic.py`

### 백엔드: 중복 통합 (단일 소스)
| 통합 결과 | 대체한 중복 |
|---|---|
| `core/http.get_client_ip` | 미들웨어, 로그인 (2곳) |
| `services/scheduler.load_schedule_config` + `apply_schedule` | `main.lifespan`, `POST /system/reload-scheduler` (각 15줄 중복) |
| `services/site_content.get_content_row` | telegram `get_system_setting`, 스케줄 설정 조회 |
| `services/site_content.list_content_items` / `to_content_item` | `/content/public`, `/content`, `PATCH /content` |
| `services/exhibitions.get_exhibition_with_photos` | admin 라우트 5곳 |
| `services/exhibitions.stamp_published_at` | 전시 수정, 상태 변경 (조건식 동일) |
| `routes/admin/photos._enqueue_photo_uploads` | 전시 업로드, 단독 업로드 (루프 동일) |
| `routes/public._list_exhibitions` / `_get_visible_exhibition_or_404` | public 라우트 4곳 |
| `models.utcnow_naive()` | `datetime.now(UTC).replace(tzinfo=None)` 직접 호출 3곳 |

### 백엔드: 정리
- 사용하지 않는 import 9개를 제거했습니다.
- 함수 안의 지연 import를 모듈 상단으로 옮겼습니다. 이미 상단에서 import한 것을 중복으로 import하던 경우도 함께 정리했습니다.

### 프론트 admin (`frontend/admin/lib/` 신설)
| 모듈 | 내용 | 대체한 중복 |
|---|---|---|
| `auth.js` | `getToken`, `setToken`, `clearToken` | app.js · settings.js |
| `api.js` | `api` | app.js · settings.js |
| `html.js` | `escapeHtml` | app.js · settings.js |
| `toast.js` | `showToast` | app.js · settings.js |
| `theme.js` | `bindThemeToggle` | app.js · settings.js |

- `settings.js`의 두 설정 폼 submit 핸들러는 성공 메시지만 달랐습니다. 이를 `saveSystemSettings(e, msg)` 하나로 합쳤습니다.

### 프론트 visitor (`frontend/visitor/lib/` 신설)
| 모듈 | 내용 |
|---|---|
| `storage.js` | 저장소 키 상수 (값 동일) |
| `dom.js` | `qs` |
| `html.js` | `escapeHtml` |
| `http.js` | `requestJson` (토큰을 인자로 받음. 각 파일에 같은 시그니처의 얇은 래퍼를 남김) |
| `media.js` | `photoForExhibition`, `setMasonrySpan`, 옵저버 팩토리 |
| `ui.js` | `setupHamburger(getCopy)`, `bindFooterLoginTrigger`, `bindUploadPreview` |

- **삭제한 죽은 코드**:
  - 양쪽 파일의 `GRADIENTS`, `placeholderImage`, `mockFeedItems`, `mockExhibitions`, `mockPhotoSpecs` (모듈 스코프 안에서 참조 0건)
  - `state` 객체에 중복으로 선언된 `adminExhibitions` 키

### 가시성 (선택 항목)
- `app.js`, `exhibition.js`, `settings.js`, 두 `styles.css`, `main.py` 상단에 섹션 인덱스 주석을 달았습니다. 자주 수정하는 UI(카피 사전, 렌더러, 폼)와 고정 셸을 구분해 표시합니다.
- CSS 규칙과 실행 순서가 중요한 문장은 순서를 바꾸지 않았습니다.

## 2. 구조 Before / After

```
Before                                   After
backend/app/                             backend/app/
├── __init__.py                          ├── __init__.py
├── auth.py                              ├── main.py              (앱 조립만, 149→87줄)
├── backup_service.py                    ├── models.py
├── config.py                            ├── schemas.py
├── database.py                          ├── routes/
├── deps.py                              │   ├── public.py        /api/public/*
├── logo_white.png                       │   ├── pages.py         /health, /exhibitions/{slug}
├── main.py                              │   └── admin/           /api/admin/*
├── media.py                             │       ├── __init__.py  (include 순서 고정)
├── models.py                            │       ├── auth.py · exhibitions.py · photos.py
├── routes/                              │       └── content.py · backups.py · system.py
│   ├── admin.py   (510줄)               ├── services/
│   └── public.py                        │   ├── site_content.py  ★ 기본 사이트 문구
├── scheduler.py                         │   ├── photos.py · exhibitions.py · serializers.py
├── schemas.py                           │   ├── storage.py · photo_metadata.py · backup.py
├── services.py                          │   └── scheduler.py · telegram.py · accounts.py
├── storage.py                           ├── middleware/traffic.py
└── telegram.py                          ├── core/  config · database · security · deps · http
                                         └── assets/logo_white.png

frontend/admin/                          frontend/admin/
├── app.js  (807)                        ├── app.js (773) · settings.js (249)
├── settings.js (301)                    ├── *.html · styles.css          (변경 없음 / 주석만)
├── *.html · styles.css                  └── lib/ api.js · auth.js · html.js · theme.js · toast.js

frontend/visitor/                        frontend/visitor/
├── app.js (1277)                        ├── app.js (1101) · exhibition.js (668)
├── exhibition.js (832)                  ├── *.html · styles.css · 이미지  (변경 없음 / 주석만)
├── *.html · styles.css · 이미지          └── lib/ dom.js · html.js · http.js · media.js · storage.js · ui.js
```

공개 URL(HTML, JS, CSS, 이미지 경로, API 경로)은 하나도 바꾸지 않았습니다.

## 3. 최적화 권장사항 (미수행)

### 백엔드
1. **방문자 미들웨어 부하**: 요청마다 DB INSERT가 발생합니다. 텔레그램 메시지마다 토글 확인용 DB 세션을 열고, `httpx.AsyncClient`도 새로 만듭니다. 클라이언트 재사용과 설정 캐시를 권장합니다. `visitor_logs`에는 보존 기간 정리 작업이 없습니다.
2. **목록 API 응답 크기**: `/api/public/exhibitions`, `/api/admin/exhibitions`는 모든 전시의 모든 사진을 직렬화해 반환합니다. 목록용 경량 응답(커버만 포함)을 권장합니다.
3. **피드 페이지네이션**: OFFSET 방식입니다. 키셋 커서와 `(exhibition_id, sort_key)` 복합 인덱스를 권장합니다.
4. **업로드 메모리**: 파일 전체를 `await file.read()`로 메모리에 올린 뒤 백그라운드로 넘깁니다(nginx 512MB 허용). 디스크 스트리밍을 권장합니다.
5. **이미지 처리**:
   - 사진마다 워터마크 로고를 디스크에서 다시 읽습니다.
   - 원본을 두 번 디코드합니다(save_assets, EXIF 추출).
   - WebP `method=6`은 느립니다.
6. **백업 생성 위치**: `POST /backups`는 tar.gz를 요청 스레드에서 동기로 만듭니다. 백그라운드 작업으로 옮기길 권장합니다.
7. **이벤트 루프 API**: `auto_backup_job`이 `asyncio.get_event_loop()`를 씁니다. `get_running_loop()`를 권장합니다.

### 프론트
8. **lib 모듈 추가 요청**: 페이지마다 lib 모듈을 추가로 요청합니다(admin 5개, visitor 6개). `<link rel="modulepreload">` 또는 nginx `/`, `/admin/` 경로의 Cache-Control 설정을 권장합니다.
9. **GA 중복 로드 가능성**: HTML에 하드코딩된 gtag(`G-XXXXXXXXXX`)와 `bootAnalytics`의 동적 로드가 겹쳐 page_view가 두 번 집계될 수 있습니다.
10. **exhibition.js 리스너 누적**: 관리자 새로고침 때마다 `loadExhibition`이 document·window 리스너를 다시 등록합니다. 햄버거 버튼에는 click 핸들러가 두 개 붙습니다.
11. **masonry 레이아웃 비용**: 카드마다 강제 reflow가 발생하고, resize 핸들러에 디바운스가 없습니다(ResizeObserver와 중복).
12. **업로드 미리보기 메모리**: `URL.createObjectURL`을 해제하지 않습니다.
13. **app.js `init` 순차 대기**: 모든 단계를 순서대로 await합니다. 그리드가 없는 페이지에서도 `/api/public/exhibitions`를 호출합니다.
14. **admin 렌더링**:
    - 렌더할 때마다 버튼별 리스너를 다시 붙입니다(이벤트 위임 권장).
    - `pollPhoto`가 사진마다 1.2초 간격으로 폴링합니다(일괄 상태 API 권장).
    - 설정 저장이 필드마다 PATCH를 보냅니다.
15. **에셋 용량**:
    - `profile_dark.jpg`(822KB), `profile.jpg`(396KB), `logo_black.png`(110KB)는 압축이나 WebP 변환을 권장합니다.
    - CSS 안의 `@import` 폰트 로드가 렌더링을 막습니다.

## 4. 보류 항목 (동작 보존이 불확실하거나 동작 변경이 필요한 지점)

### URL·API 네이밍 (외부 계약이라 동결)
- `GET /api/admin/content/public`: admin 접두사 아래 있지만 인증 없는 공개 API입니다. 규칙상 `/api/public/content`가 맞습니다.
- `GET /api/admin/me`: 규칙상 `/api/admin/auth/me`로 `auth/login`과 맞춰야 합니다.
- `PATCH /exhibitions/{id}/status`, `/order`: `PATCH /exhibitions/{id}`와 기능이 겹칩니다.
- 라우트 함수 이름(`ended_feed` 등)은 OpenAPI operationId라서 바꾸지 않았습니다.
- `_PhotoAssign`은 OpenAPI 스키마 이름이라서 `schemas.py`로 옮기지 않았습니다.
- 전시 상세 페이지가 두 갈래입니다. `/exhibitions/{slug}`는 백엔드가 렌더한 HTML에 `exhibition.js`를 쓰고, `exhibition.html`은 목록 페이지로 `app.js`를 씁니다. 파일명과 역할이 어긋나 혼동되지만 URL이라서 유지했습니다.

### 통합하지 않은 중복 (출력이나 동작이 실제로 다름)
- **visitor app.js ↔ exhibition.js**:
  - `verifyAdminSession`, `bootAnalytics`, `applyPreferences`
  - `setupRevealHeader`: 스크롤 임계값 +6/−6 vs +4/−10
  - `open/closeAdminModal`: aria-hidden 처리 유무
  - 모달 셸의 닫기 라벨
  - `exhibitionFormHtml`: `show_in_gallery` 기본값과 `data-exhibition-id` 속성이 다름
  - `uploadFormHtml`, `openLoginModal`, 업로드·삭제 핸들러
  - `statusLabel`: 언어 fallback 유무
  - 카피 사전: 키 이름이 다름
  - 제목 언어 선택식: `lang==="ko"` vs `lang==="en"`
  - 라이트박스, 스와이프
- **admin app.js ↔ settings.js**: `ensureSession`(리다이렉트 동작), 탭 전환, 로그아웃, 백업 다운로드(직접 fetch).
- **HTML `<head>` 인라인 스크립트**: 테마 초기화 스크립트(visitor 4곳, admin 4곳)와 GA 스니펫이 반복되지만, FOUC를 막으려면 인라인이어야 해서 유지했습니다.
- **백엔드 `logo_white.png`**: `frontend/visitor`와 바이트가 같지만, Docker 빌드 컨텍스트와 nginx 루트가 서로 달라 하나로 합칠 수 없습니다.

### 발견했지만 고치지 않은 기존 버그·위험 (수정하면 동작이 바뀜)
- `send_weekly_report`가 `message_type`을 넘기지 않아서 `system.alert_weekly` 토글이 무시됩니다.
- `render_exhibition_html`이 전시 제목과 설명을 HTML escape 없이 meta 태그에 넣습니다(HTML 주입 위험).
- `restore_backup`과 `download_backup`은 파일명을 검증하지 않습니다(`delete_backup`에는 검증이 있음).
- 전역 예외 핸들러가 `str(exc)`를 응답으로 그대로 노출합니다. CORS는 `*`와 credentials를 함께 허용합니다.
- admin 로컬 프리뷰 모드에서는 검색과 상태 필터가 빈 목록을 보여줍니다(mock 데이터가 `cachedExhibitions`에 들어가지 않음).
- `app.js`에 남은 미사용 코드: `qsa`, 빈 `loadSiteContent`(await되고 있어 타이밍 보존을 위해 유지), 대응하는 DOM이 없는 `contentFormHtml`·`submitContentForm`.
- `mock_dashboard.html`은 참조하는 곳이 없습니다. 다만 서빙되는 URL이라 삭제하지 않았습니다.

### 미세한 비기능 차이 (동작·렌더링 결과는 동일)
- **lib 파일 요청**: ES 모듈 의존성 때문에 페이지 스크립트가 실행되기 전에 lib 파일 요청이 추가됩니다. module 스크립트는 원래 defer 방식이라 `DOMContentLoaded` 이전에 실행된다는 순서는 그대로입니다.
- **배포 요구사항**: 새 `frontend/*/lib/` 디렉토리가 반드시 같이 배포돼야 합니다. 저장소에 docker-compose나 프론트 복사 단계가 없어서 확인하지 못했습니다. 빠지면 nginx `try_files`가 index.html을 대신 돌려줘서 페이지가 깨집니다.
- **Python 로거 이름**: 모듈 경로 변경으로 `app.services` 같은 이름이 `app.services.photos` 등으로 바뀝니다. 기본 로깅 설정에서는 로거 이름이 출력되지 않으므로 출력은 같습니다.
