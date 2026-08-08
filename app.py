from flask import Flask, request
import requests

app = Flask(__name__)

TELEGRAM_BOT_TOKEN = "8715636473:AAGMLA52Mm4-3UntekGcydMbyGjax9JjWrA"
TELEGRAM_CHAT_ID = "1701728542"

def send_telegram_message(text):
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": TELEGRAM_CHAT_ID,
        "text": text,
        "parse_mode": "Markdown"
    }
    try:
        requests.post(url, json=payload)
    except Exception as e:
        print(f"Errore invio Telegram: {e}")

@app.route('/webhook', methods=['POST'])
def webhook():
    data = request.json
    if not data:
        return "No data received", 400

    signal_type = data.get("type")
    rsi1w = data.get("rsi1w", "N/D")
    rsi1m = data.get("rsi1m", "N/D")
    price = data.get("price", "N/D")

    if signal_type == "BUY":
        msg = (
            "🚀 *NOBIS GOLD TREND — MACRO OPPORTUNITÀ SWITCH*\n\n"
            f"📊 *XAUUSD Spot*: {price} $\n"
            f"📈 *RSI Settimanale (1W)*: {rsi1w} (Incrocio RIALZISTA confermato)\n"
            f"🟢 *RSI Mensile (1M)*: {rsi1m} (Area Supporto Macro)\n\n"
            "⚡ *Azione Consigliata*:\n"
            "Inversione dei minimi completata su timeframe 1W. Il NAV Nobis deve ancora aggiornarsi:\n"
            "👉 *Eseguire SWITCH da Gestione Separata a GOLD TREND*."
        )
    elif signal_type == "SELL":
        msg = (
            "🔔 *NOBIS GOLD TREND — TAKE PROFIT / PROTEZIONE*\n\n"
            f"📊 *XAUUSD Spot*: {price} $\n"
            f"🚨 *RSI Settimanale (1W)*: {rsi1w} (Ipercomprato Macro)\n"
            f"🔴 *RSI Mensile (1M)*: {rsi1m}\n\n"
            "🛡️ *Azione Consigliata*:\n"
            "Raggiunto il top di periodo sul grafico Settimanale.\n"
            "👉 *Eseguire SWITCH da Gold Trend a GESTIONE SEPARATA* per congelare i profitti."
        )
    else:
        msg = f"🔔 *Notifica Nobis Bot*: Ricevuto segnale da TradingView.\n{data}"

    send_telegram_message(msg)
    return "OK", 200

@app.route('/', methods=['GET'])
def home():
    return "Nobis Gold Bot Webhook Active", 200

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)
