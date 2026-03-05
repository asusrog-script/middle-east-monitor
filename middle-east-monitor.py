#!/usr/bin/env python3
"""
Middle East Regional Monitoring System
A real-time aircraft, fire, and news monitoring dashboard
Optimized for CachyOS + Fish Shell
"""

import requests
import schedule
import time
import threading
import logging
import sys
from datetime import datetime
from pathlib import Path
from typing import List, Dict, Optional
import json
import os

# Import check with helpful messages for Fish users
try:
    import feedparser
    import pandas as pd
    from flask import Flask, render_template_string, jsonify
except ImportError as e:
    print(f"❌ Missing dependency: {e.name}")
    print("")
    print("Install with:")
    print("  pip install requests feedparser pandas flask schedule")
    print("")
    print("Or use the automated setup:")
    print("  bash install.fish")
    sys.exit(1)

# ============================================================================
# CONFIGURATION
# ============================================================================

# Use XDG Base Directory Specification (Fish + Arch compatible)
XDG_CACHE_HOME = Path(os.environ.get('XDG_CACHE_HOME', Path.home() / '.cache'))
LOG_DIR = XDG_CACHE_HOME / "middle-east-monitor"
LOG_FILE = LOG_DIR / "monitor.log"
DATA_FILE = LOG_DIR / "score_history.log"
LOG_DIR.mkdir(parents=True, exist_ok=True)

# Setup logging with better formatting for Fish terminal
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s',
    datefmt='%Y-%m-%d %H:%M:%S',
    handlers=[
        logging.FileHandler(LOG_FILE),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Monitoring configuration
REGION_NAME = "UAE / GCC Monitoring Sector"
MIN_LAT, MAX_LAT = 12, 40
MIN_LON, MAX_LON = 30, 65

# Military aircraft callsign prefixes
MIL_TYPES = ["KC", "C17", "C5", "E3", "P8", "RC", "MC", "F15", "F16", "B52", "A400"]

# RSS feeds for news
RSS_FEEDS = [
    "https://news.google.com/rss/search?q=gulf+security",
    "https://news.google.com/rss/search?q=uae+security",
    "https://news.google.com/rss/search?q=middle+east+conflict"
]

# API endpoints with timeouts
OPENSKY_URL = "https://opensky-network.org/api/states/all"
AIRPLANES_LIVE_URL = "https://api.airplanes.live/v2/point/25/54/1000"
NASA_FIRMS_URL = "https://firms.modaps.eosdis.nasa.gov/api/area/csv/VIIRS_SNPP_NRT/world/1"

API_TIMEOUT = 10
MAX_AIRCRAFT = 120
UPDATE_INTERVAL = 2  # minutes

# ============================================================================
# UTILITIES
# ============================================================================

def in_region(lat: Optional[float], lon: Optional[float]) -> bool:
    """Check if coordinates are within monitored region."""
    if lat is None or lon is None:
        return False
    return MIN_LAT <= lat <= MAX_LAT and MIN_LON <= lon <= MAX_LON


def is_military(callsign: Optional[str]) -> bool:
    """Determine if aircraft is military based on callsign."""
    if callsign is None:
        return False
    callsign = callsign.upper().strip()
    return any(callsign.startswith(prefix) for prefix in MIL_TYPES)


def safe_request(url: str, timeout: int = API_TIMEOUT) -> Optional[Dict]:
    """Make HTTP request with error handling."""
    try:
        response = requests.get(url, timeout=timeout)
        response.raise_for_status()
        return response.json() if response.text else None
    except requests.exceptions.Timeout:
        logger.debug(f"Timeout: {url}")
    except requests.exceptions.ConnectionError:
        logger.debug(f"Connection error: {url}")
    except requests.exceptions.HTTPError as e:
        logger.debug(f"HTTP {e.response.status_code}: {url}")
    except ValueError:
        logger.debug(f"Invalid JSON: {url}")
    except Exception as e:
        logger.debug(f"Request error: {url} - {type(e).__name__}")
    return None

# ============================================================================
# DATA COLLECTION
# ============================================================================

class AircraftMonitor:
    """Handles aircraft data collection from multiple sources."""

    def __init__(self):
        self.aircraft_trails: Dict[str, List] = {}

    def get_aircraft(self) -> List[Dict]:
        """Fetch aircraft data from multiple sources."""
        aircraft = []

        # OpenSky Network API
        data = safe_request(OPENSKY_URL)
        if data and "states" in data:
            for state in data["states"]:
                try:
                    callsign = state[1]
                    lat = state[6]
                    lon = state[5]
                    alt = state[7]
                    heading = state[10]

                    if callsign and in_region(lat, lon):
                        aircraft.append({
                            "callsign": callsign.strip(),
                            "lat": lat,
                            "lon": lon,
                            "alt": alt,
                            "heading": heading,
                            "source": "opensky"
                        })
                except (IndexError, TypeError):
                    continue

        # Airplanes.live API
        data = safe_request(AIRPLANES_LIVE_URL)
        if data and "ac" in data:
            for ac in data["ac"]:
                try:
                    lat = ac.get("lat")
                    lon = ac.get("lon")

                    if in_region(lat, lon):
                        aircraft.append({
                            "callsign": ac.get("flight", "UNKNOWN").strip(),
                            "lat": lat,
                            "lon": lon,
                            "alt": ac.get("alt_baro", 0),
                            "heading": ac.get("track", 0),
                            "speed": ac.get("gs", 0),
                            "source": "airplanes.live"
                        })
                except (KeyError, TypeError):
                    continue

        return aircraft[:MAX_AIRCRAFT]

    def update_trails(self, aircraft: List[Dict]) -> List[Dict]:
        """Update and attach movement trails to aircraft."""
        for ac in aircraft:
            callsign = ac["callsign"]

            if callsign not in self.aircraft_trails:
                self.aircraft_trails[callsign] = []

            self.aircraft_trails[callsign].append([ac["lat"], ac["lon"]])
            self.aircraft_trails[callsign] = self.aircraft_trails[callsign][-6:]

            ac["trail"] = self.aircraft_trails[callsign]
            ac["military"] = is_military(callsign)

        return aircraft


class NewsMonitor:
    """Handles news feed monitoring."""

    @staticmethod
    def get_news() -> List[str]:
        """Fetch headlines from RSS feeds."""
        headlines = []

        for url in RSS_FEEDS:
            try:
                feed = feedparser.parse(url)
                for entry in feed.entries[:10]:
                    if entry.get("title"):
                        headlines.append(entry.title)
            except Exception as e:
                logger.debug(f"Feed error: {type(e).__name__}")
                continue

        return headlines[:50]


class FireMonitor:
    """Handles fire/thermal event detection."""

    @staticmethod
    def get_fires() -> List[List[float]]:
        """Fetch fire/thermal events from NASA FIRMS."""
        events = []

        try:
            response = requests.get(NASA_FIRMS_URL, timeout=API_TIMEOUT)
            response.raise_for_status()

            rows = response.text.split("\n")[1:100]

            for row in rows:
                if not row.strip():
                    continue

                try:
                    cols = row.split(",")
                    if len(cols) > 2:
                        lat = float(cols[0])
                        lon = float(cols[1])

                        if in_region(lat, lon):
                            events.append([lat, lon])
                except (ValueError, IndexError):
                    continue

        except Exception as e:
            logger.debug(f"Fire data error: {type(e).__name__}")

        return events

# ============================================================================
# ANALYSIS
# ============================================================================

def calculate_escalation_index(news_count: int, aircraft_count: int) -> int:
    """Calculate escalation index (1-10) based on activity."""
    score = 1
    score += min(news_count // 5, 4)
    score += min(aircraft_count // 20, 5)
    score = min(score, 10)

    try:
        with open(DATA_FILE, "a") as f:
            f.write(f"{time.time()},{score}\n")
    except IOError as e:
        logger.debug(f"Could not write score: {e}")

    return score


def get_ai_analysis(news: List[str], aircraft_count: int) -> str:
    """Generate AI analysis using ollama (optional)."""
    now = datetime.utcnow()

    prompt = f"""Regional Monitoring Brief

Sector: {REGION_NAME}
Date: {now.strftime("%Y-%m-%d %H:%M UTC")}
News Signals: {len(news)}
Aircraft Activity: {aircraft_count}

Provide a concise operational assessment in 2-3 sentences."""

    try:
        import ollama
        response = ollama.chat(
            model="llama3",
            messages=[{"role": "user", "content": prompt}],
            stream=False
        )
        return response.get("message", {}).get("content", "Analysis unavailable.")
    except ImportError:
        return "💡 Tip: Install Ollama for AI analysis: pip install ollama && ollama pull llama3"
    except Exception as e:
        return f"⚙️ AI service unavailable ({type(e).__name__})"

# ============================================================================
# FLASK APPLICATION
# ============================================================================

app = Flask(__name__)
app.config['JSON_SORT_KEYS'] = False

# Global state
latest_data = {}
aircraft_monitor = AircraftMonitor()
news_monitor = NewsMonitor()
fire_monitor = FireMonitor()


@app.route("/health")
def health():
    """Health check endpoint."""
    return jsonify({"status": "ok", "timestamp": datetime.utcnow().isoformat()})


@app.route("/aircraft")
def aircraft_api():
    """Get current aircraft data."""
    try:
        aircraft = aircraft_monitor.get_aircraft()
        aircraft = aircraft_monitor.update_trails(aircraft)
        return jsonify({"aircraft": aircraft, "count": len(aircraft)})
    except Exception as e:
        logger.error(f"Aircraft endpoint error: {e}")
        return jsonify({"error": str(e)}), 500


@app.route("/heatmap")
def heatmap():
    """Get heatmap data for aircraft density."""
    try:
        aircraft = aircraft_monitor.get_aircraft()
        return jsonify([[a["lat"], a["lon"], 1] for a in aircraft if a.get("lat") and a.get("lon")])
    except Exception as e:
        logger.error(f"Heatmap error: {e}")
        return jsonify({"error": str(e)}), 500


@app.route("/fires")
def fires():
    """Get fire/thermal event locations."""
    try:
        return jsonify(fire_monitor.get_fires())
    except Exception as e:
        logger.error(f"Fires error: {e}")
        return jsonify({"error": str(e)}), 500


@app.route("/news")
def news():
    """Get latest news headlines."""
    try:
        return jsonify({"news": news_monitor.get_news()})
    except Exception as e:
        logger.error(f"News error: {e}")
        return jsonify({"error": str(e)}), 500


@app.route("/scoredata")
def scoredata():
    """Get historical escalation score data."""
    try:
        if not DATA_FILE.exists():
            return jsonify({"labels": [], "values": []})

        df = pd.read_csv(DATA_FILE, names=["time", "score"], engine='python')
        df["time"] = pd.to_datetime(df["time"], unit="s")

        labels = df["time"].dt.strftime("%H:%M").tolist()
        values = df["score"].tolist()

        return jsonify({"labels": labels, "values": values})
    except Exception as e:
        logger.error(f"Score data error: {e}")
        return jsonify({"labels": [], "values": []})


@app.route("/map")
def map_view():
    """Interactive map view."""
    return render_template_string("""
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Regional Monitoring - Map</title>
    <link rel="stylesheet" href="https://unpkg.com/leaflet/dist/leaflet.css"/>
    <script src="https://unpkg.com/leaflet/dist/leaflet.js"></script>
    <script src="https://unpkg.com/leaflet.heat/dist/leaflet-heat.js"></script>
    <style>
        body { margin: 0; font-family: Arial, sans-serif; background: #0b1220; }
        #map { height: 100vh; }
        .info { background: white; padding: 10px; border-radius: 5px; }
    </style>
</head>
<body>
    <div id="map"></div>
    <script>
        const map = L.map('map').setView([25.5, 54], 6);
        
        L.tileLayer('https://{s}.basemaps.cartocdn.com/dark_all/{z}/{x}/{y}{r}.png', {
            attribution: '© OpenStreetMap © CARTO',
            subdomains: 'abcd',
            maxZoom: 19
        }).addTo(map);

        let markers = {}, trails = {}, targets = {}, heatLayer, fireLayer;

        function formatFL(alt) { return alt ? `FL ${Math.round(alt/100)}` : 'N/A'; }

        function interpolateMovement() {
            for (let cs in markers) {
                let marker = markers[cs], target = targets[cs];
                if (!target) continue;
                let current = marker.getLatLng();
                marker.setLatLng([
                    current.lat + (target.lat - current.lat) * 0.1,
                    current.lng + (target.lon - current.lng) * 0.1
                ]);
            }
        }

        setInterval(interpolateMovement, 100);

        async function updateAircraft() {
            const r = await fetch('/aircraft');
            const data = await r.json();
            
            data.aircraft.forEach(ac => {
                targets[ac.callsign] = {lat: ac.lat, lon: ac.lon};
                let icon = L.divIcon({
                    html: `<div style="color:${ac.military ? 'red' : '#22c55e'};transform:rotate(${ac.heading}deg);font-size:22px">✈</div>`,
                    className: '',
                    iconSize: [20, 20]
                });
                let popup = `<b>${ac.callsign}</b><br>Alt: ${formatFL(ac.alt)}<br>Hdg: ${Math.round(ac.heading)}°`;

                if (markers[ac.callsign]) {
                    markers[ac.callsign].setIcon(icon).setPopupContent(popup);
                } else {
                    markers[ac.callsign] = L.marker([ac.lat, ac.lon], {icon})
                        .addTo(map).bindPopup(popup);
                }

                if (ac.trail) {
                    if (trails[ac.callsign]) map.removeLayer(trails[ac.callsign]);
                    trails[ac.callsign] = L.polyline(ac.trail, {color: '#22c55e', weight: 2}).addTo(map);
                }
            });
        }

        async function updateHeat() {
            const r = await fetch('/heatmap');
            const pts = await r.json();
            if (heatLayer) map.removeLayer(heatLayer);
            heatLayer = L.heatLayer(pts, {radius: 25, blur: 20}).addTo(map);
        }

        async function updateFires() {
            const r = await fetch('/fires');
            const fires = await r.json();
            if (fireLayer) map.removeLayer(fireLayer);
            fireLayer = L.layerGroup();
            fires.forEach(f => {
                L.circleMarker(f, {radius: 6, color: 'orange', fill: true}).addTo(fireLayer);
            });
            fireLayer.addTo(map);
        }

        setInterval(updateAircraft, 5000);
        setInterval(updateHeat, 15000);
        setInterval(updateFires, 20000);
        updateAircraft(); updateHeat(); updateFires();
    </script>
</body>
</html>
    """)


@app.route("/")
def dashboard():
    """Main dashboard view."""
    return render_template_string("""
<!DOCTYPE html>
<html>
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <meta http-equiv="refresh" content="60">
    <title>Regional Monitoring Dashboard</title>
    <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body { background: #0b1220; color: #e5e7eb; font-family: 'Courier New', monospace; }
        .header { background: #020617; padding: 20px; font-size: 24px; font-weight: bold; }
        .timestamp { float: right; font-size: 13px; color: #94a3b8; }
        .ticker { background: #1e293b; padding: 10px; overflow: hidden; white-space: nowrap; border-bottom: 1px solid #374151; }
        .ticker-text { display: inline-block; padding-left: 100%; animation: scroll 60s linear infinite; }
        .ticker-text:hover { animation-play-state: paused; }
        @keyframes scroll { 0% { transform: translateX(0); } 100% { transform: translateX(-100%); } }
        .container { display: grid; grid-template-columns: 25% 50% 25%; height: 95vh; }
        .panel { padding: 20px; overflow-y: auto; border-right: 1px solid #1e293b; }
        .panel-right { border-right: none; }
        .panel h3 { margin-top: 20px; margin-bottom: 10px; color: #60a5fa; font-size: 16px; }
        .score-display { font-size: 48px; font-weight: bold; margin: 20px 0; text-align: center; }
        .score-green { color: #22c55e; } .score-yellow { color: #facc15; } .score-red { color: #ef4444; }
        .stat { margin: 10px 0; padding: 8px; background: #1e293b; border-left: 3px solid #3b82f6; }
        .news-list { list-style: none; }
        .news-list li { padding: 8px 0; border-bottom: 1px solid #374151; font-size: 13px; }
        .alerts { list-style: none; }
        .alerts li { padding: 8px; margin: 5px 0; background: #7f1d1d; border-left: 3px solid #dc2626; border-radius: 3px; }
        iframe { border: 1px solid #374151; border-radius: 5px; }
    </style>
</head>
<body>
    <div class="header">Regional Monitoring Dashboard <span class="timestamp">{{ last_update }}</span></div>
    <div class="ticker"><div class="ticker-text">⚠ Intelligence Feed — {% for n in news[:5] %}{{ n }} — {% endfor %}</div></div>
    <div class="container">
        <div class="panel">
            <h3>📰 News ({{ news|length }})</h3>
            <ul class="news-list">{% for n in news %}<li>{{ n }}</li>{% endfor %}</ul>
        </div>
        <div class="panel">
            <h3>🗺️ Activity Map</h3>
            <iframe src="/map" style="width:100%;height:50%;margin-bottom:20px;"></iframe>
            <h3>📈 Escalation Trend</h3>
            <canvas id="chart"></canvas>
            <script>
                async function loadChart() {
                    const r = await fetch('/scoredata');
                    const data = await r.json();
                    const ctx = document.getElementById('chart');
                    new Chart(ctx, {
                        type: 'line',
                        data: {
                            labels: data.labels,
                            datasets: [{
                                label: 'Escalation Index',
                                data: data.values,
                                borderColor: '#22c55e',
                                backgroundColor: 'rgba(34,197,94,0.1)',
                                tension: 0.3,
                                fill: true
                            }]
                        },
                        options: {
                            responsive: true,
                            plugins: { legend: { display: true, labels: { color: '#e5e7eb' } } },
                            scales: { y: { min: 0, max: 10, ticks: { color: '#e5e7eb' } }, x: { ticks: { color: '#e5e7eb' } } }
                        }
                    });
                }
                loadChart();
            </script>
        </div>
        <div class="panel panel-right">
            <h3>🎯 Escalation Index</h3>
            <div class="score-display {% if score <= 3 %}score-green{% elif score <= 6 %}score-yellow{% else %}score-red{% endif %}">{{ score }} / 10</div>
            <div class="stat"><strong>Sector:</strong> {{ region }}<br><strong>Date:</strong> {{ date }}<br><strong>Time:</strong> {{ time }}</div>
            <div class="stat">✈ <strong>Aircraft:</strong> {{ aircraft_count }}<br>📡 <strong>News:</strong> {{ news|length }}</div>
            <h3>⚠️ Alerts</h3>
            <ul class="alerts">{% for a in alerts %}<li>{{ a }}</li>{% endfor %}</ul>
            <h3>🤖 AI Analysis</h3>
            <div style="background: #1e293b; padding: 12px; border-radius: 5px; font-size: 12px; line-height: 1.6;">{{ analysis }}</div>
        </div>
    </div>
</body>
</html>
    """, **latest_data)

# ============================================================================
# MONITORING LOOP
# ============================================================================

def monitor_cycle():
    """Execute one monitoring cycle."""
    try:
        logger.info("Monitoring cycle started...")

        # Collect data
        news = news_monitor.get_news()
        aircraft = aircraft_monitor.get_aircraft()
        fires = fire_monitor.get_fires()

        # Analyze
        score = calculate_escalation_index(len(news), len(aircraft))
        alerts = []

        if len(aircraft) > 80:
            alerts.append("⚠️ High aircraft density")
        if len(news) > 30:
            alerts.append("⚠️ Elevated news activity")
        if len(fires) > 10:
            alerts.append("🔥 Thermal events detected")

        # Get analysis
        analysis = get_ai_analysis(news, len(aircraft))

        # Update global state
        latest_data.update({
            "news": news,
            "score": score,
            "analysis": analysis,
            "alerts": alerts,
            "aircraft_count": len(aircraft),
            "region": REGION_NAME,
            "date": datetime.utcnow().strftime("%Y-%m-%d"),
            "time": datetime.utcnow().strftime("%H:%M UTC"),
            "last_update": datetime.utcnow().strftime("%H:%M:%S UTC")
        })

        logger.info(f"✓ Cycle done | Aircraft: {len(aircraft)} | News: {len(news)} | Score: {score}/10")

    except Exception as e:
        logger.error(f"Monitoring error: {e}", exc_info=True)


def scheduler_loop():
    """Background scheduler for periodic monitoring."""
    schedule.every(UPDATE_INTERVAL).minutes.do(monitor_cycle)
    monitor_cycle()

    logger.info("✓ Scheduler running")

    while True:
        try:
            schedule.run_pending()
            time.sleep(1)
        except Exception as e:
            logger.error(f"Scheduler error: {e}")
            time.sleep(5)


# ============================================================================
# MAIN
# ============================================================================

if __name__ == "__main__":
    print("\n" + "="*60)
    print("🛫 Middle East Regional Monitoring System")
    print("="*60)
    print(f"📍 Region: {REGION_NAME}")
    print(f"📝 Logs:  {LOG_FILE}")
    print(f"💾 Data:  {DATA_FILE}")
    print("="*60 + "\n")

    # Start background scheduler
    scheduler_thread = threading.Thread(target=scheduler_loop, daemon=True)
    scheduler_thread.start()

    # Start Flask app
    print("🌐 Starting web server...")
    print("📊 Dashboard: http://localhost:5000")
    print("🗺️  Map:       http://localhost:5000/map")
    print("⚕️  Health:    http://localhost:5000/health")
    print("\n🎯 Press Ctrl+C to stop\n")

    try:
        app.run(
            host="127.0.0.1",
            port=5000,
            debug=False,
            use_reloader=False,
            threaded=True
        )
    except KeyboardInterrupt:
        print("\n\n👋 Shutdown gracefully...")
        logger.info("Application terminated")
    except Exception as e:
        logger.error(f"Fatal error: {e}", exc_info=True)
        sys.exit(1)