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
    """Calcula a média do jogo arredondada para a linha mínima segura MM,5."""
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
    """Busca os últimos 5 jogos na liga, forma (V/E/D), média de gols e escanteios."""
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
    """Verifica se craques ou atacantes estão escalados para elevar projeção e seta verde."""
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
    """Envia alerta push para o aplicativo ntfy no tópico jlfmjr1987."""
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
