server {
    listen 80;
    server_name boostlinkedin.app www.boostlinkedin.app;
    return 301 https://$host$request_uri;
}

server {
    listen 443 ssl;
    server_name boostlinkedin.app www.boostlinkedin.app;

    ssl_certificate /etc/letsencrypt/live/boostlinkedin.app/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/boostlinkedin.app/privkey.pem;
    include /etc/letsencrypt/options-ssl-nginx.conf;
    ssl_dhparam /etc/letsencrypt/ssl-dhparams.pem;

    location /api/ {
        proxy_pass http://127.0.0.1:8000/;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    location / {
        proxy_pass http://127.0.0.1:3000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
