import requests

API_KEY = "226634d14c5d010cf7f1e30bfd46fe42"
TOPICO_NTFY = "jlfmjr1987"
ESPORTE = "soccer_brazil_campeonato" # Brasileirão
BANCA_TOTAL = 100.0 # Valor total em R$ para dividir nas apostas

url = f"https://the-odds-api.com{ESPORTE}/odds/"
params = {
    "apiKey": API_KEY,
    "regions": "eu,uk",
    "markets": "h2h",
    "oddsFormat": "decimal"
}

resposta = requests.get(url, params=params)
jogos = resposta.json()

for jogo in jogos:
    time_casa = jogo["home_team"]
    time_fora = jogo["away_team"]
    
    melhor_casa = {"odd": 0, "site": ""}
    melhor_empate = {"odd": 0, "site": ""}
    melhor_fora = {"odd": 0, "site": ""}

    for bookmaker in jogo["bookmakers"]:
        nome_casa = bookmaker["title"]
        for market in bookmaker["markets"]:
            if market["key"] == "h2h":
                for outcome in market["outcomes"]:
                    if outcome["name"] == time_casa and outcome["price"] > melhor_casa["odd"]:
                        melhor_casa = {"odd": outcome["price"], "site": nome_casa}
                    elif outcome["name"] == time_fora and outcome["price"] > melhor_fora["odd"]:
                        melhor_fora = {"odd": outcome["price"], "site": nome_casa}
                    elif outcome["name"] == "Draw" and outcome["price"] > melhor_empate["odd"]:
                        melhor_empate = {"odd": outcome["price"], "site": nome_casa}

    if melhor_casa["odd"] > 0 and melhor_empate["odd"] > 0 and melhor_fora["odd"] > 0:
        prob_total = (1 / melhor_casa["odd"]) + (1 / melhor_empate["odd"]) + (1 / melhor_fora["odd"])
        
        if prob_total < 1.0:
            lucro_pct = ((1 / prob_total) - 1) * 100
            aposta_1 = (BANCA_TOTAL / melhor_casa["odd"]) / prob_total
            aposta_x = (BANCA_TOTAL / melhor_empate["odd"]) / prob_total
            aposta_2 = (BANCA_TOTAL / melhor_fora["odd"]) / prob_total
            
            mensagem = (
                f"🔥 ARBITRAGEM ({lucro_pct:.2f}% Lucro)\n"
                f"{time_casa} x {time_fora}\n"
                f"1 ({melhor_casa['site']}): {melhor_casa['odd']} -> Apostar R$ {aposta_1:.2f}\n"
                f"X ({melhor_empate['site']}): {melhor_empate['odd']} -> Apostar R$ {aposta_x:.2f}\n"
                f"2 ({melhor_fora['site']}): {melhor_fora['odd']} -> Apostar R$ {aposta_2:.2f}"
            )
            
            requests.post(f"https://ntfy.sh{TOPICO_NTFY}", data=mensagem.encode('utf-8'))
