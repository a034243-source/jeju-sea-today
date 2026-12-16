"""리포트의 문항별 집계를 엑셀(report.xlsx)로 만들어요.

사용법:
  python build_report_xlsx.py <응답.xlsx> <form_structure.json> <report.xlsx> [--simulated]

- 문항마다 시트 하나: 집계 표 + 그 표를 참조하는 차트
- 응답 수(파란 글씨)를 고치면 비율 수식과 차트가 함께 바뀌어요.
- 집계 방식은 report.html과 같아요 (build_report.build_data 사용).
"""
import argparse
import os
import sys

from openpyxl import Workbook
from openpyxl.chart import BarChart, Reference
from openpyxl.chart.label import DataLabelList
from openpyxl.chart.marker import DataPoint
from openpyxl.chart.shapes import GraphicalProperties
from openpyxl.comments import Comment
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_report import SCALE6, build_data  # noqa: E402

FONT = "Arial"
SERIES = "0E6E8C"
MUTED = "B4C1C6"
DIVERGING = {"매우 어려웠어요": "C93536", "어려웠어요": "EE8A8A", "보통이었어요": "D9D9D9",
             "쉬웠어요": "84B9F3", "매우 쉬웠어요": "1B64BE"}
SHEET = {1: "연령대", 2: "동행", 11: "이동 수단", 3: "방문 횟수", 4: "불편한 점", 5: "날씨로 계획 변경",
         6: "대안 찾기 난이도", 7: "정보 출처", 8: "바다 활동", 9: "원하는 기능", 10: "자유 의견"}

f_title = Font(name=FONT, size=14, bold=True)
f_note = Font(name=FONT, size=9, color="5E6E76")
f_head = Font(name=FONT, size=10, bold=True, color="FFFFFF")
f_body = Font(name=FONT, size=10)
f_input = Font(name=FONT, size=10, color="0000FF")          # 고칠 수 있는 숫자
f_bold = Font(name=FONT, size=10, bold=True)
f_warn = Font(name=FONT, size=10, bold=True, color="9C5700")
fill_head = PatternFill("solid", fgColor=SERIES)
fill_total = PatternFill("solid", fgColor="EEF4F5")
fill_warn = PatternFill("solid", fgColor="FFF4D6")
thin = Side(style="thin", color="DCE6E8")
box = Border(top=thin, bottom=thin, left=thin, right=thin)
PCT = "0.0%"


def style_chart(ch, title, n_rows, horizontal, pct=True):
    ch.title = title
    ch.title.overlay = False
    ch.roundedCorners = False
    ch.legend = None
    ch.x_axis.delete = False
    ch.y_axis.delete = False
    ch.gapWidth = 60
    ch.y_axis.majorGridlines = None
    if pct:
        ch.y_axis.number_format = "0%"
        ch.y_axis.scaling.min = 0
    if horizontal:
        ch.type = "bar"
        ch.x_axis.scaling.orientation = "maxMin"   # 표 순서대로 위에서 아래로
        ch.y_axis.crosses = "max"                  # 값 축은 아래쪽에 (제목과 겹치지 않게)
    else:
        ch.type = "col"
    ch.width = 17
    ch.height = max(7.5, 1.0 * n_rows + 2.5)
    ch.dataLabels = DataLabelList()
    ch.dataLabels.showVal = True
    ch.dataLabels.showSerName = False
    ch.dataLabels.showCatName = False
    ch.dataLabels.showLegendKey = False
    if pct:
        ch.dataLabels.numFmt = "0%"


def color_series(series, color):
    series.graphicalProperties = GraphicalProperties(solidFill=color)
    series.graphicalProperties.line.solidFill = color


def write_header(ws, r, labels, widths=None):
    for c, lab in enumerate(labels, start=1):
        cell = ws.cell(r, c, lab)
        cell.font, cell.fill, cell.border = f_head, fill_head, box
        cell.alignment = Alignment(horizontal="center", vertical="center")
    if widths:
        for c, w in enumerate(widths, start=1):
            ws.column_dimensions[get_column_letter(c)].width = w


def sheet_title(ws, q, sub):
    ws.sheet_view.showGridLines = False
    ws["A1"] = f"Q{q['disp']}. {q['text']}"
    ws["A1"].font = f_title
    ws["A2"] = sub
    ws["A2"].font = f_note
    ws["A3"] = "파란 숫자(응답 수)를 고치면 비율과 오른쪽 차트가 함께 바뀌어요."
    ws["A3"].font = Font(name=FONT, size=9, color="0000FF")


def choice_sheet(ws, q):
    multi = q["kind"] == "multi"
    bars = q["bars"]
    first = 6
    last = first + len(bars) - 1
    base_row = last + 1
    sub = (f"복수 선택 · 응답자 {q['base']}명 기준이라 비율 합계가 100%를 넘을 수 있어요"
           if multi else f"하나만 고르는 문항 · 응답자 {q['base']}명")
    if q.get("skipped"):
        sub += f" · {q['skipped']}명은 이 문항을 건너뛰었어요"
    sheet_title(ws, q, sub)
    write_header(ws, 5, ["보기", "응답 수", "비율"], [34, 11, 11])

    for i, b in enumerate(bars):
        r = first + i
        ws.cell(r, 1, b["label"]).font = f_body
        c = ws.cell(r, 2, b["count"])
        c.font, c.number_format = f_input, "#,##0"
        p = ws.cell(r, 3, f"=IF($B${base_row}=0,0,B{r}/$B${base_row})")
        p.font, p.number_format = f_body, PCT
        for col in (1, 2, 3):
            ws.cell(r, col).border = box

    # 비율의 기준(분모)
    lab = ws.cell(base_row, 1, "응답자 수 (비율 기준)")
    if multi:
        bc = ws.cell(base_row, 2, q["base"])
        bc.font = f_input
        bc.comment = Comment("복수 선택 문항이라 응답 수의 합이 아니라, 이 문항에 답한 사람 수가 기준이에요. "
                             "원본: 설문 응답 엑셀에서 이 문항이 비어 있지 않은 응답 수.", "report")
        tot = ws.cell(base_row + 1, 1, "고른 보기 수 합계")
        tot.font = f_note
        s = ws.cell(base_row + 1, 2, f"=SUM(B{first}:B{last})")
        s.font, s.number_format = f_note, "#,##0"
    else:
        bc = ws.cell(base_row, 2, f"=SUM(B{first}:B{last})")
        bc.font = f_bold
    lab.font = f_bold
    bc.number_format = "#,##0"
    tp = ws.cell(base_row, 3, f"=SUM(C{first}:C{last})" if not multi else "")
    tp.font, tp.number_format = f_bold, PCT
    for col in (1, 2, 3):
        ws.cell(base_row, col).fill = fill_total
        ws.cell(base_row, col).border = box

    note_r = base_row + (3 if multi else 2)
    if q.get("etc"):
        ws.cell(note_r, 1, "기타 응답: " + " · ".join(q["etc"])).font = f_note
        note_r += 1
    if q.get("analysis"):
        ws.cell(note_r, 1, "분석 (리포트 생성 시점 기준)").font = f_bold
        for k, line in enumerate(q["analysis"], start=1):
            ws.cell(note_r + k, 1, line).font = f_body

    # 차트: 표의 비율 열을 그대로 참조
    horizontal = q["chart"] != "column" and q["no"] != 6
    ch = BarChart()
    chart_rows = bars
    end = last
    if q["no"] == 6:  # 척도 문항: '해당 없어요'는 빼고 어려움↔쉬움 순서로
        idx = [i for i, b in enumerate(bars) if b["label"] in DIVERGING]
        end = first + max(idx)
        chart_rows = bars[: max(idx) + 1]
    style_chart(ch, f"Q{q['disp']} {SHEET[q['no']]} (비율)", len(chart_rows), horizontal)
    ch.add_data(Reference(ws, min_col=3, min_row=5, max_row=end), titles_from_data=True)
    ch.set_categories(Reference(ws, min_col=1, min_row=first, max_row=end))
    s = ch.series[0]
    color_series(s, SERIES)
    for i, b in enumerate(chart_rows):
        color = DIVERGING.get(b["label"]) if q["no"] == 6 else (MUTED if (b.get("none") or b["label"] == "기타") else None)
        if color:
            pt = DataPoint(idx=i)
            pt.graphicalProperties = GraphicalProperties(solidFill=color)
            pt.graphicalProperties.line.solidFill = color
            s.dPt.append(pt)
    ws.add_chart(ch, "E5")
    ws.freeze_panes = "A6"


def text_sheet(ws, q):
    themes = q["themes"]
    n_ans = len(q["answers"])
    sheet_title(ws, q, f"주관식 · 응답 {n_ans}명 / 전체 {q['base']}명 · 비슷한 의견끼리 묶어 많은 순")
    write_header(ws, 5, ["주제", "인원", "비율"], [46, 11, 11])
    first = 6
    last = first + len(themes) - 1
    base_row = last + 1
    for i, t in enumerate(themes):
        r = first + i
        ws.cell(r, 1, t["name"]).font = f_body
        c = ws.cell(r, 2, t["count"])
        c.font, c.number_format = f_input, "#,##0"
        p = ws.cell(r, 3, f"=IF($B${base_row}=0,0,B{r}/$B${base_row})")
        p.font, p.number_format = f_body, PCT
        for col in (1, 2, 3):
            ws.cell(r, col).border = box
    ws.cell(base_row, 1, "의견을 남긴 사람 (비율 기준)").font = f_bold
    b = ws.cell(base_row, 2, f"=SUM(B{first}:B{last})")
    b.font, b.number_format = f_bold, "#,##0"
    t = ws.cell(base_row, 3, f"=SUM(C{first}:C{last})")
    t.font, t.number_format = f_bold, PCT
    for col in (1, 2, 3):
        ws.cell(base_row, col).fill = fill_total
        ws.cell(base_row, col).border = box

    ch = BarChart()
    style_chart(ch, f"Q{q['disp']} 자유 의견 주제 (인원)", len(themes), True, pct=False)
    ch.add_data(Reference(ws, min_col=2, min_row=5, max_row=last), titles_from_data=True)
    ch.set_categories(Reference(ws, min_col=1, min_row=first, max_row=last))
    color_series(ch.series[0], SERIES)
    ch.y_axis.scaling.min = 0
    ch.y_axis.majorUnit = 1
    ws.add_chart(ch, "E5")

    r = base_row + 2
    ws.cell(r, 1, "주제별 의견 (같은 의견은 한 번만 적고 인원 표시)").font = f_bold
    r += 1
    write_header(ws, r, ["의견", "인원", "주제"])
    ws.column_dimensions["C"].width = 26
    for th in themes:
        for it in th["items"]:
            r += 1
            ws.cell(r, 1, it["text"]).font = f_body
            ws.cell(r, 1).alignment = Alignment(wrap_text=True, vertical="top")
            ws.cell(r, 2, it["count"]).font = f_body
            ws.cell(r, 3, th["name"]).font = f_note
            for col in (1, 2, 3):
                ws.cell(r, col).border = box
    ws.cell(r + 2, 1, "※ 주제는 미리 정한 키워드로 자동 분류했어요. 표의 인원은 위 목록에서 센 값이에요.").font = f_note
    ws.freeze_panes = "A6"


def summary_sheet(ws, d, order):
    s = d["summary"]
    ws.sheet_view.showGridLines = False
    ws.column_dimensions["A"].width = 12
    ws.column_dimensions["B"].width = 70
    ws["A1"] = "제주 여행 경험 조사 · 문항별 집계"
    ws["A1"].font = f_title
    r = 3
    if s["simulated"]:
        ws.merge_cells(start_row=r, start_column=1, end_row=r, end_column=2)
        w = ws.cell(r, 1, f"⚠ 테스트용 가상 응답 {s['n']}건이에요. 스크립트가 무작위로 만든 데이터라 결론을 내리는 데 쓰면 안 돼요.")
        w.font, w.fill = f_warn, fill_warn
        r += 2
    info = [("총 응답", f"{s['n']}명"),
            ("수집 기간", f"{s['period'][0]} ~ {s['period'][1]}" if s["period"] else "-"),
            ("원본 파일", s["source"]),
            ("만든 시각", s["built"]),
            ("고치는 법", "각 시트의 파란 숫자(응답 수)를 고치면 비율 수식과 차트가 함께 바뀌어요."),
            ("비율 기준", "그 문항에 답한 사람 수. 복수 선택 문항은 합계가 100%를 넘을 수 있어요.")]
    for k, v in info:
        ws.cell(r, 1, k).font = f_bold
        ws.cell(r, 2, v).font = f_body
        r += 1
    r += 1
    ws.cell(r, 1, "시트").font = f_bold
    ws.cell(r, 2, "문항 (이름을 누르면 해당 시트로 이동)").font = f_bold
    for name, q in order:
        r += 1
        ws.cell(r, 1, name).font = f_body
        link = ws.cell(r, 2, f"Q{q['disp']}. {q['text']}")
        link.hyperlink = f"#'{name}'!A1"
        link.font = Font(name=FONT, size=10, color="0563C1", underline="single")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("xlsx")
    ap.add_argument("form_json")
    ap.add_argument("out_xlsx")
    ap.add_argument("--simulated", action="store_true")
    a = ap.parse_args()

    d = build_data(a.xlsx, a.form_json, a.simulated)
    wb = Workbook()
    summary = wb.active
    summary.title = "요약"
    order = []
    for q in d["questions"]:
        name = f"Q{q['disp']} {SHEET[q['no']]}"
        ws = wb.create_sheet(name)
        (text_sheet if q["kind"] == "text" else choice_sheet)(ws, q)
        order.append((name, q))
    summary_sheet(summary, d, order)
    wb.calculation.fullCalcOnLoad = True   # 엑셀이 열 때 수식을 다시 계산
    wb.save(a.out_xlsx)
    print("saved", a.out_xlsx, "sheets", len(wb.sheetnames))


if __name__ == "__main__":
    main()
