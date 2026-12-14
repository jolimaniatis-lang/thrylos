#!/usr/bin/env python3
"""Στατιστικά αγώνα μπάσκετ (εκτός Ευρωλίγκας, που έχει δική της πηγή) από το API-Sports (Free: 100 αιτήματα/ημέρα).
Γράφει στο ίδιο matchstats.json με κλειδί "b|<ημερομηνία>|<αντίπαλος>". Κλειδί ΜΟΝΟ από τη μεταβλητή APISPORTS_KEY.
Ανά αγώνα ≤ 1 ανανέωση/6': αναζήτηση 1 + παιχνίδι 1 + ομάδες 1 + παίκτες 1. Σταματά αν μείνουν <15 αιτήματα.
Χρήση: basket_stats.py <matchstats.json>"""
import json, os, re, sys, time, datetime, urllib.request
from zoneinfo import ZoneInfo
ATH = ZoneInfo("Europe/Athens"); H = "v1.basketball.api-sports.io"
key = os.environ.get("APISPORTS_KEY", "")
if not key or len(sys.argv) < 2: sys.exit(0)
path = sys.argv[1]
try: doc = json.load(open(path, encoding="utf8"))
except Exception: doc = {}
doc.setdefault("matches", {})
now = datetime.datetime.now(ATH); today = now.strftime("%Y-%m-%d")
season = json.load(open("data/schedule/season.json", encoding="utf8"))["matches"]
def kick(m):
    mm = re.match(r"^(\d{1,2}):(\d{2})$", m.get("t") or "")
    if not mm: return None
    y, mo, d = map(int, m["d"].split("-"))
    return datetime.datetime(y, mo, d, int(mm[1]), int(mm[2]), tzinfo=ATH)
eur = re.compile(r"euroleague|ευρωλίγκα", re.I)
todo = []
for m in season:
    if m.get("d") != today or m.get("sport") != "basketball" or m.get("gender") == "w" or eur.search(m.get("comp") or ""): continue
    k = kick(m)
    if k and -20*60 <= (now - k).total_seconds() <= 3*3600 + 900: todo.append(m)
if not todo: sys.exit(0)
rem = [99]
def get(p):
    r = urllib.request.urlopen(urllib.request.Request("https://%s/%s" % (H, p), headers={"x-apisports-key": key, "User-Agent": "thrylos"}), timeout=25)
    v = r.headers.get("x-ratelimit-requests-remaining")
    if v and v.isdigit(): rem[0] = int(v)
    d = json.load(r)
    if d.get("errors"): raise RuntimeError(str(d["errors"])[:80])
    return d.get("response", [])
isoly = lambda n: bool(re.search(r"olympia[ck]os", n or "", re.I))
def g(o, *ks):
    for k in ks:
        if not isinstance(o, dict): return None
        o = o.get(k)
    return o
def fr(t, k):
    a, b = g(t, k, "total"), g(t, k, "attempts")
    return "%s/%s" % (a, b) if a is not None and b is not None else None
for m in todo:
    if rem[0] < 15: break
    k = "b|" + m["d"] + "|" + m["opp"]; e = doc["matches"].get(k) or {}
    if e.get("at") and time.time() - e["at"] < 360: continue
    try:
        gid = e.get("gid")
        if not gid:
            kk = kick(m)
            for x in get("games?date=%s&timezone=Europe/Athens" % m["d"]):
                tn = [x["teams"]["home"]["name"], x["teams"]["away"]["name"]]
                if not any(isoly(n) for n in tn): continue
                if kk and x.get("time") and abs(datetime.datetime.strptime(m["d"] + " " + x["time"], "%Y-%m-%d %H:%M").replace(tzinfo=ATH).timestamp() - kk.timestamp()) > 2700: continue
                gid = x["id"]; e["gid"] = gid; break
        if not gid: continue
        e["at"] = time.time()
        gm = get("games?id=%d&timezone=Europe/Athens" % gid)[0]; st = gm["status"]["short"]; e["status"] = st
        if st in ("NS", "PST", "CANC"): doc["matches"][k] = e; continue
        side = lambda tid: "oly" if tid == (gm["teams"]["home"]["id"] if isoly(gm["teams"]["home"]["name"]) else gm["teams"]["away"]["id"]) else "opp"
        oh = isoly(gm["teams"]["home"]["name"]); O, P = ("home", "away") if oh else ("away", "home")
        q = []
        for i in ("quarter_1", "quarter_2", "quarter_3", "quarter_4", "over_time"):
            a, b = g(gm, "scores", O, i), g(gm, "scores", P, i)
            if a is not None and b is not None: q.append("%d-%d" % (a, b))
        e["quarters"] = q
        tm = get("games/statistics/teams?id=%d" % gid); T = {}
        for t in tm: T[side(t["team"]["id"])] = t
        o, p = T.get("oly"), T.get("opp"); rows = []
        if o and p:
            def add(lbl, f):
                a, b = f(o), f(p)
                if a is not None and b is not None: rows.append([lbl, a, b])
            add("Εύστοχα σουτ", lambda t: fr(t, "field_goals")); add("Τρίποντα", lambda t: fr(t, "threepoint_goals")); add("Βολές", lambda t: fr(t, "freethrows_goals"))
            add("Ριμπάουντ", lambda t: g(t, "rebounds", "total")); add("Ασίστ", lambda t: t.get("assists")); add("Κλεψίματα", lambda t: t.get("steals"))
            add("Μπλοκ", lambda t: t.get("blocks")); add("Λάθη", lambda t: t.get("turnovers")); add("Φάουλ", lambda t: t.get("personal_fouls"))
        e["stats"] = rows
        pl = {"oly": [], "opp": []}
        for x in get("games/statistics/players?id=%d" % gid):
            mn = x.get("minutes")
            if not mn or mn in ("0", "00:00"): continue
            pl[side(x["team"]["id"])].append({"name": g(x, "player", "name"), "min": mn, "pts": x.get("points"), "reb": g(x, "rebounds", "total"), "ast": x.get("assists"), "stl": x.get("steals"), "to": x.get("turnovers"), "pf": x.get("fouls") if x.get("fouls") is not None else x.get("personal_fouls")})
        for s in pl: pl[s].sort(key=lambda z: -(z["pts"] or 0))
        e["players"] = pl
        if st in ("FT", "AOT"): e["final"] = True
        doc["matches"][k] = e
    except Exception as ex:
        print("basket_stats:", str(ex)[:100])
doc["updatedAt"] = now.isoformat(timespec="seconds")
json.dump(doc, open(path, "w", encoding="utf8"), ensure_ascii=False)
print("ok", rem[0])
