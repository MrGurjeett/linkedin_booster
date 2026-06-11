FROM python:3.10

WORKDIR /app

COPY requirements.txt .

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Install Playwright Python package
RUN pip install playwright

# Install system dependencies
RUN apt-get update && apt-get install -y \
    xvfb \
    xauth \
    x11-utils \
    x11-xserver-utils \
    fluxbox \
    x11vnc \
    websockify \
    novnc \
    libnss3 \
    libatk1.0-0 \
    libatk-bridge2.0-0 \
    libcups2 \
    libxkbcommon0 \
    libxcomposite1 \
    libxdamage1 \
    libxrandr2 \
    libgbm1 \
    libasound2 \
    fonts-liberation \
    libpango-1.0-0 \
    libpangocairo-1.0-0 \
    libgtk-3-0 \
    libxshmfence1 \
    libglu1 \
    && rm -rf /var/lib/apt/lists/*

# Install Playwright browser
RUN playwright install chromium

COPY . .

# Copy startup script
COPY start_browser_env.sh /start_browser_env.sh
RUN chmod +x /start_browser_env.sh

# Ports for API + VNC
EXPOSE 7000
EXPOSE 5900
EXPOSE 6080

# Start browser gateway environment
CMD ["/start_browser_env.sh"]