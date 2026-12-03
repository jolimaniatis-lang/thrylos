#!/usr/bin/env python3
"""Διευθυντής-έλεγχος: ελέγχει ότι πιλότος, GitHub Actions και δεδομένα ανανεώνονται.
Εκτύπωση: γραμμές προβλημάτων (κενό = όλα καλά). Εξοδος 0 πάντα. Χρήση: watchdog.py [--send]"""
import json,os,re,sys,urllib.request,datetime as dt
ATH=dt.timezone(dt.timedelta(hours=2))
now=dt.datetime.now(ATH)
def pu(u):
    if not u:return None
    u=str(u).strip();m=re.match(r"^(\d{1,2})/(\d{1,2})/(\d{4})(?:\s+(\d{1,2}):(\d{2}))?$",u)
    if m:return dt.datetime(int(m[3]),int(m[2]),int(m[1]),int(m[4] or 12),int(m[5] or 0),tzinfo=ATH)
    try:
        d=dt.datetime.fromisoformat(u.replace("Z","+00:00"));return d if d.tzinfo else d.replace(tzinfo=ATH)
    except Exception:return None
def load(p):
    try:return json.load(open(p,encoding="utf8"))
    except Exception:return None
def raw(branch,path):
    repo=os.environ.get("GITHUB_REPOSITORY","jolimaniatis-lang/thrylos")
    try:
        with urllib.request.urlopen(f"https://raw.githubusercontent.com/{repo}/{branch}/{path}",timeout=20) as r:return json.load(r)
    except Exception:return None
P=[]
def age(d):return (now-d).total_seconds()/3600
for k,lim in [("scorers",72),("discipline",72),("rumors",72),("quotes",72),("betting",72),("opponents",96),("amateur",96)]:
    d=load(f"data/schedule/{k}.json");u=pu((d or {}).get("updatedAt"))
    if u is None:P.append(f"{k}: χωρίς ημερομηνία ενημέρωσης")
    elif age(u)>lim:P.append(f"{k}: δεν ανανεώνεται από {u:%d/%m %H:%M} ({int(age(u)/24)} ημ.)")
pl=load("data/schedule/pilot.json") or {}
f=pu(pl.get("finishedAt"))
if f is None or (7<=now.hour<=23 and age(f)>4):P.append("πιλότος: τελευταία ολοκλήρωση "+(f"{f:%d/%m %H:%M}" if f else "άγνωστη"))
if pl.get("blocked"):P.append("πιλότος blocked: "+str(pl["blocked"])[:160])
n=raw("news-data","news.json")
if n is None:P.append("news-data/news.json δεν διαβάζεται")
else:
    t=pu(n.get("updatedAt") or n.get("t"))
    if t and age(t)>3:P.append(f"ειδήσεις RSS: τελευταία ενημέρωση πριν {int(age(t))} ώρες")
s=raw("news-data","schedulefixes.json")
if s is None:P.append("schedulefixes.json δεν υπάρχει")
else:
    g=pu(s.get("updatedAt") or s.get("generatedAt"))
    if g and age(g)>24:P.append(f"έλεγχος προγράμματος: τελευταίος πριν {int(age(g))} ώρες")
    if s.get("fixes") or s.get("adds"):P.append(f"εκκρεμούν στο πρόγραμμα: {len(s.get('fixes') or [])} αλλαγές, {len(s.get('adds') or [])} νέοι αγώνες")
season=load("data/schedule/season.json") or {}
miss=[m for m in season.get("matches",[]) if m.get("d") and m["d"]<now.strftime("%Y-%m-%d") and not m.get("score") and not m.get("postponed")]
if miss:P.append(f"{len(miss)} αγώνες χωρίς σκορ ενώ έχουν παιχτεί (π.χ. {miss[0]['d']} {miss[0].get('opp')})")
out="\n".join(P)
print(out)
if "--send" in sys.argv and out:
    tok=os.environ.get("TELEGRAM_BOT_TOKEN");chat=os.environ.get("TELEGRAM_CHAT_ID")
    if tok and chat:
        txt="🔎 Θρύλος Daily · έλεγχος\n"+out
        req=urllib.request.Request(f"https://api.telegram.org/bot{tok}/sendMessage",data=json.dumps({"chat_id":chat,"text":txt[:3900]}).encode(),headers={"Content-Type":"application/json"})
        try:urllib.request.urlopen(req,timeout=20);print("(στάλθηκε στο Telegram)")
        except Exception as e:print("Telegram σφάλμα:",type(e).__name__)
    else:print("(δεν έχουν οριστεί τα μυστικά Telegram)")
