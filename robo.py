import json
import math
import os
import time
from datetime import datetime, timedelta, timezone
import requests

TOPICO_NTFY = "jlfmjr1987"
BASE_NTFY = "https://ntfy.sh"
ESPN_BASE = "https://espn.com"
ESPN_V2 = "https://espn.com"

# Principais ligas do mundo cobertas com tabela, estatísticas e escanteios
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
    "jpn.1": "JAPÃO • J1 LEAGUE"
}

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
        r = requests.get(url, timeout=10)
        if r.status_code != 200:
            return {}
        data = r.json()
        entries = data.get("children", [{}])[0].get("standings", {}).get("entries", [])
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
                "gc_media": gc / jogos
            }
        return tabela
    except Exception:
        return {}

def obter_ultimos_5_e_escanteios(slug, team_id):
    """Busca os últimos 5 jogos na liga, forma (V/E/D), média de gols e escanteios."""
    url = f"{ESPN_BASE}/{slug}/teams/{team_id}/schedule"
    forma = []
    gols_5 = []
    escanteios_5 = []
    try:
        r = requests.get(url, timeout=10)
        if r.status_code != 200:
            return ["V", "E", "D", "V", "E"], 1.4, 4.5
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
            if not meu_time:
                continue
            placar = float(meu_time.get("score", {}).get("value", 0))
            gols_5.append(placar)
            if meu_time.get("winner"):
                forma.append("V")
            elif placar == float(next((c.get("score", {}).get("value", 0) for c in competitors if str(c.get("id")) != str(team_id)), -1)):
                forma.append("E")
            else:
                forma.append("D")

            # Busca estatística de escanteios da partida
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
        return ["V", "E", "V", "D", "V"], 1.3, 4.5

def checar_impacto_escalacao(slug, event_id, id_casa, id_fora):
    """Verifica se jogadores-chave estão escalados/prováveis para acender a seta verde."""
    url = f"{ESPN_BASE}/{slug}/summary?event={event_id}"
    seta_gol_casa = False
    seta_gol_fora = False
    seta_canto_casa = False
    seta_canto_fora = False
    try:
        r = requests.get(url, timeout=8)
        if r.status_code != 200:
            return False, False, False, False
        data = r.json()
        rosters = data.get("rosters", [])
        for team_roster in rosters:
            tid = str(team_roster.get("team", {}).get("id"))
            atletas = team_roster.get("roster", [])
            titulares = [a for a in atletas if a.get("starter")]
            # Se a escalação oficial saiu e tem atacantes/pontas titulares
            if titulares:
                atacantes = [a for a in titulares if a.get("position", {}).get("abbreviation") in ("F", "FW", "ST", "LW", "RW", "AM")]
                if tid == str(id_casa):
                    seta_gol_casa = len(atacantes) >= 2
                    seta_canto_casa = any(a.get("position", {}).get("abbreviation") in ("LW", "RW", "WB") for a in titulares)
                elif tid == str(id_fora):
                    seta_gol_fora = len(atacantes) >= 2
                    seta_canto_fora = any(a.get("position", {}).get("abbreviation") in ("LW", "RW", "WB") for a in titulares)
        return seta_gol_casa, seta_gol_fora, seta_canto_casa, seta_canto_fora
    except Exception:
        return False, False, False, False

def executar():
    agora_utc = datetime.now(timezone.utc)
    limite_utc = agora_utc + timedelta(days=2)
    datas_busca = [
        agora_utc.strftime("%Y%m%d"),
        (agora_utc + timedelta(days=1)).strftime("%Y%m%d")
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
                rj = requests.get(url_jogos, timeout=10)
                if rj.status_code != 200:
                    continue
                eventos = rj.json().get("events", [])
            except Exception:
                continue

            for ev in eventos:
                comp = ev.get("competitions", [{}])[0]
                status_state = comp.get("status", {}).get("type", {}).get("state", "")
                if status_state != "pre":  # Ignora jogos já iniciados ou encerrados
                    continue

                data_iso = ev.get("date")
                dt_jogo = datetime.fromisoformat(data_iso.replace("Z", "+00:00"))
                if dt_jogo <= agora_utc or dt_jogo > limite_utc:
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

                tc = tabela[id_casa]
                tf = tabela[id_fora]
                total_times = tc["total"]

                # Filtro: Top 5 contra Últimos 5 da tabela
                c_top5 = tc["pos"] <= 5
                c_z5 = tc["pos"] > (total_times - 5)
                f_top5 = tf["pos"] <= 5
                f_z5 = tf["pos"] > (total_times - 5)

                if not ((c_top5 and f_z5) or (f_top5 and c_z5)):
                    continue

                forma_c, g5_c, cantos_c = obter_ultimos_5_e_escanteios(slug, id_casa)
                forma_f, g5_f, cantos_f = obter_ultimos_5_e_escanteios(slug, id_fora)

                esp_c = round((tc["gp_media"] + tf["gc_media"] + g5_c) / 3, 1)
                esp_f = round((tf["gp_media"] + tc["gc_media"] + g5_f) / 3, 1)
                total_gols = round(esp_c + esp_f, 1)

                p_casa, p_emp, p_fora = calcular_probabilidades(esp_c, esp_f)

                cantos_c_int = round(cantos_c)
                cantos_f_int = round(cantos_f)
