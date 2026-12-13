# Deploy na VPS (Docker Compose ou Dokploy)

O `docker-compose.yml` sobe o Comparaí numa máquina só, mas com **cada componente no seu contêiner**, como na arquitetura do trabalho: os 4 serviços de supermercado, o backend, o site do cliente e o painel. Os contêineres se falam pela rede interna do Docker por nome (`http://mateus:5003`, `http://backend:8000`), usando as mesmas variáveis `*_URL` que permitiriam espalhar as peças em máquinas diferentes.

Na frente fica um proxy (Caddy), o único contêiner com portas abertas. Ele atende o domínio com HTTPS automático e encaminha cada caminho:

| Caminho | Vai para | Senha |
|---|---|---|
| `/` | site do cliente (`cliente:8080`) | não |
| `/api/busca`, `/api/mercados` | backend (`backend:8000`) | não |
| `/docs` | OpenAPI do backend | não |
| `/painel/` | painel de controle (`painel:8081`) | sim |
| `/painel/api/...` | backend, chamado pelo painel | sim |
| `/api/admin/...` | backend (para `curl`) | sim |

Os serviços de supermercado não ficam acessíveis de fora: só o backend fala com eles.

```
navegador ──HTTPS──▶ proxy ─┬─▶ cliente
                            ├─▶ painel
                            └─▶ backend ──▶ atacadao, carrefour, mateus, paodeacucar ──▶ sites reais
```

Nada é guardado entre deploys: o cache dos serviços e o registro de eventos começam vazios a cada subida. Só os certificados HTTPS ficam no volume `certificados`, para não pedir um certificado novo ao Let's Encrypt a cada deploy (há limite de pedidos por semana).

## Primeira subida

Na VPS, com Docker instalado e as portas 80 e 443 liberadas:

1. Crie um registro DNS do tipo A apontando o domínio (ex.: `comparai.seudominio.com`) para o IP da VPS.
2. Copie o projeto para a VPS (`git clone` ou `rsync`) e entre na pasta.
3. Gere o hash da senha do painel:

   ```bash
   docker run --rm caddy:2-alpine caddy hash-password --plaintext 'sua-senha'
   ```

4. Crie o `.env` a partir do modelo e preencha `DOMINIO` e `PAINEL_SENHA_HASH` (entre aspas simples):

   ```bash
   cp .env.example .env
   ```

5. Suba tudo:

   ```bash
   docker compose up -d --build
   ```

Abra `https://comparai.seudominio.com` (site do cliente) e `https://comparai.seudominio.com/painel/` (usuário `admin` e a senha do passo 3).

## Atualizar depois de mudar o código

```bash
git pull
```

```bash
docker compose up -d --build
```

O `deploy/Caddyfile` vai dentro da imagem do proxy (`deploy/proxy.Dockerfile`), então mudanças nele também entram com `--build`.

## Comandos úteis

```bash
docker compose ps
```

```bash
docker compose logs -f backend
```

Derrubar um supermercado de verdade, para a demonstração de tolerância a falhas (o site continua com os outros três, e o circuito do Mateus abre no painel):

```bash
docker compose stop mateus
```

```bash
docker compose start mateus
```

Desligar tudo:

```bash
docker compose down
```

## No Dokploy

O Dokploy já tem o próprio proxy (Traefik) nas portas 80 e 443, que cuida do domínio e do HTTPS. Por isso há um arquivo próprio, o `docker-compose.dokploy.yml`: os mesmos contêineres, mas o Caddy não publica portas nem pede certificado. Ele só escuta na porta 80 da rede interna e continua fazendo as rotas (`/`, `/api`, `/painel`) e a senha do painel.

1. **Suba o código para um repositório Git** (GitHub, GitLab ou qualquer Git). Em repositório privado, conecte o GitHub ao Dokploy ou cadastre uma chave SSH.
2. **Crie o serviço:** no Dokploy, crie um projeto e, dentro dele, *Create Service → Compose*, tipo *Docker Compose*.
3. **Origem do código:** em *General*, escolha o provedor (GitHub ou Git), o repositório e o branch. Em **Compose Path** coloque:

   ```text
   ./docker-compose.dokploy.yml
   ```

4. **Variáveis:** em *Environment*, cole as linhas abaixo, com o hash gerado por `docker run --rm caddy:2-alpine caddy hash-password --plaintext 'sua-senha'`, entre aspas simples:

   ```text
   PAINEL_USUARIO=admin
   PAINEL_SENHA_HASH='$2a$14$...'
   FONTE=auto
   ```

   `DOMINIO` e as portas não entram aqui: no Dokploy quem cuida disso é o Traefik.
5. **Redes:** não precisa mexer. Deixe *Isolated Deployments* desligado (está obsoleto) e não altere a seção *Networks*. O Dokploy liga só o `proxy` à rede compartilhada `dokploy-network`, para o Traefik alcançá-lo; os outros contêineres ficam na rede própria do app. O proxy chama os demais por apelidos únicos (`comparai-backend`, `comparai-cliente`, `comparai-painel`), então um serviço chamado `backend` em outro app não se mistura com o nosso.
6. **Domínio:** aponte o DNS (registro A) do domínio para o IP da VPS. Em *Domains → Add Domain*, preencha:
   - **Service:** `proxy`
   - **Host:** `comparai.seudominio.com`
   - **Path:** `/`
   - **Container Port:** `80`
   - **HTTPS:** ligado, com o certificado **Let's Encrypt**
7. **Deploy:** clique em *Deploy*. A cada mudança de domínio é preciso fazer o deploy de novo.

O site fica em `https://comparai.seudominio.com` e o painel em `https://comparai.seudominio.com/painel/`.

- **Domínio grátis do Dokploy (sslip.io):** também funciona, mas só em HTTP.
- **Deploy automático:** ligue *Autodeploy* para fazer o deploy a cada push no branch.
- **Logs:** cada contêiner tem os seus na aba *Logs*.
- **Derrubar um supermercado na demonstração:** use **Fora do ar** no painel, como no roteiro. Para encerrar o processo de verdade, pare o contêiner dele (por exemplo `mateus`) na aba de serviços do Dokploy ou com `docker stop` no terminal da VPS.

## Testar no próprio computador

Sem domínio, deixe `DOMINIO` vazio ou use `DOMINIO=:80` no `.env` (só HTTP) e, se a porta 80 estiver ocupada, `PORTA_HTTP=8888`. O site fica em `http://localhost:8888` e o painel em `http://localhost:8888/painel/`.

## Se os sites dos supermercados bloquearem a VPS

Alguns sites recusam pedidos vindos de IPs de datacenter. Com `FONTE=auto` (padrão), o serviço afetado responde com o snapshot gravado no repositório e o sistema continua funcionando. Para usar só os snapshots, ponha `FONTE=snapshot` no `.env` e rode `docker compose up -d` de novo.

## Desenvolvimento continua igual

`python start.py` continua subindo tudo sem Docker, nas portas 8000, 8080 e 8081. O frontend identifica o modo pela porta: nas portas 8080 e 8081 procura o backend na 8000; atrás do proxy usa o próprio domínio.
