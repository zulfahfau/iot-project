import requests
from config import BLYNK_TOKEN, BASE_URL

def blynk_get(pin):
    """Fetch data from Blynk virtual pin"""
    try:
        r = requests.get(f"{BASE_URL}/get?token={BLYNK_TOKEN}&pin={pin}", timeout=5)
        return float(r.text)
    except:
        return None

def blynk_set(pin, val):
    """Update Blynk virtual pin value"""
    try:
        requests.get(f"{BASE_URL}/update?token={BLYNK_TOKEN}&pin={pin}&value={val}", timeout=5)
    except:
        pass
