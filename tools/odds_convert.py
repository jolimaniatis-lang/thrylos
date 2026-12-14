#!/usr/bin/env python3
"""Μετατρέπει την έξοδο του OddsHarvester (oddsportal) σε odds.json για την καρτέλα Στοίχημα.
Μόνο αποδόσεις και η κίνησή τους. Αγώνες του Ολυμπιακού από το season.json (ανδρών· ποδόσφαιρο και μπάσκετ), επόμενες 7 ημέρες.
Χρήση: odds_convert.py <φάκελος_json> <odds.json>"""
import json, glob, os, re, sys, datetime
from zoneinfo import ZoneInfo
ATH = ZoneInfo("Europe/Athens"); UTC = datetime.timezone.utc
src, out = sys.argv[1], sys.argv[2]
now = datetime.datetime.now(ATH); t0 = now.strftime("%Y-%m-%d"); t1 = (now + datetime.timedelta(days=7)).strftime("%Y-%m-%d")
season = json.load(open("data/schedule/season.json", encoding="utf8"))["matches"]
want = [m for m in season if t0 <= m.get("d", "") <= t1 and m.get("sport") in ("football", "basketball") and m.get("gender") != "w" and not m.get("score")]
isoly = lambda n: bool(re.search(r"olympia[ck]os", n or "", re.I))
def num(x):
    try: return float(str(x).replace(",", "."))
    except Exception: return None
recs = []
for f in glob.glob(os.path.join(src, "*.json")):
    try: d = json.load(open(f, encoding="utf8"))
    except Exception: continue
    recs += [r for r in (d if isinstance(d, list) else [d]) if isinstance(r, dict)]
res = []
for m in want:
    for r in recs:
        ht, at = r.get("home_team"), r.get("away_team")
        if not (isoly(ht) or isoly(at)): continue
        try: k = datetime.datetime.strptime(r["match_date"], "%Y-%m-%d %H:%M:%S UTC").replace(tzinfo=UTC).astimezone(ATH)
        except Exception: continue
        if k.strftime("%Y-%m-%d") != m["d"]: continue
        mk = r.get("1x2_market") if m["sport"] == "football" else r.get("home_away_market")
        if not mk: continue
        oh = isoly(ht)  # ο Ολυμπιακός γηπεδούχος στην πηγή
        oly = "Ολυμπιακός"; opp = m["opp"]
        H, A = (oly, opp) if oh else (opp, oly)
        labs = [("1", H), ("X", "Ισοπαλία"), ("2", A)] if m["sport"] == "football" else [("1", H), ("2", A)]
        books = []
        for e in mk:
            items = []
            for i, (key, lab) in enumerate(labs):
                v = num(e.get(key))
                if v is None: items = []; break
                it = {"l": lab, "v": v}
                hb = (e.get("odds_history_data") or [])
                hb = hb[i] if i < len(hb) and isinstance(hb[i], dict) else {}
                op = num((hb.get("opening_odds") or {}).get("odds"))
                hist = [[h.get("timestamp"), num(h.get("odds"))] for h in (hb.get("odds_history") or []) if num(h.get("odds")) is not None]
                if op is None and hist: op = hist[-1][1]
                if op is not None: it["open"] = op
                if hist: it["hist"] = hist[:12]
                items.append(it)
            if items and e.get("bookmaker_name"): books.append({"b": e["bookmaker_name"], "asOf": now.strftime("%d/%m %H:%M"), "items": items})
        if books:
            res.append({"d": m["d"], "t": m.get("t"), "sport": m["sport"], "comp": m.get("comp"), "match": (oly + " – " + opp) if m.get("home", True) else (opp + " – " + oly),
                        "odds": {"books": books[:8], "src": "oddsportal"}})
        break
if not res:
    print("odds_convert: δεν βρέθηκαν αποδόσεις"); sys.exit(0)
json.dump({"updatedAt": now.isoformat(timespec="seconds"), "matches": res}, open(out, "w", encoding="utf8"), ensure_ascii=False)
print("ok", len(res))
