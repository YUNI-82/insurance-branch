"""index.html + data.json + dept.json → 더블클릭으로 여는 파일 하나"""
import os

os.chdir(os.path.dirname(os.path.abspath(__file__)))
read = lambda f: open(f, encoding="utf-8").read()
data, dept = (read(f).replace("</", "<\\/") for f in ("data.json", "dept.json"))
h = read("index.html")
mark = "Promise.all(['data.json', 'dept.json'].map(f => fetch(f + '?' + Date.now()).then(r => r.ok ? r.json() : {})))"
assert mark in h
h = h.replace(mark, f"Promise.resolve([{data},{dept}])")
open("관할지사찾기.html", "w", encoding="utf-8").write(h)
