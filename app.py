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
    """
    Scrapes 10-day historical 22K gold price from GoodReturns Bengaluru.
    For a production app, you would append this to a CSV daily to build 
    a multi-month dataset for the Prophet model.
    """
    url = "https://www.goodreturns.in/gold-rates/bangalore.html"
    headers = {"User-Agent": "Mozilla/5.0"}
    response = requests.get(url, headers=headers)
    soup = BeautifulSoup(response.content, 'html.parser')
    
    # Locate the historical data table on GoodReturns
    tables = soup.find_all('table')
    
    dates = []
    prices = []
    
    # Parsing logic (specifically targeting the 10-day history table)
    for table in tables:
        if 'Date' in table.text and '22 Carat' in table.text:
            rows = table.find_all('tr')[1:] # Skip header
            for row in rows:
                cols = row.find_all('td')
                if len(cols) >= 2:
                    date_str = cols[0].text.strip()
                    # Clean ₹ and commas to get pure integer
                    price_str = cols[1].text.strip().replace('₹', '').replace(',', '').strip()
                    try:
                        # Convert to datetime and int
                        date_obj = datetime.datetime.strptime(date_str, "%d %b %Y")
                        dates.append(date_obj)
                        prices.append(int(price_str) / 10) # Convert 10g price to 1g price
                    except:
                        continue
            break
            
    # Prophet requires columns to be named 'ds' (datestamp) and 'y' (value)
    df = pd.DataFrame({'ds': dates, 'y': prices})
    return df.sort_values(by='ds')

# --- 3. PREDICTION MODEL ---
def predict_lowest_day(df):
    if len(df) < 5:
        return None, None
        
    m = Prophet(daily_seasonality=True, yearly_seasonality=False)
    m.fit(df)
    
    # Predict next 30 days
    future = m.make_future_dataframe(periods=30)
    forecast = m.predict(future)
    
    current_date = datetime.datetime.now()
    next_month = (current_date.replace(day=1) + datetime.timedelta(days=32)).replace(day=1)
    
    # Filter for the first 12 days of the NEXT month
    first_12_days = forecast[
        (forecast['ds'].dt.month == next_month.month) & 
        (forecast['ds'].dt.year == next_month.year) & 
        (forecast['ds'].dt.day <= 12)
    ]
    
    if not first_12_days.empty:
        lowest = first_12_days.loc[first_12_days['yhat'].idxmin()]
        return lowest['ds'], lowest['yhat']
    return None, None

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
