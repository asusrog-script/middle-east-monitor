#!/usr/bin/env fish
# Installation script for Middle East Monitor on CachyOS (Fish shell)

set -l VENV_PATH ~/.local/share/middle-east-monitor/venv
set -l INSTALL_DIR ~/.local/bin
set -l MONITOR_SCRIPT $INSTALL_DIR/middle-east-monitor

echo "=================================================="
echo "Middle East Regional Monitor - CachyOS Setup"
echo "=================================================="
echo ""

# Check Python
if not command -v python3 &>/dev/null
    echo "❌ Python 3 not found"
    echo "Install with: sudo pacman -S python"
    exit 1
end

set -l PYTHON_VERSION (python3 --version 2>&1 | string match -r '\d+\.\d+')
echo "✓ Python $PYTHON_VERSION detected"

# Check if venv exists
if test -d $VENV_PATH
    echo "✓ Virtual environment already exists at $VENV_PATH"
else
    echo "📦 Creating Python virtual environment..."
    python3 -m venv $VENV_PATH
end

# Activate venv
echo "🔧 Activating virtual environment..."
source $VENV_PATH/bin/activate.fish

# Upgrade pip
echo "📥 Upgrading pip..."
pip install --quiet --upgrade pip setuptools wheel

# Install dependencies
echo "📥 Installing dependencies..."
pip install --quiet requests feedparser pandas flask schedule

# Optional Ollama
echo ""
read -l -P "Install Ollama for AI analysis? (y/n) [n]: " install_ollama
if test "$install_ollama" = "y" -o "$install_ollama" = "Y"
    pip install --quiet ollama
    echo "ℹ️  Install Ollama from https://ollama.ai/"
    echo "   Then: ollama pull llama3"
else
    echo "⏭️  Skipping Ollama installation"
end

# Create installation directory
mkdir -p $INSTALL_DIR

# Copy and make executable
echo ""
echo "📝 Installing monitor script..."
cp middle-east-monitor.py $MONITOR_SCRIPT
chmod +x $MONITOR_SCRIPT

# Create Fish function/alias
mkdir -p ~/.config/fish/conf.d
cat > ~/.config/fish/conf.d/middle-east-monitor.fish << 'EOF'
# Middle East Monitor convenience function
function middle-east-monitor --description "Run Middle East Regional Monitor"
    set -l VENV_PATH ~/.local/share/middle-east-monitor/venv
    if test -d $VENV_PATH
        source $VENV_PATH/bin/activate.fish
    end
    ~/.local/bin/middle-east-monitor $argv
end
EOF

echo "✓ Fish function installed"

# Create systemd service for Fish
mkdir -p ~/.config/systemd/user
cat > ~/.config/systemd/user/middle-east-monitor.service << EOF
[Unit]
Description=Middle East Regional Monitor
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=$USER
WorkingDirectory=$HOME
ExecStart=$MONITOR_SCRIPT
Restart=on-failure
RestartSec=30
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=default.target
EOF

echo "✓ Systemd service created"

echo ""
echo "=================================================="
echo "✅ Installation Complete!"
echo "=================================================="
echo ""
echo "Quick Start:"
echo "  middle-east-monitor"
echo ""
echo "Access Dashboard:"
echo "  http://localhost:5000"
echo ""
echo "View Logs:"
echo "  tail -f ~/.cache/middle-east-monitor/monitor.log"
echo ""
echo "Autostart (optional):"
echo "  systemctl --user enable middle-east-monitor"
echo "  systemctl --user start middle-east-monitor"
echo ""
echo "Stop/Status:"
echo "  systemctl --user stop middle-east-monitor"
echo "  systemctl --user status middle-east-monitor"
echo ""