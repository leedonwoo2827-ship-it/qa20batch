"""GPT 로그인/답변 브리지 — 자립형(codex 내장).

이 PC 뿐 아니라 배포된 어느 PC에서도 동작하도록, OpenAI Codex CLI(`codex`)를
직접 호출한다. 별도 형제 프로젝트(mujejip) 없이 동작한다.
  - 인증: 사용자가 터미널에서 `codex login` 1회 (ChatGPT OAuth, API 키 불필요).
  - 호출: `codex exec -` 로 stdin 프롬프트를 넘기고 stdout 을 답변으로 사용.
  - 공급자 'agy'(Gemini)는 선택 사항 — mujejip(REF_PROJECT_DIR)이 있으면 그때만 사용.
"""
from __future__ import annotations

import base64
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Optional

PROJECT_ROOT = Path(__file__).resolve().parents[1]
_PROVIDER_FILE = PROJECT_ROOT / "data" / "llm_provider.json"
_SIBLING_REF = PROJECT_ROOT.parent / "260718-compy-ui-mujejip"

CODEX_BIN = os.environ.get("CODEX_BIN", "codex")
AUTH_PATH = os.environ.get("CODEX_AUTH_PATH", str(Path.home() / ".codex" / "auth.json"))
CODEX_TIMEOUT = int(os.environ.get("CODEX_EXEC_TIMEOUT", "900"))
CODEX_MODEL = os.environ.get("CODEX_MODEL", "").strip()

_FALLBACK_CODEX_PATHS = [
    os.path.expanduser("~/.local/bin/codex"),
    os.path.expandvars(r"%APPDATA%\npm\codex.cmd"),
    os.path.expandvars(r"%APPDATA%\npm\codex"),
    os.path.expandvars(r"%ProgramFiles%\nodejs\codex.cmd"),
]

_GUARD_SYSTEM = (
    "You are a text and document generation assistant. "
    "Do NOT run shell commands, do NOT read or write files, do NOT use any tools, "
    "and do NOT perform any coding or repository actions. "
    "Respond with ONLY the requested content as your message - nothing else."
)

LABELS = {"codex": "OpenAI (ChatGPT)", "agy": "Gemini (Google)"}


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


_load_dotenv()


# ── codex 실행 파일 / 인증 ───────────────────────────────────────────────────
def codex_path() -> Optional[str]:
    if os.path.sep in CODEX_BIN or (os.path.altsep and os.path.altsep in CODEX_BIN):
        return CODEX_BIN if os.path.isfile(CODEX_BIN) else None
    found = shutil.which(CODEX_BIN)
    if found:
        return found
    for p in _FALLBACK_CODEX_PATHS:
        if p and os.path.isfile(p):
            return p
    return None


def _codex_installed() -> bool:
    return codex_path() is not None


def _codex_authed() -> bool:
    path = codex_path()
    if not path:
        return False
    try:
        p = subprocess.run([path, "login", "status"], capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=20)
        return p.returncode == 0
    except Exception:
        return False


def _decode_jwt_email(token: str) -> Optional[str]:
    try:
        payload_b64 = token.split(".")[1]
        payload_b64 += "=" * (-len(payload_b64) % 4)
        payload = json.loads(base64.urlsafe_b64decode(payload_b64).decode("utf-8"))
        for k in ("email", "preferred_username"):
            v = payload.get(k)
            if isinstance(v, str) and "@" in v:
                return v.strip().lower()
    except Exception:
        pass
    return None


def _deep_find(obj, keys) -> Optional[str]:
    if isinstance(obj, dict):
        for k, v in obj.items():
            if k in keys and isinstance(v, str) and v.strip():
                return v.strip()
        for v in obj.values():
            r = _deep_find(v, keys)
            if r:
                return r
    elif isinstance(obj, list):
        for v in obj:
            r = _deep_find(v, keys)
            if r:
                return r
    return None


def _codex_email() -> Optional[str]:
    try:
        if os.path.isfile(AUTH_PATH):
            obj = json.load(open(AUTH_PATH, "r", encoding="utf-8"))
            email = _deep_find(obj, {"email", "account_email", "preferred_username"})
            if email and "@" in email:
                return email.strip().lower()
            idt = _deep_find(obj, {"id_token", "idToken", "access_token", "accessToken"})
            if idt and idt.count(".") >= 2:
                return _decode_jwt_email(idt)
    except Exception:
        pass
    return None


# ── (선택) mujejip = Gemini(agy) 용 ──────────────────────────────────────────
_mj = "?"


def _mujejip():
    """REF_PROJECT_DIR/형제 폴더에 mujejip 이 있으면 그 backend 모듈을 반환(없으면 None)."""
    global _mj
    if _mj != "?":
        return _mj
    ref = Path(os.environ.get("REF_PROJECT_DIR", str(_SIBLING_REF))).expanduser()
    if not (ref / "services" / "llm" / "backend.py").exists():
        _mj = None
        return None
    if str(ref) not in sys.path:
        sys.path.append(str(ref))
    try:
        from services.llm import backend as b  # type: ignore
        _mj = b
    except Exception:
        _mj = None
    return _mj


# ── 공급자 선택 ──────────────────────────────────────────────────────────────
def get_provider() -> str:
    try:
        if _PROVIDER_FILE.is_file():
            p = json.loads(_PROVIDER_FILE.read_text(encoding="utf-8")).get("provider", "")
            if p in ("codex", "agy"):
                return p
    except Exception:
        pass
    env = (os.environ.get("LLM_PROVIDER", "codex").strip() or "codex")
    return env if env in ("codex", "agy") else "codex"


def set_provider(name: str) -> bool:
    name = (name or "").strip()
    if name not in ("codex", "agy"):
        return False
    if name == "agy" and _mujejip() is None:
        raise RuntimeError("Gemini(agy)는 이 PC에서 사용할 수 없습니다. ChatGPT(codex)를 사용하세요.")
    try:
        _PROVIDER_FILE.parent.mkdir(parents=True, exist_ok=True)
        _PROVIDER_FILE.write_text(json.dumps({"provider": name}, ensure_ascii=False),
                                  encoding="utf-8")
        return True
    except Exception:
        return False


# ── 상태 / 로그인 (routes.py 가 기대하는 형태) ───────────────────────────────
def available() -> bool:
    return _codex_installed() or (_mujejip() is not None)


def _codex_status() -> dict:
    inst = _codex_installed()
    authed = _codex_authed() if inst else False
    return {"provider": "codex", "label": LABELS["codex"], "installed": inst,
            "authenticated": authed, "email": _codex_email() if authed else None}


def _agy_status() -> dict:
    b = _mujejip()
    if not b:
        return {"provider": "agy", "label": LABELS["agy"], "installed": False,
                "authenticated": False, "email": None}
    try:
        return b.status_all().get("providers", {}).get("agy", {}) or {
            "provider": "agy", "label": LABELS["agy"], "installed": True,
            "authenticated": False, "email": None}
    except Exception:
        return {"provider": "agy", "label": LABELS["agy"], "installed": True,
                "authenticated": False, "email": None}


def status() -> dict:
    prov = get_provider()
    codex_s = _codex_status()
    agy_s = _agy_status()
    active = codex_s if prov == "codex" else agy_s
    avail = codex_s["installed"] or (_mujejip() is not None)
    res = {
        "available": avail,
        "provider": prov,
        "label": active.get("label", LABELS.get(prov, prov)),
        "providers": {"codex": codex_s, "agy": agy_s},
        "active": active,
    }
    if not avail:
        res["error"] = ("OpenAI Codex CLI(codex)가 설치되어 있지 않습니다.\n"
                        "설치(예: npm i -g @openai/codex) 후 터미널에서 `codex login` 을 실행하세요.")
    return res


def login(name: Optional[str] = None) -> str:
    prov = (name or get_provider())
    if prov == "agy":
        b = _mujejip()
        if not b:
            raise RuntimeError("Gemini(agy) 로그인은 이 PC에서 지원되지 않습니다. ChatGPT(codex)를 사용하세요.")
        cmd = b.login_cmd("agy")
    else:
        cmd = [codex_path() or CODEX_BIN, "login"]
    if sys.platform.startswith("win"):
        subprocess.Popen(cmd, creationflags=0x00000010)  # CREATE_NEW_CONSOLE
    else:
        subprocess.Popen(cmd)
    return " ".join(cmd)


# ── 답변 생성 ────────────────────────────────────────────────────────────────
def _classify_codex_error(stdout: str, stderr: str, rc: int) -> str:
    blob = f"{stdout}\n{stderr}".lower()
    if any(k in blob for k in ("not logged in", "please run", "codex login", "unauthorized",
                               "401", "authenticate", "sign in")):
        return "codex 에 ChatGPT 로그인이 필요합니다. 터미널에서 `codex login` 을 실행하세요."
    if any(k in blob for k in ("quota", "rate limit", "429", "too many requests",
                               "usage limit", "exceeded")):
        return "ChatGPT 계정 사용 한도를 초과했습니다. 잠시 후 다시 시도하세요."
    return f"codex 호출 실패(exit={rc}): {(stderr or stdout or '').strip()[:300]}"


def _codex_chat(prompt: str) -> str:
    path = codex_path()
    if not path:
        raise RuntimeError("OpenAI Codex CLI(codex)가 설치되어 있지 않습니다. "
                           "설치 후 `codex login` 으로 ChatGPT 로그인하세요.")
    model_opt = (["-m", CODEX_MODEL] if CODEX_MODEL else [])
    cmd = [path, "exec", "-", "-s", "read-only", "--skip-git-repo-check", *model_opt]
    full = f"{_GUARD_SYSTEM}\n\n{prompt}"
    try:
        proc = subprocess.run(cmd, input=full, capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=CODEX_TIMEOUT + 30)
    except FileNotFoundError as e:
        raise RuntimeError(f"codex 실행 실패: {e}") from e
    except subprocess.TimeoutExpired as e:
        raise RuntimeError(f"codex 응답 시간 초과({CODEX_TIMEOUT}s).") from e
    text = (proc.stdout or "").strip()
    if not text:
        raise RuntimeError(_classify_codex_error(proc.stdout or "", proc.stderr or "", proc.returncode))
    return text


_DEFAULT_PROMPT = (
    "당신은 자격증 담당 강사입니다. 학생의 1:1 게시판 질문에 존댓말로 친절히 답하세요.\n\n"
    "질문 제목: {title}\n질문 내용:\n{body}"
)


def gen_answer(title: str, body: str, prompt_template: Optional[str] = None) -> str:
    """한 문항의 초안 답변을 생성한다(동기 · blocking). 배치 러너가 스레드풀에서 호출."""
    tmpl = prompt_template or _DEFAULT_PROMPT
    try:
        prompt = tmpl.format(title=title or "", body=body or "")
    except (KeyError, IndexError):
        prompt = f"{tmpl}\n\n질문 제목: {title or ''}\n질문 내용:\n{body or ''}"

    if get_provider() == "agy":
        b = _mujejip()
        if b:
            client = b.active_client()
            model = b.get_model() or None
            res = client.chat(model, [{"role": "user", "content": prompt}], max_tokens=4000)
            return (getattr(res, "text", "") or "").strip()
        # agy 인데 mujejip 없으면 codex 로 폴백
    return _codex_chat(prompt)
