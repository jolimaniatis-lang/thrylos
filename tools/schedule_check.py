#!/usr/bin/env python3
"""Έλεγχος προγράμματος: συγκρίνει τους επόμενους αγώνες του data/schedule/season.json με το 365scores (χωρίς κλειδί)
και γράφει schedulefixes.json: διορθώσεις ημέρας/ώρας και νέους αγώνες που λείπουν. Η εφαρμογή τα εφαρμόζει μόνη της.
Μόνο ό,τι δίνει η πηγή· σε αμφιβολία (πολλαπλές αντιστοιχίες) δεν αλλάζει τίποτα. Χρήση: schedule_check.py <schedulefixes.json> [ημέρες=30]"""
import json, re, sys, datetime, urllib.request, urllib.parse
from zoneinfo import ZoneInfo
ATH = ZoneInfo("Europe/Athens")
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/120 Safari/537.36", "Accept": "application/json"}
BASE = "https://webws.365scores.com/web/"
DAYS = int(sys.argv[2]) if len(sys.argv) > 2 else 30
now = datetime.datetime.now(ATH); today = now.date()
def get(path, **q):
    q.update(appTypeId=5, langId=1, timezoneName="Europe/Athens", userCountryId=21)
    with urllib.request.urlopen(urllib.request.Request(BASE + path + "?" + urllib.parse.urlencode(q), headers=UA), timeout=25) as r:
        return json.load(r)
OLY = re.compile(r"^olympia[ck]os(\s+piraeus)?(\s*\((w|women)\)|\s+w|\s+women)?$", re.I)
def is_oly(c): return bool(OLY.match((c.get("name") or "").strip())) and c.get("countryId") == 13
def is_w(c): return bool(re.search(r"\((w|women)\)|\sw$|women", c.get("name", ""), re.I))
SPN = {1: "Ποδόσφαιρο", 2: "Μπάσκετ", 5: "Χάντμπολ", 8: "Βόλεϊ"}
def kind_of(m):
    c = m.get("comp") or ""; s = m.get("sport")
    w = m.get("gender") == "w" or bool(re.search(r"γυναικ", c))
    if s == "football": return (1, w)
    if s == "basketball": return (2, w)
    for k, n in ((8, "Βόλεϊ"), (5, "Χάντμπολ"), (2, "Μπάσκετ"), (1, "Ποδόσφαιρο")):
        if n in c: return (k, w)
    return None
season = json.load(open("data/schedule/season.json", encoding="utf8"))["matches"]
S = [m for m in season if m.get("d") and not m.get("score") and not m.get("res") and today.isoformat() <= m["d"] <= (today + datetime.timedelta(days=DAYS + 10)).isoformat()]
G = []
for i in range(DAYS + 1):
    d = today + datetime.timedelta(days=i); ds = d.strftime("%d/%m/%Y")
    try: j = get("games/allscores/", startDate=ds, endDate=ds, showOdds="false")
    except Exception as e: print("ERR", ds, str(e)[:60]); continue
    for g in j.get("games", []):
        h, a = g.get("homeCompetitor") or {}, g.get("awayCompetitor") or {}
        if g.get("sportId") not in SPN or not (is_oly(h) or is_oly(a)): continue
        try: st = datetime.datetime.fromisoformat(g["startTime"]).astimezone(ATH)
        except Exception: continue
        oh = is_oly(h); opp = re.sub(r"\s*\((W|Women)\)\s*$", "", (a if oh else h).get("name", "")).strip()
        G.append({"k": (g["sportId"], is_w(h if oh else a) or is_w(h) or is_w(a)), "d": st.date().isoformat(), "t": st.strftime("%H:%M"), "opp": opp, "home": oh, "comp": re.sub(r"\s*\((W|Women)\)", "", g.get("competitionDisplayName") or ""), "sid": g["sportId"], "id": g.get("id")})
print("πηγή:", len(G), "αγώνες · πρόγραμμα:", len(S))
fixes, adds, unres = [], [], []
byk = {}
for m in S:
    k = kind_of(m)
    if k: byk.setdefault(k, [[], []])[0].append(m)
for g in G: byk.setdefault(g["k"], [[], []])[1].append(g)
for k, (ms, gs) in byk.items():
    ms = sorted(ms, key=lambda m: (m["d"], m.get("t") or "")); gs = sorted(gs, key=lambda g: (g["d"], g["t"]))
    lm, lg = list(ms), list(gs)
    # 1) ίδια ημέρα: αν 1-1 ανά ημέρα, σύγκριση ώρας
    for d in sorted({m["d"] for m in ms}):
        a = [m for m in lm if m["d"] == d]; b = [g for g in lg if g["d"] == d]
        if len(a) == 1 and len(b) == 1:
            m, g = a[0], b[0]; lm.remove(m); lg.remove(g)
            if m.get("t") and g["t"] != m["t"]: fixes.append({"d": m["d"], "opp": m["opp"], "sport": m["sport"], "t": g["t"], "prevT": m["t"], "src": "365scores"})
            elif not m.get("t"): fixes.append({"d": m["d"], "opp": m["opp"], "sport": m["sport"], "t": g["t"], "src": "365scores"})
        elif len(a) == len(b) and a:
            for m, g in zip(a, b): lm.remove(m); lg.remove(g)  # πολλαπλοί την ίδια μέρα: δεν αγγίζουμε
    # 2) υπόλοιπα: 1 αγώνας προγράμματος + 1 πηγής στο ίδιο άθλημα σε ±10 ημέρες = μετάθεση ημερομηνίας
    dd = lambda x, y: abs((datetime.date.fromisoformat(x) - datetime.date.fromisoformat(y)).days)
    for g in list(lg):
        near = [m for m in lm if dd(m["d"], g["d"]) <= 10]
        gnear = [x for x in lg if any(dd(m["d"], x["d"]) <= 10 for m in near)] if near else []
        if len(near) == 1 and len(gnear) == 1:
            m = near[0]; lm.remove(m); lg.remove(g)
            fixes.append({"d": m["d"], "opp": m["opp"], "sport": m["sport"], "newD": g["d"], "t": g["t"], "prevT": m.get("t"), "src": "365scores"})
        elif not near:
            sid = g["sid"]; w = g["k"][1]
            comp = SPN[sid] + (" γυναικών" if w else (" ανδρών" if sid in (5, 8) else "")) + " · " + g["comp"] if (w or sid in (5, 8)) else g["comp"]
            sport = "amateur" if (w or sid in (5, 8)) else ("football" if sid == 1 else "basketball")
            adds.append({"d": g["d"], "t": g["t"], "opp": g["opp"], "home": g["home"], "comp": comp, "sport": sport, "gender": "w" if w else "m", "auto": True, "src": "365scores"}); lg.remove(g)
        else: unres.append({"d": g["d"], "opp": g["opp"], "why": "αμφίσημη αντιστοιχία"})
print("διορθώσεις:", len(fixes), "νέοι:", len(adds), "αδιευκρίνιστα:", len(unres))
new = {"checkedAt": now.isoformat(timespec="minutes"), "fixes": fixes, "adds": adds, "unresolved": unres}
try: old = json.load(open(sys.argv[1], encoding="utf8"))
except Exception: old = {}
if {k: old.get(k) for k in ("fixes", "adds", "unresolved")} != {k: new[k] for k in ("fixes", "adds", "unresolved")} or not old:
    json.dump(new, open(sys.argv[1], "w", encoding="utf8"), ensure_ascii=False); print("schedulefixes.json ενημερώθηκε")
else: print("καμία αλλαγή")
