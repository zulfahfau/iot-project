# Blynk Configuration
BLYNK_TOKEN = "G1m1XrOsHIo_sJeqkWkGwBE6oIYqliEs"
BASE_URL = "https://blynk.cloud/external/api"

# Sensor Pins
VPINS = {
    "temperature": "V0", 
    "humidity": "V1", 
    "aqi": "V2",
    "tvoc": "V3", 
    "eco2": "V4", 
    "pir": "V5", 
    "ir": "V6", 
    "spray": "V7",
    "fan_manual": "V8",
    "mode": "V9",
    "fan": "V10"
}

# Thresholds
THR = {
    "temp_max": 25, 
    "temp_min": 22, 
    "hum_min": 70, 
    "hum_max": 80,
    "eco2_max": 2000, 
    "tvoc_max": 500
}

# General App Config
MAX_HISTORY = 40
REFRESH_INTERVAL = 5
