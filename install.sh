#!/usr/bin/env bash
# ============================================================
#  Discord Ticket Bot — VPS Installer
#  Run this on your VPS:
#    bash <(curl -fsSL YOUR_RAW_SCRIPT_URL)
#  Or if you already cloned the repo:
#    chmod +x install.sh && ./install.sh
# ============================================================

set -euo pipefail

# ── Colours ──────────────────────────────────────────────────
RED='\033[0;31m'; GREEN='\033[0;32m'; YELLOW='\033[1;33m'
CYAN='\033[0;36m'; BOLD='\033[1m'; RESET='\033[0m'

info()    { echo -e "${CYAN}[INFO]${RESET}  $*"; }
success() { echo -e "${GREEN}[OK]${RESET}    $*"; }
warn()    { echo -e "${YELLOW}[WARN]${RESET}  $*"; }
error()   { echo -e "${RED}[ERROR]${RESET} $*"; exit 1; }
header()  { echo -e "\n${BOLD}${CYAN}══ $* ══${RESET}\n"; }

prompt() {
    # prompt <VAR_NAME> <display_label> [default]
    local var="$1" label="$2" default="${3:-}"
    local value=""
    while [[ -z "$value" ]]; do
        if [[ -n "$default" ]]; then
            echo -ne "${BOLD}  $label${RESET} [${default}]: "
            read -r value
            value="${value:-$default}"
        else
            echo -ne "${BOLD}  $label${RESET}: "
            read -r value
        fi
        if [[ -z "$value" ]]; then
            warn "This field cannot be empty. Please enter a value."
        fi
    done
    printf -v "$var" '%s' "$value"
}

prompt_secret() {
    local var="$1" label="$2"
    local value=""
    while [[ -z "$value" ]]; do
        echo -ne "${BOLD}  $label${RESET}: "
        read -rs value
        echo
        if [[ -z "$value" ]]; then
            warn "This field cannot be empty."
        fi
    done
    printf -v "$var" '%s' "$value"
}

prompt_optional() {
    local var="$1" label="$2" default="${3:-}"
    echo -ne "${BOLD}  $label${RESET} [${default}]: "
    read -r value
    printf -v "$var" '%s' "${value:-$default}"
}

# ── Welcome ───────────────────────────────────────────────────
clear
echo -e "${BOLD}${CYAN}"
echo "  ╔════════════════════════════════════════════════╗"
echo "  ║       Discord Ticket Bot — VPS Installer       ║"
echo "  ╚════════════════════════════════════════════════╝"
echo -e "${RESET}"
echo "  This script will:"
echo "    1. Install Python 3.12 and MongoDB"
echo "    2. Download the bot from your GitHub repo"
echo "    3. Ask for your bot credentials"
echo "    4. Set everything up automatically"
echo "    5. Start the bot as a background service"
echo
echo -e "  ${YELLOW}Takes about 3–5 minutes. Press Enter to continue or Ctrl+C to cancel.${RESET}"
read -r

# ── Root check ────────────────────────────────────────────────
if [[ $EUID -ne 0 ]]; then
    error "Please run this script as root: sudo bash install.sh"
fi

# ── Detect OS ─────────────────────────────────────────────────
header "Detecting system"
if [[ ! -f /etc/os-release ]]; then
    error "Cannot detect OS. This script supports Ubuntu 20.04/22.04/24.04."
fi
source /etc/os-release
info "Detected: $PRETTY_NAME"

if [[ "$ID" != "ubuntu" && "$ID" != "debian" ]]; then
    warn "This script is tested on Ubuntu/Debian. Proceeding anyway..."
fi

UBUNTU_CODENAME="${UBUNTU_CODENAME:-$VERSION_CODENAME}"

# ── Step 1: System packages ───────────────────────────────────
header "Step 1/6 — Installing system packages"

apt-get update -qq
apt-get install -y -qq \
    curl wget gnupg git nano software-properties-common \
    build-essential ca-certificates lsb-release

success "Base packages installed"

# ── Python 3.12 ───────────────────────────────────────────────
info "Installing Python 3.12..."
if command -v python3.12 &>/dev/null; then
    success "Python 3.12 already installed — $(python3.12 --version)"
else
    add-apt-repository -y ppa:deadsnakes/ppa -q
    apt-get update -qq
    apt-get install -y -qq python3.12 python3.12-venv python3.12-dev python3-pip
    success "Python 3.12 installed — $(python3.12 --version)"
fi

# ── MongoDB 7 ─────────────────────────────────────────────────
info "Installing MongoDB 7..."
if systemctl is-active --quiet mongod 2>/dev/null; then
    success "MongoDB already running"
else
    curl -fsSL https://www.mongodb.org/static/pgp/server-7.0.asc \
        | gpg --dearmor -o /usr/share/keyrings/mongodb-server-7.0.gpg

    echo "deb [ arch=amd64,arm64 signed-by=/usr/share/keyrings/mongodb-server-7.0.gpg ] \
https://repo.mongodb.org/apt/ubuntu ${UBUNTU_CODENAME}/mongodb-org/7.0 multiverse" \
        > /etc/apt/sources.list.d/mongodb-org-7.0.list

    apt-get update -qq
    apt-get install -y -qq mongodb-org

    systemctl start mongod
    systemctl enable mongod
    sleep 2

    if systemctl is-active --quiet mongod; then
        success "MongoDB installed and running"
    else
        error "MongoDB failed to start. Run: systemctl status mongod"
    fi
fi

# ── Step 2: Get the bot code ──────────────────────────────────
header "Step 2/6 — Downloading bot code"

echo -e "  How do you want to get the bot code?\n"
echo "    1) Clone from GitHub (recommended)"
echo "    2) The code is already in this directory"
echo
echo -ne "  ${BOLD}Enter choice [1/2]${RESET}: "
read -r CODE_CHOICE

BOT_DIR="/root/discord-ticket-bot"

if [[ "$CODE_CHOICE" == "2" ]]; then
    # Running from inside the repo already
    SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
    BOT_DIR="$SCRIPT_DIR"
    info "Using existing directory: $BOT_DIR"
else
    # Clone from GitHub
    echo
    echo -e "  ${YELLOW}You need to push the bot folder to GitHub first.${RESET}"
    echo -e "  If you haven't done that yet, see the instructions at the bottom"
    echo -e "  of this script (press Ctrl+C now, push to GitHub, then re-run).\n"
    prompt GITHUB_URL "GitHub repository URL (e.g. https://github.com/youruser/ticket-bot)"

    if [[ -d "$BOT_DIR" ]]; then
        warn "Directory $BOT_DIR already exists."
        echo -ne "  Overwrite it? [y/N]: "
        read -r OVERWRITE
        if [[ "${OVERWRITE,,}" == "y" ]]; then
            rm -rf "$BOT_DIR"
        else
            info "Using existing directory. Pulling latest changes..."
            cd "$BOT_DIR" && git pull && cd /root
        fi
    fi

    if [[ ! -d "$BOT_DIR" ]]; then
        info "Cloning repo..."
        git clone "$GITHUB_URL" "$BOT_DIR"
        success "Repo cloned to $BOT_DIR"
    fi
fi

cd "$BOT_DIR"

# ── Step 3: Bot credentials ───────────────────────────────────
header "Step 3/6 — Bot configuration"

echo -e "  ${YELLOW}Have your Discord Developer Portal open at:${RESET}"
echo -e "  https://discord.com/developers/applications\n"

prompt_secret DISCORD_TOKEN   "Discord Bot Token (from Bot → Reset Token)"
prompt        APP_ID          "Application ID   (from General Information)"
echo
echo -e "  ${CYAN}── Company Branding ──────────────────────────────────${RESET}"
prompt          COMPANY_NAME  "Company name shown in embeds"  "My Hosting Co."
prompt          SUPPORT_EMAIL "Support email address"          "support@example.com"
prompt          WEBSITE_URL   "Website URL"                    "https://example.com"
echo
echo -e "  ${CYAN}── Optional (press Enter to keep defaults) ───────────${RESET}"
prompt_optional UNCLAIMED_HRS "Hours before unclaimed ticket auto-closes" "12"
prompt_optional LOG_LEVEL     "Log level (INFO / DEBUG / WARNING)"        "INFO"

# ── Step 4: Write .env ────────────────────────────────────────
header "Step 4/6 — Writing configuration"

cat > "$BOT_DIR/.env" <<EOF
# ── Discord ───────────────────────────────────────────────────
DISCORD_TOKEN=${DISCORD_TOKEN}
APPLICATION_ID=${APP_ID}

# ── Database ──────────────────────────────────────────────────
MONGODB_URI=mongodb://localhost:27017
MONGODB_DB=ticketbot
REDIS_URL=redis://localhost:6379

# ── Branding ──────────────────────────────────────────────────
COMPANY_NAME=${COMPANY_NAME}
SUPPORT_EMAIL=${SUPPORT_EMAIL}
WEBSITE_URL=${WEBSITE_URL}

# ── Behaviour ─────────────────────────────────────────────────
UNCLAIMED_TICKET_HOURS=${UNCLAIMED_HRS}

# ── API ───────────────────────────────────────────────────────
API_HOST=0.0.0.0
API_PORT=8000

# ── Logging ───────────────────────────────────────────────────
LOG_LEVEL=${LOG_LEVEL}
EOF

# Lock down permissions so only root can read the token
chmod 600 "$BOT_DIR/.env"
success ".env written and secured (chmod 600)"

# ── Step 5: Python environment ────────────────────────────────
header "Step 5/6 — Installing Python dependencies"

python3.12 -m venv "$BOT_DIR/.venv"
source "$BOT_DIR/.venv/bin/activate"

pip install --upgrade pip -q
pip install -r "$BOT_DIR/requirements.txt" -q

success "All Python packages installed"

# Create required directories
mkdir -p "$BOT_DIR/transcripts/output" "$BOT_DIR/logs"

# ── Step 6: systemd service ───────────────────────────────────
header "Step 6/6 — Setting up system service"

cat > /etc/systemd/system/ticketbot.service <<EOF
[Unit]
Description=Discord Ticket Bot
After=network-online.target mongod.service
Wants=network-online.target

[Service]
Type=simple
User=root
WorkingDirectory=${BOT_DIR}
ExecStart=${BOT_DIR}/.venv/bin/python main.py
Restart=always
RestartSec=5
StandardOutput=journal
StandardError=journal

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable ticketbot
systemctl start ticketbot

sleep 3

# ── Final status ──────────────────────────────────────────────
echo
if systemctl is-active --quiet ticketbot; then
    echo -e "${GREEN}${BOLD}"
    echo "  ╔════════════════════════════════════════════════╗"
    echo "  ║          ✅  Bot is running!                   ║"
    echo "  ╚════════════════════════════════════════════════╝"
    echo -e "${RESET}"
    echo -e "  ${BOLD}Next step:${RESET} Go to your Discord server and type ${BOLD}/tsetup${RESET}"
    echo -e "  to run the setup wizard and configure roles/channels.\n"
else
    echo -e "${RED}${BOLD}"
    echo "  ╔════════════════════════════════════════════════╗"
    echo "  ║   ⚠️  Bot started but may have an error        ║"
    echo "  ╚════════════════════════════════════════════════╝"
    echo -e "${RESET}"
    echo -e "  Check the logs to see what went wrong:"
fi

echo -e "  ${CYAN}Useful commands:${RESET}"
echo    "  ┌─────────────────────────────────────────────────────────┐"
echo    "  │ journalctl -u ticketbot -f          (live logs)         │"
echo    "  │ journalctl -u ticketbot -n 50       (last 50 lines)     │"
echo    "  │ systemctl restart ticketbot         (restart bot)       │"
echo    "  │ systemctl stop ticketbot            (stop bot)          │"
echo    "  │ systemctl status ticketbot          (check status)      │"
echo    "  └─────────────────────────────────────────────────────────┘"
echo

# ── How to push to GitHub (shown at end for reference) ────────
echo -e "${YELLOW}${BOLD}  ── How to push code to GitHub (if you haven't yet) ───────${RESET}"
echo    "  1. Create a free account at https://github.com"
echo    "  2. Click '+' → New repository → name it 'ticket-bot' → Create"
echo    "  3. In your Replit shell, run:"
echo    "       cd discord-ticket-bot"
echo    "       git init"
echo    "       git add ."
echo    "       git commit -m 'Initial commit'"
echo    "       git remote add origin https://github.com/YOURUSERNAME/ticket-bot.git"
echo    "       git push -u origin main"
echo    "  4. Then re-run this installer and choose option 1 (GitHub)"
echo
