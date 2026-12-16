"""설문 분석 결과·인사이트·대표 그룹·페르소나를 Word 보고서(report.docx)로 만들어요.

사용법:
  python build_report_docx.py <응답.xlsx> <form_structure.json> <report.docx> [--simulated]

- 그래프 대신 결과 숫자를 표로 넣어요.
- 집계·분석 문장·인사이트·그룹은 report.html과 같은 계산(build_report.build_data)을 써요.
- 페르소나는 대표 그룹 숫자를 바탕으로 만든 '가상 인물'이에요.
"""
import argparse
import os
import sys

from docx import Document
from docx.enum.section import WD_ORIENT  # noqa: F401  (세로 A4 기본)
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_report import build_data  # noqa: E402

FONT = "맑은 고딕"
INK = RGBColor(0x1F, 0x2A, 0x30)
INK2 = RGBColor(0x5E, 0x6E, 0x76)
SEA = RGBColor(0x0E, 0x6E, 0x8C)
HEAD_FILL = "0E6E8C"
ZEBRA = "F3F8F9"
WARN_FILL = "FFF4D6"
CONTENT_W = 17.0  # cm (A4 21cm - 여백 2cm×2)

# ── 페르소나: 그룹 숫자로 채우는 가상 인물 ──
PERSONA_BASE = {
    "혼자 온 자유 여행자": {"name": "한서윤", "who": "연차를 내고 혼자 온 직장인", "trip": "3박 4일 · 혼자"},
    "친구·연인과 온 여행자": {"name": "이도현", "who": "연인과 기념일 여행을 온 직장인", "trip": "2박 3일 · 연인과 둘이"},
    "아이와 온 가족": {"name": "박지은", "who": "아이 둘과 함께 온 부모", "trip": "4박 5일 · 아이 동반 가족"},
    "어른끼리 온 가족·단체": {"name": "최영숙", "who": "동창 모임으로 온 중년 여행자", "trip": "2박 3일 · 친구 4명"},
}
PAIN_STORY = {
    "날씨 때문에 바뀐 일정": "바람이 불어 배가 끊기면 그날 계획이 통째로 사라져요. 그럴 때 어디로 가야 할지 몰라 숙소에만 있게 돼요.",
    "비용": "물가도 입장료도 생각보다 비싸서, 갈 곳을 고를 때마다 돈값을 할지 망설여요.",
    "이동": "가고 싶은 곳끼리 거리가 멀고 이동이 번거로워서, 하루에 갈 수 있는 곳이 생각보다 적어요.",
    "식당 이용": "유명한 식당은 줄이 길어서, 기다리다 일정이 밀리는 일이 많아요.",
    "관광지 혼잡": "사진에서 본 곳은 사람이 너무 많아서 제대로 즐기지 못했어요.",
    "여행지 정보 찾기": "블로그·SNS·지도 앱을 오가며 정보를 모으느라 여행 준비가 오래 걸려요.",
    "숙소": "숙소 위치를 잘못 골라서 매일 이동하는 데 시간을 많이 썼어요.",
}
WANT_HOW = {
    "날씨에 맞는 장소 추천": "날씨·파도가 바뀌면 숨비 삼촌이 지금 갈 수 있는 바다와 실내 대안을 바로 알려 줘요.",
    "현지인 추천 장소": "숨비 삼촌이 현지인이 즐겨 찾는 덜 알려진 바다와 동네 맛집을 골라 줘요.",
    "실시간 혼잡도": "포인트와 주변 식당이 지금 얼마나 붐비는지 보여 주고, 한적한 시간대를 알려 줘요.",
    "이동 안내": "지금 있는 곳에서 갈 수 있는 바다를 이동 시간 순으로 보여 주고, 길 찾기는 지도 앱으로 바로 넘겨요.",
    "일정 자동 짜기": "그날 바다 상태에 맞춰 하루 동선을 자동으로 짜 주고, 날씨가 바뀌면 일정도 다시 짜 줘요.",
    "제주 이야기·문화 해설": "바다와 마을에 얽힌 해녀 이야기·지명 유래를 숨비 삼촌이 들려줘요.",
}


def first_key(label, table):
    for k, v in table.items():
        if label.startswith(k):
            return v
    return None


def make_personas(segments):
    out = []
    for g in segments:
        base = PERSONA_BASE.get(g["name"], {"name": "가상 여행자", "who": g["name"], "trip": "-"})
        pain = g["pain"][0]["label"]
        want = g["want"][0]["label"]
        sea = "바다에 직접 들어가 보고 싶어 해요" if g["water"] >= 50 else "바다는 걷거나 보며 즐기는 편이에요"
        visit = "제주는 여러 번 와 봤어요" if g["repeat"] >= 50 else "제주는 처음이거나 거의 처음이에요"
        out.append({
            "group": g["name"], "pct": g["pct"], "n": g["n"],
            "title": f"{base['name']} · {g['age_top']} · {base['who']}",
            "rows": [
                ("여행 형태", base["trip"]),
                ("배경", f"{visit}. {sea}."),
                ("이동", g["move"]),
                ("가장 큰 불편", ", ".join(f"‘{p['label']}’" for p in g["pain"]) + f" ({g['pain'][0]['pct']}%)"),
                ("원하는 기능", ", ".join(f"‘{w['label']}’" for w in g["want"]) + f" ({g['want'][0]['pct']}%)"),
                ("이렇게 말해요", "“" + (first_key(pain, PAIN_STORY) or "여행 중 불편한 점이 몇 가지 있었어요.") + "”"),
                ("앱이 도울 일", first_key(want, WANT_HOW) or "숨비 삼촌이 오늘 바다에 맞는 곳을 골라 줘요."),
                ("근거", f"‘{g['name']}’ 그룹 {g['n']}명({g['pct']}%) · 연령 {g['age']} · 재방문 {g['repeat']}% · 물속 활동 관심 {g['water']}%"),
            ],
        })
    return out


# ── python-docx 도우미 ──
def set_font(run, size=None, bold=None, color=None):
    run.font.name = FONT
    run._element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:eastAsia"), FONT)
    if size:
        run.font.size = Pt(size)
    if bold is not None:
        run.bold = bold
    if color is not None:
        run.font.color.rgb = color


def shade(el, fill):
    pr = el.get_or_add_tcPr() if hasattr(el, "get_or_add_tcPr") else el.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    pr.append(shd)


def para(doc, text="", size=10.5, bold=False, color=INK, align=None, after=4, before=0, style=None, keep=False):
    p = doc.add_paragraph(style=style)
    if text:
        set_font(p.add_run(text), size, bold, color)
    pf = p.paragraph_format
    pf.space_after, pf.space_before = Pt(after), Pt(before)
    if align:
        p.alignment = align
    pf.keep_with_next = keep
    return p


def bullet(doc, text):
    p = doc.add_paragraph(style="List Bullet")
    set_font(p.add_run(text), 10.5, color=INK)
    p.paragraph_format.space_after = Pt(2)
    return p


def heading(doc, text, level):
    h = doc.add_heading(level=level)
    set_font(h.add_run(text), {1: 16, 2: 13, 3: 11.5}[level], True, SEA if level == 1 else INK)
    h.paragraph_format.keep_with_next = True
    h.paragraph_format.space_before = Pt({1: 18, 2: 12, 3: 8}[level])
    h.paragraph_format.space_after = Pt(6)
    return h


def table(doc, header, rows, widths, align_right=(), first_bold=False, zebra=True):
    """header: 열 이름, rows: 값 목록, widths: cm (합 = 본문 폭)"""
    t = doc.add_table(rows=1, cols=len(header))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False

    def fill_cell(cell, text, w, bold=False, color=INK, right=False, fillc=None):
        cell.width = Cm(w)
        cell.text = ""
        p = cell.paragraphs[0]
        set_font(p.add_run(str(text)), 10, bold, color)
        p.paragraph_format.space_after = Pt(0)
        if right:
            p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        if fillc:
            shade(cell._tc, fillc)

    hdr = t.rows[0]
    for i, h in enumerate(header):
        fill_cell(hdr.cells[i], h, widths[i], True, RGBColor(0xFF, 0xFF, 0xFF), i in align_right, HEAD_FILL)
    trpr = hdr._tr.get_or_add_trPr()
    th = OxmlElement("w:tblHeader")
    th.set(qn("w:val"), "true")
    trpr.append(th)
    for k, r in enumerate(rows):
        cells = t.add_row().cells
        for i, v in enumerate(r):
            fill_cell(cells[i], v, widths[i], bold=(first_bold and i == 0), right=i in align_right,
                      fillc=ZEBRA if zebra and k % 2 else None)
    for row in t.rows:   # 행이 페이지 사이에서 잘리지 않게
        cs = OxmlElement("w:cantSplit")
        cs.set(qn("w:val"), "true")
        row._tr.get_or_add_trPr().append(cs)
    # 표 다음 여백
    doc.add_paragraph().paragraph_format.space_after = Pt(2)
    return t


def keep_table_together(t):
    for row in t.rows[:-1]:
        for c in row.cells:
            for p in c.paragraphs:
                p.paragraph_format.keep_with_next = True


def note_box(doc, title, text):
    p = doc.add_paragraph()
    shade(p._p, WARN_FILL)
    set_font(p.add_run(title + "  "), 10.5, True, RGBColor(0x6B, 0x4A, 0x00))
    set_font(p.add_run(text), 10, False, RGBColor(0x6B, 0x4A, 0x00))
    p.paragraph_format.space_after = Pt(8)
    return p


def pct(c, b):
    return f"{round(c * 100 / b) if b else 0}%"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("xlsx")
    ap.add_argument("form_json")
    ap.add_argument("out_docx")
    ap.add_argument("--simulated", action="store_true")
    a = ap.parse_args()
    d = build_data(a.xlsx, a.form_json, a.simulated)
    s, qs = d["summary"], d["questions"]

    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(21), Cm(29.7)
    for m in ("left_margin", "right_margin"):
        setattr(sec, m, Cm(2))
    sec.top_margin, sec.bottom_margin = Cm(2), Cm(2)
    st = doc.styles["Normal"]
    st.font.name, st.font.size = FONT, Pt(10.5)
    st.element.get_or_add_rPr().get_or_add_rFonts().set(qn("w:eastAsia"), FONT)

    # 쪽 번호 (바닥글)
    fp = sec.footer.paragraphs[0]
    fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    set_font(fp.add_run("제주 여행 경험 조사 결과 보고서 · "), 8.5, color=INK2)
    r = fp.add_run()
    for tag, val in (("w:fldChar", "begin"), ("w:instrText", "PAGE"), ("w:fldChar", "end")):
        e = OxmlElement(tag)
        if tag == "w:fldChar":
            e.set(qn("w:fldCharType"), val)
        else:
            e.set(qn("xml:space"), "preserve")
            e.text = val
        r._r.append(e)
    set_font(r, 8.5, color=INK2)

    # ── 표지 영역 ──
    para(doc, "제주 여행 경험 조사 · 결과 보고서", 10, True, RGBColor(0xB4, 0x5A, 0x08), after=2)
    para(doc, "제주 여행자는 무엇이 불편하고, 무엇을 원할까?", 20, True, INK, after=4)
    para(doc, f"「오늘의 제주 바다」 앱 기획을 위한 설문 분석 · 응답 {s['n']}명"
              + (f" · 수집 {s['period'][0][:10]}" if s["period"] else ""), 10.5, color=INK2, after=10)
    if s["simulated"]:
        note_box(doc, "⚠ 테스트용 가상 응답이에요.",
                 f"이 보고서의 숫자는 실제 여행자가 아니라 스크립트가 무작위로 만든 응답 {s['n']}건으로 계산했어요. "
                 "보고서 구성을 확인하기 위한 것이라, 숫자와 분석을 근거로 결론을 내리면 안 돼요.")

    # ── 1. 조사 개요 ──
    heading(doc, "1. 조사 개요", 1)
    table(doc, ["항목", "내용"], [
        ("조사 목적", "제주 여행자가 겪는 불편과 여행 앱에 바라는 기능을 알아보기"),
        ("응답자", f"{s['n']}명" + (" (테스트용 가상 응답)" if s["simulated"] else "")),
        ("수집 기간", f"{s['period'][0]} ~ {s['period'][1]}" if s["period"] else "-"),
        ("문항", f"{len(qs)}문항 (기본 정보·여행 경험 객관식, 마지막 주관식 1문항)"),
        ("원본 데이터", s["source"]),
        ("비율 기준", "그 문항에 답한 사람 수. 복수 선택 문항은 합계가 100%를 넘을 수 있어요."),
    ], [3.5, 13.5], first_bold=True, zebra=False)

    heading(doc, "한눈에 보는 핵심 숫자", 2)
    table(doc, ["지표", "결과", "근거"], [(t["label"], t["value"], t["sub"]) for t in s["tiles"]],
          [8.0, 3.0, 6.0], align_right=(1,))

    # ── 2. 문항별 분석 결과 ──
    heading(doc, "2. 문항별 분석 결과", 1)
    for q in qs:
        heading(doc, f"Q{q['disp']}. {q['text']}", 2)
        if q["kind"] == "text":
            n_ans = len(q["answers"])
            para(doc, f"응답 {n_ans}명 / 전체 {q['base']}명 (선택 문항) · 비슷한 의견끼리 묶어 많은 순", 9.5, color=INK2, keep=True)
            t = table(doc, ["주제", "인원", "비율"],
                      [(th["name"], f"{th['count']}명", pct(th["count"], n_ans)) for th in q["themes"]],
                      [11.0, 3.0, 3.0], align_right=(1, 2))
            keep_table_together(t)
            heading(doc, "주제별 대표 의견", 3)
            for th in q["themes"]:
                for it in th["items"][:2]:
                    bullet(doc, f"[{th['name']}] {it['text']}" + (f" ({it['count']}명)" if it["count"] > 1 else ""))
        else:
            multi = q["kind"] == "multi"
            sub = f"응답 {q['base']}명" + (" · 복수 선택이라 합계가 100%를 넘을 수 있어요" if multi else "")
            if q.get("skipped"):
                sub += f" · {q['skipped']}명은 건너뛰었어요"
            para(doc, sub, 9.5, color=INK2, keep=True)
            rows = [(b["label"], f"{b['count']}명", pct(b["count"], q["base"])) for b in q["bars"]]
            if not multi:
                rows.append(("합계", f"{sum(b['count'] for b in q['bars'])}명", "100%"))
            t = table(doc, ["보기", "응답 수", "비율"], rows, [11.0, 3.0, 3.0], align_right=(1, 2))
            keep_table_together(t)
            if q.get("etc"):
                para(doc, "기타 응답: " + " · ".join(q["etc"]), 9.5, color=INK2)
        para(doc, "분석", 10, True, SEA, after=2).paragraph_format.keep_with_next = True
        for k, line in enumerate(q["analysis"]):
            bullet(doc, line).paragraph_format.keep_with_next = k < len(q["analysis"]) - 1

    # ── 3. 핵심 인사이트 ──
    heading(doc, "3. 핵심 인사이트", 1)
    if s["simulated"]:
        para(doc, "가상 응답으로 계산한 예시예요. 실제 응답을 받으면 같은 방법으로 다시 계산해 확인해야 해요.", 9.5, color=INK2, keep=True)
    table(doc, ["#", "인사이트", "근거 숫자", "앱 반영"],
          [(i, it["title"], it["evidence"], it["action"]) for i, it in enumerate(d["insights"], 1)],
          [0.8, 4.0, 6.4, 5.8])

    # ── 4. 대표 그룹 ──
    segs = d["segments"]
    heading(doc, "4. 대표 응답자 그룹", 1)
    para(doc, "불편과 원하는 기능이 가장 크게 갈리는 ‘동행’을 기준으로 응답자를 묶었어요. "
              "수가 적은 ‘가족(아이 없이)’과 ‘단체·모임’은 한 그룹으로 합쳤어요.", 10.5, keep=True)
    col_w = (CONTENT_W - 3.0) / len(segs)
    rows = [
        ("비율", *[f"{g['pct']}% ({g['n']}명)" for g in segs]),
        ("동행", *[g["companion"] for g in segs]),
        ("연령", *[g["age"] for g in segs]),
        ("이동", *[g["move"] for g in segs]),
        ("재방문", *[f"2번째 이상 {g['repeat']}%" for g in segs]),
        ("물속 활동 관심", *[f"{g['water']}%" for g in segs]),
        ("가장 큰 불편", *[", ".join(p["label"] for p in g["pain"]) + f" ({g['pain'][0]['pct']}%)" for g in segs]),
        ("원하는 기능", *[", ".join(w["label"] for w in g["want"]) + f" ({g['want'][0]['pct']}%)" for g in segs]),
        ("눈에 띄는 점", *[g["standout"] or "-" for g in segs]),
    ]
    table(doc, ["항목", *[g["name"] for g in segs]], rows, [3.0] + [col_w] * len(segs), first_bold=True)
    para(doc, f"※ 그룹마다 {min(g['n'] for g in segs)}~{max(g['n'] for g in segs)}명이라 1~2명 차이로도 비율이 크게 바뀌어요. "
              "경향을 보는 용도로만 써 주세요." + ("" if segs[0].get("has_move") else
              " 이 응답은 ‘이동 수단’ 문항을 추가하기 전에 받은 거라, 이동은 ‘이동이 불편했다’·‘이동 안내 기능을 원한다’ 비율로 대신 적었어요."),
         9.5, color=INK2)

    # ── 5. 페르소나 ──
    heading(doc, "5. 페르소나", 1)
    para(doc, "대표 그룹마다 숫자를 바탕으로 만든 가상 인물이에요. 이름·직업·여행 일정은 이해를 돕기 위해 지어낸 설정이고, "
              "불편·원하는 기능·근거는 그룹 집계에서 가져왔어요.", 10.5)
    for k, pnode in enumerate(make_personas(segs), 1):
        heading(doc, f"페르소나 {k}. {pnode['title']}", 2)
        para(doc, f"대표 그룹: {pnode['group']} ({pnode['pct']}%, {pnode['n']}명)", 9.5, color=INK2, keep=True)
        t = table(doc, ["항목", "내용"], pnode["rows"], [3.5, 13.5], first_bold=True, zebra=False)
        keep_table_together(t)

    # ── 6. 해석 시 주의 ──
    heading(doc, "6. 해석할 때 주의할 점", 1)
    if s["simulated"]:
        bullet(doc, "모든 숫자는 테스트용 가상 응답으로 계산했어요. 실제 응답을 모은 뒤 같은 스크립트로 다시 만들어야 해요.")
    bullet(doc, f"응답자가 {s['n']}명이라 그룹·교차 분석은 몇 명만 달라져도 결과가 바뀔 수 있어요.")
    bullet(doc, "주관식 주제는 미리 정한 키워드로 자동 분류했어요. 새로운 이야기는 ‘기타 의견’으로 모이니 직접 읽어 확인해 주세요.")
    bullet(doc, "페르소나의 이름·직업·일정은 지어낸 설정이에요.")
    para(doc, f"데이터: {s['source']} · 보고서 생성 {s['built']}", 9, color=INK2, before=10)

    doc.core_properties.title = "제주 여행 경험 조사 결과 보고서"
    doc.core_properties.author = "오늘의 제주 바다"
    doc.save(a.out_docx)
    print("saved", a.out_docx)


if __name__ == "__main__":
    main()
