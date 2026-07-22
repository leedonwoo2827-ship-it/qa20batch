"""엑셀 입출력 — openpyxl.

- make_sample(): 전산회계 2급 샘플 20문항 워크북(1시트 '질문') 생성.
- parse_upload(): 업로드된 xlsx 를 헤더 자동 감지 + 컬럼 매핑으로 행 목록으로 변환.
- build_export(): 질문+AI답변+선생님답변을 xlsx 로, build_csv(): CSV(BOM) 로.
"""
from __future__ import annotations

import csv
import io
from typing import Any

from openpyxl import Workbook, load_workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from . import config

# 표준 헤더(내가 정의) — 샘플/내보내기 공통
HEADERS = ["번호", "회원ID", "이름", "과목", "제목", "질문내용", "등록일시"]

# 내부 필드명 ← 표준 헤더 매핑
_HEADER_TO_FIELD = {
    "번호": "no", "회원ID": "member_id", "이름": "name", "과목": "subject",
    "제목": "title", "질문내용": "body", "등록일시": "posted_at",
}

# ── 전산회계 2급 샘플 20문항 (초급 실전형) ─────────────────────────────────
_SAMPLE_ROWS: list[dict[str, Any]] = [
    ("user0412", "김수현", "상품 외상 매입 분개가 헷갈려요",
     "상품 500,000원을 외상으로 매입했습니다. 이때 분개를 어떻게 해야 하나요? 매입 계정이 맞는지, 외상매입금으로 처리하는 게 맞는지 헷갈립니다."),
    ("user1130", "이지은", "상품과 비품의 계정과목 구분",
     "사무용으로 쓰려고 산 프린터는 어떤 계정으로 처리하나요? 상품인지 비품인지 소모품비인지 구분이 안 됩니다."),
    ("user0025", "박준영", "현금과부족 처리 방법",
     "장부상 현금보다 실제 현금이 3,000원 부족합니다. 원인을 아직 모를 때 어떤 계정으로 분개하나요?"),
    ("user0777", "최서윤", "외상매출금 회수 시 분개",
     "외상매출금 300,000원을 현금으로 회수했습니다. 차변 대변을 어떻게 잡아야 하는지 알려주세요."),
    ("user0333", "정민수", "대손충당금 설정 개념",
     "기말에 외상매출금에 대해 대손충당금을 1% 설정하라고 하는데, 대손상각비와 대손충당금 중 어디가 차변인가요?"),
    ("user0908", "한가람", "감가상각 정액법 계산",
     "취득원가 1,000,000원, 잔존가치 0원, 내용연수 5년인 비품의 1년 감가상각비는 얼마이고 분개는 어떻게 하나요?"),
    ("user0561", "오세라", "선급금과 선수금 차이",
     "상품을 주문하면서 계약금을 미리 준 경우와 미리 받은 경우, 각각 선급금인지 선수금인지 헷갈립니다."),
    ("user0246", "임도현", "급여 지급 시 예수금 처리",
     "직원 급여 2,000,000원 중 소득세 등 100,000원을 떼고 나머지를 현금 지급했습니다. 예수금 분개가 궁금합니다."),
    ("user0619", "강하늘", "인출금 계정이 뭔가요",
     "개인기업에서 사장님이 개인적으로 현금을 가져갔을 때 인출금으로 처리한다는데, 자본금과 어떻게 다른가요?"),
    ("user0184", "윤채원", "시산표에서 대차가 안 맞아요",
     "합계잔액시산표를 작성했는데 차변 합계와 대변 합계가 안 맞습니다. 보통 어떤 실수를 점검해야 하나요?"),
    ("user0450", "배성호", "이월상품과 매입 계정 관계",
     "결산 때 이월상품과 매입, 상품매출원가 계정이 어떻게 대체되는지 흐름을 모르겠어요."),
    ("user0872", "신유진", "부가세예수금/대급금 구분",
     "물건을 팔 때 받은 부가세와 살 때 낸 부가세는 각각 어떤 계정으로 처리하나요? 2급 범위에서 알려주세요."),
    ("user0037", "곽민재", "당좌예금과 보통예금 차이",
     "당좌예금과 보통예금은 분개할 때 어떤 기준으로 구분해서 쓰나요? 수표를 발행하면 당좌인가요?"),
    ("user0713", "문소연", "미수금과 외상매출금 구분",
     "상품이 아닌 비품을 팔고 대금을 나중에 받기로 했습니다. 이건 외상매출금인가요 미수금인가요?"),
    ("user0299", "류재원", "결산 정리 분개 순서",
     "결산할 때 정리분개를 하는 항목들(감가상각, 대손, 미수수익 등) 순서나 빠뜨리기 쉬운 게 있을까요?"),
    ("user0526", "황지아", "KcLep 일반전표입력 방법",
     "케이렙에서 일반전표입력 메뉴를 어떻게 여나요? 날짜랑 구분(차변/대변) 입력하는 순서를 모르겠어요."),
    ("user0641", "노건우", "접대비와 복리후생비 구분",
     "거래처 식사비와 직원 회식비는 각각 어떤 계정과목으로 처리하나요? 자꾸 헷갈립니다."),
    ("user0088", "서예린", "가지급금 처리",
     "직원 출장비로 미리 100,000원을 줬는데 정산 전이라 계정을 뭘로 해야 할지 모르겠어요."),
    ("user0402", "조민준", "손익계산서 마감 분개",
     "수익과 비용 계정을 손익 계정으로 대체하는 마감분개가 잘 이해가 안 갑니다. 예시로 설명해 주세요."),
    ("user0955", "권나은", "받을어음 배서양도",
     "받을어음을 거래처에 배서양도해서 외상매입금을 갚았습니다. 이 경우 분개를 어떻게 하나요?"),
]


def _sample_items() -> list[dict[str, Any]]:
    items = []
    base_hour = 0
    for i, (mid, name, title, body) in enumerate(_SAMPLE_ROWS, start=1):
        hh = (base_hour + i * 7) % 6  # 00~05시 사이 밤샘 등록 느낌
        mm = (i * 13) % 60
        items.append({
            "no": i, "member_id": mid, "name": name, "subject": "전산회계2급",
            "title": title, "body": body,
            "posted_at": f"2026-07-22 {hh:02d}:{mm:02d}",
        })
    return items


def make_sample() -> bytes:
    """전산회계 2급 샘플 엑셀(20행)을 바이트로 반환."""
    wb = Workbook()
    ws = wb.active
    ws.title = "질문"
    header_fill = PatternFill("solid", fgColor="EA6F1E")
    header_font = Font(bold=True, color="FFFFFF")
    ws.append(HEADERS)
    for c in range(1, len(HEADERS) + 1):
        cell = ws.cell(row=1, column=c)
        cell.fill = header_fill
        cell.font = header_font
        cell.alignment = Alignment(vertical="center")
    for it in _sample_items():
        ws.append([it["no"], it["member_id"], it["name"], it["subject"],
                   it["title"], it["body"], it["posted_at"]])
    widths = [6, 12, 10, 14, 30, 60, 18]
    for i, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w
    for row in ws.iter_rows(min_row=2):
        row[5].alignment = Alignment(wrap_text=True, vertical="top")  # 질문내용
    ws.freeze_panes = "A2"
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _norm(s: Any) -> str:
    return str(s or "").strip().lower().replace(" ", "")


def parse_upload(data: bytes) -> list[dict[str, Any]]:
    """업로드 xlsx → 행 목록. 헤더명을 config.column_map 으로 자동 매핑."""
    wb = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    ws = wb.active
    rows = list(ws.iter_rows(values_only=True))
    if not rows:
        return []
    header = rows[0]
    cmap = config.column_map()
    # 헤더 인덱스 → 내부 필드 결정
    col_field: dict[int, str] = {}
    for idx, h in enumerate(header):
        hn = _norm(h)
        if not hn:
            continue
        matched = None
        for field, names in cmap.items():
            if hn in [_norm(n) for n in names]:
                matched = field
                break
        if matched is None and h in _HEADER_TO_FIELD:  # 표준 헤더 정확 일치
            matched = _HEADER_TO_FIELD[h]
        if matched:
            col_field[idx] = matched

    items: list[dict[str, Any]] = []
    for r in rows[1:]:
        if r is None or all(v is None or str(v).strip() == "" for v in r):
            continue
        rec: dict[str, Any] = {"no": None, "member_id": "", "name": "", "subject": "",
                               "title": "", "body": "", "posted_at": "",
                               "ai_answer": "", "teacher_answer": ""}
        for idx, val in enumerate(r):
            f = col_field.get(idx)
            if f:
                rec[f] = "" if val is None else str(val).strip()
        # 번호는 정수화 시도
        try:
            rec["no"] = int(float(rec["no"])) if rec["no"] not in ("", None) else len(items) + 1
        except (ValueError, TypeError):
            rec["no"] = len(items) + 1
        if not rec["body"] and not rec["title"]:
            continue  # 질문 내용이 전혀 없으면 스킵
        items.append(rec)
    return items


_EXPORT_HEADERS = ["번호", "회원ID", "이름", "과목", "제목", "질문내용", "등록일시",
                   "AI초안답변", "선생님답변", "상태"]


def _export_row(it: dict[str, Any]) -> list[Any]:
    ai = it.get("ai_answer", it.get("aiAnswer")) or ""
    teacher = it.get("teacher_answer", it.get("teacherAnswer")) or ""
    status = it.get("status") or ("reviewed" if teacher.strip() else ("draft" if ai.strip() else ""))
    return [it.get("no"), it.get("member_id", it.get("memberId")), it.get("name"),
            it.get("subject"), it.get("title"), it.get("body"),
            it.get("posted_at", it.get("date")), ai, teacher, status]


def build_export(items: list[dict[str, Any]]) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "답변"
    header_fill = PatternFill("solid", fgColor="EA6F1E")
    header_font = Font(bold=True, color="FFFFFF")
    ws.append(_EXPORT_HEADERS)
    for c in range(1, len(_EXPORT_HEADERS) + 1):
        ws.cell(row=1, column=c).fill = header_fill
        ws.cell(row=1, column=c).font = header_font
    for it in items:
        ws.append(_export_row(it))
    widths = [6, 12, 10, 12, 26, 44, 16, 60, 60, 10]
    for i, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w
    for row in ws.iter_rows(min_row=2):
        for j in (5, 7, 8):  # 질문내용, AI초안, 선생님답변
            row[j].alignment = Alignment(wrap_text=True, vertical="top")
    ws.freeze_panes = "A2"
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def build_csv(items: list[dict[str, Any]]) -> bytes:
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(_EXPORT_HEADERS)
    for it in items:
        w.writerow(_export_row(it))
    return ("﻿" + buf.getvalue()).encode("utf-8")  # BOM: 엑셀 한글 깨짐 방지
