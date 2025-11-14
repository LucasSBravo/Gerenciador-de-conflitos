import sqlite3
import requests
import os
import sys
import unicodedata
from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS
from datetime import datetime, timedelta
import webbrowser
import time
import threading

# ==========================================================
# 1) FUNÇÃO PARA ACHAR ARQUIVOS NO PYINSTALLER
# ==========================================================
def resource_path(relative_path):
    """ Pega o caminho absoluto para o recurso, funciona para dev e PyInstaller """
    try:
        base_path = sys._MEIPASS  # PyInstaller
    except Exception:
        base_path = os.path.abspath(".")
    return os.path.join(base_path, relative_path)

# ==========================================================
# 2) DEFINIÇÃO DO CAMINHO E DO APP
# ==========================================================
static_folder_path = resource_path('frontend')

app = Flask(
    __name__,
    static_folder=static_folder_path,
    static_url_path='/'
)
CORS(app)

# --- Configurações ---
UCDP_API_BASE = "https://ucdpapi.pcr.uu.se/api"
NEWS_API_KEY = "82e464aa83a54718a72400c749a5b2bb"

# ==========================================================
# 3) FUNÇÕES AUXILIARES
# ==========================================================
def parse_wkt_point(wkt_string):
    """Extrai coordenadas do formato WKT 'POINT (lon lat)'."""
    try:
        coords_str = wkt_string.replace("POINT (", "").replace(")", "")
        lon, lat = coords_str.split()
        return float(lat), float(lon)
    except (ValueError, AttributeError):
        return None, None

def map_conflict_type(ucdp_type_id):
    """Mapeia o tipo de violência da UCDP para o nosso formato."""
    if ucdp_type_id == 1:
        return "Conflito Estatal"
    if ucdp_type_id == 2:
        return "Conflito Não-Estatal"
    if ucdp_type_id == 3:
        return "Violência Unilateral"
    return "Outro"

def normalize_text(s: str) -> str:
    """Remove acentos e coloca tudo em minúsculo para comparação flexível."""
    if not s:
        return ""
    return ''.join(
        c for c in unicodedata.normalize('NFD', s)
        if unicodedata.category(c) != 'Mn'
    ).lower().strip()

# Dicionário de equivalências (português → inglês)
COUNTRY_ALIASES = {
    "argelia": "algeria",
    "egito": "egypt",
    "siria": "syria",
    "ucrania": "ukraine",
    "estados unidos": "united states",
    "reino unido": "united kingdom",
    "congo": "democratic republic of the congo",
    "republica centro-africana": "central african republic",
    "sudao": "sudan",
    "sudao do sul": "south sudan",
    "niger": "niger",
    "nigeria": "nigeria",
    "etiopia": "ethiopia",
    "somalia": "somalia",
    "ira": "iran",
    "iraque": "iraq",
    "turquia": "turkey",
    "india": "india",
    "china": "china",
    "russia": "russia",
    "brasil": "brazil",
    "mexico": "mexico",
    "colombia": "colombia",
    "argentina": "argentina",
    "venezuela": "venezuela"
}

# Códigos GWNO usados pela UCDP (para versões 25.0.x)
COUNTRY_CODES = {
    "brazil": 140,
    "argentina": 160,
    "mexico": 70,
    "colombia": 100,
    "venezuela": 101,
    "peru": 135,
    "chile": 155,
    "nigeria": 475,
    "ethiopia": 530,
    "ukraine": 369,
    "russia": 365,
    "china": 710,
    "india": 750,
    "turkey": 640,
    "iran": 630,
    "iraq": 645,
    "sudan": 625,
    "south sudan": 626,
    "syria": 652,
    "egypt": 651,
    "israel": 666,
    "palestine": 669,
    "somalia": 520,
    "congo": 490,
    "democratic republic of the congo": 490
}

# ==========================================================
# 4) ROTA PRINCIPAL DE CONFLITOS
# ==========================================================
@app.route('/api/conflicts', methods=['GET'])
def get_conflicts():
    start_date_q = request.args.get('startDate')
    end_date_q   = request.args.get('endDate')
    country_q    = request.args.get('country')
    tipo_q       = request.args.get('type')
    periodo_dias = request.args.get('date')
    version      = request.args.get('version', '25.1')
    resource     = "gedevents"

    ucdp_url = f"{UCDP_API_BASE}/{resource}/{version}"
    ucdp_params = {'pagesize': 2000}

    # --- TRATAMENTO DO CAMPO COUNTRY ---
    if country_q:
        normalized = normalize_text(country_q)
        english_name = COUNTRY_ALIASES.get(normalized, normalized)

        if version.startswith("25.0."):
            gw_code = COUNTRY_CODES.get(english_name)
            if not gw_code:
                return jsonify({
                    "error": f"A versão {version} requer código GWNO. País '{country_q}' não encontrado no mapeamento."
                }), 400
            ucdp_params['Country'] = gw_code
        else:
            ucdp_params['Country'] = english_name.capitalize()

    # --- OUTROS FILTROS ---
    if start_date_q:
        ucdp_params['StartDate'] = start_date_q
    if end_date_q:
        ucdp_params['EndDate'] = end_date_q

    print(f"[UCDP] GET {ucdp_url} | params={ucdp_params}")

    try:
        resp = requests.get(ucdp_url, params=ucdp_params, timeout=60)
        resp.raise_for_status()
        payload = resp.json()
    except requests.exceptions.RequestException as e:
        print(f"[ERRO] Falha ao chamar UCDP API: {e}")
        return jsonify({"error": "Falha ao acessar a UCDP API", "details": str(e)}), 500

    # --- TRANSFORMA RESULTADOS ---
    transformed_data = []
    for event in payload.get('Result', []):
        lat, lon = parse_wkt_point(event.get('geom_wkt'))
        if lat is None or lon is None:
            continue
        transformed_data.append({
            'id': event['id'],
            'titulo': event.get('source_headline', f"Evento em {event.get('country', 'Desconhecido')}"),
            'pais': event.get('country', ''),
            'latitude': lat,
            'longitude': lon,
            'intensidade': int(event.get('best', 0)),
            'data': (event.get('date_start') or '').split('T')[0],
            'tipo_conflito': map_conflict_type(event.get('type_of_violence')),
            'resumo': f"Tipo de evento: {event.get('dyad_name', '')}. Fatalidades: {event.get('best', 0)}."
        })

    print(f"[UCDP] Recebidos {len(transformed_data)} registros.")
    return jsonify(transformed_data)

# ==========================================================
# 5) ROTA DE NOTÍCIAS
# ==========================================================
@app.route('/api/news', methods=['GET'])
def get_news():
    query = request.args.get('q')
    if not query:
        return jsonify({"error": "Termo de busca 'q' é obrigatório"}), 400

    if not NEWS_API_KEY or NEWS_API_KEY == "SUA_CHAVE_API_AQUI":
        print("[NEWS] NEWS_API_KEY não configurada. Retornando mock.")
        mock_news = [
            {"title": "Chave da NewsAPI não configurada", "url": "#",
             "urlToImage": "https://placehold.co/80x60/red/white?text=ERRO",
             "source": {"name": "Sistema"}},
            {"title": "Obtenha uma chave gratuita em newsapi.org e cole-a no app.py", "url": "#",
             "urlToImage": "https://placehold.co/80x60/red/white?text=ERRO",
             "source": {"name": "Sistema"}}
        ]
        return jsonify(mock_news)

    news_url = "https://newsapi.org/v2/everything"
    news_params = {
        'q': query,
        'apiKey': NEWS_API_KEY,
        'pageSize': 5,
        'sortBy': 'relevancy',
    }

    try:
        response = requests.get(news_url, params=news_params, timeout=10)
        response.raise_for_status()
        news_data = response.json()
        return jsonify(news_data.get('articles', []))
    except requests.exceptions.Timeout:
        return jsonify({"error": "API de notícias demorou a responder"}), 504
    except requests.exceptions.RequestException as e:
        print(f"[NEWS] Erro: {e}")
        return jsonify({"error": "Falha ao buscar notícias"}), 500

# ==========================================================
# 6) SERVE FRONTEND
# ==========================================================
@app.route('/', defaults={'path': ''})
@app.route('/<path:path>')
def serve(path):
    """Serve os arquivos do frontend."""
    if path != "" and os.path.exists(os.path.join(app.static_folder, path)):
        return send_from_directory(app.static_folder, path)
    else:
        return send_from_directory(app.static_folder, 'index.html')

# ==========================================================
# 7) EXECUTAR APP (corrigido para 1 aba)
# ==========================================================
def abrir_navegador():
    """Abre o navegador após o servidor estar pronto."""
    time.sleep(2)
    try:
        webbrowser.open_new("http://127.0.0.1:5500")
    except Exception as e:
        print(f"[AVISO] Falha ao abrir navegador: {e}")

if __name__ == '__main__':
    threading.Thread(target=abrir_navegador, daemon=True).start()
    app.run(debug=False, port=5500)
