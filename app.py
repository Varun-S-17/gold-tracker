import streamlit as st
import pandas as pd
import requests
from bs4 import BeautifulSoup
from prophet import Prophet
import datetime
import urllib.parse

# --- 1. CONFIGURATION ---
# Get this free API key by sending "I allow callmebot to send me messages" 
# to +34 698 28 89 73 on WhatsApp
PHONE_NUMBER = "+91YOUR_PHONE_NUMBER" # e.g. +919876543210
CALLMEBOT_API_KEY = "YOUR_API_KEY"

# --- 2. WEB SCRAPER (Bengaluru 22K Gold) ---
@st.cache_data(ttl=3600) # Cache for 1 hour to prevent IP blocks
def fetch_historical_gold_data():
  @st.cache_data(ttl=3600) 
def fetch_historical_gold_data():
    url = "https://www.goodreturns.in/gold-rates/bangalore.html"
    # Added a standard Chrome User-Agent to bypass basic bot-blockers
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/114.0.0.0 Safari/537.36"
    }
    
    try:
        response = requests.get(url, headers=headers, timeout=10)
        soup = BeautifulSoup(response.content, 'html.parser')
        
        dates = []
        prices = []
        
        # Search all tables for historical data
        for table in soup.find_all('table'):
            text = table.get_text().lower()
            # Look for tables containing both 'date' and either '22 carat' or '22k'
            if 'date' in text and ('22 carat' in text or '22k' in text):
                rows = table.find_all('tr')
                for row in rows:
                    cols = row.find_all(['td', 'th'])
                    if len(cols) >= 2:
                        date_str = cols[0].text.strip()
                        # Strip currency symbols, commas, and whitespace
                        price_str = cols[1].text.strip().replace('₹', '').replace(',', '').strip()
                        
                        try:
                            # GoodReturns dates format: "24 Aug 2026"
                            date_obj = datetime.datetime.strptime(date_str, "%d %b %Y")
                            dates.append(date_obj)
                            prices.append(float(price_str) / 10) # Convert 10g price to 1g
                        except ValueError:
                            # If date parsing fails (e.g., header row), skip it safely
                            continue
                
                # Stop looking once we've found and parsed the correct table
                if len(dates) > 0:
                    break
                    
        df = pd.DataFrame({'ds': dates, 'y': prices})
        return df.sort_values(by='ds')
        
    except Exception as e:
        # In case of network errors or missing elements
        st.error(f"Scraper Error: {e}")
        return pd.DataFrame()
        
# --- 4. WHATSAPP NOTIFICATION ---
def send_whatsapp(date_obj, price):
    date_formatted = date_obj.strftime('%d %B %Y')
    message = f"📉 Gold Prediction: Lowest 22K price (ex-GST) in the first 12 days is predicted to be ₹{price:.2f}/gram on {date_formatted}."
    encoded_message = urllib.parse.quote(message)
    
    url = f"https://api.callmebot.com/whatsapp.php?phone={PHONE_NUMBER}&text={encoded_message}&apikey={CALLMEBOT_API_KEY}"
    requests.get(url)

# --- 5. STREAMLIT WEB INTERFACE ---
st.title("🪙 Bengaluru 22K Gold Tracker & Predictor")
st.write("Tracking base price without GST.")

with st.spinner('Scraping latest gold rates...'):
    df = fetch_historical_gold_data()

if not df.empty:
    st.subheader("Recent Historical Trend")
    st.line_chart(df.set_index('ds')['y'])
    
    date_pred, price_pred = predict_lowest_day(df)
    
    if date_pred:
        st.success(f"**Prediction Engine:** The lowest price in the first 12 days of the month is expected on **{date_pred.strftime('%d %B')}** at roughly **₹{price_pred:.2f} / gram**.")
        
        if st.button("Send me a WhatsApp Alert Now"):
            send_whatsapp(date_pred, price_pred)
            st.toast("WhatsApp message sent!")
else:
    st.error("Failed to scrape data. The website structure may have changed.")
