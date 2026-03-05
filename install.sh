#!/bin/bash
# Complete fresh installation for CachyOS + Fish

set -e

VENV_PATH="$HOME/.local/share/middle-east-monitor/venv"
INSTALL_DIR="$HOME/.local/bin"
SCRIPT_DIR="$HOME/.local/share/middle-east-monitor"

echo "=================================================="
echo "Middle East Monitor - Fresh Install"
echo "=================================================="
echo ""

# Remove old installation
if [ -d "$VENV_PATH" ]; then
    echo "🗑️  Removing old virtual environment..."
    rm -rf "$VENV_PATH"
fi

# Create fresh venv
echo "📦 Creating new virtual environment..."
python3 -m venv "$VENV_PATH"

# Activate and upgrade
echo "🔧 Activating and upgrading pip..."
source "$VENV_PATH/bin/activate"
pip install --upgrade pip setuptools wheel

# Install dependencies
echo "📥 Installing dependencies..."
pip install requests feedparser pandas flask schedule

# Optional Ollama
echo ""
read -p "Install Ollama? (y/n) [n]: " install_ollama
if [[ $install_ollama =~ ^[Yy]$ ]]; then
    pip install ollama
    echo "✓ Ollama installed"
fi

# Create directories
mkdir -p "$INSTALL_DIR"
mkdir -p "$SCRIPT_DIR"

# Copy Python script
echo "📝 Installing Python script..."
cp middle-east-monitor.py "$SCRIPT_DIR/middle-east-monitor.py"

# Create BASH wrapper (this activates venv automatically)
echo "🔧 Creating wrapper script..."
cat > "$INSTALL_DIR/middle-east-monitor" << 'WRAPPER'
#!/bin/bash
VENV_PATH="$HOME/.local/share/middle-east-monitor/venv"
SCRIPT_PATH="$HOME/.local/share/middle-east-monitor/middle-east-monitor.py"

if [ ! -f "$VENV_PATH/bin/activate" ]; then
    echo "❌ Virtual environment not found. Run: bash reinstall.sh"
    exit 1
fi

source "$VENV_PATH/bin/activate"
exec python3 "$SCRIPT_PATH" "$@"
WRAPPER

chmod +x "$INSTALL_DIR/middle-east-monitor"
echo "✓ Wrapper script created"

# Create Fish function
mkdir -p "$HOME/.config/fish/conf.d"
cat > "$HOME/.config/fish/conf.d/middle-east-monitor.fish" << 'FISH'
function middle-east-monitor --description "Run Middle East Regional Monitor"
    ~/.local/bin/middle-east-monitor $argv
end
FISH

echo "✓ Fish function installed"

# Systemd service
mkdir -p "$HOME/.config/systemd/user"
cat > "$HOME/.config/systemd/user/middle-east-monitor.service" << SYSTEMD
[Unit]
Description=Middle East Regional Monitor
After=network-online.target

[Service]
Type=simple
User=$USER
ExecStart=$INSTALL_DIR/middle-east-monitor
Restart=on-failure
RestartSec=30

[Install]
WantedBy=default.target
SYSTEMD

echo "✓ Systemd service created"

echo ""
echo "=================================================="
echo "✅ Installation Complete!"
echo "=================================================="
echo ""
echo "Next steps:"
echo "1. Reload Fish config:"
echo "   source ~/.config/fish/config.fish"
echo ""
echo "2. Start the monitor:"
echo "   middle-east-monitor"
echo ""
echo "3. Open in browser:"
echo "   http://localhost:5000"
echo ""
echo "4. View logs:"
echo "   tail -f ~/.cache/middle-east-monitor/monitor.log"
echo ""