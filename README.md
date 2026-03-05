# 🛫 Middle East Regional Monitor

Real-time monitoring dashboard for aircraft, fires, and news in the UAE/GCC region.
**Optimized for CachyOS + Fish Shell**

## 🚀 Quick Start (30 seconds)

### 1. Install Python & Git
```fish
sudo pacman -S python python-pip git
```

### 2. Clone or Download
```fish
git clone https://github.com/asusrog-script/middle-east-monitor.git
cd middle-east-monitor
```

### 3. Run Installer
```fish
bash install.fish
```

### 4. Start Monitor
```fish
middle-east-monitor
```

Open: **http://localhost:5000**

## 📋 Features

- 🛫 **Live Aircraft Tracking** (OpenSky + Airplanes.live)
- 🔥 **Fire Detection** (NASA FIRMS)
- 📰 **News Monitoring** (Google News RSS)
- 🤖 **AI Analysis** (Ollama llama3, optional)
- 📊 **Escalation Index** (Real-time threat scoring)
- 🗺️ **Interactive Maps** (Leaflet.js)
- 📈 **Historical Trends** (Chart.js)

## 💾 Install Paths (Fish Shell)

After installation with `bash install.fish`:

```fish
# Run anytime:
middle-east-monitor

# View logs:
tail -f ~/.cache/middle-east-monitor/monitor.log

# View data:
cat ~/.cache/middle-east-monitor/score_history.log
```

## ⚙️ Systemd Autostart (Optional)

Enable to run at login:

```fish
systemctl --user enable middle-east-monitor
systemctl --user start middle-east-monitor

# Check status:
systemctl --user status middle-east-monitor

# View logs:
journalctl --user -u middle-east-monitor -f
```

## 🔌 API Endpoints

| Endpoint | Purpose |
|----------|---------|
| `GET /` | Main dashboard |
| `GET /map` | Interactive Leaflet map |
| `GET /aircraft` | Aircraft data (JSON) |
| `GET /heatmap` | Density heatmap data |
| `GET /fires` | Fire locations (JSON) |
| `GET /news` | News headlines (JSON) |
| `GET /scoredata` | Historical escalation scores |
| `GET /health` | Health check |

**Example:**
```fish
curl http://localhost:5000/aircraft | jq
curl http://localhost:5000/news | jq
```

## 🤖 Optional: AI Analysis

Install Ollama for intelligent analysis:

1. Download: https://ollama.ai
2. Install the model:
   ```fish
   ollama pull llama3
   ```
3. Install Python binding:
   ```fish
   pip install --user ollama
   ```

The monitor will automatically use it if available.

## ⚙️ Configuration

Edit `middle-east-monitor.py` to customize:

```python
REGION_NAME = "UAE / GCC Monitoring Sector"
MIN_LAT, MAX_LAT = 12, 40        # Latitude bounds
MIN_LON, MAX_LON = 30, 65        # Longitude bounds
UPDATE_INTERVAL = 2              # Minutes between updates
MAX_AIRCRAFT = 120               # Max aircraft to track
API_TIMEOUT = 10                 # API request timeout
```

## 📊 Monitoring Data

Historical data stored in:
```
~/.cache/middle-east-monitor/score_history.log
```

Format: `timestamp,escalation_score`

Escalation score (1-10):
- **1-3**: Low activity ✅
- **4-6**: Moderate activity ⚠️
- **7-10**: High activity 🔴

## 🐛 Troubleshooting

### Port 5000 already in use
```fish
lsof -i :5000
kill -9 <PID>
```

### Python dependency errors
```fish
pip install --user requests feedparser pandas flask schedule
```

### Missing virtual environment
```fish
python3 -m venv ~/.local/share/middle-east-monitor/venv
source ~/.local/share/middle-east-monitor/venv/bin/activate.fish
pip install requests feedparser pandas flask schedule
```

### Check logs
```fish
tail -f ~/.cache/middle-east-monitor/monitor.log
```

## 📝 Requirements

- **Python 3.8+** (`pacman -S python`)
- **pip** (included with Python)
- **~50MB** disk space (minimal)
- **Internet connection** (for APIs)

## 🛠️ Manual Installation (Without Script)

```fish
# 1. Create venv
python3 -m venv ~/.local/share/middle-east-monitor/venv

# 2. Activate in Fish
source ~/.local/share/middle-east-monitor/venv/bin/activate.fish

# 3. Install deps
pip install requests feedparser pandas flask schedule

# 4. Copy script
cp middle-east-monitor.py ~/.local/bin/middle-east-monitor
chmod +x ~/.local/bin/middle-east-monitor

# 5. Add to Fish config
echo "alias middle-east-monitor='source ~/.local/share/middle-east-monitor/venv/bin/activate.fish && ~/.local/bin/middle-east-monitor'" >> ~/.config/fish/config.fish
```

## 🔒 Security Notes

- Only listens on `127.0.0.1:5000` (localhost only)
- All data is public (ADS-B, NASA FIRMS, Google News)
- No credentials stored
- No external calls outside monitoring region
- Logs stored locally

## 📄 License

Educational/Research Use Only

## ⚠️ Disclaimer

This tool monitors **publicly available data**:
- ADS-B aircraft transponder data
- NASA FIRMS public satellite thermal data
- Google News RSS feeds

Ensure compliance with local regulations and terms of service.

## 🤝 Contributions Welcome

Issues, feature requests, and PRs appreciated!

## 📞 Support

```fish
# View logs
tail -f ~/.cache/middle-east-monitor/monitor.log

# Check Python version
python3 --version

# List installed packages
pip list | grep -E "requests|feedparser|pandas|flask"
```

---

Made for **CachyOS** with ❤️ and **Fish** 🐟
