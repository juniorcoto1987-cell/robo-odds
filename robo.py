import json
import math
import os
import unicodedata
from datetime import datetime, timedelta, timezone
import requests

TOPICO_NTFY = "jlfmjr1987"
BASE_NTFY = "https://ntfy.sh"
ESPN_BASE = "https://site." + "api." + "espn.com" + "/apis/site/v2/sports/soccer"
ESPN_V2 = "https://site." + "api." + "espn.com" + "/apis/v2/sports/soccer"

LIGAS = {
    "bra.1": "BRASIL • BRASILEIRÃO A",
    "bra.2": "BRASIL • BRASILEIRÃO B",
    "esp.1": "ESPANHA • LALIGA",
    "eng.1": "INGLATERRA • PREMIER LEAGUE",
    "eng.2": "INGLATERRA • CHAMPIONSHIP",
    "ita.1": "ITÁLIA • SERIE A",
    "ger.1": "ALEMANHA • BUNDESLIGA",
    "fra.1": "FRANÇA • LIGUE 1",
    "por.1": "PORTUGAL • PRIMEIRA LIGA",
    "ned.1": "HOLANDA • EREDIVISIE",
    "arg.1": "ARGENTINA • LIGA PROFISSIONAL",
    "mex.1": "MÉXICO • LIGA MX",
    "usa.1": "EUA • MLS",
    "tur.1": "TURQUIA • SUPER LIG",
    "bel.1": "BÉLGICA • PRO LEAGUE",
    "sco.1": "ESCÓCIA • PREMIERSHIP",
    "sau.1": "ARÁBIA SAUDITA • PRO LEAGUE",
    "jpn.1": "JAPÃO • J1 LEAGUE",
    "uefa.champions": "EUROPA • CHAMPIONS LEAGUE",
    "uefa.europa": "EUROPA • EUROPA LEAGUE",
    "conmebol.libertadores": "AMÉRICA • LIBERTADORES",
    "conmebol.sudamericana": "AMÉRICA • SUL-AMERICANA",
}

CRAQUES_IMPACTO = {
    "haaland", "mbappe", "vinicius", "bellingham", "yamal", "raphinha",
    "pedri", "lewandowski", "kane", "musiala", "olise", "salah", "palmer",
    "saka", "isak", "lautaro", "thuram", "lookman", "dembele", "barcola",
    "gyokeres", "pedro", "arrascaeta", "samuel lino", "lino", "estevao",
    "yuri alberto", "memphis", "depay", "hulk", "neymar", "messi", "ronaldo",
}


def norm(txt):
    s = unicodedata.normalize("NFD", str(txt or "").lower())
    return "".join(c for c in s if unicodedata.category(c) != "Mn")


def poisson(k, lamb):
    return (lamb ** k) * math.exp(-lamb) / math.factorial(k)


def calcular_probabilidades(media_c, media_f):
    p_casa = p_emp = p_fora = 0.0
    for gc in range(7):
        for gf in range(7):
            p = poisson(gc, media_c) * poisson(gf, media_f)
            if gc > gf:
                p_casa += p
            elif gc == gf:
                p_emp += p
            else:
                p_fora += p
    return round(p_casa * 100), round(p_emp * 100), round(p_fora * 100)


def calcular_mm_escanteios(cantos_c, cantos_f):
    media_jogo = (float(cantos_c) + float(cantos_f)) / 2.0
    base_int = max(3, int(math.floor(media_jogo)))
    return round(base_int + 0.5, 1)


def carregar_json(caminho, padrao):
    if os.path.exists(caminho):
        try:
            with open(caminho, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return padrao
    return padrao


def salvar_json(caminho, dados):
    with open(caminho, "w", encoding="utf-8") as f:
        json.dump(dados, f, ensure_ascii=False, indent=2)


def obter_tabela(slug):
    url = f"{ESPN_V2}/{slug}/standings"
    try:
        r = requests.get(url, timeout=12)
        if r.status_code != 200:
            return {}
        data = r.json()
        children = data.get("children", [])
        if not children:
            return {}
        entries = children[0].get("standings", {}).get("entries", [])
        total = len(entries)
        tabela = {}
        for idx, item in enumerate(entries):
            team = item.get("team", {})
            tid = str(team.get("id"))
            stats_map = {s["name"]: s.get("value", 0) for s in item.get("stats", [])}
            jogos = max(stats_map.get("gamesPlayed", 1), 1)
            pos = int(stats_map.get("rank", idx + 1))
            gp = stats_map.get("pointsFor", 0)
            gc = stats_map.get("pointsAgainst", 0)
            tabela[tid] = {
                "pos": pos,
                "total": total,
                "nome": team.get("shortDisplayName") or team.get("displayName"),
                "gp_media": gp / jogos,
                "gc_media": gc / jogos,
            }
        return tabela
    except Exception:
        return {}


def obter_ultimos_5_e_escanteios(slug, team_id):
    url = f"{ESPN_BASE}/{slug}/teams/{team_id}/schedule"
    forma = []
    gols_5 = []
    escanteios_5 = []
    try:
        r = requests.get(url, timeout=12)
        if r.status_code != 200:
            return ["V", "E", "V", "E", "D"], 1.4, 4.5
        eventos = r.json().get("events", [])
        finalizados = [
            e for e in eventos
            if e.get("competitions", [{}])[0].get("status", {}).get("type", {}).get("completed")
        ]
        ultimos = finalizados[-5:]
        for ev in ultimos:
            comp = ev["competitions"][0]
            competitors = comp.get("competitors", [])
            meu_time = next((c for c in competitors if str(c.get("id")) == str(team_id)), None)
            rival = next((c for c in competitors if str(c.get("id")) != str(team_id)), None)
            if not meu_time:
                continue
            placar = float(meu_time.get("score", {}).get("value", 0))
            placar_rival = float(rival.get("score", {}).get("value", -1)) if rival else -1
            gols_5.append(placar)
            if meu_time.get("winner"):
                forma.append("V")
            elif placar == placar_rival:
                forma.append("E")
            else:
                forma.append("D")

            ev_id = ev.get("id")
            if ev_id:
                sum_url = f"{ESPN_BASE}/{slug}/summary?event={ev_id}"
                sr = requests.get(sum_url, timeout=8)
                if sr.status_code == 200:
                    box = sr.json().get("boxscore", {}).get("teams", [])
                    for b in box:
                        if str(b.get("team", {}).get("id")) == str(team_id):
                            for st in b.get("statistics", []):
                                if "corner" in st.get("name", "").lower():
                                    try:
                                        escanteios_5.append(float(st.get("displayValue", 0)))
                                    except ValueError:
                                        pass
        while len(forma) < 5:
            forma.insert(0, "E")
        media_gols = sum(gols_5) / len(gols_5) if gols_5 else 1.3
        media_cantos = round(sum(escanteios_5) / len(escanteios_5), 1) if escanteios_5 else 4.5
        return forma[-5:], media_gols, media_cantos
    except Exception:
        return ["V", "E", "V", "E", "D"], 1.3, 4.5


def checar_impacto_escalacao(slug, event_id, id_casa, id_fora):
    url = f"{ESPN_BASE}/{slug}/summary?event={event_id}"
    seta_gol_casa = False
    seta_gol_fora = False
    seta_canto_casa = False
    seta_canto_fora = False
    bonus_casa = 0.0
    bonus_fora = 0.0
    try:
        r = requests.get(url, timeout=8)
        if r.status_code != 200:
            return False, False, False, False, 0.0, 0.0
        data = r.json()
        rosters = data.get("rosters", [])
        for team_roster in rosters:
            tid = str(team_roster.get("team", {}).get("id"))
            atletas = team_roster.get("roster", [])
            titulares = [a for a in atletas if a.get("starter")]
            lista_checar = titulares if titulares else atletas
            nomes_ativos = [norm(a.get("athlete", {}).get("displayName", "")) for a in lista_checar]
            tem_craque = any(c in n for n in nomes_ativos for c in CRAQUES_IMPACTO)
            atacantes = [
                a for a in lista_checar
                if a.get("position", {}).get("abbreviation") in ("F", "FW", "ST", "LW", "RW", "AM")
            ]
            pontas = [
                a for a in lista_checar
                if a.get("position", {}).get("abbreviation") in ("LW", "RW", "WB")
            ]
            if tid == str(id_casa):
                seta_gol_casa = tem_craque or len(atacantes) >= 2
                seta_canto_casa = tem_craque or len(pontas) >= 1
                if tem_craque:
                    bonus_casa = 0.30
            elif tid == str(id_fora):
                seta_gol_fora = tem_craque or len(atacantes) >= 2
                seta_canto_fora = tem_craque or len(pontas) >= 1
                if tem_craque:
                    bonus_fora = 0.30
        return seta_gol_casa, seta_gol_fora, seta_canto_casa, seta_canto_fora, bonus_casa, bonus_fora
    except Exception:
        return False, False, False, False, 0.0, 0.0


def enviar_notificacao_ntfy(jogo):
    try:
        titulo = f"{jogo['casa']} ({jogo['pos_casa']}º) x {jogo['fora']} ({jogo['pos_fora']}º)"
        corpo = (
            f"{jogo['liga']}\n"
            f"Gols: {jogo['total_gols']:.1f} ({jogo['selo_gols']}) | "
            f"Vitória: {jogo['prob_casa']}% / {jogo['prob_fora']}%\n"
            f"Escanteios: {jogo['cantos_casa']} x {jogo['cantos_fora']} | MM: {jogo['min_cantos']:.1f}"
        )
        requests.post(
            f"{BASE_NTFY}/{TOPICO_NTFY}",
            data=corpo.encode("utf-8"),
            headers={
                "Title": titulo.encode("utf-8"),
                "Priority": "high" if jogo.get("destaque") else "default",
                "Tags": "soccer,fire" if jogo.get("destaque") else "soccer",
            },
            timeout=8,
        )
    except Exception as e:
        print(f"Aviso ntfy: {e}")


def executar():
    agora_utc = datetime.now(timezone.utc)
    limite_utc = agora_utc + timedelta(days=2)
    datas_busca = [
        agora_utc.strftime("%Y%m%d"),
        (agora_utc + timedelta(days=1)).strftime("%Y%m%d"),
    ]

    notificados = carregar_json("notificados.json", [])
    novos_notificados = list(notificados)
    jogos_selecionados = []

    for slug, nome_liga in LIGAS.items():
        tabela = obter_tabela(slug)
        if not tabela:
            continue

        for dt_str in datas_busca:
            url_jogos = f"{ESPN_BASE}/{slug}/scoreboard?dates={dt_str}"
            try:
                rj = requests.get(url_jogos, timeout=12)
                if rj.status_code != 200:
continue
eventos = rj.json().get("events", [])
except Exception:
continue
for ev in eventos:
comp = ev.get("competitions", [{}])[0]
status_state = comp.get("status", {}).get("type", {}).get("state", "")
if status_state != "pre":
continue
data_iso = ev.get("date", "")
try:
dt_jogo = datetime.fromisoformat(data_iso.replace("Z", "+00:00"))
if dt_jogo < agora_utc or dt_jogo > limite_utc:
continue
except Exception:
continue
competitors = comp.get("competitors", [])
casa_obj = next((c for c in competitors if c.get("homeAway") == "home"), None)
fora_obj = next((c for c in competitors if c.get("homeAway") == "away"), None)
if not casa_obj or not fora_obj:
continue
id_casa = str(casa_obj.get("id"))
id_fora = str(fora_obj.get("id"))
if id_casa not in tabela or id_fora not in tabela:
continue
info_c = tabela[id_casa]
info_f = tabela[id_fora]
pos_c = info_c["pos"]
pos_f = info_f["pos"]
total_times = info_c["total"]
top5_contra_z5 = (pos_c <= 5 and pos_f >= max(6, total_times - 4)) or (
pos_f <= 5 and pos_c >= max(6, total_times - 4)
)
if not top5_contra_z5:
continue
forma_c, g5_c, cantos_c = obter_ultimos_5_e_escanteios(slug, id_casa)
forma_f, g5_f, cantos_f = obter_ultimos_5_e_escanteios(slug, id_fora)
ev_id = str(ev.get("id"))
sg_c, sg_f, sc_c, sc_f, bonus_c, bonus_f = checar_impacto_escalacao(
slug, ev_id, id_casa, id_fora
)
media_c = round((info_c["gp_media"] * 0.5) + (info_f["gc_media"] * 0.3) + (g5_c * 0.2) + bonus_c, 1)
media_f = round((info_f["gp_media"] * 0.5) + (info_c["gc_media"] * 0.3) + (g5_f * 0.2) + bonus_f, 1)
media_c = max(0.4, min(3.5, media_c))
media_f = max(0.4, min(3.5, media_f))
total_gols = round(media_c + media_f, 1)
prob_c, prob_e, prob_f = calcular_probabilidades(media_c, media_f)
min_cantos = calcular_mm_escanteios(cantos_c, cantos_f)
destaque = total_gols >= 2.5 or prob_c >= 65 or prob_f >= 65
jogo_dict = {
"id": ev_id,
"liga": nome_liga,
"data_iso": data_iso,
"casa": info_c["nome"],
"fora": info_f["nome"],
"pos_casa": pos_c,
"pos_fora": pos_f,
"forma_casa": forma_c,
"forma_fora": forma_f,
"gols_casa": media_c,
"gols_fora": media_f,
"total_gols": total_gols,
"selo_gols": "MÉDIA > 2.5 GOLS" if total_gols >= 2.5 else "MÉDIA > 1.5 GOLS",
"prob_casa": prob_c,
"prob_empate": prob_e,
"prob_fora": prob_f,
"cantos_casa": int(round(cantos_c)),
"cantos_fora": int(round(cantos_f)),
"min_cantos": min_cantos,
"seta_gol_casa": sg_c,
"seta_gol_fora": sg_f,
"seta_canto_casa": sc_c,
"seta_canto_fora": sc_f,
"destaque": destaque,
}
jogos_selecionados.append(jogo_dict)
if ev_id not in novos_notificados:
enviar_notificacao_ntfy(jogo_dict)
novos_notificados.append(ev_id)
jogos_selecionados.sort(key=lambda x: x["data_iso"])
salvar_json("dados.json", {"atualizado_em": agora_utc.isoformat(), "jogos": jogos_selecionados})
salvar_json("notificados.json", novos_notificados[-500:])
print(f"Concluído: {len(jogos_selecionados)} jogo(s) salvo(s) em dados.json.")
