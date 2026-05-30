#!/usr/bin/env bash
# SynBio Platform - Quick Start Script
# This script starts both the backend and frontend services

echo "=============================================="
echo "  SynBio Genetic Circuit Platform"
echo "=============================================="
echo ""

# Colors
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
NC='\033[0m'

# Check Python
echo -e "${BLUE}[1/3] Checking Python environment...${NC}"
if command -v python3 &> /dev/null; then
    PYTHON=python3
elif command -v python &> /dev/null; then
    PYTHON=python
else
    echo -e "${RED}Error: Python not found!${NC}"
    exit 1
fi
echo -e "${GREEN}Python found: $($PYTHON --version)${NC}"

# Check Node.js
echo -e "${BLUE}[2/3] Checking Node.js environment...${NC}"
if command -v node &> /dev/null; then
    echo -e "${GREEN}Node.js found: $(node --version)${NC}"
else
    echo -e "${RED}Error: Node.js not found!${NC}"
    exit 1
fi

# Install dependencies
echo -e "${BLUE}[3/3] Installing dependencies...${NC}"

echo ""
echo "Installing Python dependencies..."
cd backend
$PYTHON -m pip install -r requirements.txt
cd ..

echo ""
echo "Installing frontend dependencies..."
cd frontend
npm install
cd ..

echo ""
echo -e "${GREEN}==============================================${NC}"
echo -e "${GREEN}  Setup Complete!${NC}"
echo -e "${GREEN}==============================================${NC}"
echo ""
echo "To start the platform:"
echo ""
echo "  Backend (Flask):"
echo "    cd backend"
echo "    python app.py"
echo ""
echo "  Frontend (React):"
echo "    cd frontend"
echo "    npm run dev"
echo ""
echo "  Initialize database:"
echo "    mysql -u root -p < database/init.sql"
echo ""
echo "  CLI Tool:"
echo "    cd cli"
echo "    pip install -e ."
echo "    synbio-cli --help"
echo ""
echo -e "${YELLOW}Make sure MySQL is running and configured!${NC}"
