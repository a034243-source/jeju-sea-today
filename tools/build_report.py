"""구글 폼 응답 엑셀(.xlsx)을 읽어 웹 리포트(report.html)를 만들어요.

사용법:
  python build_report.py <응답.xlsx> <form_structure.json> <report.html> [--simulated]

- 문항 성격에 맞춰 차트를 골라요.
    연령대(순서 있는 항목)      → 세로 막대
    한 개만 고르는 문항          → 분할 막대 (전체 100%를 나눠 보여 줌)
    쉽다↔어렵다 척도 문항        → 가운데 기준 막대 (보통을 가운데에)
    여러 개 고르는 문항          → 많은 순 가로 막대
    주관식                       → 비슷한 의견끼리 묶어 많은 순
- 각 차트 아래에 데이터로 계산한 분석 문장을 2~3줄 달아요.
--simulated : 테스트용 가상 응답일 때 리포트 맨 위에 경고 배너를 달아요.
"""
import argparse
import json
import re
from collections import Counter
from datetime import datetime

import openpyxl

NONE_WORDS = ("없었어요", "없어요")

# 차트 종류 (문항 번호 → 형태)
CHART = {1: "column", 2: "segment", 3: "segment", 4: "rank", 5: "segment",
         6: "diverging", 7: "rank", 8: "rank", 9: "rank", 10: "themes", 11: "rank"}

# 6번 척도: 어려움(음) ↔ 보통 ↔ 쉬움(양)
SCALE6 = {"neg": ["매우 어려웠어요", "어려웠어요"], "mid": "보통이었어요", "pos": ["쉬웠어요", "매우 쉬웠어요"]}

# 주관식 묶음 규칙: (주제, 키워드들) — 위에서부터 먼저 맞는 주제로 묶어요
THEMES = [
    ("날씨·바다 상황에 맞춘 대안 추천", ["비 오는", "바람", "파도", "대신 갈", "일정이 바뀌", "물놀이 가능", "날씨"]),
    ("교통·주차 정보", ["버스", "렌터카", "주차", "교통", "배차"]),
    ("식당·맛집 정보", ["식당", "맛집", "웨이팅"]),
    ("나에게 맞는 코스·정보 정리", ["코스", "오름", "정보", "일정"]),
    ("덜 붐비는 곳·시간", ["붐", "혼잡", "사람이 많"]),
    ("체험 프로그램 비교", ["체험", "업체", "다이빙", "스노클"]),
    ("제주 이야기·문화", ["사투리", "지명", "이야기", "문화", "역사"]),
]


# 문항을 번호가 아니라 내용으로 찾아요. 문항이 추가돼 번호가 밀려도 그대로 동작해요.
# (아래 코드의 번호는 처음 10문항 설문 기준의 '고유 번호', 이동 수단 문항은 11)
KEYS = [(1, "연령대"), (2, "누구와"), (11, "이동 수단"), (3, "몇 번째"), (4, "불편했던 점"),
        (5, "계획을 바꾼 적"), (6, "대신 할 거리"), (7, "여행 정보"), (8, "바다에서 해 보고"),
        (9, "기능을 쓰고"), (10, "있었으면")]
MOVE_CAR = ("렌터카", "자가용 (배로 싣고 온 차 등)")


def short(title):
    """'3. 문항 내용' → (고유 번호, 문항 내용)"""
    _, _, rest = title.partition(". ")
    for key, kw in KEYS:
        if kw in rest:
            return key, rest
    raise ValueError(f"모르는 문항이에요: {title}")


def parse_multi(cell, options):
    """체크박스 셀 → 고른 보기 목록 (모르는 값은 '기타')"""
    if not cell:
        return [], []
    picked, etc, rest = [], [], str(cell)
    for opt in sorted(options, key=len, reverse=True):
        if opt in rest:
            picked.append(opt)
            rest = rest.replace(opt, "")
    leftover = [x.strip() for x in rest.split(",") if x.strip()]
    if leftover:
        picked.append("기타")
        etc += leftover
    return picked, etc


def pct(c, b):
    return round(c * 100 / b) if b else 0


def josa(word, a, b):
    """받침에 따라 조사 고르기 (이/가, 은/는 등)"""
    ch = word.rstrip(")）] ")[-1:]
    if not ch or not ("가" <= ch <= "힣"):
        return b
    return a if (ord(ch) - 0xAC00) % 28 else b


def ieyo(word):
    """명사 뒤 '이에요/예요'"""
    return "이에요" if josa(word, "1", "0") == "1" else "예요"


def euro(word):
    """명사 뒤 '으로/로' (ㄹ 받침은 '로')"""
    ch = word.rstrip(")）] ’")[-1:]
    if ch and "가" <= ch <= "힣":
        jong = (ord(ch) - 0xAC00) % 28
        return "으로" if jong and jong != 8 else "로"
    return "로"


def names(items):
    return ", ".join(f"‘{x}’" for x in items)


def analyze(q, all_q, n):
    """문항별 분석 문장 2~3줄"""
    no = q["no"]
    if q["kind"] == "text":
        th = q["themes"]
        if not th:
            return ["자유 의견이 아직 없어요."]
        top = th[0]
        lines = [f"{q['base']}명 중 {len(q['answers'])}명({pct(len(q['answers']), q['base'])}%)이 의견을 남겼어요.",
                 f"가장 많이 나온 이야기는 ‘{top['name']}’{euro(top['name'])}, {top['count']}명이 비슷한 의견을 냈어요."]
        if len(th) > 1:
            lines.append(f"이어서 ‘{th[1]['name']}’({th[1]['count']}명), ‘{th[2]['name']}’({th[2]['count']}명) 순이에요." if len(th) > 2
                         else f"이어서 ‘{th[1]['name']}’({th[1]['count']}명)이 많았어요.")
        return lines

    bars, base = q["bars"], q["base"]
    by = {b["label"]: b["count"] for b in bars}
    real = [b for b in bars if not b["none"] and b["label"] != "기타"]
    ranked = sorted(real, key=lambda b: -b["count"])

    def top_group(k=1):
        best = ranked[0]["count"]
        tied = [b["label"] for b in ranked if b["count"] == best]
        return tied, best

    if no == 1:
        tied, best = top_group()
        young = by.get("20대", 0) + by.get("30대", 0)
        low = min(real, key=lambda b: b["count"])
        return [f"{names(tied)} 응답자가 가장 많아요. ({'각 ' if len(tied) > 1 else ''}{best}명, {pct(best, base)}%)",
                f"20~30대가 합쳐서 {pct(young, base)}%로 응답자의 중심이에요.",
                f"‘{low['label']}’는 {low['count']}명({pct(low['count'], base)}%)으로 가장 적어요."]
    if no == 2:
        a, b2 = ranked[0], ranked[1]
        fam = by.get("가족 (아이 동반)", 0) + by.get("가족 (아이 없이)", 0)
        return [f"‘{a['label']}’{josa(a['label'], '과', '와')} 함께 온 여행자가 {pct(a['count'], base)}%로 가장 많아요.",
                f"가족 여행은 아이 동반 여부를 합치면 {pct(fam, base)}%로, 두 번째로 큰 무리예요." if fam > b2["count"]
                else f"다음은 ‘{b2['label']}’({pct(b2['count'], base)}%)예요.",
                f"혼자 온 여행자는 {pct(by.get('혼자', 0), base)}%예요."]
    if no == 11:
        car = sum(by.get(x, 0) for x in MOVE_CAR)
        top = ranked[0]
        return [f"가장 많이 이용하는 이동 수단은 ‘{top['label']}’{ieyo(top['label'])}. ({top['count']}명, {pct(top['count'], base)}%)",
                f"렌터카·자가용으로 직접 운전하는 사람이 {pct(car, base)}%, 차 없이 다니는 사람이 {pct(base - car, base)}%예요.",
                "운전하는 여행자에겐 주차·도로 정보, 차 없는 여행자에겐 버스·도보로 갈 수 있는 곳 정보가 필요해요."]
    if no == 3:
        rep = by.get("2~3번째", 0) + by.get("4번째 이상", 0)
        return [f"다시 찾은 여행자(2번째 이상)가 {pct(rep, base)}%로, 처음 온 여행자({pct(by.get('처음', 0), base)}%)보다 훨씬 많아요.",
                f"4번 이상 온 여행자도 {pct(by.get('4번째 이상', 0), base)}%나 돼요. 이미 아는 곳보다 새로운 선택지에 관심이 클 수 있어요."]
    if no == 5:
        ch = by.get("여러 번 있었어요", 0) + by.get("한 번 있었어요", 0)
        return [f"응답자의 {pct(ch, base)}%({ch}명)가 날씨 때문에 계획을 바꾼 적이 있어요.",
                f"그중 ‘여러 번’ 바꿨다는 사람이 {by.get('여러 번 있었어요', 0)}명으로, 한 번 이상 겪는 일이 드물지 않아요.",
                f"바꾼 적이 없다는 응답은 {pct(by.get('없었어요', 0), base)}%예요."]
    if no == 6:
        neg = sum(by.get(x, 0) for x in SCALE6["neg"])
        pos = sum(by.get(x, 0) for x in SCALE6["pos"])
        mid = by.get(SCALE6["mid"], 0)
        valid = neg + pos + mid
        return [f"계획을 바꿔 본 {valid}명 중 {pct(neg, valid)}%가 대신 할 거리를 찾기 ‘어려웠다’고 답했어요.",
                f"‘쉬웠다’는 {pct(pos, valid)}%에 그쳐서, 어렵다는 쪽이 {max(neg - pos, 0)}명 더 많아요.",
                f"‘보통’은 {pct(mid, valid)}%예요. 날씨가 바뀐 순간 대안을 알려 주는 기능이 필요하다는 신호로 볼 수 있어요." if neg > pos
                else f"‘보통’은 {pct(mid, valid)}%예요."]
    # 여러 개 고르는 문항 (4, 7, 8, 9)
    avg = q["picks"] / base if base else 0
    top3 = ranked[:3]
    lines = [f"가장 많이 고른 보기는 {names([b['label'] for b in top3[:2]])}{ieyo(top3[1]['label'])}. ({top3[0]['count']}명·{top3[1]['count']}명)"]
    if no == 4:
        none = by.get("특별히 불편한 점은 없었어요", 0)
        lines.append(f"세 번째는 ‘{top3[2]['label']}’({pct(top3[2]['count'], base)}%)이고, 불편한 점이 없었다는 응답은 {pct(none, base)}%뿐이에요.")
        lines.append(f"한 사람이 평균 {avg:.1f}개를 골라, 여러 불편을 함께 겪는 경우가 많아요.")
    elif no == 7:
        lines.append(f"한 사람이 평균 {avg:.1f}곳에서 정보를 찾아요. 정보가 여러 곳에 흩어져 있다는 뜻이기도 해요.")
    elif no == 8:
        water = q["water"]
        none = by.get("해 보고 싶은 바다 활동은 없어요", 0)
        lines.append(f"스노클링이나 체험다이빙처럼 물속에 들어가는 활동을 하나 이상 고른 사람은 {water}명({pct(water, base)}%)이에요.")
        lines.append(f"바다 활동에 관심이 없다는 응답은 {pct(none, base)}%예요.")
    elif no == 9:
        rank_w = next((i + 1 for i, b in enumerate(ranked) if b["label"] == "날씨에 맞는 장소 추천"), None)
        if rank_w:
            lines.append(f"‘날씨에 맞는 장소 추천’은 {rank_w}위({pct(by.get('날씨에 맞는 장소 추천', 0), base)}%)로, 「오늘의 제주 바다」가 다루려는 기능과 맞닿아 있어요.")
        lines.append(f"쓰고 싶은 기능이 없다는 응답은 {pct(by.get('특별히 쓰고 싶은 기능은 없어요', 0), base)}%예요.")
    return lines


def build_insights(rows, form, by):
    """리포트 숫자로 인사이트 5가지 + 근거 + 앱 반영 방안"""
    col = {short(f["title"])[0]: i for i, f in enumerate(form, start=1)}
    opts = {short(f["title"])[0]: f["options"] for f in form}

    def picks(r, no):
        return parse_multi(r[col[no]], opts[no])[0]

    def cnt(no, labels):
        return sum(b["count"] for b in by[no]["bars"] if b["label"] in labels)

    # 1. 날씨 변수
    b5, b6 = by[5]["base"], by[6]["base"]
    changed = cnt(5, ("여러 번 있었어요", "한 번 있었어요"))
    hard = cnt(6, tuple(SCALE6["neg"]))
    easy = cnt(6, tuple(SCALE6["pos"]))

    # 2. 날씨 맞춤 추천 수요 (계획 변경 경험별 교차 분석)
    W = "날씨에 맞는 장소 추천"
    ch_rows = [r for r in rows if r[col[5]] in ("여러 번 있었어요", "한 번 있었어요")]
    st_rows = [r for r in rows if r[col[5]] == "없었어요"]
    ch_w = sum(W in picks(r, 9) for r in ch_rows)
    st_w = sum(W in picks(r, 9) for r in st_rows)
    q9 = sorted([b for b in by[9]["bars"] if not b["none"] and b["label"] != "기타"], key=lambda b: -b["count"])
    w_rank = next(i + 1 for i, b in enumerate(q9) if b["label"] == W)
    w_cnt = q9[w_rank - 1]["count"]
    th = by[10]["themes"]
    th_w = next((t["count"] for t in th if t["name"].startswith("날씨")), 0)
    n10 = len(by[10]["answers"])

    # 3. 바다 활동
    b8 = by[8]["base"]
    sea = b8 - cnt(8, ("해 보고 싶은 바다 활동은 없어요",))
    water = by[8]["water"]

    # 4. 정보 분산
    b7 = by[7]["base"]
    avg7 = by[7]["picks"] / b7 if b7 else 0
    many = sum(len(picks(r, 7)) >= 3 for r in rows if r[col[7]])
    top7 = max(by[7]["bars"], key=lambda b: b["count"])

    # 5. 재방문
    b3 = by[3]["base"]
    rep = cnt(3, ("2~3번째", "4번째 이상"))
    rep4 = cnt(3, ("4번째 이상",))

    return [
        {"title": "날씨가 바뀌면 여행이 멈춰요",
         "evidence": f"날씨 때문에 계획을 바꾼 사람 {pct(changed, b5)}%({changed}/{b5}명), 그중 대신 할 거리를 찾기 어려웠던 사람 {pct(hard, b6)}%({hard}명) · 쉬웠다는 {pct(easy, b6)}%",
         "action": "비·바람·파도 특보가 뜨면 숨비 삼촌이 ‘지금 갈 수 있는 대안 장소’를 먼저 알려 주는 알림을 넣어요."},
        {"title": "날씨를 겪어 본 사람일수록 날씨 맞춤 추천을 원해요",
         "evidence": f"‘{W}’ {w_rank}위({pct(w_cnt, by[9]['base'])}%) · 계획을 바꿔 본 사람 {pct(ch_w, len(ch_rows))}%({ch_w}/{len(ch_rows)}명) vs 안 바꾼 사람 {pct(st_w, len(st_rows))}%({st_w}/{len(st_rows)}명) · 주관식 1위 주제도 날씨 대안({th_w}/{n10}명)",
         "action": "첫 화면 맨 위에 ‘오늘 이 날씨엔 여기’ 카드를 두고, 앱의 핵심 기능으로 가장 먼저 만들어요."},
        {"title": "절반은 바다에 직접 들어가고 싶어 해요",
         "evidence": f"해 보고 싶은 바다 활동이 있는 사람 {pct(sea, b8)}%({sea}/{b8}명), 스노클링·체험다이빙을 고른 사람 {pct(water, b8)}%({water}명)",
         "action": "포인트마다 파도·수온·시야로 ‘오늘 입수 가능’ 신호등을 보여 주고, 가능한 날엔 체험 업체로 바로 연결해요."},
        {"title": "정보를 여러 곳에서 따로 모으고 있어요",
         "evidence": f"한 사람이 평균 {avg7:.1f}곳에서 정보를 찾고, 3곳 이상 쓰는 사람이 {pct(many, b7)}%({many}명) · 가장 많이 쓰는 곳은 {top7['label'].split(' (')[0]}({pct(top7['count'], b7)}%)",
         "action": "바다 상태·장소·체험 정보를 한 화면에 모으고, 길 찾기는 지도 앱으로 바로 넘겨서 앱을 오가는 수고를 줄여요."},
        {"title": "제주를 다시 찾은 여행자가 대부분이에요",
         "evidence": f"2번째 이상 방문 {pct(rep, b3)}%({rep}/{b3}명), 그중 4번 이상 방문도 전체의 {pct(rep4, b3)}%({rep4}명)",
         "action": "유명 해변보다 덜 알려진 바다·포인트를 추천하고, 가 본 곳을 기록해 ‘아직 안 가 본 바다’를 제안해요."},
    ]


# 응답자 그룹: 여행 방식(동행)이 불편·원하는 기능을 가장 크게 가르는 축이라 동행으로 묶어요.
# 수가 적은 '가족(아이 없이)'·'단체·모임'은 '어른끼리'로 합쳐요.
SEGMENTS = [
    ("혼자 온 자유 여행자", ["혼자"]),
    ("친구·연인과 온 여행자", ["친구·연인"]),
    ("아이와 온 가족", ["가족 (아이 동반)"]),
    ("어른끼리 온 가족·단체", ["가족 (아이 없이)", "단체·모임"]),
]


def build_segments(rows, form):
    col = {short(f["title"])[0]: i for i, f in enumerate(form, start=1)}
    opts = {short(f["title"])[0]: f["options"] for f in form}
    n = len(rows)

    def picks(r, no):
        return parse_multi(r[col[no]], opts[no])[0]

    def share(rs, no, multi):
        """보기별 (인원, 비율) — 없어요·기타 제외"""
        c = Counter()
        base = 0
        for r in rs:
            if r[col[no]] in (None, ""):
                continue
            base += 1
            c.update(picks(r, no) if multi else [r[col[no]]])
        out = {o: c.get(o, 0) for o in opts[no] if not any(w in o for w in NONE_WORDS)}
        return out, base

    def tops(d, base, k=1):
        best = sorted(d.items(), key=lambda kv: -kv[1])
        hi = best[0][1]
        tied = [o for o, v in best if v == hi][:3] if k == 1 else [o for o, _ in best[:k]]
        return [{"label": o.split(" (")[0], "full": o, "count": d[o], "pct": pct(d[o], base)} for o in tied]

    all4, b4all = share(rows, 4, True)
    all9, b9all = share(rows, 9, True)
    others = [r for r in rows if not any(r[col[2]] in labels for _, labels in SEGMENTS)]
    out = []
    for name, labels in SEGMENTS:
        rs = [r for r in rows if r[col[2]] in labels]
        if name.startswith("어른끼리"):
            rs += others  # 동행 '기타'가 있으면 여기에
        if not rs:
            continue
        g = len(rs)
        ages, _ = share(rs, 1, False)
        age_top = tops(ages, g, k=2)
        young = sum(ages.get(a, 0) for a in ("10대", "20대", "30대"))
        comp, _ = share(rs, 2, False)
        visits, b3 = share(rs, 3, False)
        repeat = visits.get("2~3번째", 0) + visits.get("4번째 이상", 0)
        s4, b4 = share(rs, 4, True)
        s9, b9 = share(rs, 9, True)
        move = s4.get("이동 (렌터카·버스·택시 등)", 0)
        move_all = all4.get("이동 (렌터카·버스·택시 등)", 0)
        nav = s9.get("이동 안내 (교통·길찾기)", 0)
        move_txt = f"이동이 불편했다 {pct(move, b4)}% (전체 {pct(move_all, b4all)}%) · 이동 안내 기능 원함 {pct(nav, b9)}%"
        if 11 in col:  # 이동 수단 문항이 있으면 실제 수단을 보여 줘요
            mv, bm = share(rs, 11, False)
            if bm:
                move_txt = " · ".join(f"{m['label']} {m['pct']}%" for m in tops(mv, bm, k=2)) + \
                    f" (직접 운전 {pct(sum(mv.get(x, 0) for x in MOVE_CAR), bm)}%) · 이동이 불편했다 {pct(move, b4)}%"
        # 전체보다 이 그룹에서 특히 높은 불편·기능 (차이가 가장 큰 것)
        lifts = []
        for no, s, b, a, ab in ((4, s4, b4, all4, b4all), (9, s9, b9, all9, b9all)):
            for o in s:
                d = pct(s[o], b) - pct(a[o], ab)
                lifts.append((d, no, o, pct(s[o], b), pct(a[o], ab)))
        d, lno, lo, lp, la = max(lifts)
        water = sum(any(x in picks(r, 8) for x in ("스노클링", "체험다이빙·스쿠버다이빙")) for r in rs)
        out.append({
            "name": name, "n": g, "pct": pct(g, n),
            "companion": ", ".join(f"{k.split(' (')[0] if len(labels) > 1 else k} {v}명" for k, v in comp.items() if v),
            "age": " · ".join(f"{a['label']} {a['pct']}%" for a in age_top) + f" (10~30대 {pct(young, g)}%)",
            "repeat": pct(repeat, b3),
            "move": move_txt, "has_move": 11 in col,
            "age_top": age_top[0]["label"], "young": pct(young, g),
            "move_pain": pct(move, b4), "nav_want": pct(nav, b9),
            "pain": tops(s4, b4), "want": tops(s9, b9),
            "standout": f"‘{lo.split(' (')[0]}’ {'불편' if lno == 4 else '기능'} {lp}% (전체 {la}%보다 {d}%p 높음)" if d > 0 else "",
            "water": pct(water, g),
        })
    return out


def group_comments(answers):
    groups = {}
    for a in answers:
        theme = next((name for name, kws in THEMES if any(k in a for k in kws)), "기타 의견")
        groups.setdefault(theme, Counter())[a] += 1
    out = [{"name": t, "count": sum(c.values()),
            "items": [{"text": s, "count": k} for s, k in c.most_common()]} for t, c in groups.items()]
    out.sort(key=lambda g: (g["name"] == "기타 의견", -g["count"]))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("xlsx")
    ap.add_argument("form_json")
    ap.add_argument("out_html")
    ap.add_argument("--simulated", action="store_true")
    a = ap.parse_args()

    d = build_data(a.xlsx, a.form_json, a.simulated)
    questions, insights, segments = d["questions"], d["insights"], d["segments"]
    by = {q["no"]: q for q in questions}
    data = json.dumps(d, ensure_ascii=False)
    html = TEMPLATE.replace("/*DATA*/null", data.replace("</", "<\\/"))
    open(a.out_html, "w", encoding="utf-8").write(html)
    print("saved", a.out_html, "responses", d["summary"]["n"])
    for q in questions:
        print(f"Q{q['no']} [{q['chart']}]", " / ".join(q["analysis"]))
    print("themes:", [(t["name"], t["count"]) for t in by[10]["themes"]])
    for i, it in enumerate(insights, 1):
        print(f"인사이트{i} {it['title']} | {it['evidence']}")
    for s in segments:
        print(json.dumps(s, ensure_ascii=False))


def build_data(xlsx, form_json, simulated=False):
    """응답 엑셀 → 리포트 데이터 (report.html·report.xlsx가 함께 써요)"""
    form = json.load(open(form_json, encoding="utf-8"))
    ws = openpyxl.load_workbook(xlsx, read_only=True).worksheets[0]
    width = len(form) + 1
    rows = [tuple(r) + (None,) * (width - len(r)) for r in ws.iter_rows(min_row=2, values_only=True) if r and r[0]]
    stamps = [r[0] for r in rows if isinstance(r[0], datetime)]
    n = len(rows)

    questions = []
    for i, f in enumerate(form, start=1):
        no, text = short(f["title"])
        col = [r[i] for r in rows]
        q = {"no": no, "disp": int(f["title"].split(".")[0]), "text": text, "chart": CHART[no],
             "kind": {2: "single", 4: "multi", 1: "text"}[f["type"]]}
        if q["kind"] == "text":
            q["answers"] = [str(c).strip() for c in col if c and str(c).strip()]
            q["base"] = n
            q["themes"] = group_comments(q["answers"])
        else:
            opts = list(f["options"])
            counts, etcs, answered, picks, water = Counter(), [], 0, 0, 0
            for c in col:
                if c in (None, ""):
                    continue
                answered += 1
                if q["kind"] == "single":
                    key = c if c in opts else "기타"
                    counts[key] += 1
                    if key == "기타":
                        etcs.append(str(c))
                else:
                    picked, etc = parse_multi(c, opts)
                    counts.update(picked)
                    etcs += etc
                    picks += len(picked)
                    water += any(x in picked for x in ("스노클링", "체험다이빙·스쿠버다이빙"))
            if f["has_other"]:
                opts.append("기타")
            bars = [{"label": o, "count": counts.get(o, 0),
                     "none": q["kind"] == "multi" and any(w in o for w in NONE_WORDS)} for o in opts]
            if q["chart"] == "rank":
                bars.sort(key=lambda b: (b["none"] or b["label"] == "기타", -b["count"]))
            q.update(base=answered, bars=bars, etc=etcs, skipped=n - answered, picks=picks, water=water)
        questions.append(q)

    for q in questions:
        q["analysis"] = analyze(q, questions, n)

    by = {q["no"]: q for q in questions}
    insights = build_insights(rows, form, by)
    segments = build_segments(rows, form)
    for q in questions:
        q.pop("water", None)

    def cnt(no, labels):
        return sum(b["count"] for b in by[no]["bars"] if b["label"] in labels)

    changed = cnt(5, ("여러 번 있었어요", "한 번 있었어요"))
    hard = cnt(6, tuple(SCALE6["neg"]))
    sea = by[8]["base"] - cnt(8, ("해 보고 싶은 바다 활동은 없어요",))
    summary = {
        "n": n,
        "period": [min(stamps).strftime("%Y-%m-%d %H:%M"), max(stamps).strftime("%Y-%m-%d %H:%M")] if stamps else None,
        "tiles": [
            {"label": "날씨 때문에 계획을 바꾼 적 있음", "value": f"{pct(changed, by[5]['base'])}%", "sub": f"{changed}명 / {by[5]['base']}명"},
            {"label": "대신 할 거리 찾기가 어려웠음", "value": f"{pct(hard, by[6]['base'])}%", "sub": f"계획을 바꾼 {by[6]['base']}명 중 {hard}명"},
            {"label": "해 보고 싶은 바다 활동 있음", "value": f"{pct(sea, by[8]['base'])}%", "sub": f"{sea}명 / {by[8]['base']}명"},
        ],
        "simulated": simulated,
        "source": xlsx.replace("\\", "/").split("/")[-1],
        "built": datetime.now().strftime("%Y-%m-%d %H:%M"),
    }
    return {"summary": summary, "questions": questions, "scale6": SCALE6, "insights": insights, "segments": segments}


TEMPLATE = r"""<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>제주 여행 경험 조사 결과 리포트</title>
<style>
  :root{
    color-scheme:light;
    --page:#F3F8F9; --surface:#FFFFFF; --ink:#1F2A30; --ink-2:#5E6E76; --line:#E3ECEE; --grid:#E7E7E7; --axis:#C2C2C2;
    --series:#0E6E8C; --muted:#B4C1C6; --accent:#E5730A;
    --warn-bg:#FFF4D6; --warn-ink:#6B4A00; --warn-line:#F1D48A;
    --c1:#257de0; --c2:#f47230; --c3:#00b894; --c4:#f2a600; --c5:#ee7fac; --c6:#008a17;
    --neg2:#c93536; --neg1:#ee8a8a; --mid:#d9d9d9; --pos1:#84b9f3; --pos2:#1b64be;
    --on-dark:#FFFFFF; --on-light:#0B0B0B;
  }
  @media (prefers-color-scheme:dark){
    :root{
      color-scheme:dark;
      --page:#0F1214; --surface:#16191B; --ink:#E8EEF0; --ink-2:#9AA8AE; --line:#262C30; --grid:#303030; --axis:#474747;
      --series:#3FB4C6; --muted:#4A5559; --accent:#FFA24C;
      --warn-bg:#2B2410; --warn-ink:#F3D58A; --warn-line:#5A4A1C;
      --c1:#338ced; --c2:#e76624; --c3:#00a888; --c4:#d28e05; --c5:#e24d8b; --c6:#0aac23;
      --neg2:#f07c7c; --neg1:#a83536; --mid:#383838; --pos1:#1d5fb3; --pos2:#6aabf1;
    }
  }
  *{box-sizing:border-box; margin:0; padding:0}
  body{font-family:system-ui,-apple-system,"Segoe UI","Malgun Gothic","Apple SD Gothic Neo",sans-serif; background:var(--page); color:var(--ink); line-height:1.55; word-break:keep-all}
  .wrap{max-width:860px; margin:0 auto; padding:28px 18px 60px}
  header .eyebrow{font-size:13px; font-weight:700; color:var(--accent)}
  header h1{font-size:28px; line-height:1.3; margin:6px 0 8px; letter-spacing:-.5px}
  header .meta{font-size:14px; color:var(--ink-2)}
  .banner{margin:18px 0 0; padding:14px 16px; border-radius:14px; background:var(--warn-bg); border:1px solid var(--warn-line); color:var(--warn-ink); font-size:14.5px; display:flex; gap:10px}
  .banner b{display:block; font-size:15px; margin-bottom:2px}
  .card{background:var(--surface); border:1px solid var(--line); border-radius:18px; padding:20px; margin-top:16px}
  .hero{display:grid; grid-template-columns:1fr; gap:16px; margin-top:18px}
  @media (min-width:640px){ .hero{grid-template-columns:1.1fr 2fr} }
  .hero .card{margin-top:0}
  .hero-num .label{font-size:14px; color:var(--ink-2)}
  .hero-num .value{font-size:56px; font-weight:700; line-height:1.1; margin-top:4px}
  .hero-num .value small{font-size:20px; font-weight:600; margin-left:4px}
  .tiles{display:grid; grid-template-columns:1fr; gap:10px}
  @media (min-width:520px){ .tiles{grid-template-columns:repeat(3,1fr)} }
  .tile{padding:14px; border-radius:14px; background:var(--page); border:1px solid var(--line)}
  .tile .label{font-size:13px; color:var(--ink-2); min-height:2.6em}
  .tile .value{font-size:28px; font-weight:700; margin-top:4px}
  .tile .sub{font-size:12.5px; color:var(--ink-2)}
  .sec-title{margin:34px 0 4px; font-size:13px; font-weight:700; color:var(--ink-2); letter-spacing:.04em}
  .q h3{font-size:17px; line-height:1.45; letter-spacing:-.2px}
  .q h3 .no{color:var(--series); margin-right:6px}
  .q .base{font-size:13px; color:var(--ink-2); margin:4px 0 16px}
  .chart-kind{display:inline-block; font-size:11.5px; font-weight:700; color:var(--ink-2); border:1px solid var(--line); border-radius:99px; padding:1px 8px; margin-left:6px; vertical-align:2px}

  /* 분석 문장 */
  .analysis{margin-top:16px; padding:12px 14px 12px 16px; border-radius:12px; background:var(--page); border-left:3px solid var(--accent); font-size:14.5px}
  .analysis b{display:block; font-size:12.5px; color:var(--ink-2); margin-bottom:4px}
  .analysis p + p{margin-top:4px}

  /* 공통: 마우스·키보드로 값 보기 */
  .hit{cursor:default; outline:none}
  .hit:focus-visible{outline:2px solid var(--series); outline-offset:2px; border-radius:4px}

  /* 세로 막대 */
  .cols{position:relative; height:200px; display:grid; grid-auto-flow:column; grid-auto-columns:1fr; align-items:end; border-bottom:1px solid var(--axis); padding-top:22px}
  .cols .grid{position:absolute; left:0; right:0; border-top:1px solid var(--grid); pointer-events:none}
  .col{position:relative; height:100%; display:flex; flex-direction:column; justify-content:flex-end; align-items:center}
  .col .cap{font-size:13px; font-weight:700; font-variant-numeric:tabular-nums; margin-bottom:4px}
  .col .bar{width:24px; background:var(--series); border-radius:4px 4px 0 0}
  .col-labels{display:grid; grid-auto-flow:column; grid-auto-columns:1fr; margin-top:6px}
  .col-labels span{font-size:12.5px; color:var(--ink-2); text-align:center}

  /* 분할 막대 */
  .seg{display:flex; gap:2px; height:28px}
  .seg .part{position:relative; height:100%; border-radius:4px; display:flex; align-items:center; padding-left:6px; font-size:12.5px; font-weight:700; white-space:nowrap; overflow:visible}
  .seg .part span{pointer-events:none}
  .legend{display:flex; flex-wrap:wrap; gap:6px 14px; margin-top:12px; font-size:13px; color:var(--ink-2)}
  .legend i{display:inline-block; width:10px; height:10px; border-radius:3px; margin-right:5px; vertical-align:-1px}

  /* 가운데 기준 막대 */
  .div-wrap{position:relative; margin-top:8px}
  .div-axis{display:flex; justify-content:space-between; font-size:12.5px; color:var(--ink-2); margin-bottom:6px}
  .div{position:relative; height:28px}
  .div .part{position:absolute; top:0; bottom:0; border-radius:4px; display:flex; align-items:center; justify-content:center; font-size:12.5px; font-weight:700}
  .div .center{position:absolute; top:-6px; bottom:-6px; width:1.5px; background:var(--ink-2); left:50%}
  .div-sum{display:flex; justify-content:space-between; font-size:13.5px; margin-top:10px}
  .div-sum b{font-size:18px}

  /* 순위 가로 막대 */
  .rank{display:flex; flex-direction:column; gap:12px}
  .rank .row .name{font-size:14px; display:flex; justify-content:space-between; gap:12px}
  .rank .row .val{font-variant-numeric:tabular-nums; font-weight:700; white-space:nowrap}
  .rank .row .val span{font-weight:400; color:var(--ink-2); margin-left:4px}
  .rank .track{position:relative; height:14px; margin-top:5px}
  .rank .fill{position:absolute; left:0; top:0; bottom:0; background:var(--series); border-radius:0 4px 4px 0}
  .rank .row.muted .fill{background:var(--muted)}
  .rank .track::before{content:""; position:absolute; left:0; top:-3px; bottom:-3px; border-left:1px solid var(--axis)}

  /* 주관식 묶음 */
  .theme{margin-top:14px}
  .theme:first-child{margin-top:0}
  .theme .comments{list-style:none; margin:8px 0 0 0}
  .theme .comments li{padding:9px 12px; border-radius:10px; background:var(--page); border:1px solid var(--line); margin-top:6px; font-size:14px}
  .cnt{display:inline-block; margin-left:6px; font-size:12px; font-weight:700; color:var(--ink-2); background:var(--surface); border:1px solid var(--line); border-radius:99px; padding:1px 8px; white-space:nowrap}

  /* 인사이트 */
  .insights ol{list-style:none}
  .insights li{display:flex; gap:14px; padding:16px 0; border-top:1px solid var(--line)}
  .insights li:first-child{border-top:0; padding-top:4px}
  .insights li:last-child{padding-bottom:0}
  .ins-no{flex:none; width:30px; height:30px; border-radius:50%; background:var(--series); color:var(--surface); font-weight:700; display:flex; align-items:center; justify-content:center; font-size:15px}
  .insights h3{font-size:16.5px; line-height:1.4; margin:3px 0 8px}
  .ins-row{font-size:14px; color:var(--ink); display:flex; gap:8px; align-items:baseline}
  .ins-row + .ins-row{margin-top:6px}
  @media (max-width:480px){ .ins-row{flex-direction:column; align-items:flex-start; gap:3px} .insights li{gap:10px} }
  .tag{flex:none; font-size:11.5px; font-weight:700; color:var(--ink-2); border:1px solid var(--line); background:var(--page); border-radius:6px; padding:1px 7px}
  .tag.app{color:var(--ink); border-color:var(--accent); background:transparent}
  .ins-note{font-size:13px; color:var(--warn-ink); background:var(--warn-bg); border:1px solid var(--warn-line); border-radius:10px; padding:8px 12px; margin-bottom:10px}

  /* 응답자 그룹 */
  .seg-intro{font-size:14px; margin-bottom:14px}
  .seg-grid{display:grid; grid-template-columns:1fr; gap:12px; margin-top:18px}
  @media (min-width:640px){ .seg-grid{grid-template-columns:1fr 1fr} }
  .seg-card{border:1px solid var(--line); border-radius:14px; padding:16px; background:var(--page)}
  .seg-card h3{font-size:16px; display:flex; align-items:center; gap:8px}
  .seg-card h3 i{flex:none; width:12px; height:12px; border-radius:3px}
  .seg-size{font-size:13.5px; color:var(--ink-2); margin:2px 0 10px 20px}
  .seg-size b{font-size:22px; color:var(--ink); margin-right:2px}
  .seg-card dl{display:grid; grid-template-columns:auto 1fr; gap:6px 12px; font-size:13.5px}
  .seg-card dt{color:var(--ink-2); white-space:nowrap}
  .seg-card dt.key, .seg-card dd.key{font-weight:700; color:var(--ink)}
  .seg-card dd.key{border-top:1px dashed var(--line)}
  .seg-card dt.key{border-top:1px dashed var(--line)}
  .muted-num{font-weight:400; color:var(--ink-2); white-space:nowrap}
  .seg-foot{font-size:12.5px; color:var(--ink-2); margin-top:14px; line-height:1.7}

  details{margin-top:12px; font-size:13.5px}
  summary{cursor:pointer; color:var(--ink-2); width:max-content}
  table{width:100%; border-collapse:collapse; margin-top:8px; font-variant-numeric:tabular-nums}
  th,td{padding:7px 8px; border-bottom:1px solid var(--line); text-align:left}
  th:not(:first-child), td:not(:first-child){text-align:right; white-space:nowrap}
  th{font-weight:600; color:var(--ink-2)}
  .etc{font-size:13px; color:var(--ink-2); margin-top:8px}

  .tip{position:fixed; z-index:9; pointer-events:none; background:var(--ink); color:var(--surface); font-size:13px; line-height:1.45; padding:8px 11px; border-radius:10px; box-shadow:0 6px 18px rgba(0,0,0,.18); opacity:0; transition:opacity .12s; max-width:260px}
  .tip.show{opacity:1}
  .tip b{display:block}
  footer{margin-top:36px; font-size:12.5px; color:var(--ink-2); line-height:1.7}
  /* PDF로 저장 버튼 */
  .head-row{display:flex; justify-content:space-between; align-items:center; gap:12px}
  .pdf-btn{flex:none; display:inline-flex; align-items:center; gap:6px; font:inherit; font-size:14px; font-weight:700; color:#fff; background:var(--series); border:0; border-radius:99px; padding:9px 16px; cursor:pointer; box-shadow:0 4px 12px rgba(14,110,140,.25)}
  .pdf-btn:hover{filter:brightness(1.08)}
  .pdf-btn:focus-visible{outline:2px solid var(--ink); outline-offset:2px}
  @media (prefers-color-scheme:dark){ .pdf-btn{color:#0F1214} }
  .head-row{flex-wrap:wrap}
  .dl-group{display:flex; flex-wrap:wrap; gap:8px}
  a.pdf-btn{text-decoration:none}
  .pdf-btn.ghost{background:var(--surface); color:var(--series); box-shadow:none; border:1.5px solid var(--series); padding:7.5px 14px}
  @media (prefers-color-scheme:dark){ .pdf-btn.ghost{color:var(--series)} }

  /* ── 인쇄·PDF (A4) ── */
  @page{size:A4 portrait; margin:12mm 11mm}
  @media print{
    :root{
      color-scheme:light;
      --page:#FFFFFF; --surface:#FFFFFF; --ink:#1F2A30; --ink-2:#5E6E76; --line:#DCE6E8; --grid:#E7E7E7; --axis:#C2C2C2;
      --series:#0E6E8C; --muted:#B4C1C6; --accent:#E5730A;
      --warn-bg:#FFF4D6; --warn-ink:#6B4A00; --warn-line:#F1D48A;
      --c1:#257de0; --c2:#f47230; --c3:#00b894; --c4:#f2a600; --c5:#ee7fac; --c6:#008a17;
      --neg2:#c93536; --neg1:#ee8a8a; --mid:#d9d9d9; --pos1:#84b9f3; --pos2:#1b64be;
    }
    html, body{background:#fff}
    *{-webkit-print-color-adjust:exact; print-color-adjust:exact}   /* 막대 색이 빠지지 않게 */
    .no-print, .tip, details{display:none !important}
    .wrap{max-width:none; padding:0}
    .card{box-shadow:none; margin-top:10px; padding:14px 16px}
    /* 그래프가 페이지 중간에 잘리지 않게: 카드·그룹·인사이트 단위로 묶기 */
    .card, .tile, .seg-card, .insights li, .theme, .analysis, .cols, .seg, .div-wrap, .rank .row, .banner{break-inside:avoid; page-break-inside:avoid}
    .card.long{break-inside:auto; page-break-inside:auto}   /* 한 페이지보다 긴 주관식 카드는 주제 단위로 나눠요 */
    .sec-title, .q h3, .q .base{break-after:avoid; page-break-after:avoid}
    .q h3{break-inside:avoid}
    .sec-title.before-long{break-before:page; page-break-before:always}   /* 긴 주관식은 새 페이지에서 시작 (제목만 남지 않게) */
    .sec-title{margin-top:18px}
    .hero{grid-template-columns:1fr 2fr}
    .tiles{grid-template-columns:repeat(3,1fr)}
    .seg-grid{grid-template-columns:1fr 1fr}
    footer{margin-top:16px}
  }
</style>
</head>
<body>
<div class="wrap" id="app"></div>
<div class="tip" id="tip" role="tooltip"></div>
<script>
const DATA = /*DATA*/null;
const S = DATA.summary, Q = DATA.questions, SC = DATA.scale6;
const esc = s => String(s).replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const pct = (c, b) => b ? Math.round(c * 100 / b) : 0;
const SECTIONS = {1:'Ⅰ. 기본 정보', 3:'Ⅱ. 여행 경험', 10:'Ⅲ. 자유 의견'};
const KIND = {column:'세로 막대', segment:'분할 막대', diverging:'가운데 기준 막대', rank:'순위 막대', themes:'주제별 묶음'};
const CAT = ['--c1','--c2','--c3','--c4','--c5','--c6'];
const DARK_TEXT_ON = new Set(['--c4']);      // 노랑 위 글자는 검정
const hit = (label, count, base, extra = '') =>
  `class="hit" tabindex="0" data-tip="${esc(label)}" data-count="${count}" data-pct="${pct(count, base)}" data-base="${base}" data-extra="${esc(extra)}" aria-label="${esc(label)}: ${count}명, ${pct(count, base)}%"`;
const table = (rows, base) => `<details><summary>표로 보기</summary><table><thead><tr><th>보기</th><th>응답 수</th><th>비율</th></tr></thead><tbody>
  ${rows.map(r => `<tr><td>${esc(r.label)}</td><td>${r.count}</td><td>${pct(r.count, base)}%</td></tr>`).join('')}</tbody></table></details>`;

function column(q){
  const max = Math.max(...q.bars.map(b => b.count), 1);
  const top = Math.ceil(max / 5) * 5;
  const grids = [0.5, 1].map(f => `<div class="grid" style="bottom:${f * (100 - 12)}%"></div>`).join('');
  return `<div class="cols">${grids}${q.bars.map(b => `
      <div class="col"><div class="cap">${pct(b.count, q.base)}%</div>
        <div class="bar" ${hit(b.label, b.count, q.base)} style="height:${b.count / top * 88}%"></div></div>`).join('')}</div>
    <div class="col-labels">${q.bars.map(b => `<span>${esc(b.label)}</span>`).join('')}</div>`;
}

function segment(q){
  const parts = q.bars.filter(b => b.count > 0);
  return `<div class="seg" role="img" aria-label="${esc(q.text)}">${parts.map(b => {
      const i = q.bars.indexOf(b), v = CAT[i % CAT.length];
      return `<div class="part" ${hit(b.label, b.count, q.base)} data-pctlabel="${pct(b.count, q.base)}%"
        style="flex:${b.count} 1 0; background:var(${v}); color:var(${DARK_TEXT_ON.has(v) ? '--on-light' : '--on-dark'})"><span></span></div>`;
    }).join('')}</div>
    <div class="legend">${q.bars.map((b, i) => `<span><i style="background:var(${CAT[i % CAT.length]})"></i>${esc(b.label)} ${b.count}명</span>`).join('')}</div>`;
}

function diverging(q){
  const by = Object.fromEntries(q.bars.map(b => [b.label, b.count]));
  const neg = SC.neg.map(l => by[l] || 0), pos = SC.pos.map(l => by[l] || 0), mid = by[SC.mid] || 0;
  const valid = neg[0] + neg[1] + mid + pos[0] + pos[1];
  // 가운데(50%)를 기준으로: 보통은 반씩 양쪽에, 어려움은 왼쪽, 쉬움은 오른쪽
  const W = c => valid ? c * 100 / valid / 2 : 0;   // 가운데 기준이라 한쪽 절반 폭이 100%
  const parts = [];
  // 왼쪽(음): 보통 왼쪽 절반 → 어려웠어요 → 매우 어려웠어요
  const L = [['보통이었어요', mid / 2, '--mid'], [SC.neg[1], neg[1], '--neg1'], [SC.neg[0], neg[0], '--neg2']];
  const R = [['보통이었어요', mid / 2, '--mid'], [SC.pos[0], pos[0], '--pos1'], [SC.pos[1], pos[1], '--pos2']];
  let cur = 50;
  L.forEach(([l, c, v]) => { const w = W(c); cur -= w; if (c) parts.push({l, c: l === '보통이었어요' ? mid : c, left: cur, w, v, half: l === '보통이었어요'}); });
  cur = 50;
  R.forEach(([l, c, v]) => { const w = W(c); if (c) parts.push({l, c: l === '보통이었어요' ? mid : c, left: cur, w, v, half: l === '보통이었어요'}); cur += w; });
  const negSum = neg[0] + neg[1], posSum = pos[0] + pos[1];
  const legendOrder = [[SC.neg[0], '--neg2'], [SC.neg[1], '--neg1'], [SC.mid, '--mid'], [SC.pos[0], '--pos1'], [SC.pos[1], '--pos2']];
  return `<div class="div-wrap">
      <div class="div-axis"><span>← 어려웠어요</span><span>쉬웠어요 →</span></div>
      <div class="div">${parts.map(p => `<div class="part" ${hit(p.l, p.c, valid, p.half ? '보통 응답은 가운데를 기준으로 반씩 나눠 그렸어요' : '')}
          data-pctlabel="${p.half ? '' : pct(p.c, valid) + '%'}"
          style="left:calc(${p.left}% + 1px); width:calc(${p.w}% - 2px); background:var(${p.v}); color:var(${p.v === '--neg2' || p.v === '--pos2' ? '--on-dark' : '--on-light'})"><span></span></div>`).join('')}
        <div class="center" aria-hidden="true"></div></div>
      <div class="div-sum"><span>어려웠어요 <b>${pct(negSum, valid)}%</b></span><span>보통 ${pct(mid, valid)}%</span><span>쉬웠어요 <b>${pct(posSum, valid)}%</b></span></div>
    </div>
    <div class="legend">${legendOrder.map(([l, v]) => `<span><i style="background:var(${v})"></i>${esc(l)} ${by[l] || 0}명</span>`).join('')}</div>`;
}

function rank(q){
  return `<div class="rank">${q.bars.map(b => `
    <div class="row${b.none || b.label === '기타' ? ' muted' : ''}" ${hit(b.label, b.count, q.base)}>
      <div class="name"><span>${esc(b.label)}</span><span class="val">${pct(b.count, q.base)}%<span>${b.count}명</span></span></div>
      <div class="track"><div class="fill" style="width:${b.count / q.base * 100}%"></div></div>
    </div>`).join('')}</div>`;
}

function themes(q){
  const max = Math.max(...q.themes.map(t => t.count), 1);
  return `<div class="rank">${q.themes.map(t => `
    <div class="theme">
      <div class="row${t.name === '기타 의견' ? ' muted' : ''}" ${hit(t.name, t.count, q.answers.length, '의견을 남긴 사람 기준')}>
        <div class="name"><span><b>${esc(t.name)}</b></span><span class="val">${t.count}명</span></div>
        <div class="track"><div class="fill" style="width:${t.count / q.answers.length * 100}%"></div></div>
      </div>
      <ul class="comments">${t.items.map(i => `<li>${esc(i.text)}${i.count > 1 ? `<span class="cnt">${i.count}명</span>` : ''}</li>`).join('')}</ul>
    </div>`).join('')}</div>`;
}

const DL_ICON = '<svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M12 3v12"/><path d="m7 10 5 5 5-5"/><path d="M5 21h14"/></svg>';
let html = `
<header>
  <div class="head-row">
    <div class="eyebrow">제주 여행 경험 조사 · 결과 리포트</div>
    <div class="dl-group no-print" role="group" aria-label="리포트 받기">
      <a class="pdf-btn ghost" href="report.docx" download="제주여행설문_보고서.docx" aria-label="보고서를 Word 파일로 받기">${DL_ICON}Word로 받기</a>
      <a class="pdf-btn ghost" href="report.xlsx" download="제주여행설문_집계.xlsx" aria-label="문항별 집계를 Excel 파일로 받기">${DL_ICON}Excel로 받기</a>
      <button type="button" class="pdf-btn" id="pdfBtn" aria-label="리포트를 A4 PDF로 저장">${DL_ICON}PDF로 저장</button>
    </div>
  </div>
  <h1>${S.simulated ? `테스트 응답 ${S.n}건` : `여행자 ${S.n}명의 응답`}을 정리했어요</h1>
  <div class="meta">${S.period ? `수집 ${esc(S.period[0])} ~ ${esc(S.period[1])}` : ''} · 원본 ${esc(S.source)}</div>
  ${S.simulated ? `<div class="banner" role="note"><div>⚠️</div><div><b>테스트용 가상 응답이에요</b>실제 여행자가 아니라 스크립트가 무작위로 만든 응답 ${S.n}건이에요. 리포트 구성을 확인하기 위한 데이터라서, 아래 숫자와 분석을 근거로 결론을 내리면 안 돼요.</div></div>` : ''}
</header>
<div class="hero">
  <div class="card hero-num"><div class="label">총 응답</div><div class="value">${S.n}<small>명</small></div></div>
  <div class="card"><div class="tiles">${S.tiles.map(t => `
    <div class="tile"><div class="label">${esc(t.label)}</div><div class="value">${esc(t.value)}</div><div class="sub">${esc(t.sub)}</div></div>`).join('')}</div></div>
</div>
<div class="sec-title">핵심 인사이트 ${DATA.insights.length}가지</div>
<section class="card insights long" id="insights" aria-label="핵심 인사이트">
  ${S.simulated ? `<p class="ins-note">가상 응답으로 계산한 예시예요. 실제 응답을 받으면 같은 방법으로 다시 계산해 확인해야 해요.</p>` : ''}
  <ol>${DATA.insights.map((it, i) => `
    <li><div class="ins-no">${i + 1}</div><div>
      <h3>${esc(it.title)}</h3>
      <p class="ins-row"><span class="tag">근거</span>${esc(it.evidence)}</p>
      <p class="ins-row"><span class="tag app">앱 반영</span>${esc(it.action)}</p>
    </div></li>`).join('')}</ol>
</section>`;

const SEG = DATA.segments || [];
if (SEG.length){
  const list = xs => xs.map(x => `‘${esc(x.label)}’`).join(', ') + ` <span class="muted-num">${xs.length > 1 ? '각 ' : ''}${xs[0].pct}% · ${xs[0].count}명</span>`;
  html += `<div class="sec-title">응답자 그룹 ${SEG.length}개</div>
  <section class="card segs long" id="segments" aria-label="응답자 그룹">
    <p class="seg-intro">불편과 원하는 기능이 가장 크게 갈리는 <b>동행</b>을 기준으로 응답자를 묶었어요. 수가 적은 ‘가족(아이 없이)’과 ‘단체·모임’은 한 그룹으로 합쳤어요.</p>
    <div class="seg" role="img" aria-label="그룹별 비율">${SEG.map((g, i) => `<div class="part" ${hit(g.name, g.n, S.n)} data-pctlabel="${g.pct}%"
        style="flex:${g.n} 1 0; background:var(${CAT[i]}); color:var(${DARK_TEXT_ON.has(CAT[i]) ? '--on-light' : '--on-dark'})"><span></span></div>`).join('')}</div>
    <div class="legend">${SEG.map((g, i) => `<span><i style="background:var(${CAT[i]})"></i>${esc(g.name)} ${g.n}명</span>`).join('')}</div>
    <div class="seg-grid">${SEG.map((g, i) => `
      <article class="seg-card">
        <h3><i style="background:var(${CAT[i]})"></i>${esc(g.name)}</h3>
        <div class="seg-size"><b>${g.pct}%</b> ${g.n}명</div>
        <dl>
          <dt>동행</dt><dd>${esc(g.companion)}</dd>
          <dt>연령</dt><dd>${esc(g.age)}</dd>
          <dt>이동</dt><dd>${esc(g.move)}</dd>
          <dt>재방문</dt><dd>2번째 이상 ${g.repeat}% · 물속 활동 관심 ${g.water}%</dd>
          <dt class="key">가장 큰 불편</dt><dd class="key">${list(g.pain)}</dd>
          <dt class="key">가장 원하는 기능</dt><dd class="key">${list(g.want)}</dd>
          ${g.standout ? `<dt>눈에 띄는 점</dt><dd>${esc(g.standout)}</dd>` : ''}
        </dl>
      </article>`).join('')}</div>
    <p class="seg-foot">${SEG[0].has_move ? '※ 이동은 가장 많이 이용하는 이동 수단 상위 2개와, 렌터카·자가용으로 직접 운전하는 비율이에요.'
      : '※ 이 응답 파일은 ‘이동 수단’ 문항을 추가하기 전에 받은 거라, 이동은 ‘이동이 불편했다’와 ‘이동 안내 기능을 원한다’ 비율로 대신 보여 줘요. 이동 수단 문항이 들어간 응답을 받으면 실제 수단이 표시돼요.'}<br>
    ※ 그룹마다 ${Math.min(...SEG.map(g => g.n))}~${Math.max(...SEG.map(g => g.n))}명이라 1~2명 차이로도 비율이 크게 바뀌어요. 경향을 보는 용도로만 써 주세요.</p>
  </section>`;
}

Q.forEach(q => {
  if (SECTIONS[q.no]) html += `<div class="sec-title${q.chart === 'themes' ? ' before-long' : ''}">${SECTIONS[q.no]}</div>`;
  const multi = q.kind === 'multi';
  let base = q.chart === 'themes'
    ? `응답 ${q.answers.length}명 / 전체 ${q.base}명 (선택 문항) · 비슷한 의견끼리 묶어 많은 순으로 보여 줘요`
    : `응답 ${q.base}명${multi ? ' · 복수 선택이라 합계가 100%를 넘을 수 있어요' : ''}${q.skipped ? ` · ${q.skipped}명은 이 문항을 건너뛰었어요` : ''}`;
  const body = {column, segment, diverging, rank, themes}[q.chart](q);
  html += `<section class="card q${q.chart === 'themes' ? ' long' : ''}" aria-labelledby="q${q.no}">
    <h3 id="q${q.no}"><span class="no">Q${q.disp}</span>${esc(q.text)}<span class="chart-kind">${KIND[q.chart]}</span></h3>
    <div class="base">${base}</div>
    ${body}
    ${q.etc && q.etc.length ? `<div class="etc">기타 응답: ${q.etc.map(esc).join(' · ')}</div>` : ''}
    <div class="analysis"><b>분석</b>${q.analysis.map(l => `<p>${esc(l)}</p>`).join('')}</div>
    ${q.bars ? table(q.bars, q.base) : table(q.themes.map(t => ({label: t.name, count: t.count})), q.answers.length)}
  </section>`;
});
html += `<footer>
  비율은 각 문항에 응답한 사람 수를 기준으로 계산했어요. 순위 막대는 막대 칸 전체가 100%예요.<br>
  분석 문장은 응답 데이터로 자동 계산한 결과예요. 주관식은 미리 정한 키워드로 주제를 묶었어요.<br>
  데이터: ${esc(S.source)} · 리포트 생성 ${esc(S.built)}
</footer>`;
document.getElementById('app').innerHTML = html;

/* 분할 막대: 칸 안에 비율이 들어갈 때만 표시 (모자라면 툴팁·표로) */
function fitLabels(){
  document.querySelectorAll('[data-pctlabel]').forEach(el => {
    const s = el.querySelector('span'); s.textContent = el.dataset.pctlabel;
    if (!el.dataset.pctlabel || s.scrollWidth + 12 > el.clientWidth) s.textContent = '';
  });
}
fitLabels(); addEventListener('resize', fitLabels);

/* PDF로 저장: 인쇄 화면을 열어요 (대상에서 'PDF로 저장' 선택). 용지는 @page에서 A4로 지정 */
document.getElementById('pdfBtn').addEventListener('click', () => { hide(); window.print(); });
addEventListener('beforeprint', () => { hide(); fitLabels(); });
addEventListener('afterprint', fitLabels);

/* 툴팁 (마우스·키보드·터치) */
const tip = document.getElementById('tip');
function show(el, x, y){
  const d = el.dataset;
  tip.innerHTML = `<b>${esc(d.tip)}</b>${d.count}명 · ${d.pct}%<br>${d.base}명 기준${d.extra ? '<br>' + esc(d.extra) : ''}`;
  tip.classList.add('show');
  const r = tip.getBoundingClientRect();
  tip.style.left = Math.min(Math.max(8, x + 12), innerWidth - r.width - 8) + 'px';
  let top = y - r.height - 12; if (top < 8) top = y + 16; tip.style.top = top + 'px';
}
const hide = () => tip.classList.remove('show');
document.querySelectorAll('.hit').forEach(el => {
  el.addEventListener('mousemove', e => show(el, e.clientX, e.clientY));
  el.addEventListener('mouseleave', hide);
  el.addEventListener('focus', () => { const r = el.getBoundingClientRect(); show(el, r.left + 20, r.top); });
  el.addEventListener('blur', hide);
  el.addEventListener('click', e => show(el, e.clientX, e.clientY));
});
addEventListener('scroll', hide, {passive:true});
</script>
</body>
</html>
"""

if __name__ == "__main__":
    main()
