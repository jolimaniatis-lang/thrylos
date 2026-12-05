#!/usr/bin/env python3
"""Live σκορ όλων των αθλημάτων του Ολυμπιακού από το 365scores (χωρίς κλειδί). Τρέχει στο GitHub Actions και γράφει auto.json.
Μόνο ό,τι επιστρέφει η πηγή — τίποτα επινοημένο. Κωδικός εξόδου 3 = κανένας αγώνας στο παράθυρο (δεν χρειάζεται βρόχος).
Χρήση: live_gh.py <out.json>"""
import json, sys, time, urllib.request, urllib.parse, datetime, re
from zoneinfo import ZoneInfo
ATH = ZoneInfo("Europe/Athens")
UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/120 Safari/537.36", "Accept": "application/json"}
BASE = "https://webws.365scores.com/web/"
def get(path, **q):
    q.update(appTypeId=5, langId=1, timezoneName="Europe/Athens", userCountryId=21)
    with urllib.request.urlopen(urllib.request.Request(BASE + path + "?" + urllib.parse.urlencode(q), headers=UA), timeout=25) as r:
        return json.load(r)
now = datetime.datetime.now(ATH); today = now.strftime("%Y-%m-%d")
season = json.load(open("data/schedule/season.json", encoding="utf8"))["matches"]
def kick(m):
    t = m.get("t") or ""
    if re.match(r"^\d{1,2}:\d{2}$", t):
        h, mi = map(int, t.split(":")); return now.replace(hour=h, minute=mi, second=0, microsecond=0)
def in_window(k): return -75*60 <= (now - k).total_seconds() <= 4*3600 + 1800
def window(m):
    k = kick(m)
    return k is None or in_window(k)
todo = [m for m in season if m.get("d") == today and window(m)]
diag = []
if not todo:
    print("κανένας αγώνας στο παράθυρο"); sys.exit(3)
SPORT = {"football": {1}, "basketball": {2}, "volleyball": {8}, "handball": {5}}
def want_sports(m):
    c = (m.get("comp") or "").lower(); s = m.get("sport")
    if s == "football": return {1}
    if s == "basketball": return {2}
    if s == "polo": return None
    if "βόλεϊ" in c: return {8}
    if "χάντμπολ" in c: return {5}
    if "μπάσκετ" in c: return {2}
    if "ποδόσφαιρο" in c: return {1}
    return None
def is_oly(c): return bool(re.search(r"olympia[ck]os", c.get("name", ""), re.I)) and c.get("countryId") == 13
def women(c): return bool(re.search(r"\(w\)|women", c.get("name", ""), re.I))
j = get("games/allscores/", startDate=now.strftime("%d/%m/%Y"), endDate=now.strftime("%d/%m/%Y"), showOdds="false")
games = [g for g in j.get("games", []) if is_oly(g["homeCompetitor"]) or is_oly(g["awayCompetitor"])]
diag.append({"games": len(j.get("games", [])), "oly": len(games)})
def clock_of(g, m):
    t, d = g.get("statusText", ""), g.get("gameTimeDisplay", "")
    if g["statusGroup"] == 4: return "Τελικό"
    if re.search(r"half\s*time|^ht$", t, re.I): return "Ημίχρονο"
    if g["sportId"] == 1 and d: return d.replace("'", "′")
    s = re.match(r"^Set (\d)", t)
    if s: return s.group(1) + "ο σετ"
    if re.match(r"^Q\d$", t) and d: return t + " " + d.replace("'", "′")
    return t or "Σε εξέλιξη"

# --- Εφεδρική πηγή: API-Sports (δωρεάν πλάνο, 100 αιτήματα/ημέρα ανά άθλημα). Ποδόσφαιρο, μπάσκετ, βόλεϊ, χάντμπολ, μόνο όταν το 365scores δεν δίνει αγώνα.
import os
APIS_HOST = {"football": "v3.football.api-sports.io", "basketball": "v1.basketball.api-sports.io", "volleyball": "v1.volleyball.api-sports.io", "handball": "v1.handball.api-sports.io"}
APIS_LAST = "/tmp/apisp_last"
def apis_fallback(m):
    key = os.environ.get("APISPORTS_KEY", "")
    sp = m.get("sport"); c = (m.get("comp") or "").lower()
    if sp not in ("football", "basketball"):
        sp = "volleyball" if "βόλεϊ" in c else "handball" if "χάντμπολ" in c else sp
    if not key or sp not in APIS_HOST: return None
    try:
        lastf = APIS_LAST + "_" + sp  # όριο ανά άθλημα (ξεχωριστό 100/ημέρα το καθένα)
        if os.path.exists(lastf) and time.time() - os.path.getmtime(lastf) < 90: return None  # όχι πιο συχνά από 1 κλήση/90″
        open(lastf, "w").write(str(time.time()))
        path = "fixtures" if sp == "football" else "games"
        req = urllib.request.Request("https://%s/%s?date=%s&timezone=Europe/Athens" % (APIS_HOST[sp], path, today), headers={"x-apisports-key": key, "User-Agent": "thrylos"})
        with urllib.request.urlopen(req, timeout=20) as r:
            rem = r.headers.get("x-ratelimit-requests-remaining", "")
            d = json.load(r)
        if rem.isdigit() and int(rem) < 5: return None
        if d.get("errors"): diag.append({"apisports": str(d["errors"])[:80]}); return None
        k = kick(m)
        for x in d.get("response", []):
            tm = x["teams"]; hn, an = tm["home"]["name"], tm["away"]["name"]
            ho = bool(re.search(r"olympia[ck]os", hn, re.I)); ao = bool(re.search(r"olympia[ck]os", an, re.I))
            if not (ho or ao): continue
            if (m.get("gender") == "w") != bool(re.search(r"\bW$|women", hn if ho else an, re.I)): continue
            if sp == "football":
                st = x["fixture"]["status"]; short = st["short"]; el = st.get("elapsed"); gh, ga = x["goals"]["home"], x["goals"]["away"]; per = ""
                when = datetime.datetime.fromisoformat(x["fixture"]["date"])
            elif sp in ("volleyball", "handball"):
                st = x["status"]; short = st["short"]; el = None; gh, ga = x["scores"]["home"], x["scores"]["away"]
                when = datetime.datetime.fromtimestamp(x["timestamp"], ATH); pl = []
                for q in ("first", "second", "third", "fourth", "fifth"):
                    pq = (x.get("periods") or {}).get(q) or {}
                    a, b = pq.get("home"), pq.get("away")
                    if a is not None and b is not None: pl.append("%d-%d" % ((a, b) if ho else (b, a)))
                per = ", ".join(pl)
            else:
                st = x["status"]; short = st["short"]; el = None; gh, ga = x["scores"]["home"].get("total"), x["scores"]["away"].get("total")
                when = datetime.datetime.fromtimestamp(x["timestamp"], ATH)
                pl = []
                for q in ("quarter_1", "quarter_2", "quarter_3", "quarter_4", "over_time"):
                    a, b = x["scores"]["home"].get(q), x["scores"]["away"].get(q)
                    if a is not None and b is not None: pl.append("%d-%d" % ((a, b) if ho else (b, a)))
                per = ", ".join(pl)
            if k and abs((when - k).total_seconds()) > 2400: continue
            if short in ("NS", "TBD", "PST", "POST", "CANC", "SUSP", "ABD", "AWD", "AW", "WO", "INTR"): return None
            if gh is None or ga is None: return None
            o, p = (gh, ga) if ho else (ga, gh)
            if short in ("FT", "AET", "PEN", "AOT"): status, clock = "ft", "Τελικό"
            elif short in ("HT", "BT"): status, clock = "ht", "Ημίχρονο"
            else:
                status = "live"
                if sp == "football": clock = ("%s′" % el) if el else "Σε εξέλιξη"
                elif sp == "volleyball": clock = (short[1:] + "ο σετ") if re.match(r"^S\d$", short) else "Σε εξέλιξη"
                elif sp == "handball": clock = {"H1": "1ο ημίχρονο", "H2": "2ο ημίχρονο"}.get(short, "Σε εξέλιξη")
                else: clock = (short + (" " + str(st.get("timer")) if st.get("timer") else "")) or "Σε εξέλιξη"
            return {"d": m["d"], "opp": m["opp"], "sport": m["sport"], "comp": m.get("comp", ""), "kickoff": m.get("t", ""), "home": m.get("home") is not False, "tv": m.get("tv", ""),
                    "olyScore": int(o), "oppScore": int(p), "status": status, "clock": clock, "periods": per, "src": "api-sports"}
    except Exception as e:
        diag.append({"apisports": str(e)[:60]})
    return None
out = []; active = False
for m in todo:
    ws = want_sports(m); k = kick(m); best = None
    for g in games:
        oc = g["homeCompetitor"] if is_oly(g["homeCompetitor"]) else g["awayCompetitor"]
        if (m.get("gender") == "w") != women(oc): continue
        if ws is not None and g["sportId"] not in ws: continue
        if ws is None and g["sportId"] in (1, 2, 5, 8): continue
        st = datetime.datetime.fromisoformat(g["startTime"])
        gap = abs((st - k).total_seconds()) if k else 0
        if gap <= 2400 and (best is None or gap < best[0]): best = (gap, g)
    if not best:
        diag.append({"match": m["opp"], "found": False})
        if k is None: continue  # χωρίς ώρα και χωρίς αγώνα στην πηγή: δεν κρατάει τον βρόχο ζωντανό
        active = True; fb = apis_fallback(m)
        if fb: out.append(fb)
        continue
    g = best[1]
    if k is None:  # χωρίς ώρα στο ημερολόγιο: παίρνουμε την ώρα έναρξης από την πηγή
        if not in_window(datetime.datetime.fromisoformat(g["startTime"])):
            diag.append({"match": m["opp"], "outside": g.get("startTime")}); continue
    active = True
    if g["statusGroup"] not in (3, 4):
        diag.append({"match": m["opp"], "status": g.get("statusText")}); fb = apis_fallback(m)
        if fb: out.append(fb)
        continue
    oh = is_oly(g["homeCompetitor"]); oc, pc = (g["homeCompetitor"], g["awayCompetitor"]) if oh else (g["awayCompetitor"], g["homeCompetitor"])
    o, p = int(max(oc.get("score", 0), 0)), int(max(pc.get("score", 0), 0))
    per = ""
    if g["sportId"] != 1:
        try:
            dj = get("game/", gameId=g["id"], topBookmaker=14); per_l = []
            for s in dj["game"].get("stages", []):
                if s.get("name") in ("Current Score", "Sets", "Score") or s.get("shortName") in ("Score", "Sets"): continue
                a, b = s.get("homeCompetitorScore", -1), s.get("awayCompetitorScore", -1)
                if a < 0 or b < 0: continue
                x, y = (a, b) if oh else (b, a)
                per_l.append("%d-%d" % (x, y))
            per = ", ".join(per_l)
        except Exception as e: diag.append({"detail": str(e)[:60]})
    status = "ft" if g["statusGroup"] == 4 else ("ht" if re.search(r"half\s*time", g.get("statusText", ""), re.I) else "live")
    out.append({"d": m["d"], "opp": m["opp"], "sport": m["sport"], "comp": m.get("comp", ""), "kickoff": m.get("t", ""), "home": m.get("home") is not False, "tv": m.get("tv", ""),
                "olyScore": o, "oppScore": p, "status": status, "clock": clock_of(g, m), "periods": per, "src": "365scores"})
if not active and not out:
    print("κανένας αγώνας σε εξέλιξη ή κοντά στην έναρξη", json.dumps(diag, ensure_ascii=False)); sys.exit(3)
doc = {"updatedAt": datetime.datetime.now(ATH).isoformat(timespec="seconds"), "matches": out, "diag": diag}
json.dump(doc, open(sys.argv[1], "w", encoding="utf8"), ensure_ascii=False)
print(json.dumps({"matches": [(x["opp"], x["status"], x["olyScore"], x["oppScore"], x["clock"], x["periods"]) for x in out], "diag": diag}, ensure_ascii=False))
