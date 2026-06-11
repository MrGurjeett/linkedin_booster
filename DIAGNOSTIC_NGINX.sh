#!/bin/bash

# DIAGNOSTIC SCRIPT FOR NGINX ROUTING ISSUES
# Run this on the server to check what's configured

echo "════════════════════════════════════════════════════════════════"
echo "NGINX CONFIGURATION DIAGNOSTICS"
echo "════════════════════════════════════════════════════════════════"
echo ""

echo "1. Checking if nginx.conf exists on server:"
if [ -f ./nginx/nginx.conf ]; then
    echo "   ✓ nginx/nginx.conf exists"
    echo "   File size: $(wc -c < ./nginx/nginx.conf) bytes"
else
    echo "   ✗ nginx/nginx.conf NOT FOUND"
fi
echo ""

echo "2. Checking docker-compose.yml nginx config:"
grep -A6 "^  nginx:" docker-compose.yml | grep -E "volumes:|nginx\." || echo "   Cannot parse docker-compose file"
echo ""

echo "3. Checking which nginx config is mounted in container:"
docker exec linkedin_nginx cat /etc/nginx/nginx.conf | head -10
echo ""

echo "4. Looking for proxy_pass syntax:"
docker exec linkedin_nginx grep "proxy_pass http://backend" /etc/nginx/nginx.conf
echo ""

echo "5. Checking nginx error logs (last 20 lines):"
docker logs linkedin_nginx 2>&1 | tail -20
echo ""

echo "6. Testing backend connectivity from nginx:"
docker exec linkedin_nginx curl -s http://backend:8000/ | head -5 || echo "   Cannot connect to backend"
echo ""

echo "7. Checking if /api/browser routes exist on backend:"
docker exec linkedin_backend grep -n "location.*browser\|route.*browser" app.py 2>/dev/null || \
docker exec linkedin_backend grep -r "@router" app/ | grep -i browser | head -3 || \
echo "   Checking alternative..."
echo ""

echo "════════════════════════════════════════════════════════════════"
echo "If nginx.conf doesn't exist, copy it from local:"
echo "  scp nginx/nginx.conf user@server:/root/linkedin_ai_growth_agent_framework/nginx/"
echo ""
echo "Then restart nginx:"
echo "  docker compose restart nginx"
echo "════════════════════════════════════════════════════════════════"
