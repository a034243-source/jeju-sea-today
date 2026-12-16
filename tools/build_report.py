"""구글 폼 응답 엑셀(.xlsx)을 읽어 웹 리포트(report.html)를 만들어요.

사용법:
  python build_report.py <응답.xlsx> <form_structure.json> <report.html> [--simulated]

--simulated : 테스트용 가상 응답일 때 리포트 맨 위에 경고 배너를 달아요.
"""
import argparse
import json
from collections import Counter
from datetime import datetime

import openpyxl

NONE_WORDS = ("없었어요", "없어요")   # '없음' 보기 판별


def short(title):
    """'4. 여행 중 ...' → 번호와 본문 분리"""
    no, _, rest = title.partition(". ")
    return int(no), rest


def parse_multi(cell, options):
    """체크박스 셀 → 보기 목록 (모르는 값은 '기타'로)"""
    if not cell:
        return [], []
    picked, etc = [], []
    rest = str(cell)
    for opt in sorted(options, key=len, reverse=True):   # 긴 보기부터 찾아 지우기
        if opt in rest:
            picked.append(opt)
            rest = rest.replace(opt, "")
    leftover = [x.strip() for x in rest.split(",") if x.strip()]
    if leftover:
        picked.append("기타")
        etc += leftover
    return picked, etc


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("xlsx")
    ap.add_argument("form_json")
    ap.add_argument("out_html")
    ap.add_argument("--simulated", action="store_true")
    a = ap.parse_args()

    form = json.load(open(a.form_json, encoding="utf-8"))
    ws = openpyxl.load_workbook(a.xlsx, read_only=True).worksheets[0]
    width = len(form) + 1   # 타임스탬프 + 문항 수 (끝의 빈칸이 잘려 나오는 줄 맞추기)
    rows = [tuple(r) + (None,) * (width - len(r)) for r in ws.iter_rows(min_row=2, values_only=True) if r and r[0]]
    stamps = [r[0] for r in rows if isinstance(r[0], datetime)]
    n = len(rows)

    questions = []
    for i, q in enumerate(form, start=1):
        no, text = short(q["title"])
        col = [r[i] for r in rows]
        item = {"no": no, "text": text, "kind": {2: "single", 4: "multi", 1: "text"}[q["type"]]}
        if item["kind"] == "text":
            item["answers"] = [str(c).strip() for c in col if c and str(c).strip()]
            item["base"] = n
        else:
            opts = list(q["options"])
            counts, etcs = Counter(), []
            answered = 0
            for c in col:
                if c in (None, ""):
                    continue
                answered += 1
                if item["kind"] == "single":
                    if c in opts:
                        counts[c] += 1
                    else:
                        counts["기타"] += 1
                        etcs.append(str(c))
                else:
                    picked, etc = parse_multi(c, opts)
                    counts.update(picked)
                    etcs += etc
            if q["has_other"]:
                opts.append("기타")
            bars = [{"label": o, "count": counts.get(o, 0),
                     "none": item["kind"] == "multi" and any(w in o for w in NONE_WORDS)} for o in opts]
            if item["kind"] == "multi":   # 복수 선택: 많은 순, '기타'·'없음'은 맨 아래
                bars.sort(key=lambda b: (b["none"] or b["label"] == "기타", -b["count"]))
            item.update(base=answered, bars=bars, etc=etcs, skipped=n - answered)
        questions.append(item)

    q = {x["no"]: x for x in questions}

    def pct(count, base):
        return round(count * 100 / base) if base else 0

    def cnt(no, labels):
        return sum(b["count"] for b in q[no]["bars"] if b["label"] in labels)

    changed = cnt(5, ("여러 번 있었어요", "한 번 있었어요"))
    hard = cnt(6, ("매우 어려웠어요", "어려웠어요"))
    sea = q[8]["base"] - cnt(8, ("해 보고 싶은 바다 활동은 없어요",))
    def top(no):
        """가장 많이 고른 보기 (공동 1위면 함께)"""
        real = [b for b in q[no]["bars"] if not b["none"] and b["label"] != "기타"]
        best = max(b["count"] for b in real)
        names = "’, ‘".join(b["label"] for b in real if b["count"] == best)
        tied = sum(b["count"] == best for b in real) > 1
        return {"label": names, "count": best, "each": "각 " if tied else ""}

    top9, top4 = top(9), top(4)

    summary = {
        "n": n,
        "period": [min(stamps).strftime("%Y-%m-%d %H:%M"), max(stamps).strftime("%Y-%m-%d %H:%M")] if stamps else None,
        "tiles": [
            {"label": "날씨 때문에 계획을 바꾼 적 있음", "value": f"{pct(changed, q[5]['base'])}%", "sub": f"{changed}명 / {q[5]['base']}명"},
            {"label": "대신 할 거리 찾기가 어려웠음", "value": f"{pct(hard, q[6]['base'])}%", "sub": f"계획을 바꾼 {q[6]['base']}명 중 {hard}명"},
            {"label": "해 보고 싶은 바다 활동 있음", "value": f"{pct(sea, q[8]['base'])}%", "sub": f"{sea}명 / {q[8]['base']}명"},
        ],
        "findings": [
            f"가장 많이 꼽은 불편은 ‘{top4['label']}’이에요. ({top4['each']}{top4['count']}명, {pct(top4['count'], q[4]['base'])}%)",
            f"응답자 {pct(changed, q[5]['base'])}%가 날씨 때문에 계획을 바꾼 적이 있고, 그중 {pct(hard, q[6]['base'])}%는 대신 할 거리를 찾기 어려웠다고 답했어요.",
            f"앱에서 가장 쓰고 싶은 기능은 ‘{top9['label']}’이에요. ({top9['each']}{top9['count']}명, {pct(top9['count'], q[9]['base'])}%)",
        ],
        "simulated": a.simulated,
        "source": a.xlsx.replace("\\", "/").split("/")[-1],
        "built": datetime.now().strftime("%Y-%m-%d %H:%M"),
    }

    html = TEMPLATE.replace("/*DATA*/null", json.dumps({"summary": summary, "questions": questions}, ensure_ascii=False))
    open(a.out_html, "w", encoding="utf-8").write(html)
    print("saved", a.out_html, "responses", n)
    for f in summary["findings"]:
        print("-", f)


TEMPLATE = r"""<!DOCTYPE html>
<html lang="ko">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>제주 여행 경험 조사 결과 리포트</title>
<style>
  :root{
    color-scheme:light;
    --page:#F3F8F9; --surface:#FFFFFF; --ink:#1F2A30; --ink-2:#5E6E76; --line:#E3ECEE; --track:#EEF4F5;
    --series:#0E6E8C; --accent:#E5730A; --accent-bg:#FFF1E2; --warn-bg:#FFF4D6; --warn-ink:#6B4A00; --warn-line:#F1D48A;
  }
  @media (prefers-color-scheme:dark){
    :root{
      color-scheme:dark;
      --page:#0F1214; --surface:#16191B; --ink:#E8EEF0; --ink-2:#9AA8AE; --line:#262C30; --track:#1E2326;
      --series:#3FB4C6; --accent:#FFA24C; --accent-bg:#2A2015; --warn-bg:#2B2410; --warn-ink:#F3D58A; --warn-line:#5A4A1C;
    }
  }
  *{box-sizing:border-box; margin:0; padding:0}
  body{font-family:system-ui,-apple-system,"Segoe UI","Malgun Gothic","Apple SD Gothic Neo",sans-serif; background:var(--page); color:var(--ink); line-height:1.55; word-break:keep-all}
  .wrap{max-width:860px; margin:0 auto; padding:28px 18px 60px}
  header .eyebrow{font-size:13px; font-weight:700; color:var(--accent); letter-spacing:.02em}
  header h1{font-size:28px; line-height:1.3; margin:6px 0 8px; letter-spacing:-.5px}
  header .meta{font-size:14px; color:var(--ink-2)}
  .banner{margin:18px 0 0; padding:14px 16px; border-radius:14px; background:var(--warn-bg); border:1px solid var(--warn-line); color:var(--warn-ink); font-size:14.5px; display:flex; gap:10px}
  .banner b{display:block; font-size:15px; margin-bottom:2px}
  .card{background:var(--surface); border:1px solid var(--line); border-radius:18px; padding:20px 20px 18px; margin-top:16px}
  .hero{display:grid; grid-template-columns:1fr; gap:16px; margin-top:18px}
  @media (min-width:640px){ .hero{grid-template-columns:1.1fr 2fr} }
  .hero-num .label{font-size:14px; color:var(--ink-2)}
  .hero-num .value{font-size:56px; font-weight:700; line-height:1.1; margin-top:4px}
  .hero-num .value small{font-size:20px; font-weight:600; margin-left:4px}
  .tiles{display:grid; grid-template-columns:1fr; gap:10px}
  @media (min-width:520px){ .tiles{grid-template-columns:repeat(3,1fr)} }
  .tile{padding:14px; border-radius:14px; background:var(--page); border:1px solid var(--line)}
  .tile .label{font-size:13px; color:var(--ink-2); min-height:2.6em}
  .tile .value{font-size:28px; font-weight:700; margin-top:4px}
  .tile .sub{font-size:12.5px; color:var(--ink-2)}
  h2{font-size:19px; letter-spacing:-.3px}
  .findings{margin-top:10px; padding-left:0; list-style:none}
  .findings li{position:relative; padding:9px 0 9px 22px; border-top:1px solid var(--line); font-size:15px}
  .findings li:first-child{border-top:0}
  .findings li::before{content:""; position:absolute; left:4px; top:17px; width:8px; height:8px; border-radius:50%; background:var(--accent)}
  .sec-title{margin:34px 0 4px; font-size:13px; font-weight:700; color:var(--ink-2); letter-spacing:.04em}
  .q h3{font-size:17px; line-height:1.45; letter-spacing:-.2px}
  .q h3 .no{color:var(--series); margin-right:6px}
  .q .base{font-size:13px; color:var(--ink-2); margin:4px 0 14px}
  .bars{display:flex; flex-direction:column; gap:12px}
  .row{display:block; width:100%; text-align:left; background:none; border:0; font:inherit; color:inherit; cursor:default; padding:2px 0; border-radius:8px}
  .row:focus-visible{outline:2px solid var(--series); outline-offset:3px}
  .row .name{font-size:14px; display:flex; justify-content:space-between; gap:12px}
  .row .name .val{font-variant-numeric:tabular-nums; font-weight:700; white-space:nowrap}
  .row .name .val span{font-weight:400; color:var(--ink-2); margin-left:4px}
  .track{position:relative; height:14px; margin-top:5px; background:var(--track); border-radius:0 4px 4px 0}
  .fill{position:absolute; left:0; top:0; bottom:0; background:var(--series); border-radius:0 4px 4px 0; min-width:2px}
  .row.muted .fill{opacity:.45}
  .row:hover .track, .row:focus-visible .track{box-shadow:0 0 0 2px var(--surface), 0 0 0 3px var(--line)}
  details{margin-top:14px; font-size:13.5px}
  summary{cursor:pointer; color:var(--ink-2); width:max-content}
  table{width:100%; border-collapse:collapse; margin-top:8px; font-variant-numeric:tabular-nums}
  th,td{padding:7px 8px; border-bottom:1px solid var(--line); text-align:left}
  th:not(:first-child), td:not(:first-child){text-align:right; white-space:nowrap}
  th{font-weight:600; color:var(--ink-2)}
  .note{font-size:12.5px; color:var(--ink-2); margin-top:10px}
  .etc{font-size:13px; color:var(--ink-2); margin-top:8px}
  .comments{list-style:none; margin-top:6px}
  .comments li{padding:11px 14px; border-radius:12px; background:var(--page); border:1px solid var(--line); margin-top:8px; font-size:14.5px}
  .comments .cnt{display:inline-block; margin-left:6px; font-size:12px; font-weight:700; color:var(--ink-2); background:var(--surface); border:1px solid var(--line); border-radius:99px; padding:1px 8px; white-space:nowrap}
  .tip{position:fixed; z-index:9; pointer-events:none; background:var(--ink); color:var(--surface); font-size:13px; line-height:1.45; padding:8px 11px; border-radius:10px; box-shadow:0 6px 18px rgba(0,0,0,.18); opacity:0; transition:opacity .12s; max-width:260px}
  .tip.show{opacity:1}
  .tip b{display:block; font-size:13.5px}
  footer{margin-top:36px; font-size:12.5px; color:var(--ink-2); line-height:1.7}
  @media print{ .tip{display:none} details{display:none} .card{break-inside:avoid} }
</style>
</head>
<body>
<div class="wrap" id="app"></div>
<div class="tip" id="tip" role="tooltip"></div>
<script>
const DATA = /*DATA*/null;
const S = DATA.summary, Q = DATA.questions;
const esc = s => String(s).replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const pct = (c, b) => b ? Math.round(c * 100 / b) : 0;
const SECTIONS = {1:'Ⅰ. 기본 정보', 3:'Ⅱ. 여행 경험', 10:'Ⅲ. 자유 의견'};

let html = `
<header>
  <div class="eyebrow">제주 여행 경험 조사 · 결과 리포트</div>
  <h1>${S.simulated ? `테스트 응답 ${S.n}건` : `여행자 ${S.n}명의 응답`}을 정리했어요</h1>
  <div class="meta">${S.period ? `수집 ${esc(S.period[0])} ~ ${esc(S.period[1])}` : ''} · 원본 ${esc(S.source)}</div>
  ${S.simulated ? `<div class="banner" role="note"><div>⚠️</div><div><b>테스트용 가상 응답이에요</b>실제 여행자가 아니라 스크립트가 무작위로 만든 응답 ${S.n}건으로, 리포트 구성을 확인하기 위한 데이터예요. 숫자를 근거로 결론을 내리지 마세요.</div></div>` : ''}
</header>

<div class="hero">
  <div class="card hero-num" style="margin-top:0">
    <div class="label">총 응답</div>
    <div class="value">${S.n}<small>명</small></div>
  </div>
  <div class="card" style="margin-top:0">
    <div class="tiles">${S.tiles.map(t => `
      <div class="tile"><div class="label">${esc(t.label)}</div><div class="value">${esc(t.value)}</div><div class="sub">${esc(t.sub)}</div></div>`).join('')}
    </div>
  </div>
</div>

<div class="card">
  <h2>한눈에 보는 결과</h2>
  <ul class="findings">${S.findings.map(f => `<li>${esc(f)}</li>`).join('')}</ul>
</div>`;

Q.forEach(q => {
  if (SECTIONS[q.no]) html += `<div class="sec-title">${SECTIONS[q.no]}</div>`;
  html += `<section class="card q" aria-labelledby="q${q.no}">
    <h3 id="q${q.no}"><span class="no">Q${q.no}</span>${esc(q.text)}</h3>`;
  if (q.kind === 'text') {
    // 같은 의견은 묶어서 많은 순으로
    const groups = {};
    q.answers.forEach(a => { groups[a] = (groups[a] || 0) + 1; });
    const list = Object.entries(groups).sort((x, y) => y[1] - x[1]);
    html += `<div class="base">응답 ${q.answers.length}명 / 전체 ${q.base}명 (선택 문항) · 같은 의견은 한 번만 적고 인원을 표시했어요</div>
      <ul class="comments">${list.map(([a, c]) => `<li>${esc(a)}${c > 1 ? ` <span class="cnt">${c}명</span>` : ''}</li>`).join('')}</ul></section>`;
    return;
  }
  const multi = q.kind === 'multi';
  html += `<div class="base">응답 ${q.base}명${multi ? ' · 복수 선택이라 합계가 100%를 넘을 수 있어요' : ''}${q.skipped ? ` · ${q.skipped}명은 이 문항을 건너뛰었어요` : ''}</div>
    <div class="bars">${q.bars.map(b => {
      const p = pct(b.count, q.base);
      return `<button type="button" class="row${b.none || b.label === '기타' ? ' muted' : ''}" data-q="${q.no}" data-label="${esc(b.label)}" data-count="${b.count}" data-pct="${p}" data-base="${q.base}" aria-label="${esc(b.label)}: ${b.count}명, ${p}%">
        <div class="name"><span>${esc(b.label)}</span><span class="val">${p}%<span>${b.count}명</span></span></div>
        <div class="track"><div class="fill" style="width:${b.count / q.base * 100}%${b.count ? '' : ';min-width:0'}"></div></div>
      </button>`;
    }).join('')}</div>
    ${q.etc && q.etc.length ? `<div class="etc">기타 응답: ${q.etc.map(esc).join(' · ')}</div>` : ''}
    <details><summary>표로 보기</summary>
      <table><thead><tr><th>보기</th><th>응답 수</th><th>비율</th></tr></thead><tbody>
      ${q.bars.map(b => `<tr><td>${esc(b.label)}</td><td>${b.count}</td><td>${pct(b.count, q.base)}%</td></tr>`).join('')}
      </tbody></table>
    </details>
  </section>`;
});

html += `<footer>
  비율은 각 문항에 응답한 사람 수를 기준으로 계산했어요. 막대 칸 전체가 100%예요.<br>
  데이터: 구글 폼 응답 시트를 내려받은 ${esc(S.source)} · 리포트 생성 ${esc(S.built)}
</footer>`;
document.getElementById('app').innerHTML = html;

/* 툴팁 (마우스·키보드·터치) */
const tip = document.getElementById('tip');
function show(el, x, y){
  const d = el.dataset;
  tip.innerHTML = `<b>${esc(d.label)}</b>${d.count}명 · ${d.pct}%<br>응답자 ${d.base}명 기준 (Q${d.q})`;
  tip.classList.add('show');
  const r = tip.getBoundingClientRect();
  let left = Math.min(Math.max(8, x + 12), innerWidth - r.width - 8);
  let top = y - r.height - 12; if (top < 8) top = y + 16;
  tip.style.left = left + 'px'; tip.style.top = top + 'px';
}
function hide(){ tip.classList.remove('show'); }
document.querySelectorAll('.row').forEach(el => {
  el.addEventListener('mousemove', e => show(el, e.clientX, e.clientY));
  el.addEventListener('mouseleave', hide);
  el.addEventListener('focus', () => { const r = el.getBoundingClientRect(); show(el, r.left + 20, r.top); });
  el.addEventListener('blur', hide);
  el.addEventListener('click', e => { const r = el.getBoundingClientRect(); show(el, e.clientX || r.left + 20, e.clientY || r.top); });
});
addEventListener('scroll', hide, {passive:true});
</script>
</body>
</html>
"""

if __name__ == "__main__":
    main()
