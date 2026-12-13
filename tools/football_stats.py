#!/usr/bin/env python3
"""Στατιστικά αγώνα ποδοσφαίρου (ανδρών) από το API-Sports (Free: 100 αιτήματα/ημέρα για το ποδόσφαιρο).
Γράφει matchstats.json (στο branch live-data). Κλειδί ΜΟΝΟ από τη μεταβλητή APISPORTS_KEY.
Όριο: ανά αγώνα ≤ 1 ανανέωση/6' (events+statistics = 2 αιτήματα) + 1 για συνθέσεις + 1 αναζήτηση + 4 στο τέλος· σταματά αν μείνουν <12 αιτήματα.
Χρήση: football_stats.py <matchstats.json>"""
import json, os, re, sys, time, datetime, urllib.request
from zoneinfo import ZoneInfo
ATH = ZoneInfo("Europe/Athens"); H = "v3.football.api-sports.io"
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
todo = []
for m in season:
    if m.get("d") != today or m.get("sport") != "football" or m.get("gender") == "w": continue
    k = kick(m)
    if k and -20*60 <= (now - k).total_seconds() <= 3*3600 + 900: todo.append(m)
# Συμπλήρωση: αγώνες των τελευταίων 14 ημερών χωρίς τελικά στατιστικά (ένας ανά εκτέλεση, μόνο αν περισσεύουν αιτήματα)
lo = (now - datetime.timedelta(days=14)).strftime("%Y-%m-%d")
catch = sorted((m for m in season if m.get("sport") == "football" and m.get("gender") != "w" and lo <= m.get("d", "") < today
                and (m.get("score") or m.get("res")) and not (doc["matches"].get(m["d"] + "|" + m["opp"]) or {}).get("final")), key=lambda m: m["d"], reverse=True)[:1]
if not todo and not catch: sys.exit(0)
rem = [99]
def get(p):
    r = urllib.request.urlopen(urllib.request.Request("https://%s/%s" % (H, p), headers={"x-apisports-key": key, "User-Agent": "thrylos"}), timeout=25)
    v = r.headers.get("x-ratelimit-requests-remaining")
    if v and v.isdigit(): rem[0] = int(v)
    d = json.load(r)
    if d.get("errors"): raise RuntimeError(str(d["errors"])[:80])
    return d.get("response", [])
isoly = lambda n: bool(re.fullmatch(r"olympia[ck]os( piraeus)?", (n or "").strip(), re.I))
LAB = {"Ball Possession": "Κατοχή", "Total Shots": "Τελικές", "Shots on Goal": "Στην εστία", "Corner Kicks": "Κόρνερ", "Fouls": "Φάουλ",
       "Offsides": "Οφσάιντ", "Yellow Cards": "Κίτρινες", "Red Cards": "Κόκκινες", "Total passes": "Πάσες", "Passes %": "Ακρίβεια πασών", "Goalkeeper Saves": "Επεμβάσεις", "Blocked Shots": "Μπλοκαρισμένες", "Shots insidebox": "Μέσα στην περιοχή", "expected_goals": "Αναμενόμενα γκολ (xG)"}
for m in todo + catch:
    if rem[0] < (12 if m in todo else 40): break
    k = m["d"] + "|" + m["opp"]; e = doc["matches"].get(k) or {}
    if e.get("final"): continue
    if e.get("at") and time.time() - e["at"] < 360: continue
    try:
        fid = e.get("fid")
        if not fid:
            kk = kick(m)
            for x in get("fixtures?date=%s&timezone=Europe/Athens" % m["d"]):
                tn = [x["teams"]["home"]["name"], x["teams"]["away"]["name"]]
                if not any(isoly(n) for n in tn) or x["league"]["name"] == "Super League 2": continue
                if kk and abs(datetime.datetime.fromisoformat(x["fixture"]["date"]).timestamp() - kk.timestamp()) > 2700: continue
                fid = x["fixture"]["id"]; e["fid"] = fid; e["oly_home"] = isoly(tn[0]); break
        if not fid: continue
        e["at"] = time.time(); oh = e.get("oly_home", True)
        fx = get("fixtures?id=%d&timezone=Europe/Athens" % fid)[0]; st = fx["fixture"]["status"]["short"]
        e["status"] = st
        if st in ("NS", "TBD", "PST", "CANC"): doc["matches"][k] = e; continue
        side = lambda tname: "oly" if isoly(tname) else "opp"
        ev = []
        for x in get("fixtures/events?fixture=%d" % fid):
            if x["type"] not in ("Goal", "Card", "subst") or x["detail"] == "Missed Penalty": continue
            mn = x["time"]["elapsed"] + (x["time"].get("extra") or 0)
            ev.append({"min": mn, "t": x["type"], "d": x["detail"], "p": x["player"]["name"], "a": (x.get("assist") or {}).get("name"), "s": side(x["team"]["name"])})
        e["events"] = ev
        sts = get("fixtures/statistics?fixture=%d" % fid); rows = {}
        for t in sts:
            for s in t["statistics"]:
                if s["type"] in LAB: rows.setdefault(s["type"], {})[side(t["team"]["name"])] = s["value"]
        e["stats"] = [[LAB[t], rows[t].get("oly"), rows[t].get("opp")] for t in LAB if t in rows]
        if not e.get("lineups"):
            lu = {}
            for t in get("fixtures/lineups?fixture=%d" % fid):
                lu[side(t["team"]["name"])] = {"formation": t.get("formation"), "coach": (t.get("coach") or {}).get("name"), "xi": [{"n": p["player"].get("number"), "name": p["player"]["name"]} for p in t.get("startXI", [])]}
            if lu: e["lineups"] = lu
        if st in ("FT", "AET", "PEN") and rem[0] >= 12:
            pl = {}
            for t in get("fixtures/players?fixture=%d" % fid):
                arr = []
                for p in t["players"]:
                    s0 = p["statistics"][0]; r = s0["games"].get("rating")
                    try: rt = float(r)
                    except Exception: continue
                    arr.append({"name": p["player"]["name"], "rating": rt, "goals": s0["goals"].get("total") or 0, "assists": s0["goals"].get("assists") or 0, "min": s0["games"].get("minutes")})
                pl[side(t["team"]["name"])] = sorted(arr, key=lambda z: -z["rating"])[:30]
            e["players"] = pl; e["final"] = True
        doc["matches"][k] = e
    except Exception as ex:
        print("football_stats:", str(ex)[:100])
doc["updatedAt"] = now.isoformat(timespec="seconds")
json.dump(doc, open(path, "w", encoding="utf8"), ensure_ascii=False)
print("ok", rem[0])
