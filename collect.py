"""4대사회보험 정보연계센터 지사찾기 → data.json"""
import json, re, html, sys, time, datetime, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor

URL = "https://www.4insure.or.kr/pbiz/ntcn/selectInstBrofSrchView.do"
SIDO = {"11": "서울특별시", "12": "전남광주통합특별시", "26": "부산광역시", "27": "대구광역시",
        "28": "인천광역시", "29": "전남광주통합특별시", "30": "대전광역시", "31": "울산광역시",
        "36": "세종특별자치시", "41": "경기도", "42": "강원특별자치도", "43": "충청북도",
        "44": "충청남도", "47": "경상북도", "48": "경상남도", "50": "제주특별자치도",
        "51": "강원특별자치도", "52": "전북특별자치도"}
ALT = {"29": ["12"], "42": ["42", "51"], "51": ["51", "42"], "52": ["52", "45"]}


def get(**q):
    req = urllib.request.Request(URL + ("?" + urllib.parse.urlencode(q) if q else ""),
                                 headers={"User-Agent": "Mozilla/5.0"})
    for i in range(3):
        try:
            return urllib.request.urlopen(req, timeout=40).read().decode("utf-8")
        except Exception:
            if i == 2:
                raise
            time.sleep(3)


def districts():
    page = re.sub(r"<!--.*?-->", "", get(), flags=re.S)
    found = {}
    for tag in re.findall(r"<area\b[^>]*>", page, re.S):
        m = re.search(r'\bid="(\d{2})\d{2}([^"]+)"', tag)
        if "subareaMap" in tag and m:
            found[(m[1], m[2])] = 1
    return list(found)


def text(s):
    return " ".join(html.unescape(re.sub(r"<!--.*?-->|<[^>]+>", " ", s, flags=re.S)).split())


def parse(page):
    body = re.search(r"<tbody.*?</tbody>", page, re.S)
    rows = []
    for tr in re.findall(r"<tr.*?</tr>", body[0] if body else "", re.S):
        td = re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)
        if len(td) < 4:
            continue
        addr = re.search(r"<div>(.*?)</div>", td[2], re.S)
        tel = re.search(r"Tel:\s*<span[^>]*>(.*?)</span>", td[2], re.S)
        fax = re.search(r"Fax:\s*<span[^>]*>(.*?)</span>", td[2], re.S)
        link = re.search(r"window\.open\('(https?://[^']+)'", td[3])
        rows.append([text(td[0]), text(td[1]), text(addr[1]) if addr else "",
                     text(tel[1]) if tel else "", text(fax[1]) if fax else "",
                     html.unescape(link[1]) if link else ""])
    return rows


def fetch(d):
    code, name = d
    try:
        for c in ALT.get(code, [code]):
            rows = parse(get(ctpvCd=c, sggNm=name))
            if rows:
                return d, rows
    except Exception as e:
        print("실패", name, e, file=sys.stderr)
    return d, []


def main():
    try:
        old = json.load(open("data.json", encoding="utf-8"))["regions"]
    except Exception:
        old = {}
    now = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).strftime("%Y-%m-%d %H:%M")
    ds = districts()
    with ThreadPoolExecutor(5) as ex:
        results = list(ex.map(fetch, ds))
    regions, stale, ok = {}, [], 0
    for (code, name), rows in results:
        sido = SIDO.get(code, code)
        if rows:
            ok += 1
            regions.setdefault(sido, {})[name] = {"rows": rows}
        else:
            prev = old.get(sido, {}).get(name)
            if prev:  # 조회 안 되면 이전 자료 유지
                regions.setdefault(sido, {})[name] = {**prev, "stale": True}
            stale.append(f"{sido} {name}")
    print(f"조회 {ok}/{len(ds)}, 안 됨: {', '.join(stale)}")
    if len(ds) < 200 or ok < len(ds) * 0.8:
        sys.exit("수집 결과가 너무 적어 저장하지 않음")
    json.dump({"updated": now, "failed": stale, "regions": regions},
              open("data.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))


if __name__ == "__main__":
    main()
