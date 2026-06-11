# Copilot Instructions — LinkedIn AI Growth Agent (Single Environment)

This repository is **single-environment only** (main branch only).

## Canonical instructions
- See `.github/copilot-instructions.md` for the full, authoritative architecture + conventions.

## Deployment (server)
- Repo root: `/root/linkedin_ai_growth_agent_framework`
- Compose file: `docker-compose.yml`
- Nginx config: `nginx/nginx.conf`

## Useful commands
```bash
cd /root/linkedin_ai_growth_agent_framework

docker compose up -d --build

docker compose ps

docker compose logs -f nginx backend browser_gateway
```

## Browser Gateway (remote login)
- WebSocket (same-origin): `wss://<domain>/api/ws/browser/{token}`
- noVNC (same-origin HTTPS): `https://<domain>/novnc/vnc.html?path=novnc/websockify&autoconnect=1&resize=scale`
