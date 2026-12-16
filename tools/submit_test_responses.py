"""테스트용 가상 응답을 만들어 구글 폼에 자동 제출해요.

사용법:
  python submit_test_responses.py <form.json> <저장할 응답.json> [--count 50] [--dry-run]

- form.json 은 form_structure.py 로 만든 문항 구조예요.
- 응답 내용은 고정 시드로 무작위 생성해요. (실제 사람의 응답이 아니에요)
- 설문 규칙을 지켜요: 4번 최대 3개, 9번 최대 2개, '없어요' 보기는 단독 선택, 5번 답에 따라 6번 건너뛰기.
"""
import argparse
import json
import random
import re
import time
import urllib.parse
import urllib.request

FORM_BASE = "https://docs.google.com/forms/d/e/1FAIpQLScPXKiM8kk5hgKn_Mqc3XoBAL3E0jk-rbBCpz1P6TTj6O6WDw"
UA = {"User-Agent": "Mozilla/5.0 (survey-test-script)"}
OTHER = "__other_option__"


def pick(rng, weights):
    """{보기: 가중치} 중 하나 고르기"""
    keys = list(weights)
    return rng.choices(keys, weights=[weights[k] for k in keys])[0]


def pick_many(rng, probs, max_n=None, none_label=None, none_p=0.0):
    """보기마다 확률로 고르기 (최소 1개, 최대 max_n개)"""
    if none_label and rng.random() < none_p:
        return [none_label]
    chosen = [k for k, p in probs.items() if rng.random() < p]
    if not chosen:
        chosen = [max(probs, key=lambda k: probs[k] * rng.random())]
    rng.shuffle(chosen)
    if max_n:
        chosen = chosen[:max_n]
    return chosen


COMMENTS = [
    "비 오는 날 아이랑 갈 만한 실내 장소를 한 번에 볼 수 있으면 좋겠어요.",
    "버스 배차 간격이 길어서 실시간 도착 정보가 정확했으면 해요.",
    "바람 때문에 배가 안 떠서 우도를 못 갔는데, 대신 갈 곳을 바로 추천해 주면 좋겠어요.",
    "현지인이 가는 식당을 알려 주는 서비스가 있었으면 좋겠어요.",
    "렌터카 없이 다닐 수 있는 코스를 짜 주면 좋겠어요.",
    "유명한 곳은 너무 붐벼서 덜 붐비는 시간대를 알고 싶었어요.",
    "바다 수영을 하고 싶은데 오늘 파도가 괜찮은지 알기 어려웠어요.",
    "체험다이빙 업체를 비교해 볼 수 있으면 좋겠어요.",
    "오름 정보가 흩어져 있어서 난이도별로 정리돼 있으면 좋겠어요.",
    "주차장이 어디 있는지 미리 알 수 있으면 좋겠어요.",
    "일정이 바뀌었을 때 숙소 근처에서 할 거리를 바로 찾고 싶었어요.",
    "제주 사투리나 지명 유래 같은 이야기를 들으면서 다니면 재밌을 것 같아요.",
    "식당 웨이팅을 원격으로 걸 수 있으면 좋겠어요.",
    "혼자 여행하는 사람을 위한 코스 추천이 있었으면 해요.",
    "해변마다 물놀이 가능 여부를 한눈에 보고 싶어요.",
]


def make_response(rng):
    r = {}
    r[1] = pick(rng, {"10대": 3, "20대": 30, "30대": 30, "40대": 18, "50대": 12, "60대 이상": 7})
    r[2] = pick(rng, {"혼자": 15, "친구·연인": 38, "가족 (아이 동반)": 20, "가족 (아이 없이)": 15,
                      "단체·모임": 8, ("기타", "회사 동료"): 2, ("기타", "동호회"): 2})
    r[3] = pick(rng, {"처음": 22, "2~3번째": 40, "4번째 이상": 33, "제주에 살고 있어요": 5})
    q4 = pick_many(rng, {
        "이동 (렌터카·버스·택시 등)": .55, "날씨 때문에 바뀐 일정": .45, "여행지 정보 찾기": .30,
        "식당 이용 (대기·예약 등)": .35, "숙소 (위치·예약 등)": .15, "비용 (물가·입장료 등)": .40,
        "관광지 혼잡": .30, ("기타", "주차"): .03,
    }, max_n=3, none_label="특별히 불편한 점은 없었어요", none_p=.05)
    r[4] = q4
    r[5] = pick(rng, {"여러 번 있었어요": 25, "한 번 있었어요": 35, "없었어요": 32, "잘 모르겠어요": 8})
    if r[5] in ("여러 번 있었어요", "한 번 있었어요"):
        r[6] = pick(rng, {"매우 어려웠어요": 18, "어려웠어요": 37, "보통이었어요": 28, "쉬웠어요": 12, "매우 쉬웠어요": 5})
    r[7] = pick_many(rng, {
        "포털 검색 (네이버·구글 등)": .60, "블로그": .55, "SNS (인스타그램·유튜브 등)": .60,
        "지도 앱 (네이버지도·카카오맵 등)": .70, "여행 플랫폼 앱 (숙소·투어 예약 앱 등)": .35,
        "지인 추천": .30, ("기타", "여행 카페"): .03,
    })
    r[8] = pick_many(rng, {
        "해수욕·물놀이": .55, "스노클링": .40, "체험다이빙·스쿠버다이빙": .30,
        "수상 레저 (서핑·카약·패들보드 등)": .25, "해안 산책": .60, "해안 드라이브": .55,
    }, none_label="해 보고 싶은 바다 활동은 없어요", none_p=.06)
    r[9] = pick_many(rng, {
        "이동 안내 (교통·길찾기)": .25, "현지인 추천 장소": .35, "일정 자동 짜기": .20,
        "날씨에 맞는 장소 추천": .35, "실시간 혼잡도 (관광지·식당 대기 등)": .30,
        "제주 이야기·문화 해설": .10, ("기타", "주차 정보"): .02,
    }, max_n=2, none_label="특별히 쓰고 싶은 기능은 없어요", none_p=.04)
    r[10] = rng.choice(COMMENTS) if rng.random() < .45 else ""
    return r


def to_payload(form, resp, fbzx):
    """응답 → formResponse 전송 데이터"""
    fields = []
    for i, q in enumerate(form, start=1):
        val = resp.get(i)
        if val in (None, "", []):
            continue
        key = f"entry.{q['entry']}"
        vals = val if isinstance(val, list) else [val]
        for v in vals:
            if isinstance(v, tuple):  # ("기타", 직접 입력)
                fields.append((key, OTHER))
                fields.append((key + ".other_option_response", v[1]))
            else:
                fields.append((key, v))
    pages = "0,1,2" if 6 in resp else "0,2"
    fields += [("pageHistory", pages), ("fvv", "1"), ("fbzx", fbzx)]
    return urllib.parse.urlencode(fields).encode("utf-8")


def readable(resp):
    """저장용: 튜플(기타)을 '기타: 내용' 문자열로"""
    def conv(v):
        return f"기타: {v[1]}" if isinstance(v, tuple) else v
    return {f"Q{k}": ([conv(x) for x in v] if isinstance(v, list) else conv(v)) for k, v in resp.items()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("form_json")
    ap.add_argument("out_json")
    ap.add_argument("--count", type=int, default=50)
    ap.add_argument("--seed", type=int, default=20261216)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    form = json.load(open(a.form_json, encoding="utf-8"))
    rng = random.Random(a.seed)
    responses = [make_response(rng) for _ in range(a.count)]

    # 규칙 점검
    for r in responses:
        assert len(r[4]) <= 3 and len(r[9]) <= 2
        assert (6 in r) == (r[5] in ("여러 번 있었어요", "한 번 있었어요"))

    json.dump([readable(r) for r in responses], open(a.out_json, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    if a.dry_run:
        print("dry-run: 생성만 하고 제출하지 않았어요", len(responses))
        return

    html = urllib.request.urlopen(urllib.request.Request(FORM_BASE + "/viewform", headers=UA), timeout=30).read().decode("utf-8")
    fbzx = re.search(r'name="fbzx" value="([^"]+)"', html).group(1)

    ok = 0
    for n, r in enumerate(responses, start=1):
        body = to_payload(form, r, fbzx)
        req = urllib.request.Request(FORM_BASE + "/formResponse", data=body, headers=UA)
        res = urllib.request.urlopen(req, timeout=30)
        page = res.read().decode("utf-8")
        success = res.status == 200 and "폭삭 속았수다" in page
        ok += success
        print(f"{n:02d} {'OK' if success else 'FAIL'}")
        if not success:
            print(page[:500])
            break
        time.sleep(1.2)
    print(f"제출 성공 {ok}/{len(responses)}")


if __name__ == "__main__":
    main()
