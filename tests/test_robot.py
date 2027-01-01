"""Tests du robot : reglement des paris, correspondance des equipes, notifications, combines.

Lancement : python tests/test_robot.py   (aucun acces reseau, aucun credit)
"""
import json
import os
import sys
import time
import unittest
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "robot"))
os.environ["NO_NOTIFY"] = "1"
import run  # noqa: E402
import learn  # noqa: E402
from teams import to_fd  # noqa: E402


def leg(market, **kw):
    d = dict(match_id=kw.pop("mid", "m1"), market=market, label=market, home="Lens", away="Lille", league="Ligue 1",
             div="F1", kickoff=kw.pop("kickoff", "2026-10-25T16:00:00Z"), odds=1.8, p=0.55, ev=-0.05, src="unibet")
    d.update(kw)
    return d


class Reglement(unittest.TestCase):
    def test_1n2(self):
        self.assertTrue(run.leg_result(leg("1"), 2, 1))
        self.assertFalse(run.leg_result(leg("1"), 1, 1))
        self.assertTrue(run.leg_result(leg("N"), 0, 0))
        self.assertTrue(run.leg_result(leg("2"), 0, 3))

    def test_buts(self):
        self.assertTrue(run.leg_result(leg("+2.5"), 2, 1))
        self.assertFalse(run.leg_result(leg("+2.5"), 1, 1))
        self.assertTrue(run.leg_result(leg("-3.5"), 2, 1))
        self.assertFalse(run.leg_result(leg("-3.5"), 3, 1))
        self.assertTrue(run.leg_result(leg("+1.5"), 1, 1))
        self.assertFalse(run.leg_result(leg("-4.5"), 4, 1))

    def test_handicap(self):
        self.assertTrue(run.leg_result(leg("H1"), 3, 1))
        self.assertFalse(run.leg_result(leg("H1"), 2, 1))
        self.assertTrue(run.leg_result(leg("H2"), 0, 2))

    def test_double_chance_et_btts(self):
        self.assertTrue(run.leg_result(leg("1N"), 1, 1)); self.assertFalse(run.leg_result(leg("1N"), 0, 1))
        self.assertTrue(run.leg_result(leg("N2"), 0, 2)); self.assertTrue(run.leg_result(leg("12"), 3, 1))
        self.assertFalse(run.leg_result(leg("12"), 2, 2))
        self.assertTrue(run.leg_result(leg("BTTS"), 1, 1)); self.assertFalse(run.leg_result(leg("BTTS"), 2, 0))
        self.assertTrue(run.leg_result(leg("NBTTS"), 2, 0))

    def test_etoiles(self):
        # cote 2,0 (style par defaut, cible ~2,1), 5 % de marge par selection : tres interessant
        self.assertEqual(run.stars(0.95 ** 2 / 2.0, 1 - 0.95 ** 2, 2), 3)
        # meme cote, 12 % de marge par selection : le prix fait baisser la note
        self.assertEqual(run.stars(0.88 ** 2 / 2.0, 1 - 0.88 ** 2, 2), 2)
        # cote 6 alors que le style vise ~2 : bon prix mais hors de ton style
        self.assertEqual(run.stars(0.95 ** 3 / 6.0, 1 - 0.95 ** 3, 3), 2)
        # cote 6 et marge de 12 % : aucun critere
        self.assertEqual(run.stars(0.88 ** 3 / 6.0, 1 - 0.88 ** 3, 3), 1)
        # marge habituelle d'Unibet (11 %) et cote dans le style : 2 etoiles
        self.assertEqual(run.stars(0.89 ** 2 / 2.1, 1 - 0.89 ** 2, 2), 2)
        # le style « gros gain » fait monter les grosses cotes
        self.assertGreater(run.interest(0.95 ** 3 / 4.0, 1 - 0.95 ** 3, 3, style=1), run.interest(0.95 ** 3 / 4.0, 1 - 0.95 ** 3, 3, style=0))

    def test_settle_combine(self):
        legs = [leg("1", mid="a"), leg("-3.5", mid="b")]
        h = {"combos": [dict(id="t", status="en attente", legs=legs, kind="x2", odds=3, p=.3, stake=2, day="2026-10-25")]}
        run.settle(h, None, {}, {"a": (2, 0), "b": (1, 1)})
        self.assertEqual(h["combos"][0]["status"], "gagne")
        legs2 = [leg("1", mid="a"), leg("-3.5", mid="b")]
        h2 = {"combos": [dict(id="u", status="en attente", legs=legs2, kind="x2", odds=3, p=.3, stake=2, day="2026-10-25")]}
        run.settle(h2, None, {}, {"a": (2, 0), "b": (3, 2)})
        self.assertEqual(h2["combos"][0]["status"], "perdu")
        self.assertEqual(legs2[1]["score"], "3-2")

    def test_settle_partiel(self):
        legs = [leg("1", mid="a"), leg("+2.5", mid="b")]
        legs[1]["kickoff"] = (run.NOW - timedelta(hours=3)).isoformat()   # match recent, pas encore de resultat
        h = {"combos": [dict(id="t", status="en attente", legs=legs, kind="x2", odds=3, p=.3, stake=2, day="2026-10-25")]}
        run.settle(h, None, {}, {"a": (2, 0)})
        self.assertEqual(h["combos"][0]["status"], "en attente")
        self.assertTrue(legs[0]["won"])
        self.assertNotIn("won", legs[1])


class Equipes(unittest.TestCase):
    def test_espn(self):
        for a, b in [("Paris Saint Germain", "Paris Saint-Germain"), ("FC Schalke 04", "Schalke 04"),
                     ("Borussia Monchengladbach", "Borussia Mönchengladbach"), ("Inter Milan", "Internazionale"),
                     ("RC Lens", "Lens"), ("Atlético Madrid", "Atlético Madrid"), ("AS Monaco", "AS Monaco")]:
            self.assertGreater(run._team_score(a, b), 0, f"{a} / {b}")
        self.assertEqual(run._team_score("Lens", "Lille"), 0)

    def test_football_data(self):
        names = {"Paris SG", "Lens", "Monaco", "Nott'm Forest", "Ath Madrid", "M'gladbach"}
        self.assertEqual(to_fd("Paris Saint Germain", names), "Paris SG")
        self.assertEqual(to_fd("RC Lens", names), "Lens")
        self.assertEqual(to_fd("Nottingham Forest", names), "Nott'm Forest")
        self.assertEqual(to_fd("Borussia Monchengladbach", names), "M'gladbach")


class Notifications(unittest.TestCase):
    def setUp(self):
        self.sent = []
        self._notify = run.notify
        run.notify = lambda title, msg, *a: self.sent.append(title)

    def tearDown(self):
        run.notify = self._notify

    def test_seulement_les_tickets_joues(self):
        h = {"combos": [dict(id="A", kind="x2", odds=2.5, status="gagne", legs=[leg("1", won=True, score="1-0")]),
                        dict(id="B", kind="x2", odds=2.0, status="perdu", legs=[leg("1", won=False, score="0-1")])]}
        run.notify_settled({"A": "en attente", "B": "en attente"}, h, {"A": {"mise": 2, "odds": 2.5}})
        self.assertEqual(len(self.sent), 1)
        self.assertIn("5,00", self.sent[0])

    def test_pas_de_doublon(self):
        h = {"combos": [dict(id="A", kind="x2", odds=2.5, status="gagne", legs=[leg("1", won=True)])]}
        run.notify_settled({"A": "gagne"}, h, {"A": {"mise": 2, "odds": 2.5}})
        self.assertEqual(self.sent, [])

    def test_sync_joues(self):
        now = time.time()
        msgs = [{"event": "message", "time": now - 50, "message": json.dumps({"action": "add", "id": "A", "mise": 2, "odds": 2.5})},
                {"event": "message", "time": now - 40, "message": json.dumps({"action": "add", "id": "B", "mise": 1, "odds": 30})},
                {"event": "message", "time": now - 30, "message": json.dumps({"action": "remove", "id": "B"})}]
        old = run.http_get
        run.http_get = lambda url, **k: ("\n".join(json.dumps(m) for m in msgs).encode(), {})
        try:
            meta = {}
            run.sync_played(meta)
            self.assertEqual(set(meta["played"]), {"A"})
        finally:
            run.http_get = old


class Championnats(unittest.TestCase):
    def test_coupes_europe(self):
        self.assertIn("soccer_uefa_europa_league", run.LEAGUES)
        self.assertEqual(run.ESPN_LEAGUE["EL"], "uefa.europa")
        self.assertEqual(run.ESPN_LEAGUE["CL"], "uefa.champions")


class ArrondiUnibet(unittest.TestCase):
    def test_cote_totale(self):
        legs = [dict(odds=1.70, p=.5, ev=0, match_id="a", market="1"), dict(odds=1.45, p=.5, ev=0, match_id="b", market="1")]
        self.assertEqual(run.make_combo("2026-11-03", "x2", legs)["odds"], 2.47)


class Combines(unittest.TestCase):
    def match(self, i, o1, oN, o2, p1, pN):
        sel = [dict(market="1", label="Victoire", odds=o1, src="unibet", p=p1),
               dict(market="N", label="Nul", odds=oN, src="unibet", p=pN),
               dict(market="2", label="Victoire ext", odds=o2, src="unibet", p=1 - p1 - pN),
               dict(market="+2.5", label="Plus de 2,5 buts", odds=1.7, src="pmu", p=0.56),
               dict(market="-2.5", label="Moins de 2,5 buts", odds=2.1, src="pmu", p=0.44)]
        for s in sel:
            s["ev"] = s["p"] * s["odds"] - 1
        k = (run.NOW + timedelta(hours=3 + i)).isoformat()
        return dict(id=f"m{i}", league="Ligue 1", div="F1", kickoff=k, day="2026-11-01", home=f"H{i}", away=f"A{i}",
                    fd_home=None, fd_away=None, sel=sel)

    def test_combines_du_jour(self):
        ms = [self.match(i, 1.4 + i * 0.1, 4.0, 6.0, 0.62 - i * 0.03, 0.22) for i in range(8)]
        cs = run.combos_for_day("2026-11-01", ms)
        kinds = [c["kind"] for c in cs]
        self.assertIn("x2", kinds)
        for c in cs:
            self.assertEqual(len({l["match_id"] for l in c["legs"]}), len(c["legs"]), "deux selections du meme match")
            prod = float(__import__("numpy").prod([l["odds"] for l in c["legs"]]))
            self.assertLessEqual(abs(c["odds"] - prod), 0.005 + 1e-9)
            if c["kind"] == "folie":
                self.assertTrue(15 <= c["odds"] <= 40)
                self.assertEqual(c["stake"], 1)


class Apprentissage(unittest.TestCase):
    """Amelioration continue (learn.py) : jeux synthetiques, aucun reseau."""

    def store(self, n, pm_good, bias=0.0, seed=1):
        import numpy as np
        rng = np.random.default_rng(seed)
        st = learn.new_store()
        for i in range(n):
            lh, la = rng.uniform(0.8, 2.2), rng.uniform(0.6, 1.8)
            truth = learn.vec(run.score_matrix(lh, la))
            noisy = learn.vec(run.score_matrix(lh * rng.uniform(0.75, 1.3), la * rng.uniform(0.75, 1.3)))
            pk = noisy if pm_good else truth
            pm = truth if pm_good else noisy
            hg, ag = int(rng.poisson(lh)), int(rng.poisson(la))
            if bias and rng.random() < bias and hg == ag:   # moins de nuls que prevu
                hg += 1
            d = (run.NOW - timedelta(days=int(rng.integers(1, 300)))).date().isoformat()
            st["preds"][f"x{i}"] = dict(d=d, k=d + "T15:00:00Z", div="F1", lg="Ligue 1", h="A", a="B", pm=pm, pk=pk, pr=pk,
                                        res=[hg, ag], src="backtest")
        return st

    def test_poids_suit_le_meilleur(self):
        bon = learn.learn_params(self.store(1500, pm_good=True), run.NOW)
        mauvais = learn.learn_params(self.store(1500, pm_good=False), run.NOW)
        self.assertGreater(bon["w_model"], learn.W_PRIOR)
        self.assertLess(mauvais["w_model"], learn.W_PRIOR)
        self.assertLessEqual(bon["w_model"], learn.W_MAX)

    def test_prudence_petit_echantillon(self):
        p = learn.learn_params(self.store(60, pm_good=False), run.NOW)
        self.assertGreater(p["w_model"], 0.12)                       # 60 matchs : on bouge a peine
        self.assertTrue(all(v == 0 for v in p["offsets"].values()))  # pas de correction sur si peu

    def test_correction_si_ecart_net(self):
        p = learn.learn_params(self.store(2500, pm_good=False, bias=0.5), run.NOW)
        self.assertLess(p["offsets"]["nul"], 0)                      # nuls surestimes : correction a la baisse
        self.assertGreaterEqual(p["offsets"]["nul"], -learn.CAL_MAX)
        sain = learn.learn_params(self.store(2500, pm_good=False), run.NOW)
        self.assertEqual(sain["offsets"]["nul"], 0.0)                # pas d'ecart : pas de correction

    def test_ajustement_coherent(self):
        p = run.probs(run.score_matrix(1.5, 1.1))
        q = learn.adjust_probs(p, {"nul": -0.2, "buts": 0.1, "hcp": -0.2})
        self.assertAlmostEqual(q["p1"] + q["pN"] + q["p2"], 1, places=6)
        self.assertLess(q["pN"], p["pN"]); self.assertGreater(q["pO"], p["pO"])
        self.assertLessEqual(q["h1"], q["p1"])
        self.assertIs(learn.adjust_probs(p, {}), p)

    def test_metriques_et_tickets(self):
        st = self.store(400, pm_good=False)
        st["preds"]["futur"] = dict(d="2099-01-01", k="2099-01-01T15:00:00Z", div="F1", lg="Ligue 1", h="A", a="B",
                                    pm=None, pk=[.4, .3, .3, .7, .5, .3, .5, .2, .1], pr=[.4, .3, .3, .7, .5, .3, .5, .2, .1], src="live")
        prm = learn.learn_params(st, run.NOW)
        h = {"combos": [dict(id=str(i), kind="x2", status="gagne" if i < 3 else "perdu", p=0.35, replaced=False,
                             legs=[leg("1", won=i < 5), leg("+2.5", mid="m2", won=True)]) for i in range(13)]}
        m = learn.metrics(st, prm, h, run.NOW)
        self.assertEqual(m["counts"]["pending"], 1)
        self.assertEqual(len(m["families"]), 6)
        self.assertTrue(m["calibration"] and m["lessons"])
        t = m["tickets"]["tickets"]
        self.assertEqual((t["n"], t["observes"]), (13, 3))
        self.assertEqual(learn.verdict(t["z"]), "hasard")             # 3 sur 13 pour 4,6 attendus : la chance
        json.dumps(m)                                                 # ecrivable tel quel dans model.json

    def test_journal_ne_reecrit_pas_un_match_regle(self):
        st = learn.new_store()
        st["preds"]["a"] = dict(d="2026-11-01", res=[1, 0])
        learn.record(st, "a", dict(d="2026-11-01"), None, [.5] * 9, [.5] * 9)
        self.assertEqual(st["preds"]["a"]["res"], [1, 0])



class TestCredits(unittest.TestCase):
    def test_apres_midi_selon_credits(self):
        now = datetime(2026, 11, 7, 16, 45, tzinfo=run.PARIS)
        self.assertTrue(run.afternoon_affordable({"credits_remaining": 380}, now))
        self.assertFalse(run.afternoon_affordable({"credits_remaining": 200}, now))
        self.assertTrue(run.afternoon_affordable({"credits_remaining": 40}, datetime(2026, 11, 29, 16, 45, tzinfo=run.PARIS)))


class TestKickoff(unittest.TestCase):
    def test_une_notif_par_match_joue(self):
        now = run.NOW
        leg = {"match_id": "mk", "home": "Toulouse", "away": "Strasbourg", "label": "Plus de 2,5 buts",
               "kickoff": (now + timedelta(minutes=5)).isoformat().replace("+00:00", "Z")}
        c1 = {"id": "t1", "status": "en attente", "legs": [dict(leg)]}
        c2 = {"id": "t2", "status": "en attente", "legs": [dict(leg, label="Toulouse ou nul")]}
        loin = {"id": "t3", "status": "en attente", "legs": [dict(leg, match_id="m2", kickoff=(now + timedelta(hours=3)).isoformat())]}
        meta = {"played": {"t1": {"mise": 2}, "t2": {"mise": 1, "snap": c2}, "t3": {"mise": 1}}}
        sent = []
        old = run.notify
        run.notify = lambda title, msg, *a, **k: sent.append((title, msg))
        try:
            self.assertTrue(run.notify_kickoffs(meta, {"combos": [c1, loin]}))
            self.assertFalse(run.notify_kickoffs(meta, {"combos": [c1, loin]}))   # pas deux fois
        finally:
            run.notify = old
        self.assertEqual(len(sent), 1)
        self.assertIn("Toulouse - Strasbourg", sent[0][0])
        self.assertIn("Plus de 2,5 buts, Toulouse ou nul", sent[0][1])


class TestRecap(unittest.TestCase):
    def test_recap_dimanche_soir(self):
        old_now, old_notify = run.NOW, run.notify
        sent = []
        run.NOW = datetime(2026, 11, 8, 23, 20, tzinfo=run.PARIS)
        run.notify = lambda title, msg, *a, **k: sent.append((title, msg))
        try:
            leg = {"label": "Plus de 2,5 buts", "home": "A", "away": "B"}
            g = {"id": "g", "day": "2026-11-07", "kind": "x2", "status": "gagne", "odds": 2.5, "legs": [leg]}
            p = {"id": "p", "day": "2026-11-08", "kind": "x2", "status": "perdu", "odds": 2.0, "legs": [leg]}
            vieux = {"id": "v", "day": "2026-11-01", "kind": "x2", "status": "gagne", "odds": 3.0, "legs": [leg]}
            meta = {"played": {"g": {"mise": 2, "odds": 2.5}, "p": {"mise": 1, "odds": 2.0}, "v": {"mise": 5, "odds": 3.0}}}
            h = {"combos": [g, p, vieux]}
            self.assertTrue(run.weekly_recap(meta, h))
            self.assertFalse(run.weekly_recap(meta, h))   # une seule fois par semaine
            run.NOW = datetime(2026, 11, 8, 20, 0, tzinfo=run.PARIS)
            self.assertFalse(run.weekly_recap({"played": meta["played"]}, h))   # trop tot
        finally:
            run.NOW, run.notify = old_now, old_notify
        self.assertEqual(len(sent), 1)
        self.assertIn("du 2 au 8 novembre : +2,00 €", sent[0][0])
        self.assertIn("Misé 3,00 €, récupéré 5,00 €", sent[0][1])
        self.assertIn("robot : 1 gagné sur 2", sent[0][1])


class TestBackup(unittest.TestCase):
    def test_reassemble_les_morceaux(self):
        import tempfile
        old_get, old_data = run.http_get, run.DATA
        run.DATA = tempfile.mkdtemp()
        def ev(t, d):
            return json.dumps({"event": "message", "time": t, "message": json.dumps(d) if isinstance(d, dict) else d})
        msgs = [ev(10, {"b": "aa", "i": 1, "n": 2, "d": "CD=="}), ev(9, {"b": "aa", "i": 0, "n": 2, "d": "1.AB"}),
                ev(11, {"b": "bb", "i": 0, "n": 3, "d": "1.XX"}),          # incomplete
                ev(12, "pas du json"), ev(13, {"b": "cc", "i": 0, "n": 1, "d": "<script>"})]   # rejete
        run.http_get = lambda url, **k: ("\n".join(msgs).encode(), {})
        try:
            self.assertTrue(run.sync_backup())
            self.assertFalse(run.sync_backup())   # deja range
            saves = run.load("backup.json", {})["saves"]
        finally:
            run.http_get, run.DATA = old_get, old_data
        self.assertEqual([(s["id"], s["blob"]) for s in saves], [("aa", "1.ABCD==")])


class TestAutresSports(unittest.TestCase):
    def test_cote_estimee_charge_l_outsider(self):
        est = run.fr_estimate([0.788, 0.212], 1.139)
        self.assertAlmostEqual(sum(1 / x for x in est), 1.139, delta=0.01)
        self.assertLess(est[0], 1 / 0.788)               # favori un peu moins paye
        self.assertLess(est[1] / (1 / 0.212), est[0] / (1 / 0.788))   # outsider bien plus taxe (comme unibet.fr)

    def test_handicap_points(self):
        self.assertTrue(run.leg_result({"market": "HC1:-7.5"}, 110, 100))
        self.assertFalse(run.leg_result({"market": "HC1:-7.5"}, 105, 100))
        self.assertTrue(run.leg_result({"market": "HC2:+7.5"}, 105, 100))
        self.assertTrue(run.leg_result({"market": "+220.5"}, 112, 110))
        # handicap Unibet (1N2 Handicap, ligne entiere) : l'egalite fait perdre
        self.assertTrue(run.leg_result({"market": "HR2:-1"}, 114, 116))
        self.assertFalse(run.leg_result({"market": "HR2:-2"}, 114, 116))
        self.assertTrue(run.leg_result({"market": "HR1:+4"}, 100, 103))
        self.assertFalse(run.leg_result({"market": "HR1:+4"}, 100, 104))

    def test_nba_depuis_espn(self):
        k = (run.NOW + timedelta(hours=5)).strftime("%Y-%m-%dT%H:%MZ")
        ev = {"events": [{"id": "1", "date": k, "competitions": [{"status": {"type": {"state": "pre"}}, "competitors": [
            {"homeAway": "home", "team": {"displayName": "Philadelphia 76ers", "shortDisplayName": "76ers"}},
            {"homeAway": "away", "team": {"displayName": "Toronto Raptors", "shortDisplayName": "Raptors"}}],
            "odds": [{"moneyline": {"home": {"close": {"odds": "-270"}}, "away": {"close": {"odds": "+221"}}},
                      "pointSpread": {"home": {"close": {"line": "-7.5", "odds": "-103"}}, "away": {"close": {"line": "+7.5", "odds": "-118"}}},
                      "total": {"over": {"close": {"line": "o223.5", "odds": "-112"}}, "under": {"close": {"line": "u223.5", "odds": "-108"}}}}]}]}]}
        old = run.http_get
        run.http_get = lambda url, **kw: (json.dumps(ev).encode(), {})
        try:
            ms = run.nba_matches(run.NOW + timedelta(days=2), {("Philadelphia 76ers", "Toronto Raptors"): (1.34, 2.85)})
        finally:
            run.http_get = old
        self.assertEqual(len(ms), 1)
        sel = {s["market"]: s for s in ms[0]["sel"]}
        self.assertEqual((sel["1"]["odds"], sel["1"]["src"]), (1.34, "unibet"))
        self.assertNotIn("HC1:-7.5", sel)              # Unibet n'a pas de ligne en ,5
        self.assertIn("HR1:-7", sel)                     # -7,5 devient [-7] au 1N2 Handicap
        self.assertIn("HR2:+8", sel)                     # +7,5 devient [+8]
        self.assertIn("temps réglementaire", sel["HR1:-7"]["label"])
        self.assertLess(sel["HR1:-7"]["p"], sel["HR2:+8"]["p"] + 0.2)
        self.assertIn("+223.5", sel)
        self.assertEqual(sel["HR1:-7"]["src"], "estimee")
        self.assertEqual(ms[0]["sport"], "basket")

    def test_tennis_resultat_espn(self):
        k = "2026-11-11T10:00Z"
        comp = {"date": k, "status": {"type": {"completed": True, "state": "post"}}, "competitors": [
            {"athlete": {"displayName": "Ugo Humbert"}, "winner": False, "linescores": [{"winner": True}, {"winner": False}, {"winner": False}]},
            {"athlete": {"displayName": "Lorenzo Musetti"}, "winner": True, "linescores": [{"winner": False}, {"winner": True}, {"winner": True}]}]}
        boards = {("tennis/atp", d): [{"groupings": [{"grouping": {"displayName": "Men's Singles"}, "competitions": [comp]}]}] for d in ("20261110", "20261111", "20261112")}
        l = {"div": "ATP", "kickoff": "2026-11-11T09:30:00Z", "home": "Lorenzo Musetti", "away": "Ugo Humbert", "market": "1"}
        self.assertEqual(run.espn_other_score(l, boards), (2, 1))

    def test_un_sport_par_ticket(self):
        k = (run.NOW + timedelta(hours=5)).isoformat()
        day = run.paris_day(k)
        def m(i, sport, odds):
            return {"id": f"m{i}", "sport": sport, "league": sport, "div": sport, "kickoff": k, "day": day, "home": f"H{i}", "away": f"A{i}",
                    "fd_home": None, "fd_away": None, "sel": [{"market": "1", "label": "x", "odds": odds, "src": "unibet", "p": 0.97 / odds, "ev": -0.03}]}
        ms = [m(1, "foot", 1.5), m(2, "foot", 1.6), m(3, "basket", 1.5), m(4, "basket", 1.55), m(5, "tennis", 1.45)]
        cands, _ = run.candidates(day, ms)
        self.assertTrue(cands)
        for c in cands:   # chaque ticket : un seul sport, sauf ceux marques « mix »
            self.assertEqual(len({l["sport"] for l in c["legs"]}) > 1, bool(c.get("mix")))
        self.assertTrue(any(c.get("mix") for c in cands))
        for c in run.combos_for_day(day, ms):   # les tickets du robot restent d'un seul sport
            self.assertFalse(c.get("mix"))
        self.assertTrue(any(c.get("mix") for c in run.alts_for_day(day, ms, set())))


class TestOddsPapi(unittest.TestCase):
    def test_actualise_le_1n2_unibet(self):
        k = "2026-11-21T15:00:00Z"
        events = {"a": {"home_team": "Paris Saint Germain", "away_team": "Le Havre", "commence_time": k,
                        "bookmakers": [{"key": "unibet_fr", "markets": [{"key": "h2h", "outcomes": [{"name": "Paris Saint Germain", "price": 1.2}]},
                                                                         {"key": "totals", "outcomes": []}]}]},
                  "b": {"home_team": "Lyon", "away_team": "Nice", "commence_time": k, "bookmakers": []},
                  "c": {"home_team": "Brest", "away_team": "Metz", "commence_time": k, "bookmakers": []}}
        ops = [{"start": "2026-11-21T15:00:00.000Z", "home": "Paris Saint-Germain", "away": "Le Havre AC", "odds": (1.27, 4.5, 5.8)},
               {"start": "2026-11-21T15:05:00.000Z", "home": "Olympique Lyonnais", "away": "OGC Nice", "odds": (2.0, 3.3, 2.65)}]
        self.assertEqual(run.apply_op(events, ops), 2)
        o = run.extract(events["a"])
        self.assertEqual(o["h2h"], (1.27, 4.5, 5.8))
        self.assertEqual(o["h2h_src"], "unibet")
        self.assertIn("totals", [m["key"] for m in events["a"]["bookmakers"][0]["markets"]])   # les buts restent
        self.assertEqual(run.extract(events["b"])["h2h"], (2.0, 3.3, 2.65))
        self.assertNotIn("h2h", run.extract(events["c"]))   # pas trouve : inchange

    def test_quota_du_mois(self):
        meta = {"oddspapi": {"month": run.NOW.strftime("%Y-%m"), "used": run.OP_LIMIT}}
        with self.assertRaises(RuntimeError):
            run.op_get(meta, "/sports")


class TestCorrections(unittest.TestCase):
    def test_apprend_des_cotes_saisies(self):
        import tempfile
        old_get, old_data = run.http_get, run.DATA
        run.DATA = tempfile.mkdtemp()
        msgs = [json.dumps({"event": "message", "id": f"e{i}", "time": i, "message": json.dumps(
            {"sport": "foot", "k": "total", "src": "pmu", "est": 1.80, "real": 1.72})}) for i in range(6)]
        msgs.append(json.dumps({"event": "message", "id": "faux", "time": 9, "message": json.dumps(
            {"sport": "foot", "k": "total", "src": "pmu", "est": 1.80, "real": 9.0})}))   # aberrant : ignore
        run.http_get = lambda url, **k: ("\n".join(msgs).encode(), {})
        try:
            adj = run.sync_corrections()
        finally:
            run.http_get, run.DATA = old_get, old_data
        self.assertAlmostEqual(adj["foot|total|pmu"], round(1.72 / 1.80, 3))
        m = {"sport": "foot", "sel": [{"market": "+2.5", "odds": 1.80, "src": "pmu", "p": 0.53, "ev": 0},
                                      {"market": "1", "odds": 1.60, "src": "unibet", "p": 0.6, "ev": 0}]}
        run.apply_adjust([m], adj)
        self.assertEqual(m["sel"][0]["odds"], 1.72)
        self.assertEqual(m["sel"][0]["raw_odds"], 1.80)
        self.assertEqual(m["sel"][1]["odds"], 1.60)   # les cotes Unibet ne bougent pas


class TestJournalAutres(unittest.TestCase):
    def test_journal_et_resume(self):
        import tempfile
        old_data, old_score = run.DATA, run.espn_other_score
        run.DATA = tempfile.mkdtemp()
        k = (run.NOW - timedelta(hours=5)).isoformat().replace("+00:00", "Z")
        ms = [{"id": f"nba-{i}", "sport": "basket", "div": "NBA", "kickoff": k, "home": f"H{i}", "away": f"A{i}",
               "sel": [{"market": "1", "p": 0.7, "odds": 1.35}]} for i in range(4)]
        run.espn_other_score = lambda l, boards: (110, 100) if l["home"] != "H3" else (90, 100)
        try:
            s = run.other_journal(ms)
        finally:
            run.DATA, run.espn_other_score = old_data, old_score
        self.assertEqual(s["basket"]["n"], 4)
        self.assertEqual(s["basket"]["fav"], 0.75)
        self.assertEqual(s["basket"]["bins"][0]["f"], 0.75)


class TestChiffrement(unittest.TestCase):
    def test_paris_joues_chiffres(self):
        import tempfile
        old = (run.CODE, run.DATA, run.http_get)
        run.CODE, run.DATA = "4X8DQ9NE7SR7F6JK", tempfile.mkdtemp()
        try:
            meta = {"played": {"t1": {"mise": 2, "odds": 2.1, "t": run.NOW.timestamp()}}}
            run.save_meta(meta)
            raw = run.load("meta.json", {})
            self.assertNotIn("played", raw)
            self.assertNotIn("mise", json.dumps(raw))   # ni les mises ni les cotes en clair
            self.assertTrue(raw["played_enc"])
            m2 = run.load_meta()
            self.assertEqual(m2["played"]["t1"]["mise"], 2)
            # message chiffre accepte, message en clair ignore une fois le chiffrement installe depuis plus de 2 jours
            enc = json.dumps({"enc": run.seal({"action": "add", "id": "t2", "mise": 1.31, "odds": 2})})
            clair = json.dumps({"action": "add", "id": "faux", "mise": 50, "odds": 2})
            t = run.NOW.timestamp()
            evs = [json.dumps({"event": "message", "time": t, "message": enc}), json.dumps({"event": "message", "time": t, "message": clair})]
            run.http_get = lambda url, **k: ("\n".join(evs).encode(), {})
            m2["enc_since"] = (run.NOW - timedelta(days=5)).isoformat()
            run.sync_played(m2)
            self.assertIn("t2", m2["played"])
            self.assertNotIn("faux", m2["played"])
        finally:
            run.CODE, run.DATA, run.http_get = old


class TestPassageComplet(unittest.TestCase):
    """Un passage complet du robot (cotes, matchs, combines, fichiers), avec des API simulees : aucun appel reseau."""

    def test_passage_complet(self):
        import tempfile
        import numpy as np
        import pandas as pd
        rng = np.random.default_rng(1)
        teams = ["Lyon", "Nice", "Lens", "Lille", "Rennes", "Nantes", "Brest", "Metz"]
        rows = []
        for i in range(140):
            h, a = rng.choice(teams, 2, replace=False)
            rows.append(dict(Div="F1", Date=pd.Timestamp(run.NOW.date()) - pd.Timedelta(days=3 + i), HomeTeam=h, AwayTeam=a,
                             FTHG=int(rng.poisson(1.5)), FTAG=int(rng.poisson(1.1)), HST=int(rng.poisson(5)), AST=int(rng.poisson(4))))
        fd = pd.DataFrame(rows)
        k1 = (run.NOW + timedelta(hours=6)).strftime("%Y-%m-%dT%H:%M:%SZ")
        k2 = (run.NOW + timedelta(hours=7)).strftime("%Y-%m-%dT%H:%M:%SZ")
        def ev(i, h, a, k):
            return {"id": f"ev{i}", "sport_key": "soccer_france_ligue_one", "commence_time": k, "home_team": h, "away_team": a, "bookmakers": [
                {"key": "unibet_fr", "link": "https://www.unibet.fr/paris-football/x", "markets": [{"key": "h2h", "outcomes": [
                    {"name": h, "price": 1.75}, {"name": "Draw", "price": 3.6}, {"name": a, "price": 4.4}]}]},
                {"key": "pmu_fr", "markets": [{"key": "totals", "outcomes": [{"name": "Over", "point": 2.5, "price": 1.8}, {"name": "Under", "point": 2.5, "price": 1.95}]}]}]}
        events = [ev(1, "Lyon", "Nice", k1), ev(2, "Lens", "Lille", k2), ev(3, "Rennes", "Nantes", k2), ev(4, "Brest", "Metz", k1)]
        calls = []
        def fake_get(url, **kw):
            calls.append(url)
            h = {"x-requests-remaining": "300", "x-requests-last": "2"}
            if "the-odds-api.com" in url:
                if "/soccer_france_ligue_one/events" in url:
                    return json.dumps([{"commence_time": k1}]).encode(), h
                if "/soccer_france_ligue_one/odds" in url:
                    return json.dumps(events).encode(), h
                return b"[]", h
            if "espn.com" in url:
                return json.dumps({"events": [], "sports": [{"leagues": [{"teams": []}]}]}).encode(), {}
            return b"", {}
        old = (run.DATA, run.http_get, run.load_history_fd, run.seed_learning, os.environ.get("FORCE"), run.KEY, run.OP_KEY)
        run.DATA = tempfile.mkdtemp()
        run.http_get, run.load_history_fd = fake_get, (lambda n=2: fd)
        run.seed_learning = lambda store: store.update(seeded=True)
        run.KEY, run.OP_KEY = "test", ""
        os.environ["FORCE"] = "1"
        try:
            run.main()
            today = run.load("today.json", {})
            meta = run.load("meta.json", {})
        finally:
            run.DATA, run.http_get, run.load_history_fd, run.seed_learning, force, run.KEY, run.OP_KEY = old
            if force is None:
                os.environ.pop("FORCE", None)
            else:
                os.environ["FORCE"] = force
        self.assertEqual(len([m for m in today["matches"] if m.get("league") == "Ligue 1"]), 4)
        m = today["matches"][0]
        self.assertTrue(m["link"].startswith("https://www.unibet.fr/") and m["odds_at"])
        self.assertTrue({"1", "N", "2", "+2.5"} <= {s["market"] for s in m["sel"]})
        self.assertTrue(today["combos"] or today.get("alts"))
        self.assertEqual(meta.get("full_day"), run.NOW.astimezone(run.PARIS).date().isoformat())
        self.assertFalse(any("api.oddspapi.io" in u for u in calls))


class TestAnnule(unittest.TestCase):
    def test_match_jamais_joue(self):
        old = (run.NOW - timedelta(hours=40)).isoformat()
        c = {"id": "t", "status": "en attente", "odds": 2.47, "legs": [
            {"match_id": "a", "sport": "tennis", "kickoff": old, "market": "1", "odds": 1.30, "home": "Andreeva", "away": "Muchova"},
            {"match_id": "b", "sport": "tennis", "kickoff": old, "market": "1", "odds": 1.90, "home": "X", "away": "Y"}]}
        run.settle({"combos": [c]}, None, {}, {"b": (2, 0)})
        self.assertTrue(c["legs"][0]["void"])
        self.assertEqual(c["status"], "gagne")
        self.assertEqual(c["odds"], 1.90)   # la selection annulee compte pour 1


class TestCloture(unittest.TestCase):
    def test_cote_de_cloture(self):
        import tempfile
        old = (run.DATA, run.OP_KEY, run.op_unibet, run._board)
        run.DATA, run.OP_KEY = tempfile.mkdtemp(), "x"
        k = (run.NOW + timedelta(minutes=10)).isoformat().replace("+00:00", "Z")
        run.save("today.json", {"matches": [
            {"id": "ev1", "sport": "foot", "league": "Ligue 1", "home": "Lyon", "away": "Nice", "kickoff": k, "sel": []},
            {"id": "nba-77", "sport": "basket", "league": "NBA", "home": "Boston Celtics", "away": "Miami Heat", "kickoff": k, "sel": []}]})
        run.save("history.json", {"combos": [{"kind": "x2", "legs": [{"match_id": "ev1", "market": "1", "p": 0.50, "sport": "foot"},
                                                                      {"match_id": "nba-77", "market": "1", "p": 0.60, "sport": "basket"}]}]})
        run.op_unibet = lambda meta, keys: [{"start": k, "home": "Olympique Lyonnais", "away": "OGC Nice", "odds": (1.75, 3.6, 4.4)}]
        run._board = lambda path, d, boards: [{"id": "77", "competitions": [{"odds": [{"moneyline": {
            "home": {"close": {"odds": "-200"}}, "away": {"close": {"odds": "+170"}}}}]}]}]
        try:
            self.assertTrue(run.record_closing({}))
            self.assertFalse(run.record_closing({}))   # deja note
            c = run.load("closing.json", {})
        finally:
            run.DATA, run.OP_KEY, run.op_unibet, run._board = old
        self.assertAlmostEqual(c["p"]["ev1|1"]["p"], round((1 / 1.75) / (1 / 1.75 + 1 / 3.6 + 1 / 4.4), 4))
        self.assertIn("nba-77|1", c["p"])
        self.assertGreater(c["summary"]["foot"]["avg"], 0)   # 0,51 de chance a la cloture contre 0,50 annonce

    def test_cloture_foot_espn_gratuit(self):
        import tempfile
        old = (run.DATA, run.OP_KEY, run.op_unibet, run._board)
        run.DATA, run.OP_KEY = tempfile.mkdtemp(), "x"
        k = (run.NOW + timedelta(minutes=10)).isoformat().replace("+00:00", "Z")
        run.save("today.json", {"matches": [{"id": "ev2", "sport": "foot", "league": "Bundesliga", "div": "D1", "home": "Bayern Munich", "away": "1. FC K\u00f6ln", "kickoff": k, "sel": []}]})
        run.save("history.json", {"combos": []})
        def boom(meta, keys):
            raise AssertionError("OddsPapi ne doit pas etre appele")
        run.op_unibet = boom
        run._board = lambda path, d, boards: [{"competitions": [{"competitors": [
            {"homeAway": "home", "team": {"displayName": "Bayern Munich"}}, {"homeAway": "away", "team": {"displayName": "FC Cologne"}}],
            "odds": [{"moneyline": {"home": {"close": {"odds": "-1600"}}, "draw": {"close": {"odds": "+950"}}, "away": {"close": {"odds": "+2500"}}}}]}]}]
        try:
            self.assertTrue(run.record_closing({}))
            c = run.load("closing.json", {})
        finally:
            run.DATA, run.OP_KEY, run.op_unibet, run._board = old
        self.assertGreater(c["p"]["ev2|1"]["p"], 0.85)

    def test_rattrapage_tickets_passes(self):
        import tempfile, pandas as pd
        old = (run.DATA, run.http_get)
        run.DATA = tempfile.mkdtemp()
        k = (run.NOW - timedelta(days=3)).isoformat().replace("+00:00", "Z")
        hist = {"combos": [{"kind": "x2", "legs": [
            {"match_id": "ev9", "market": "+2.5", "p": 0.55, "sport": "foot", "kickoff": k, "div": "F1", "fd_home": "Lyon", "fd_away": "Nice"},
            {"match_id": "nba-88", "market": "2", "p": 0.40, "sport": "basket", "kickoff": k}]}]}
        meta = {"played": {"perso1": {"snap": {"legs": [{"match_id": "ev9", "market": "1N", "p": 0.7, "kickoff": k}]}}}}
        fd = pd.DataFrame([{"Div": "F1", "HomeTeam": "Lyon", "AwayTeam": "Nice", "Date": pd.Timestamp(run.paris_day(k)),
                            "AvgCH": 2.0, "AvgCD": 3.5, "AvgCA": 3.8, "AvgC>2.5": 1.8, "AvgC<2.5": 2.05}])
        run.http_get = lambda url, *a, **kw: (json.dumps({"pickcenter": [{"moneyline": {
            "home": {"close": {"odds": "-150"}}, "away": {"close": {"odds": "+130"}}}}]}).encode(), {})
        try:
            self.assertTrue(run.backfill_closing(fd, hist, meta))
            self.assertFalse(run.backfill_closing(fd, hist, meta))   # deja rattrape
            c = run.load("closing.json", {})
        finally:
            run.DATA, run.http_get = old
        for key in ("ev9|1", "ev9|1N", "ev9|+2.5", "ev9|-2.5", "nba-88|2"):
            self.assertIn(key, c["p"])
        self.assertAlmostEqual(c["p"]["ev9|1N"]["p"], c["p"]["ev9|1"]["p"] + c["p"]["ev9|N"]["p"], places=3)
        self.assertIn("basket", c["summary"])

class TestTempsReglementaire(unittest.TestCase):
    def test_score_apres_4_quart_temps(self):
        k = "2026-11-23T00:00Z"
        q = lambda *v: [{"value": x} for x in v]
        board = [{"competitions": [{"date": k, "status": {"type": {"completed": True}}, "competitors": [
            {"homeAway": "home", "team": {"displayName": "Utah Jazz"}, "score": "120", "linescores": q(25, 25, 25, 25, 20)},
            {"homeAway": "away", "team": {"displayName": "Dallas Mavericks"}, "score": "112", "linescores": q(25, 25, 25, 25, 12)}]}]}]
        old = run._board
        run._board = lambda path, d, boards: board
        try:
            leg = {"div": "NBA", "kickoff": k, "home": "Utah Jazz", "away": "Dallas Mavericks"}
            self.assertEqual(run.espn_other_score(dict(leg, market="HR1:-1"), {}), (100, 100))
            self.assertEqual(run.espn_other_score(dict(leg, market="1"), {}), (120, 112))
        finally:
            run._board = old


class TestAudit26(unittest.TestCase):
    def test_noms_non_reconnus(self):
        k = (run.NOW + timedelta(hours=3)).isoformat().replace("+00:00", "Z")
        ms = [dict(id="a", div="D1", league="Bundesliga", home="Bayern Munich", away="1. FC K\u00f6ln", kickoff=k),
              dict(id="b", div="D1", league="Bundesliga", home="Mainz", away="Inconnu FC", kickoff=k)]
        board = [{"competitions": [{"competitors": [{"team": {"displayName": "Bayern Munich"}}, {"team": {"displayName": "FC Cologne"}}]}]},
                 {"competitions": [{"competitors": [{"team": {"displayName": "Mainz"}}, {"team": {"displayName": "Wolfsburg"}}]}]}]
        sent = []
        old = (run._board, run.notify)
        run._board = lambda path, d, boards: board
        run.notify = lambda *a, **kw: sent.append(a)
        try:
            meta = {}
            self.assertEqual(run.check_names(ms, meta), ["Mainz - Inconnu FC (Bundesliga)"])
            self.assertEqual(run.check_names(ms, meta), [])   # une seule fois par jour
        finally:
            run._board, run.notify = old
        self.assertEqual(len(sent), 1)

    def test_folie_le_samedi_seulement(self):
        self.assertIsNone(run.folie_for_day("2026-11-26", []))   # jeudi

    def test_correction_par_type_de_pari(self):
        k = "2026-11-01T15:00Z"
        mk = lambda i, won: {"id": f"c{i}", "kind": "x2", "status": "perdu", "p": 0.3, "legs": [
            {"market": "1", "p": 0.6, "won": won, "sport": "foot", "kickoff": k}]}
        h = {"combos": [mk(i, i % 3 == 0) for i in range(60)]}   # 20 gagnes pour 36 attendus : ecart net
        f = learn.ticket_families(h)["dom"]
        self.assertLess(f["offset"], 0)
        h = {"combos": [mk(i, i % 5 < 3) for i in range(60)]}    # 36 sur 36 : rien a corriger
        self.assertEqual(learn.ticket_families(h)["dom"]["offset"], 0.0)

    def test_nba_du_soir_gratuit(self):
        k = (run.NOW + timedelta(hours=8)).isoformat().replace("+00:00", "Z")
        prev = [dict(id="nba-1", sport="basket", div="NBA", league="NBA", home="Utah Jazz", away="Dallas Mavericks", kickoff=k,
                     odds_at="2026-11-26T06:30:00+00:00", link="u", sel=[{"market": "1", "odds": 2.4, "src": "unibet"}, {"market": "2", "odds": 1.6, "src": "unibet"}])]
        seen = {}
        def fake(horizon, ub):
            seen.update(ub)
            return [dict(prev[0], odds_at=run.NOW.isoformat(), sel=[{"market": "1", "odds": 2.4, "src": "unibet", "p": 0.38}])]
        old = (run.nba_matches, run.NOW)
        run.nba_matches = fake
        run.NOW = run.NOW.astimezone(run.PARIS).replace(hour=19, minute=30).astimezone(timezone.utc)
        try:
            out = run.other_sports(prev, run.NOW + timedelta(days=2), paid=False)
        finally:
            run.nba_matches, run.NOW = old
        self.assertEqual(seen[("Utah Jazz", "Dallas Mavericks")][:2], (2.4, 1.6))   # cotes Unibet du matin gardees
        self.assertEqual(out[0]["odds_at"], "2026-11-26T06:30:00+00:00")          # avec leur heure


class TestCorrectionCloture(unittest.TestCase):
    def test_baisse_si_ecart_net(self):
        legs = lambda i, close: ({"id": f"c{i}", "kind": "x2", "legs": [{"match_id": f"m{i}", "market": "1", "p": 0.60, "sport": "basket"}]},
                                 {f"m{i}|1": {"p": close}})
        h, cp = {"combos": []}, {}
        for i in range(60):
            c, k = legs(i, 0.58 + (0.01 if i % 2 else -0.01))   # ~3 % plus bas au coup d'envoi, tres regulier
            h["combos"].append(c); cp.update(k)
        f = run.clv_factors(h, cp)
        self.assertIn("basket|1", f)
        self.assertLess(f["basket|1"], 1)
        self.assertGreaterEqual(f["basket|1"], 1 - run.CLV_CAP)
        m = [{"sport": "basket", "sel": [{"market": "1", "p": 0.6, "odds": 1.7}, {"market": "2", "p": 0.4, "odds": 2.3}]}]
        run.apply_clv(m, f)
        self.assertLess(m[0]["sel"][0]["p"], 0.6)
        self.assertEqual(m[0]["sel"][1]["p"], 0.4)

    def test_rien_si_hasard(self):
        h, cp = {"combos": []}, {}
        for i in range(60):
            h["combos"].append({"id": f"c{i}", "kind": "x2", "legs": [{"match_id": f"m{i}", "market": "1", "p": 0.6, "sport": "foot"}]})
            cp[f"m{i}|1"] = {"p": 0.6 + (0.05 if i % 2 else -0.05)}
        self.assertEqual(run.clv_factors(h, cp), {})


class TestNHL(unittest.TestCase):
    def test_vainqueur_unibet_ou_estime(self):
        k = (run.NOW + timedelta(hours=10)).isoformat().replace("+00:00", "Z")
        data = [{"id": "a1", "home_team": "Boston Bruins", "away_team": "Toronto Maple Leafs", "commence_time": k, "bookmakers": [
                    {"key": "betclic_fr", "markets": [{"outcomes": [{"name": "Boston Bruins", "price": 1.80}, {"name": "Toronto Maple Leafs", "price": 1.95}]}]},
                    {"key": "unibet_fr", "link": "https://u", "markets": [{"outcomes": [{"name": "Boston Bruins", "price": 1.78}, {"name": "Toronto Maple Leafs", "price": 1.93}]}]}]},
                {"id": "a3", "home_team": "Washington Capitals", "away_team": "St Louis Blues", "commence_time": k, "bookmakers": [
                    {"key": "betclic_fr", "markets": [{"outcomes": [{"name": "Washington Capitals", "price": 1.55}, {"name": "St Louis Blues", "price": 2.40}]}]},
                    {"key": "unibet_fr", "markets": [{"outcomes": [{"name": "Washington Capitals", "price": 1.91}, {"name": "Draw", "price": 4.0}, {"name": "St Louis Blues", "price": 2.95}]}]}]},
                {"id": "a2", "home_team": "New York Rangers", "away_team": "Ottawa Senators", "commence_time": k, "bookmakers": [
                    {"key": "winamax_fr", "markets": [{"outcomes": [{"name": "New York Rangers", "price": 1.60}, {"name": "Ottawa Senators", "price": 2.30}]}]}]}]
        old = (run.odds_api, dict(run.credits))
        run.odds_api = lambda path, **kw: data
        run.credits["remaining"] = 300
        try:
            ms = run.nhl_matches(run.NOW + timedelta(days=2))
        finally:
            run.odds_api = old[0]; run.credits.clear(); run.credits.update(old[1])
        self.assertEqual([m["id"] for m in ms], ["nhl-a1", "nhl-a3", "nhl-a2"])
        w = {x["market"]: x for x in ms[1]["sel"]}
        self.assertEqual(w["1"]["src"], "estimee")      # le 1N2 temps reglementaire d'Unibet n'est pas le Face a face
        self.assertLess(w["1"]["odds"], 1.6)
        s = {x["market"]: x for x in ms[0]["sel"]}
        self.assertEqual((s["1"]["odds"], s["1"]["src"]), (1.78, "unibet"))
        self.assertIn("prolongation", s["1"]["label"])
        self.assertEqual(ms[2]["sel"][0]["src"], "estimee")
        self.assertEqual(ms[0]["sport"], "hockey")
        self.assertEqual(run.ESPN_OTHER["NHL"], "hockey/nhl")


class TestCoupe(unittest.TestCase):
    def test_coupe_de_france_declaree(self):
        self.assertEqual(run.LEAGUES["soccer_france_coupe_de_france"][0], "CDF")
        self.assertEqual(run.ESPN_LEAGUE["CDF"], "fra.coupe_de_france")

    def test_prolongation_reglee_a_90_minutes(self):
        k = (run.NOW - timedelta(hours=5)).replace(microsecond=0).isoformat().replace("+00:00", "Z")
        ev = lambda st, h, a: [{"id": "9", "date": k, "status": {"type": {"state": "post", "name": st}}, "competitions": [{"competitors": [
            {"homeAway": "home", "score": h, "team": {"id": "1", "displayName": "Lyon"}},
            {"homeAway": "away", "score": a, "team": {"id": "2", "displayName": "Nice"}}]}]}]
        def fake(url, *a, **kw):
            if "summary" in url:
                return json.dumps({"keyEvents": []}).encode(), {}
            return json.dumps({"events": FAKE["ev"]}).encode(), {}
        FAKE = {}
        old = run.http_get
        run.http_get = fake
        try:
            h = {"combos": [{"id": "c", "status": "en attente", "legs": [{"match_id": "m", "div": "CL", "home": "Lyon", "away": "Nice", "kickoff": k, "market": "1"}]}]}
            FAKE["ev"] = ev("STATUS_FINAL_AET", "2", "1")      # gagne en prolongation : nul a la 90e
            self.assertEqual(run.espn_scores(h), {"m": "nul90"})
            h["combos"][0]["legs"][0]["div"] = "CDF"
            FAKE["ev"] = ev("STATUS_FINAL_PEN", "1", "1")      # Coupe de France : tirs au but juste apres 90 min
            self.assertEqual(run.espn_scores(h), {"m": (1, 1)})
        finally:
            run.http_get = old


class TestCoherence(unittest.TestCase):
    def test_retire_les_cotes_impossibles(self):
        ms = [{"id": "h", "sport": "hockey", "home": "Washington Capitals", "away": "St Louis Blues", "sel": [
                  {"market": "1", "label": "Victoire Washington", "odds": 1.91, "src": "unibet", "p": 0.6, "ev": 0.15},
                  {"market": "2", "label": "Victoire St Louis", "odds": 2.95, "src": "unibet", "p": 0.4, "ev": 0.18}]},
              {"id": "f", "sport": "foot", "home": "Lyon", "away": "Nice", "sel": [
                  {"market": "1", "label": "Victoire Lyon", "odds": 1.9, "src": "unibet", "p": 0.5, "ev": -0.05},
                  {"market": "N", "label": "Nul", "odds": 3.6, "src": "unibet", "p": 0.26, "ev": -0.06},
                  {"market": "2", "label": "Victoire Nice", "odds": 4.2, "src": "unibet", "p": 0.24, "ev": 0.0}]}]
        sent = []
        old = run.notify
        run.notify = lambda *a, **kw: sent.append(a)
        try:
            meta = {}
            out = run.check_coherence(ms, meta)
            run.check_coherence(ms, meta)
        finally:
            run.notify = old
        self.assertEqual(len(out), 2)
        self.assertEqual(ms[0]["sel"], [])
        self.assertEqual(len(ms[1]["sel"]), 3)       # 1N2 coherent : rien ne bouge
        self.assertEqual(len(sent), 1)               # une seule alerte par jour

    def test_recalibration_inactive_si_hasard(self):
        items = {str(i): {"sport": "basket", "p": 0.6, "won": i % 5 < 3} for i in range(200)}
        self.assertIsNone(run.sport_calibration(items, "basket"))

    def test_recalibration_si_biais_net(self):
        items = {str(i): {"sport": "basket", "p": 0.6 if i % 4 < 2 else 0.8, "won": i % 2 == 0} for i in range(400)}   # annonce 70 % en moyenne, arrive 50 %
        c = run.sport_calibration(items, "basket")
        self.assertIsNotNone(c)
        m = [{"sport": "basket", "sel": [{"market": "1", "p": 0.7, "odds": 1.4}, {"market": "2", "p": 0.3, "odds": 3.0}]}]
        run.apply_sport_calibration(m, {"basket": c})
        self.assertLess(m[0]["sel"][0]["p"], 0.7)
        self.assertAlmostEqual(m[0]["sel"][0]["p"] + m[0]["sel"][1]["p"], 1, places=3)


class TestCotesVerifiees(unittest.TestCase):
    def test_cote_vue_prioritaire(self):
        import tempfile
        old = run.DATA
        run.DATA = tempfile.mkdtemp()
        now = run.NOW.timestamp()
        run.save("corrections.json", {"items": [], "adj": {}, "verified": {
            "m1|1": {"v": 1.55, "t": now - 3600}, "m1|2": {"v": 2.9, "t": now - 20 * 3600}}})
        ms = [{"id": "m1", "sel": [{"market": "1", "odds": 1.62, "src": "estimee", "p": 0.6, "ev": -0.03},
                                   {"market": "2", "odds": 2.5, "src": "estimee", "p": 0.35, "ev": -0.12}]}]
        try:
            n = run.apply_verified(ms)
        finally:
            run.DATA = old
        self.assertEqual(n, 1)
        s = {x["market"]: x for x in ms[0]["sel"]}
        self.assertEqual((s["1"]["odds"], s["1"]["src"]), (1.55, "unibet"))
        self.assertIn("verified_at", s["1"])
        self.assertEqual(s["2"]["odds"], 2.5)        # vue il y a 20 h : trop vieille


if __name__ == "__main__":
    unittest.main(verbosity=1)
