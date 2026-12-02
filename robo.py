import json, math, os, unicodedata, requests
from datetime import datetime, timedelta, timezone

TOPICO_NTFY = "jlfmjr1987"
BASE_NTFY = "https://ntfy.sh"
ESPN_BASE = "https://site." + "api." + "espn.com" + "/apis/site/v2/sports/soccer"
ESPN_V2 = "https://site." + "api." + "espn.com" + "/apis/v2/sports/soccer"

LIGAS = {
    "bra.1": "BRASIL • BRASILEIRÃO A", "bra.2": "BRASIL • BRASILEIRÃO B",
    "esp.1": "ESPANHA • LALIGA", "eng.1": "INGLATERRA • PREMIER LEAGUE",
    "eng.2": "INGLATERRA • CHAMPIONSHIP", "ita.1": "ITÁLIA • SERIE A",
    "ger.1": "ALEMANHA • BUNDESLIGA", "fra.1": "FRANÇA • LIGUE 1",
    "por.1": "PORTUGAL • PRIMEIRA LIGA", "ned.1": "HOLANDA • EREDIVISIE",
    "arg.1": "ARGENTINA • LIGA PROFISSIONAL", "mex.1": "MÉXICO • LIGA MX",
    "usa.1": "EUA • MLS", "tur.1": "TURQUIA • SUPER LIG",
    "bel.1": "BÉLGICA • PRO LEAGUE", "sco.1": "ESCÓCIA • PREMIERSHIP",
    "sau.1": "ARÁBIA SAUDITA • PRO LEAGUE", "jpn.1": "JAPÃO • J1 LEAGUE",
    "uefa.champions": "EUROPA • CHAMPIONS LEAGUE", "uefa.europa": "EUROPA • EUROPA LEAGUE",
    "conmebol.libertadores": "AMÉRICA • LIBERTADORES", "conmebol.sudamericana": "AMÉRICA • SUL-AMERICANA",
}

CRAQUES = {
    "haaland", "mbappe", "vinicius", "bellingham", "yamal", "raphinha", "pedri",
    "lewandowski", "kane", "musiala", "olise", "salah", "palmer", "saka", "isak",
    "lautaro", "thuram", "lookman", "dembele", "barcola", "gyokeres", "pedro",
    "arrascaeta", "samuel lino", "lino", "estevao", "yuri alberto", "memphis",
    "depay", "hulk", "neymar", "messi", "ronaldo",
}

def norm(t):
    s = unicodedata.normalize("NFD", str(t or "").lower())
    return "".join(c for c in s if unicodedata.category(c) != "Mn")

def poisson(k, l):
    return (l ** k) * math.exp(-l) / math.factorial(k)

def probs(mc, mf):
    pc = pe = pf = 0.0
    for gc in range(7):
        for gf in range(7):
            p = poisson(gc, mc) * poisson(gf, mf)
            if gc > gf: pc += p
            elif gc == gf: pe += p
            else: pf += p
    return round(pc * 100), round(pe * 100), round(pf * 100)

def mm_cantos(cc, cf):
    return round(max(3, int(math.floor((float(cc) + float(cf)) / 2.0))) + 0.5, 1)

def ler_json(p, d):
    try:
        with open(p, "r", encoding="utf-8") as f: return json.load(f)
    except Exception: return d

def salvar_json(p, d):
    with open(p, "w", encoding="utf-8") as f: json.dump(d, f, ensure_ascii=False, indent=2)

def obter_tabela(slug):
    try:
        r = requests.get(f"{ESPN_V2}/{slug}/standings", timeout=12)
        if r.status_code != 200: return {}
        ch = r.json().get("children", [])
        if not ch: return {}
        entries = ch[0].get("standings", {}).get("entries", [])
        tot, tab = len(entries), {}
        for i, it in enumerate(entries):
            tm = it.get("team", {})
            tid = str(tm.get("id"))
            sm = {s["name"]: s.get("value", 0) for s in it.get("stats", [])}
            jg = max(sm.get("gamesPlayed", 1), 1)
            tab[tid] = {
                "pos": int(sm.get("rank", i + 1)), "total": tot,
                "nome": tm.get("shortDisplayName") or tm.get("displayName"),
                "gp": sm.get("pointsFor", 0) / jg, "gc": sm.get("pointsAgainst", 0) / jg,
            }
        return tab
    except Exception: return {}

def ultimos_5(slug, tid):
    forma, gols, cantos = [], [], []
    try:
        r = requests.get(f"{ESPN_BASE}/{slug}/teams/{tid}/schedule", timeout=12)
        if r.status_code != 200: return ["V", "E", "V", "E", "D"], 1.4, 4.5
        evs = [e for e in r.json().get("events", []) if e.get("competitions", [{}])[0].get("status", {}).get("type", {}).get("completed")]
        for ev in evs[-5:]:
            comp = ev["competitions"][0]
            cs = comp.get("competitors", [])
            eu = next((c for c in cs if str(c.get("id")) == str(tid)), None)
            rv = next((c for c in cs if str(c.get("id")) != str(tid)), None)
            if not eu: continue
            sc = float(eu.get("score", {}).get("value", 0))
            sr_v = float(rv.get("score", {}).get("value", -1)) if rv else -1
            gols.append(sc)
            forma.append("V" if eu.get("winner") else ("E" if sc == sr_v else "D"))
            sr = requests.get(f"{ESPN_BASE}/{slug}/summary?event={ev.get('id')}", timeout=8)
            if sr.status_code == 200:
                for b in sr.json().get("boxscore", {}).get("teams", []):
                    if str(b.get("team", {}).get("id")) == str(tid):
                        for st in b.get("statistics", []):
                            if "corner" in st.get("name", "").lower():
                                try: cantos.append(float(st.get("displayValue", 0)))
                                except ValueError: pass
        while len(forma) < 5: forma.insert(0, "E")
        return forma[-5:], (sum(gols) / len(gols) if gols else 1.3), (round(sum(cantos) / len(cantos), 1) if cantos else 4.5)
    except Exception: return ["V", "E", "V", "E", "D"], 1.3, 4.5

def checar_craques(slug, eid, idc, idf):
    sgc = sgf = scc = scf = False
    bc = bf = 0.0
    try:
        r = requests.get(f"{ESPN_BASE}/{slug}/summary?event={eid}", timeout=8)
        if r.status_code != 200: return sgc, sgf, scc, scf, bc, bf
        for tr in r.json().get("rosters", []):
            tid = str(tr.get("team", {}).get("id"))
            ats = tr.get("roster", [])
            tits = [a for a in ats if a.get("starter")] or ats
            nomes = [norm(a.get("athlete", {}).get("displayName", "")) for a in tits]
            craque = any(c in n for n in nomes for c in CRAQUES)
            atcs = [a for a in tits if a.get("position", {}).get("abbreviation") in ("F", "FW", "ST", "LW", "RW", "AM")]
            pnts = [a for a in tits if a.get("position", {}).get("abbreviation") in ("LW", "RW", "WB")]
            if tid == str(idc):
                sgc, scc, bc = (craque or len(atcs) >= 2), (craque or len(pnts) >= 1), (0.30 if craque else 0.0)
            elif tid == str(idf):
                sgf, scf, bf = (craque or len(atcs) >= 2), (craque or len(pnts) >= 1), (0.30 if craque else 0.0)
    except Exception: pass
    return sgc, sgf, scc, scf, bc, bf

def notificar(j):
    try:
        tit = f"{j['casa']} ({j['pos_casa']}º) x {j['fora']} ({j['pos_fora']}º)"
        msg = f"{j['liga']}\nGols: {j['total_gols']:.1f} ({j['selo_gols']}) | Vitória: {j['prob_casa']}% / {j['prob_fora']}%\nEscanteios: {j['cantos_casa']} x {j['cantos_fora']} | MM: {j['min_cantos']:.1f}"
        requests.post(f"{BASE_NTFY}/{TOPICO_NTFY}", data=msg.encode("utf-8"), headers={"Title": tit.encode("utf-8"), "Priority": "high" if j.get("destaque") else "default", "Tags": "soccer,fire"}, timeout=8)
    except Exception: pass

def executar():
    agora = datetime.now(timezone.utc)
    limite = agora + timedelta(days=2)
    datas = [agora.strftime("%Y%m%d"), (agora + timedelta(days=1)).strftime("%Y%m%d")]
    notifs = ler_json("notificados.json", [])
    novos = list(notifs)
    jogos = []

    for slug, liga in LIGAS.items():
        tab = obter_tabela(slug)
        if not tab: continue
        for dt in datas:
            try:
                rj = requests.get(f"{ESPN_BASE}/{slug}/scoreboard?dates={dt}", timeout=12)
                evs = rj.json().get("events", []) if rj.status_code == 200 else []
            except Exception: evs = []
            for ev in evs:
                comp = ev.get("competitions", [{}])[0]
                if comp.get("status", {}).get("type", {}).get("state") != "pre": continue
                diso = ev.get("date", "")
                try:
                    dtj = datetime.fromisoformat(diso.replace("Z", "+00:00"))
                    if dtj < agora or dtj > limite: continue
                except Exception: continue
                cs = comp.get("competitors", [])
                co = next((c for c in cs if c.get("homeAway") == "home"), None)
                fo = next((c for c in cs if c.get("homeAway") == "away"), None)
                if not co or not fo: continue
                idc, idf = str(co.get("id")), str(fo.get("id"))
                if idc not in tab or idf not in tab: continue
                ic, inf = tab[idc], tab[idf]
                pc_pos, pf_pos, tot = ic["pos"], inf["pos"], ic["total"]
                if not ((pc_pos <= 5 and pf_pos >= max(6, tot - 4)) or (pf_pos <= 5 and pc_pos >= max(6, tot - 4))): continue
                fc, g5c, cc = ultimos_5(slug, idc)
                ff, g5f, cf = ultimos_5(slug, idf)
                eid = str(ev.get("id"))
                sgc, sgf, scc, scf, bc, bf = checar_craques(slug, eid, idc, idf)
                mc = max(0.4, min(3.5, round(ic["gp"] * 0.5 + inf["gc"] * 0.3 + g5c * 0.2 + bc, 1)))
                mf = max(0.4, min(3.5, round(inf["gp"] * 0.5 + ic["gc"] * 0.3 + g5f * 0.2 + bf, 1)))
                tg = round(mc + mf, 1)
                pc, pe, pf = probs(mc, mf)
                mcnt = mm_cantos(cc, cf)
                dest = tg >= 2.5 or pc >= 65 or pf >= 65
                jd = {
                    "id": eid, "liga": liga, "data_iso": diso, "casa": ic["nome"], "fora": inf["nome"],
                    "pos_casa": pc_pos, "pos_fora": pf_pos, "forma_casa": fc, "forma_fora": ff,
                    "gols_casa": mc, "gols_fora": mf, "total_gols": tg,
                    "selo_gols": "MÉDIA > 2.5 GOLS" if tg >= 2.5 else "MÉDIA > 1.5 GOLS",
                    "prob_casa": pc, "prob_empate": pe, "prob_fora": pf,
                    "cantos_casa": int(round(cc)), "cantos_fora": int(round(cf)), "min_cantos": mcnt,
                    "seta_gol_casa": sgc, "seta_gol_fora": sgf, "seta_canto_casa": scc, "seta_canto_fora": scf,
                    "destaque": dest,
                }
                jogos.append(jd)
                if eid not in novos:
                    notificar(jd)
                    novos.append(eid)

    jogos.sort(key=lambda x: x["data_iso"])
salvar_json("dados.json", {"atualizado_em": agora.isoformat(), "jogos": jogos})
salvar_json("notificados.json", novos[-500:])
print(f"Concluído: {len(jogos)} jogo(s) salvo(s).")
if __name__ == "__main__":
    executar()

