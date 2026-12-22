"""각 공단 지사 페이지 → dept.json (부서별 연락처). 직원 이름은 원문에서 주석 처리돼 있어 담지 않는다."""
import json, re, sys, html, time, datetime, urllib.request
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urljoin


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    for i in range(3):
        try:
            return urllib.request.urlopen(req, timeout=40).read().decode("utf-8", "replace")
        except Exception:
            if i == 2:
                raise
            time.sleep(3)


def clean(page):
    return re.sub(r"<!--.*?-->|<script\b.*?</script>|<style\b.*?</style>", "", page, flags=re.S)


def cell(s):
    s = re.sub(r"<select.*?</select>", "", s, flags=re.S)
    s = re.sub(r"</p>|<br\s*/?>", "\n", s)
    lines = [" ".join(x.split()) for x in html.unescape(re.sub(r"<[^>]+>", " ", s)).split("\n")]
    return " · ".join(x for x in lines if x)


def tables(page):
    for t in re.findall(r"<table.*?</table>", clean(page), re.S):
        yield [[cell(c) for c in re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", r, re.S)]
               for r in re.findall(r"<tr.*?</tr>", t, re.S)]


def pick(page, *heads):
    """머리글에 heads 가 모두 있는 표를 {머리글: 값} 목록으로"""
    for t in tables(page):
        if t and all(any(h in c for c in t[0]) for h in heads):
            keys = [c.replace(" ", "") for c in t[0]]
            return [dict(zip(keys, r)) for r in t[1:] if len(r) == len(keys)]
    return []


def col(row, word):
    return next((v for k, v in row.items() if word in k), "")


def nps(url):
    code = re.search(r"brofCd=(\w+)", url)[1]
    page = get("https://www.nps.or.kr/pbcpgdnc/ognzprsn/getOHAG0015M1List.do?menuId=MN24001022&brofCd=" + code)
    rows = [[col(r, "부명"), "", col(r, "담당업무"), col(r, "전화"), col(r, "팩스")]
            for r in pick(page, "부명", "전화번호")]
    return {"all": rows}


def nhis(url):
    m = re.search(r'href="([^"]+m01\.do)"[^>]*>\s*부서안내', get(url))
    base = urljoin(url, m[1])
    # recordCountPerPage 를 크게 주면 전체 직원 목록이 한 번에 온다
    page = get(base + "?recordCountPerPage=1000")
    rows = [[col(r, "부서명"), col(r, "직책"), col(r, "담당업무"), col(r, "전화"), col(r, "팩스")]
            for r in pick(page, "부서명", "담당업무")]
    return {"all": rows, "src": base}


def comwel(url):
    page = get(url)
    work = [[col(r, "부서"), "", col(r, "담당업무"), col(r, "담당자전화"), col(r, "팩스")]
            for r in pick(page, "부서", "팩스번호", "담당업무")]
    full = []
    for t in tables(page):
        full += [[r[0], r[2], r[3], r[1], ""] for r in t if len(r) == 4 and re.match(r"[\d\-]{8,}$", r[1])]
    return {"all": full or work, "work": work}


KIND = {"nps.or.kr": nps, "nhis.or.kr": nhis, "comwel.or.kr": comwel}


def one(url):
    f = next((f for k, f in KIND.items() if k in url), None)
    if not f:
        return url, None
    try:
        v = f(url)
        return url, v if v["all"] else None
    except Exception as e:
        print("부서 실패", url, repr(e), file=sys.stderr)
        return url, None


TODAY = datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=9))).date()


def fresh(v):
    """다른 곳(사무실 PC)에서 최근 2일 안에 받은 자료인가"""
    return "at" in v and (TODAY - datetime.date.fromisoformat(v["at"])).days <= 2


def main(only=""):
    """only 를 주면 그 주소가 들어간 지사만 새로 받고 나머지는 그대로 둔다"""
    d = json.load(open("data.json", encoding="utf-8"))
    urls = sorted({r[5] for s in d["regions"].values() for g in s.values() for r in g["rows"] if r[5]})
    try:
        old = json.load(open("dept.json", encoding="utf-8"))
    except Exception:
        old = {}
    if only:
        urls = [u for u in urls if only in u]
    out, fail = dict(old) if only else {}, {}
    with ThreadPoolExecutor(10) as ex:
        for url, v in ex.map(one, urls):
            if v:
                out[url] = {**v, "at": TODAY.isoformat()}
            else:
                host = url.split("/")[2]
                fail[host] = fail.get(host, 0) + 1
                if url in old:
                    out[url] = {**old[url], "stale": not fresh(old[url])}
    print(f"부서 {len(urls) - sum(fail.values())}/{len(urls)}, 안 됨: {fail}")
    json.dump(out, open("dept.json", "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
    if sum(fail.values()) > len(urls) * 0.2:
        sys.exit("부서 수집 실패가 많음")


if __name__ == "__main__":
    main(*sys.argv[1:2])
