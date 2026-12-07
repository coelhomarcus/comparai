# Proxy do Comparaí: o Caddy com o Caddyfile do repositório já dentro da imagem.
# (Copiar em vez de montar o arquivo evita depender da pasta do repositório no
# servidor, que o Dokploy apaga e clona de novo a cada deploy.)
FROM caddy:2-alpine
COPY deploy/Caddyfile /etc/caddy/Caddyfile
