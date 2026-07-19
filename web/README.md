# ScaleFlow Web

Versão web do ScaleFlow (FastAPI + Jinja2 + htmx), pensada pra hospedar no
seu servidor Linux e acessar via `barcellos.tec.br` atrás do Cloudflare
Tunnel que você já usa pros outros apps (ex: `wave.barcellos.tec.br`).

Reaproveita toda a lógica de negócio do app desktop (`app/`) — motor de
rodízio, geração de escala, validações, exportação PDF/Excel, schema do
banco. O que muda é só a camada de interface: em vez de janelas Qt, são
páginas HTML renderizadas pelo servidor.

O app desktop continua funcionando normalmente, sem nenhuma mudança de uso —
os dois compartilham o mesmo arquivo `data/scaleflow.db`.

## Rodar localmente (dev)

```bash
cd scaleflow          # raiz do projeto (a que tem app/, web/, main.py)
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt -r web\requirements.txt   # Windows
# source .venv/bin/activate && pip install -r requirements.txt -r web/requirements.txt  # Linux/Mac

.venv\Scripts\python.exe -m uvicorn web.main:app --reload --port 5200
```

Acesse `http://127.0.0.1:5200/login` — usuários padrão: `admin`/`admin123`
(Administrador) e `operador`/`operador123` (Operador). **Troque essas
senhas antes de expor publicamente** (tela de Usuários → Ativar/Inativar
existe, mas a troca de senha em si é feita recriando o usuário ou via
`app.repositories.redefinir_senha` — não há botão dedicado ainda).

## Deploy no servidor Linux

1. **Copiar o projeto** pra uma pasta fixa no servidor, ex: `/opt/scaleflow`.
   O zip de deploy **não tem pasta de embrulho** — `app/`, `web/`, `main.py`
   etc. já ficam na raiz do zip. Extraia o conteúdo *dentro* de
   `/opt/scaleflow` (não crie um `/opt/scaleflow/scaleflow` aninhado — se
   sua ferramenta de extração criar uma subpasta extra automaticamente,
   mova o conteúdo um nível acima antes de seguir).

2. **Criar o venv e instalar dependências**:
   ```bash
   cd /opt/scaleflow
   python3 -m venv .venv
   .venv/bin/pip install -r requirements.txt -r web/requirements.txt
   ```

3. **Configurar variáveis de ambiente**: crie o arquivo **fora** da pasta
   do projeto, em `/etc/scaleflow/scaleflow-web.env` — assim ele nunca é
   apagado quando você substitui `/opt/scaleflow` por uma versão nova do
   código:
   ```bash
   sudo mkdir -p /etc/scaleflow
   sudo tee /etc/scaleflow/scaleflow-web.env > /dev/null << EOF
   SCALEFLOW_ENV=production
   SCALEFLOW_SECRET_KEY=$(python3 -c "import secrets; print(secrets.token_urlsafe(32))")
   SCALEFLOW_HTTPS_ONLY=0
   EOF
   sudo chmod 600 /etc/scaleflow/scaleflow-web.env
   ```
   Sem isso o app recusa subir com `SCALEFLOW_ENV=production`. Deixe
   `SCALEFLOW_HTTPS_ONLY=0` se você acessa direto pelo IP local sem TLS
   (ex: `http://10.20.0.3:5200`) — com `1`, o navegador descarta o cookie
   de sessão em conexão HTTP pura e o login sempre cai em "Sessão
   expirada". Só use `1` se o acesso for exclusivamente via HTTPS.

4. **Instalar o serviço systemd**: copie `web/scaleflow-web.service` pra
   `/etc/systemd/system/scaleflow-web.service`, ajuste `User=` e os
   caminhos absolutos (`WorkingDirectory`, `ExecStart`) pro caminho real
   onde você colocou o projeto (`EnvironmentFile` já aponta pro arquivo
   fixo do passo 3, não precisa mexer). Depois:
   ```bash
   sudo systemctl daemon-reload
   sudo systemctl enable --now scaleflow-web
   sudo systemctl status scaleflow-web
   ```

5. **Confirmar que está no ar localmente** antes de expor:
   ```bash
   curl -I http://127.0.0.1:5200/login
   ```

6. **Confirmar WAL mode ativo** (necessário pra aguentar acesso concorrente
   de múltiplos usuários sem travar o SQLite):
   ```bash
   sqlite3 /opt/scaleflow/data/scaleflow.db "PRAGMA journal_mode;"
   # deve responder: wal
   ```

7. **Expor via Cloudflare Tunnel**: adicione uma nova regra de *ingress* no
   `config.yml` do `cloudflared` que você já usa pros outros apps (mesmo
   esquema do `wave.barcellos.tec.br`), apontando o subdomínio escolhido
   (ex: `scaleflow.barcellos.tec.br`) pra `http://localhost:5200` (ou
   `http://10.20.0.3:5200`, dependendo de onde o `cloudflared` roda em
   relação a este serviço). Depois:
   ```bash
   sudo systemctl restart cloudflared   # ou o nome do serviço que você usa
   ```

8. **Teste de fora da rede** (ex: 4G do celular): acesse a URL pública,
   confirme HTTPS, faça login, confira no DevTools que o cookie de sessão
   tem a flag `Secure`.

9. **Troque as senhas padrão** (`admin`/`admin123`, `operador`/`operador123`)
   antes de considerar o rollout concluído — a partir daqui o app está
   acessível pela internet.

## Por que só 1 worker (`--workers 1`)

O SQLite não ganha nada com múltiplos processos uvicorn — cada worker abriria
sua própria conexão e isso só aumentaria a chance de contenção de escrita
sem ganho real de throughput, considerando o volume baixo de uso (uma loja,
poucos usuários simultâneos). Se algum dia isso crescer muito, o caminho é
migrar pra Postgres antes de pensar em múltiplos workers.

## Arquivos deste diretório

- `main.py` — app FastAPI, monta rotas/middleware/static.
- `deps.py` — autenticação por requisição (substitui `app/session.py`).
- `csrf.py` — proteção CSRF pras rotas de mutação.
- `routers/` — uma rota por área (auth, dashboard, funcionários, escalas...).
- `templates/` — HTML (Jinja2) + partials htmx.
- `static/` — CSS (paleta portada de `app/theme.py`) e a logo.
- `.env.example` — variáveis de ambiente necessárias em produção.
- `scaleflow-web.service` — unit file de referência pro systemd.
