# Smart Greenhouse Monitoring and Automation System

A comprehensive IoT monitoring and automation platform designed for precision agriculture. This system integrates real-time environmental data acquisition via ESP32 and Blynk IoT, advanced data visualization with Plotly, and predictive analytics using Random Forest machine learning models.

## Core Features

- **Real-time Environmental Monitoring**: Continuous tracking of Temperature, Humidity, eCO2, TVOC, AQI, and Motion (PIR) with high-frequency telemetry updates.
- **Automated Health Assessment**: Real-time health index calculation based on established agronomic thresholds.
- **Predictive Fertilizer AI**: Implementation of Random Forest Classifier and Regressor models to determine optimal fertilization intensity and cycle counts.
- **Statistical Anomaly Detection**: Automated identification of sensor data deviations to prevent hardware failure or environmental stress.
- **Operational Control Modes**: Support for both manual override and autonomous AI-driven management of ventilation and irrigation systems.
- **Comprehensive Alert Logging**: Systematic recording of threshold violations and critical system events.

## Project Architecture

```text
.
├── main.py              # Application entry point and UI layout
├── config.py            # Global configuration and system thresholds
├── utils/               # Core logic modules
│   ├── blynk.py         # IoT cloud communication layer
│   ├── sensors.py       # Data processing and statistical analysis
│   └── models.py        # Machine learning and decision engines
├── firmware/            # Embedded systems source code
│   └── iot.cpp          # ESP32 firmware implementation
└── notes/               # Technical documentation and developmental logs
```

## Technology Stack

- **Frontend/Dashboard**: Streamlit Framework
- **Cloud Infrastructure**: Blynk IoT Platform
- **Machine Learning**: Scikit-learn (Random Forest Algorithms)
- **Data Visualization**: Plotly Analytics Engine
- **Hardware Platform**: ESP32 Microcontroller

## Installation and Deployment

### 1. System Requirements
- Python 3.9 or higher
- Active Blynk IoT account and template configuration

### 2. Environment Setup
```bash
# Clone the project repository
git clone <repository-url>
cd iot-greenhouse

# Install required dependencies
pip install streamlit requests pandas numpy scikit-learn plotly streamlit-autorefresh
```

### 3. System Configuration
Modify the `config.py` file with the appropriate credentials:
```python
BLYNK_TOKEN = "YOUR_BLYNK_TOKEN"
```

### 4. Application Execution
```bash
streamlit run main.py
```

## Machine Learning Integration

The system utilizes a Random Forest model trained on agronomic datasets to facilitate intelligent decision-making:
- **Classification**: Determines the appropriate fertilization category (None, Light, or Heavy).
- **Regression**: Estimates the precise number of pulses required for irrigation cycles.
- **Feature Importance**: Provides transparency by visualizing the impact of specific environmental variables on system decisions.

---
*Project documentation for Smart Agriculture and IoT Systems.*
