import requests
import math
import time
from datetime import datetime, timedelta, timezone

TOKEN = "082f17f0fd2a49028c4e3ac245a214f8"
TOPICO_NTFY = "jlfmjr1987"
HEADERS = {"X-Auth-Token": TOKEN}

BASE_API = "https://" + "api.football-data.org" + "/v4/competitions/"
BASE_NTFY = "https://" + "ntfy.sh" + "/"

LIGAS = {
    "PPL": "Portugal - Primeira Liga",
    "BSA": "Brasil - Brasileirão Série A",
    "PL":  "Inglaterra - Premier League",
    "ELC": "Inglaterra - Championship",
    "PD":  "Espanha - La Liga",
    "SA":  "Itália - Serie A",
    "BL1": "Alemanha - Bundesliga",
    "FL1": "França - Ligue 1",
    "DED": "Holanda - Eredivisie"
}

def poisson(k, lamb):
    return (lamb ** k) * math.exp(-lamb) / math.factorial(k)

def calcular_probabilidades(media_gols_casa, media_gols_fora):
    prob_casa = 0.0
    prob_empate = 0.0
    prob_fora = 0.0
    for gols_c in range(7):
        for gols_f in range(7):
            p = poisson(gols_c, media_gols_casa) * poisson(gols_f, media_gols_fora)
            if gols_c > gols_f:
                prob_casa += p
            elif gols_c == gols_f:
                prob_empate += p
            else:
                prob_fora += p
    return prob_casa * 100, prob_empate * 100, prob_fora * 100

hoje = datetime.now(timezone.utc).date()
daqui_3_dias = hoje + timedelta(days=3)
encontrados = 0

for codigo, nome_liga in LIGAS.items():
    url_tabela = BASE_API + codigo + "/standings"
    resp_tab = requests.get(url_tabela, headers=HEADERS)
    if resp_tab.status_code != 200:
        time.sleep(7)
        continue

    dados_tab = resp_tab.json()
    standings_list = dados_tab.get("standings", [])
    if not standings_list:
        time.sleep(7)
        continue

    tabela = standings_list.pop(0).get("table", [])
    total_times = len(tabela)

    stats = {}
    for linha in tabela:
        tid = linha["team"]["id"]
        jogos = max(linha["playedGames"], 1)
        stats[tid] = {
            "pos": linha["position"],
            "nome": linha["team"].get("shortName") or linha["team"]["name"],
            "gp_media": linha["goalsFor"] / jogos,
            "gc_media": linha["goalsAgainst"] / jogos
        }

    time.sleep(6.5)

    url_jogos = BASE_API + codigo + f"/matches?status=SCHEDULED,TIMED&dateFrom={hoje}&dateTo={daqui_3_dias}"
    resp_jogos = requests.get(url_jogos, headers=HEADERS)
    if resp_jogos.status_code != 200:
        time.sleep(7)
        continue

    partidas = resp_jogos.json().get("matches", [])
    for jogo in partidas:
        id_casa = jogo["homeTeam"]["id"]
        id_fora = jogo["awayTeam"]["id"]
        if id_casa not in stats or id_fora not in stats:
            continue

        c = stats[id_casa]
        f = stats[id_fora]

        c_top5 = c["pos"] <= 5
        c_z5 = c["pos"] > (total_times - 5)
        f_top5 = f["pos"] <= 5
        f_z5 = f["pos"] > (total_times - 5)

        if (c_top5 and f_z5) or (f_top5 and c_z5):
            esp_gols_casa = (c["gp_media"] + f["gc_media"]) / 2
            esp_gols_fora = (f["gp_media"] + c["gc_media"]) / 2
            p_casa, p_emp, p_fora = calcular_probabilidades(esp_gols_casa, esp_gols_fora)
            data_jogo = jogo["utcDate"][:16].replace("T", " ")

            msg = (
                f"📊 {nome_liga}\n"
                f"🆚 {c['nome']} ({c['pos']}º) x {f['nome']} ({f['pos']}º)\n"
                f"🕒 {data_jogo} UTC\n"
                f"⚽ Média Gols: {c['nome']} faz {c['gp_media']:.2f}/j | {f['nome']} faz {f['gp_media']:.2f}/j\n"
                f"🎯 Chance Vitória: Casa {p_casa:.1f}% | Empate {p_emp:.1f}% | Fora {p_fora:.1f}%"
            )
            requests.post(BASE_NTFY + TOPICO_NTFY, data=msg.encode("utf-8"))
            encontrados += 1

    time.sleep(6.5)

if encontrados == 0:
    aviso = f"✅ Varredura concluída ({hoje}): nenhum confronto Top 5 x Z-5 nos próximos 3 dias."
    requests.post(BASE_NTFY + TOPICO_NTFY, data=aviso.encode("utf-8"))
