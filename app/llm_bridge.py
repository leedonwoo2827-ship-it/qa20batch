"""GPT 로그인 브리지 — 형제 프로젝트(mujejip)의 LLM 로그인/공급자를 재사용해
'질문 → 초안 답변' 을 생성한다.

- mujejip 의 services.llm.backend(codex=OpenAI/ChatGPT OAuth, agy=Gemini)를 그대로 사용.
- 이 PC 는 codex(ChatGPT OAuth) 경로 고정 권장 — API 키 불필요.
- mujejip 이 없으면 available()=False 로 비활성.
- REF_PROJECT_DIR 로 위치 override 가능.
  (framecast/llm_bridge.py 를 답변 생성용으로 수정)
"""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
# 자동 탐지: 이 프로젝트 상위 폴더의 260718-compy-ui-mujejip
_SIBLING_REF = PROJECT_ROOT.parent / "260718-compy-ui-mujejip"

_backend = None
_err = ""


def _load_dotenv() -> None:
    env_path = PROJECT_ROOT / ".env"
    if not env_path.exists():
        return
    for raw in env_path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        os.environ.setdefault(key.strip(), val.strip().strip('"').strip("'"))


def _ref_dir() -> Path:
    _load_dotenv()
    return Path(os.environ.get("REF_PROJECT_DIR", str(_SIBLING_REF))).expanduser()


def _load():
    global _backend, _err
    if _backend is not None:
        return _backend
    ref = _ref_dir()
    if not (ref / "services" / "llm" / "backend.py").exists():
        _err = (f"LLM 백엔드(mujejip)를 찾을 수 없습니다: {ref}\n"
                f".env 의 REF_PROJECT_DIR 로 위치를 지정하거나, mujejip에서 codex login 을 하세요.")
        return None
    if str(ref) not in sys.path:
        sys.path.append(str(ref))  # 우선순위 낮게(끝)
    try:
        from services.llm import backend as b  # type: ignore
        _backend = b
    except Exception as exc:  # noqa: BLE001
        _err = f"LLM 백엔드 import 실패: {exc}"
        return None
    return _backend


def available() -> bool:
    return _load() is not None


def status() -> dict:
    b = _load()
    if not b:
        return {"available": False, "error": _err}
    try:
        s = b.status_all()
        s["available"] = True
        return s
    except Exception as exc:  # noqa: BLE001
        return {"available": False, "error": str(exc)}


def set_provider(name: str) -> bool:
    b = _load()
    if not b:
        raise RuntimeError(_err)
    return b.set_provider(name)


def login(name: str | None = None) -> str:
    b = _load()
    if not b:
        raise RuntimeError(_err)
    cmd = b.login_cmd(name)
    if sys.platform.startswith("win"):
        subprocess.Popen(cmd, creationflags=0x00000010)  # CREATE_NEW_CONSOLE
    else:
        subprocess.Popen(cmd)
    return " ".join(cmd)


_DEFAULT_PROMPT = (
    "당신은 자격증 담당 강사입니다. 학생의 1:1 게시판 질문에 존댓말로 친절히 답하세요.\n\n"
    "질문 제목: {title}\n질문 내용:\n{body}"
)


def gen_answer(title: str, body: str, prompt_template: str | None = None) -> str:
    """한 문항의 초안 답변을 생성한다(동기 · blocking).

    prompt_template 에 {title}/{body} 자리표시자가 있으면 채운다. 배치 러너가
    run_in_executor 로 감싸 호출한다.
    """
    b = _load()
    if not b:
        raise RuntimeError(_err)
    tmpl = prompt_template or _DEFAULT_PROMPT
    try:
        prompt = tmpl.format(title=title or "", body=body or "")
    except (KeyError, IndexError):
        # 사용자 프롬프트에 {} 가 있어 format 실패 시, 안전하게 뒤에 붙인다
        prompt = f"{tmpl}\n\n질문 제목: {title or ''}\n질문 내용:\n{body or ''}"
    client = b.active_client()
    model = b.get_model() or None
    res = client.chat(model, [{"role": "user", "content": prompt}], max_tokens=4000)
    return (getattr(res, "text", "") or "").strip()
