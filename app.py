import time
import requests
from bs4 import BeautifulSoup
import yfinance as yf
import pandas as pd
import ta
import json
import os

# --- CONFIGURAZIONE TELEGRAM ---
TELEGRAM_BOT_TOKEN = "8715636473:AAGMLA52Mm4-3UntekGcydMbyGjax9JjWrA"
TELEGRAM_CHAT_ID = "1701728542"
URL_TELEBORSA = "https://www.teleborsa.it/fondi/nobis-vita-linea-gold-trend-nobval-RkMuTk9CVkFM/grafico"
STATE_FILE = "bot_state.json"

# --- GESTIONE STATO DEL PORTAFOGLIO ---
def load_portfolio_state():
    if os.path.exists(STATE_FILE):
        try:
            with open(STATE_FILE, "r") as f:
                return json.load(f).get("position", "SEPARATA")
        except Exception:
            return "SEPARATA"
    return "SEPARATA"

def save_portfolio_state(position):
    with open(STATE_FILE, "w") as f:
        json.dump({"position": position}, f)

# --- TELEGRAM API HELPER ---
def send_telegram_message(text, reply_markup=None):
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    payload = {
        "chat_id": TELEGRAM_CHAT_ID,
        "text": text,
        "parse_mode": "Markdown"
    }
    if reply_markup:
        payload["reply_markup"] = reply_markup
    try:
        requests.post(url, json=payload)
    except Exception as e:
        print(f"Errore invio Telegram: {e}")

def answer_callback_query(callback_query_id, text):
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/answerCallbackQuery"
    try:
        requests.post(url, json={"callback_query_id": callback_query_id, "text": text})
    except Exception as e:
        print(f"Errore callback Telegram: {e}")

# --- TASTI INTERATTIVI (KEYBOARD) ---
def get_control_keyboard():
    current_pos = load_portfolio_state()
    
    keyboard = {
        "inline_keyboard": [
            [
                {"text": "🚀 Ho COMPRATO (Fondo Gold)", "callback_data": "SET_GOLD"},
                {"text": "🛡️ Ho VENDUTO (Gest. Separata)", "callback_data": "SET_SEPARATA"}
            ],
            [
                {"text": "📊 Aggiorna Report / Stato", "callback_data": "REFRESH"}
            ]
        ]
    }
    return keyboard

# --- SCRAPING NAV NOBIS ---
def get_nobis_nav():
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/115.0.0.0 Safari/537.36"
    }
    try:
        response = requests.get(URL_TELEBORSA, headers=headers, timeout=10)
        if response.status_code == 200:
            soup = BeautifulSoup(response.text, 'html.parser')
            nav_element = soup.find("span", {"id": "ctl00_cphDati_lblUltimoValore"}) or soup.find("span", class_="price")
            date_element = soup.find("span", {"id": "ctl00_cphDati_lblDataUltimoValore"})
            
            nav_value = nav_element.text.strip() if nav_element else "N/D"
            nav_date = date_element.text.strip() if date_element else "N/D"

            if nav_value == "N/D":
                for span in soup.find_all("span"):
                    text = span.text.strip()
                    if "," in text and len(text) <= 7 and text.replace(",", "").replace(".", "").isdigit():
                        nav_value = text
                        break

            return nav_value, nav_date
    except Exception as e:
        print(f"Errore nello scraping Teleborsa: {e}")
    return "N/D", "N/D"

# --- DATI ORO E RSI ---
def get_gold_data():
    gold = yf.Ticker("GC=F")
    df_1w = gold.history(period="2y", interval="1wk")
    df_1m = gold.history(period="5y", interval="1mo")

    if df_1w.empty or df_1m.empty:
        return None

    df_1w['rsi'] = ta.momentum.rsi(df_1w['Close'], window=14)
    df_1m['rsi'] = ta.momentum.rsi(df_1m['Close'], window=14)

    rsi1w = round(df_1w['rsi'].iloc[-2], 2)
    rsi1m = round(df_1m['rsi'].iloc[-2], 2)
    price = round(df_1w['Close'].iloc[-1], 2)

    return price, rsi1w, rsi1m

# --- LOGICA NOTIFICHE ---
def check_and_notify_status(mode="check"):
    gold_data = get_gold_data()
    nav_val, nav_date = get_nobis_nav()
    current_pos = load_portfolio_state()

    if not gold_data:
        if mode in ["manual", "heartbeat"]:
            send_telegram_message("❌ Errore nel recupero dati di mercato dell'Oro.")
        return

    price, rsi1w, rsi1m = gold_data
    pos_str = "🟡 GOLD TREND (Esposto)" if current_pos == "GOLD" else "🛡️ GESTIONE SEPARATA (Protetto)"

    if mode == "heartbeat":
        msg = (
            "🟢 *NOBIS BOT ONLINE (Check 6 Ore)*\n\n"
            f"• *Posizione Attuale*: {pos_str}\n"
            f"• *Prezzo Oro Spot (XAUUSD)*: ${price}\n"
            f"• *Quota Nobis Gold Trend*: {nav_val} € (al {nav_date})\n"
            f"• *RSI Settimanale (1W)*: {rsi1w}\n"
            f"• *RSI Mensile (1M)*: {rsi1m}\n\n"
            "Aggiorna la tua posizione se hai eseguito uno switch."
        )
        send_telegram_message(msg, reply_markup=get_control_keyboard())

    elif mode == "manual":
        msg = (
            "📊 *REPORT IN TEMPO REALE — NOBIS GOLD*\n\n"
            f"• *Posizione Registrata*: {pos_str}\n"
            f"• *Prezzo Oro Spot (XAUUSD)*: ${price}\n"
            f"• *Quota Nobis Gold Trend*: {nav_val} € (al {nav_date})\n"
            f"• *RSI Settimanale (1W)*: {rsi1w}\n"
            f"• *RSI Mensile (1M)*: {rsi1m}\n\n"
            f"💡 *Stato Grafico*: " + ("Area Acquisto (BUY)" if rsi1w <= 35 else "Area Vendita (SELL)" if rsi1w >= 65 else "Fase Neutra")
        )
        send_telegram_message(msg, reply_markup=get_control_keyboard())

    elif mode == "check":
        if rsi1w <= 35 and current_pos == "SEPARATA":
            msg = (
                "🚀 *NOBIS GOLD TREND — MACRO OPPORTUNITÀ SWITCH*\n\n"
                f"📊 *XAUUSD Spot*: ${price}\n"
                f"📊 *Quota Nobis Trend*: {nav_val} € (al {nav_date})\n"
                f"📈 *RSI Settimanale (1W)*: {rsi1w} (Ipervenduto)\n"
                f"🟢 *RSI Mensile (1M)*: {rsi1m}\n\n"
                "⚡ *Azione Consigliata*:\n"
                "Inversione dei minimi su timeframe 1W.\n"
                "👉 *Esegui SWITCH da Gestione Separata a GOLD TREND.*"
            )
            send_telegram_message(msg, reply_markup=get_control_keyboard())

        elif rsi1w >= 65 and current_pos == "GOLD":
            msg = (
                "🔔 *NOBIS GOLD TREND — TAKE PROFIT / PROTEZIONE*\n\n"
                f"📊 *XAUUSD Spot*: ${price}\n"
                f"📊 *Quota Nobis Trend*: {nav_val} € (al {nav_date})\n"
                f"🚨 *RSI Settimanale (1W)*: {rsi1w} (Ipercomprato)\n"
                f"🔴 *RSI Mensile (1M)*: {rsi1m}\n\n"
                "🛡️ *Azione Consigliata*:\n"
                "Massimi di periodo raggiunti su 1W.\n"
                "👉 *Esegui SWITCH da Gold Trend a GESTIONE SEPARATA.*"
            )
            send_telegram_message(msg, reply_markup=get_control_keyboard())

# --- ASCOLTO TASTI E COMANDI TELEGRAM ---
def listen_telegram_updates():
    last_update_id = 0
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/getUpdates"
    
    while True:
        try:
            res = requests.get(url, params={"offset": last_update_id + 1, "timeout": 30}).json()
            for result in res.get("result", []):
                last_update_id = result["update_id"]

                if "callback_query" in result:
                    cb = result["callback_query"]
                    cb_id = cb["id"]
                    cb_data = cb["data"]
                    chat_id = str(cb["message"]["chat"]["id"])

                    if chat_id == TELEGRAM_CHAT_ID:
                        if cb_data == "SET_GOLD":
                            save_portfolio_state("GOLD")
                            answer_callback_query(cb_id, "Posizione aggiornata: GOLD TREND 🟡")
                            send_telegram_message("✅ *Stato aggiornato*: Capitale impostato su *GOLD TREND*. Ora il bot monitorerà i segnali di vendita/take-profit.", reply_markup=get_control_keyboard())
                        elif cb_data == "SET_SEPARATA":
                            save_portfolio_state("SEPARATA")
                            answer_callback_query(cb_id, "Posizione aggiornata: GESTIONE SEPARATA 🛡️")
                            send_telegram_message("✅ *Stato aggiornato*: Capitale impostato su *GESTIONE SEPARATA*. Ora il bot monitorerà i segnali di acquisto.", reply_markup=get_control_keyboard())
                        elif cb_data == "REFRESH":
                            answer_callback_query(cb_id, "Aggiornamento dati in corso...")
                            check_and_notify_status(mode="manual")

                elif "message" in result:
                    msg = result["message"]
                    message_text = msg.get("text", "").strip().lower()
                    chat_id = str(msg.get("chat", {}).get("id"))

                    if chat_id == TELEGRAM_CHAT_ID:
                        if message_text in ["/stato", "/check", "/oro", "stato"]:
                            check_and_notify_status(mode="manual")

        except Exception as e:
            print(f"Errore ascolto Telegram: {e}")
        
        time.sleep(2)

if __name__ == '__main__':
    import threading
    print("Bot Nobis Gold attivo con Gestione Stato e Tasti Interattivi...")
    
    threading.Thread(target=listen_telegram_updates, daemon=True).start()

    send_telegram_message("🚀 *Nobis Gold Bot Avviato!*\nTasti interattivi attivi. Seleziona la tua posizione attuale:", reply_markup=get_control_keyboard())

    while True:
        check_and_notify_status(mode="check")
        check_and_notify_status(mode="heartbeat")
        time.sleep(21600)
