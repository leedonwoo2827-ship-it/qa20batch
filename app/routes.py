"""웹 API — 엑셀 업로드 → 초안 답변 일괄 생성(백그라운드 잡) → 내보내기/DB 저장.

엔드포인트 (prefix /api/qa):
  GET  /config                     → 설정(과목/선생님/프롬프트/컬럼매핑)
  POST /config                     → 설정 저장
  GET  /sample.xlsx                → 전산회계 2급 샘플 엑셀(20행)
  POST /upload  (multipart)        → 엑셀 파싱 → {rows:[...]}
  POST /batch   {subject, rows}    → 잡 생성 → {job_id, total}
  GET  /jobs/{id}                  → 잡 상태(폴링, 부분 answers 포함)
  POST /export  {subject, items, fmt}→ 엑셀/CSV 다운로드
  POST /db/batch {subject, items}  → SQLite 저장 → {batch_id}
  GET  /db/batches?subject=        → 배치 이력
  GET  /db/batch/{id}              → 배치 상세
  GET  /llm/status, POST /llm/provider, POST /llm/login → GPT 로그인
"""
from __future__ import annotations

import asyncio
from typing import Any, Optional

from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel

from . import config, db, excel, jobs, llm_bridge

router = APIRouter()

_CONCURRENCY = 4  # 동시 LLM 호출 수


# ── 설정 ──────────────────────────────────────────────────────────────────
@router.get("/config")
def get_config() -> dict:
    return config.load()


@router.post("/config")
def post_config(cfg: dict[str, Any]) -> dict:
    if not isinstance(cfg.get("subjects"), list) or not cfg["subjects"]:
        raise HTTPException(status_code=400, detail="subjects 목록이 필요합니다.")
    return config.save(cfg)


# ── 샘플/업로드 ─────────────────────────────────────────────────────────────
@router.get("/sample.xlsx")
def sample_xlsx() -> Response:
    data = excel.make_sample()
    return Response(
        content=data,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="qa20_sample_hoegye2.xlsx"'},
    )


@router.post("/upload")
async def upload(file: UploadFile = File(...)) -> dict:
    name = (file.filename or "").lower()
    if not (name.endswith(".xlsx") or name.endswith(".xlsm")):
        raise HTTPException(status_code=400, detail="xlsx 파일을 올려주세요.")
    data = await file.read()
    try:
        rows = excel.parse_upload(data)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=f"엑셀 파싱 실패: {exc}")
    if not rows:
        raise HTTPException(status_code=400, detail="질문 행을 찾지 못했습니다. 헤더/시트를 확인하세요.")
    return {"rows": rows, "count": len(rows), "source_file": file.filename}


# ── 일괄 답변 생성 (백그라운드 잡) ───────────────────────────────────────────
class BatchReq(BaseModel):
    subject: str                      # subject id
    rows: list[dict[str, Any]]


@router.post("/batch")
async def batch(req: BatchReq) -> dict:
    subj = config.get_subject(req.subject)
    if not subj:
        raise HTTPException(status_code=400, detail="알 수 없는 과목입니다.")
    if not llm_bridge.available():
        raise HTTPException(status_code=400, detail=llm_bridge.status().get("error", "LLM 미연결"))
    if not req.rows:
        raise HTTPException(status_code=400, detail="질문이 없습니다.")

    prompt = subj.get("prompt")
    job = jobs.get_registry().create(kind="batch", subject=req.subject, total=len(req.rows))

    async def _task() -> None:
        job.status = "running"
        job.add_log(f"[{subj.get('name')}] {len(req.rows)}개 질문 초안 생성 시작 (동시 {_CONCURRENCY})")
        sem = asyncio.Semaphore(_CONCURRENCY)
        loop = asyncio.get_running_loop()

        async def one(i: int, row: dict[str, Any]) -> None:
            async with sem:
                title = row.get("title") or ""
                body = row.get("body") or ""
                try:
                    text = await loop.run_in_executor(
                        None, llm_bridge.gen_answer, title, body, prompt)
                    job.answers[i] = {"ok": True, "text": text}
                    job.add_log(f"✔ {i + 1}/{len(req.rows)} · {(title or body)[:24]}")
                except Exception as exc:  # noqa: BLE001
                    job.answers[i] = {"ok": False, "error": str(exc)}
                    job.add_log(f"✖ {i + 1}/{len(req.rows)} 실패: {exc}")
                finally:
                    job.completed = len(job.answers)
                    job.stage = f"{job.completed}/{len(req.rows)} 완료"

        try:
            await asyncio.gather(*(one(i, r) for i, r in enumerate(req.rows)))
            ok = sum(1 for v in job.answers.values() if v.get("ok"))
            job.add_log(f"완료 — 성공 {ok} / 실패 {len(req.rows) - ok}")
            jobs.get_registry().finish(job, status="done",
                                       result={"ok": ok, "fail": len(req.rows) - ok})
        except Exception as exc:  # noqa: BLE001
            job.add_log(f"오류: {exc}")
            jobs.get_registry().finish(job, status="error", error=str(exc))

    asyncio.create_task(_task())
    return {"job_id": job.job_id, "total": len(req.rows)}


@router.get("/jobs/{job_id}")
def job_status(job_id: str) -> dict:
    job = jobs.get_registry().get(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="job 없음")
    return job.to_dict()


# ── 단일 문항 답변 생성 (그 문제만 / 재생성) ────────────────────────────────
class AnswerReq(BaseModel):
    subject: str
    title: str = ""
    body: str = ""


@router.post("/answer")
def answer_one(req: AnswerReq) -> dict:
    subj = config.get_subject(req.subject)
    if not subj:
        raise HTTPException(status_code=400, detail="알 수 없는 과목입니다.")
    if not (req.title.strip() or req.body.strip()):
        raise HTTPException(status_code=400, detail="질문 내용이 비어 있습니다.")
    if not llm_bridge.available():
        raise HTTPException(status_code=400, detail=llm_bridge.status().get("error", "LLM 미연결"))
    try:  # 일반 def 라우트 → 스레드풀에서 실행되어 이벤트 루프를 막지 않음
        text = llm_bridge.gen_answer(req.title, req.body, subj.get("prompt"))
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=f"답변 생성 실패: {exc}")
    return {"ok": True, "text": text}


# ── 내보내기 ────────────────────────────────────────────────────────────────
def _cd(filename_utf8: str, ascii_fallback: str) -> str:
    """Content-Disposition: latin-1 헤더 제약 회피 (ASCII 폴백 + RFC5987 UTF-8)."""
    import urllib.parse
    q = urllib.parse.quote(filename_utf8)
    return f"attachment; filename=\"{ascii_fallback}\"; filename*=UTF-8''{q}"


class ExportReq(BaseModel):
    subject: str
    items: list[dict[str, Any]]
    fmt: str = "xlsx"                 # xlsx | csv


@router.post("/export")
def export(req: ExportReq) -> Response:
    subj = config.get_subject(req.subject)
    label = (subj or {}).get("name", req.subject).replace(" ", "")
    ascii_id = req.subject  # 과목 id 는 ASCII (예: jeonsan-hoegye-2)
    if req.fmt == "csv":
        data = excel.build_csv(req.items)
        return Response(content=data, media_type="text/csv; charset=utf-8",
                        headers={"Content-Disposition": _cd(f"qa20_{label}.csv", f"qa20_{ascii_id}.csv")})
    data = excel.build_export(req.items)
    return Response(
        content=data,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": _cd(f"qa20_{label}.xlsx", f"qa20_{ascii_id}.xlsx")},
    )


# ── DB (SQLite) ─────────────────────────────────────────────────────────────
class DbSaveReq(BaseModel):
    subject: str
    items: list[dict[str, Any]]
    source_file: Optional[str] = None


@router.post("/db/batch")
def db_save(req: DbSaveReq) -> dict:
    subj = config.get_subject(req.subject)
    name = (subj or {}).get("name", req.subject)
    batch_id = db.save_batch(name, req.source_file or "", req.items)
    return {"ok": True, "batch_id": batch_id}


@router.get("/db/batches")
def db_batches(subject: Optional[str] = None) -> dict:
    name = None
    if subject:
        subj = config.get_subject(subject)
        name = (subj or {}).get("name", subject)
    return {"batches": db.list_batches(name)}


@router.get("/db/batch/{batch_id}")
def db_batch(batch_id: int) -> dict:
    out = db.get_batch(batch_id)
    if out is None:
        raise HTTPException(status_code=404, detail="배치가 없습니다.")
    return out


# ── GPT 로그인 (framecast 그대로) ────────────────────────────────────────────
class LLMProviderReq(BaseModel):
    provider: str


class LLMLoginReq(BaseModel):
    provider: Optional[str] = None


@router.get("/llm/status")
def llm_status() -> dict:
    return llm_bridge.status()


@router.post("/llm/provider")
def llm_provider(req: LLMProviderReq) -> dict:
    try:
        ok = llm_bridge.set_provider(req.provider)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=str(exc))
    if not ok:
        raise HTTPException(status_code=400, detail="알 수 없는 공급자 (codex|agy)")
    return llm_bridge.status()


@router.post("/llm/login")
def llm_login(req: LLMLoginReq) -> dict:
    try:
        cmd = llm_bridge.login(req.provider)
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=400, detail=str(exc))
    return {"ok": True, "cmd": cmd, "hint": "새로 열린 콘솔에서 로그인을 완료한 뒤 ↻ 를 누르세요."}
