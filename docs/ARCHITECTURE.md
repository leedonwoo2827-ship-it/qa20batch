# 구조 (Architecture)

Python **FastAPI** + 단일 HTML SPA(무빌드, 바닐라 JS). 렌더 엔진·ComfyUI 없음.

## 모듈

| 파일 | 역할 |
|---|---|
| `app/main.py` | FastAPI 앱 팩토리, `/` SPA 서빙, `/api/qa/*` 마운트, 시작 시 DB init |
| `app/routes.py` | API 엔드포인트 (설정·업로드·일괄/개별 생성·잡·내보내기·DB·GPT 로그인) |
| `app/jobs.py` | 인메모리 백그라운드 잡 레지스트리 (폴링 + 부분 결과 `answers`) |
| `app/llm_bridge.py` | GPT 로그인 브리지 + `gen_answer()` 답변 생성 |
| `app/excel.py` | openpyxl: 샘플 생성 · 업로드 파싱(헤더 자동매핑) · 내보내기(xlsx/csv) |
| `app/db.py` | SQLite(`sqlite3`) 스키마·CRUD |
| `app/config.py` | `config/subjects.json` 로드·저장 |
| `app/web/templates/index.html` | 전체 프론트엔드(1파일) |

## API (`/api/qa`)

- `GET/POST /config` — 설정 CRUD
- `GET /sample.xlsx` — 샘플 엑셀 생성
- `POST /upload` (multipart) — 엑셀 → 행 목록
- `POST /batch` `{subject, rows}` → `{job_id}` · `GET /jobs/{id}` 폴링
- `POST /answer` `{subject, title, body}` → `{text}` (단일/재생성)
- `POST /export` `{subject, items, fmt}` — xlsx/csv 다운로드
- `POST /db/batch` · `GET /db/batches?subject=` · `GET /db/batch/{id}` — SQLite 이력
- `GET /llm/status` · `POST /llm/provider` · `POST /llm/login` — GPT 로그인

## LLM 브리지

형제 프로젝트 `260718-compy-ui-mujejip` 의 `services.llm.backend`(codex=ChatGPT OAuth / agy=Gemini)를
동적 import 해 재사용합니다. 재로그인 불필요. 위치가 다르면 `.env` 의 `REF_PROJECT_DIR` 로 지정.
없으면 답변 기능만 비활성(나머지는 정상).

- `gen_answer(title, body, prompt_template)` → 과목별 프롬프트(설정에서 편집)로 `client.chat(...)` 호출.
- 배치는 세마포어(동시 4)로 `run_in_executor` 를 써서 blocking codex 호출을 병렬화.

## DB 스키마 (SQLite `data/qa.db`)

- `batches(id, subject, source_file, created_at)`
- `questions(id, batch_id, no, member_id, name, subject, title, body, posted_at,
  ai_answer, teacher_answer, status, updated_at)` — `status` = draft / reviewed / empty

## 엑셀 컬럼 매핑

업로드 시 헤더명을 `config.column_map` 의 별칭 목록과 대조해 내부 필드로 매핑합니다.
`AI초안답변`·`선생님답변` 별칭도 포함되어 있어 **내보낸 파일 재업로드 시 답변이 복원**됩니다.

## 범위 밖 / 향후

- 게시판 DB **전송** API 실연동(스펙 미정 → 내보내기/복사/로컬 DB 로 대체, `config.board_api` 자리만).
- 원격 DB 동기화, API 키 방식 LLM(회사 PC 전용).
