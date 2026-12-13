"""Quels autres sports ont des cotes Unibet FR chez The Odds API ? (liste gratuite, puis 1 credit par sport teste)."""
import json, os, sys, urllib.request
KEY = os.environ["ODDS_API_KEY"]
API = "https://api.the-odds-api.com/v4"
get = lambda p: json.loads(urllib.request.urlopen(f"{API}{p}{'&' if '?' in p else '?'}apiKey={KEY}", timeout=30).read())
sports = get("/sports")
keep = [s for s in sports if s["active"] and not s["has_outrights"] and s["group"] not in ("Soccer", "Basketball", "Tennis", "Politics")]
for s in sports:
    if s["active"] and s["group"] in ("Soccer", "Basketball") and s["key"] not in (
            "soccer_france_ligue_one", "soccer_epl", "soccer_spain_la_liga", "soccer_italy_serie_a", "soccer_germany_bundesliga",
            "soccer_uefa_champs_league", "soccer_uefa_europa_league", "basketball_nba"):
        keep.append(s)
print("ACTIFS :", ", ".join(f"{s['key']}" for s in keep))
want = [k for k in ("icehockey_nhl", "handball_germany_bundesliga", "handball_champions_league", "rugbyunion_top14", "rugbyunion_six_nations",
                    "basketball_euroleague", "soccer_france_ligue_two", "soccer_uefa_europa_conference_league", "americanfootball_nfl",
                    "rugbyunion_champions_cup") if any(s["key"] == k for s in keep)]
print("TESTES :", want)
for k in want:
    try:
        d = get(f"/sports/{k}/odds?regions=fr&markets=h2h&oddsFormat=decimal")
    except Exception as e:
        print(k, "erreur", e); continue
    ub = [e for e in d if any(b["key"] == "unibet_fr" for b in e["bookmakers"])]
    books = sorted({b["key"] for e in d for b in e["bookmakers"]})
    marg = []
    for e in ub:
        b = next(b for b in e["bookmakers"] if b["key"] == "unibet_fr")
        o = [x["price"] for x in b["markets"][0]["outcomes"]]
        marg.append(sum(1 / x for x in o) - 1)
    print(f"{k}: {len(d)} matchs, {len(ub)} avec Unibet, marge Unibet moy {100 * sum(marg) / max(len(marg), 1):.1f} %, books {books}")
