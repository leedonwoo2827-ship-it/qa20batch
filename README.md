# QA20Batch

간밤에 쌓인 자격증 1:1 게시판 질문(전산회계·전산세무)을 엑셀로 올리면,
**ChatGPT 로그인만으로 초안 답변을 한 번에 일괄 생성**하는 로컬 웹툴입니다.
(선생님 검토 전, 아침에 먼저 올릴 임시 초안용 · API 키 불필요)

## 사전 준비 — ChatGPT(Codex) 로그인 (답변 생성용, 최초 1회)

답변 생성은 **OpenAI Codex CLI**를 통해 ChatGPT 계정으로 동작합니다. **API 키는 필요 없습니다.**
아직 설치 안 돼 있으면(대부분 처음엔 없음):

1. **Node.js 설치** — https://nodejs.org (LTS)
2. **codex CLI 설치** — 터미널(명령 프롬프트)에서 `npm i -g @openai/codex`
3. **로그인** — `codex login` → 브라우저에서 ChatGPT 로그인

> `setup.bat`이 codex 설치 여부를 확인해 위 안내를 그대로 출력해 줍니다.

## 빠른 시작

1. **다운로드** — 초록색 `Code` → `Download ZIP` → 압축 해제
2. `setup.bat` 더블클릭 (가상환경 + 의존성 자동 설치 + codex 설치 여부 안내, 최초 1회)
3. (위 **사전 준비**대로) `codex login` 완료
4. `run.bat` 더블클릭 → 브라우저에서 http://localhost:8850 자동 오픈
   - 헤더 상태가 초록불(로그인됨)이면 준비 완료

## 사용 흐름

1. 과목 탭(예: **전산회계 2급**)에서 `📂 엑셀 업로드` (양식 예시는 사내 게시판 첨부 `_sample` 참고)
2. `⚡ 답변 일괄 생성` → 상단 진행 로그가 차오르며 카드마다 AI 초안이 채워짐
3. 개별 재생성은 각 카드의 `🔄 생성`, 새 질문은 `＋ 문제 추가`
4. 검토·수정 후 `💾 DB 저장` / `⬇ 엑셀·CSV 내보내기` / 카드별 `복사`로 게시판에 붙여넣기

> 내보낸 엑셀을 다시 업로드하면 AI초안·선생님답변까지 복원됩니다(왕복 가능).

## 폴더

| 경로 | 설명 |
|---|---|
| `app/` | FastAPI 서버 + 단일 HTML SPA |
| `config/subjects.json` | 과목·선생님·답변 프롬프트·컬럼 매핑 (설정 탭에서 편집) |
| `_sample/` | 업로드 샘플 엑셀 + 시연용 질문 텍스트 *(사내 배포 · GitHub 미포함)* |
| `data/qa.db` | SQLite 저장소 (자동 생성) |
| `docs/` | 상세 문서 (구조·사용법) |

## 참고

- 이 PC는 **ChatGPT OAuth(codex) 경로만** 사용합니다. API 키 방식은 회사 PC 전용.
- 게시판 DB 직접 전송 API는 아직 없어, 지금은 내보내기/복사 + 로컬 DB 저장까지 지원합니다.
- 자세한 내용은 [docs/USAGE.md](docs/USAGE.md), [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) 참고.
