"""과목/선생님/프롬프트/컬럼매핑 설정 로드·저장.

config/subjects.json 을 읽고 쓴다. 웹 UI(설정 탭)에서 CRUD 한다.
파일이 없으면 시드(config/subjects.json 이 저장소에 포함)가 있어야 하며,
없을 때를 대비한 최소 기본값도 내장한다.
"""
from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = PROJECT_ROOT / "config" / "subjects.json"

_lock = threading.Lock()

# 파일이 통째로 없을 때만 쓰는 최소 폴백(정상 배포에는 config/subjects.json 이 존재).
_FALLBACK: dict[str, Any] = {
    "provider": "codex",
    "board_api": {"enabled": False, "url": "", "auth_header": "", "note": ""},
    "column_map": {
        "no": ["번호", "no", "순번"],
        "member_id": ["회원id", "아이디", "id"],
        "name": ["이름", "성명", "작성자"],
        "subject": ["과목", "subject", "분류"],
        "title": ["제목", "title"],
        "body": ["질문내용", "내용", "질문", "body", "content"],
        "posted_at": ["등록일시", "등록일", "작성일", "date"],
        "ai_answer": ["ai초안답변", "ai답변", "초안답변", "ai_answer"],
        "teacher_answer": ["선생님답변", "teacher_answer", "최종답변"],
    },
    "subjects": [
        {"id": "jeonsan-hoegye-2", "name": "전산회계 2급", "teacher": "미지정",
         "example": True, "prompt": "질문에 친절히 답하세요.\n\n제목: {title}\n내용:\n{body}"},
    ],
}


def load() -> dict[str, Any]:
    with _lock:
        if CONFIG_PATH.exists():
            try:
                return json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
            except Exception:
                pass
        return json.loads(json.dumps(_FALLBACK))  # deep copy


def save(cfg: dict[str, Any]) -> dict[str, Any]:
    with _lock:
        CONFIG_PATH.parent.mkdir(parents=True, exist_ok=True)
        CONFIG_PATH.write_text(
            json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    return cfg


def subjects() -> list[dict[str, Any]]:
    return load().get("subjects", [])


def get_subject(subject_id: str) -> dict[str, Any] | None:
    for s in subjects():
        if s.get("id") == subject_id:
            return s
    return None


def column_map() -> dict[str, list[str]]:
    return load().get("column_map", _FALLBACK["column_map"])
