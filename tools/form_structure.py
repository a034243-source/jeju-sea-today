"""구글 폼 공개 페이지에서 문항 구조(입력칸 ID, 보기, 섹션)를 읽어 JSON으로 저장해요."""
import json
import re
import sys
import urllib.request

VIEW_URL = "https://docs.google.com/forms/d/e/1FAIpQLScPXKiM8kk5hgKn_Mqc3XoBAL3E0jk-rbBCpz1P6TTj6O6WDw/viewform"


def main(out_path):
    req = urllib.request.Request(VIEW_URL, headers={"User-Agent": "Mozilla/5.0"})
    html = urllib.request.urlopen(req, timeout=30).read().decode("utf-8")
    m = re.search(r"FB_PUBLIC_LOAD_DATA_ = (.*?);</script>", html, re.S)
    data = json.loads(m.group(1))
    items = data[1][1]
    out, page = [], 0
    for it in items:
        title, typ = it[1], it[3]
        if typ == 8:  # 페이지 나눔(섹션)
            page += 1
            continue
        if not it[4]:  # 제목/설명 블록
            continue
        q = it[4][0]
        out.append({
            "title": title,
            "type": typ,          # 2 객관식, 4 체크박스, 1 장문형
            "entry": q[0],
            "page": page,
            "options": [o[0] for o in (q[1] or []) if o[0]],
            "has_other": any(o[0] == "" or (len(o) > 4 and o[4]) for o in (q[1] or [])),
            "required": bool(q[2]),
        })
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)
    for q in out:
        print(q["page"], q["type"], q["entry"], q["title"][:30], len(q["options"]), "기타" if q["has_other"] else "")


if __name__ == "__main__":
    main(sys.argv[1])
