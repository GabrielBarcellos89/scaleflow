# ScaleFlow

Sistema desktop de geração inteligente de escalas mensais para equipes de
varejo/loja — com rodízio automático justo, controle de férias, validação de
regras de cobertura e histórico completo por auditoria.

> Projeto de portfólio (BNS). Modelo de negócio e regras genéricas, sem
> vínculo com nenhuma empresa específica.

## Stack

- **Python 3.13**
- **PySide6 (Qt)** — interface desktop
- **SQLite** — persistência
- **ReportLab** — exportação em PDF
- **OpenPyXL** — exportação em Excel
- **bcrypt** — hash de senha

## Identidade visual

| Cor | Hex | Uso |
|---|---|---|
| Vermelho primário | `#E31B23` | Ações principais, destaque de marca |
| Preto | `#111111` | Sidebar, textos fortes |
| Branco | `#FFFFFF` | Fundos de card |
| Cinza claro | `#F5F6F8` | Fundo geral |
| Cinza | `#C8CDD5` | Bordas |
| Cinza escuro | `#525B66` | Texto secundário |

Tipografia: **Rajdhani** (títulos), **Inter** (texto), **Montserrat** (botões).
As fontes não vêm empacotadas — instale localmente ou carregue via
`QFontDatabase` apontando para `.ttf` em `app/resources/fonts/` (a criar).

Toda a paleta e o QSS global vivem em `app/theme.py` — não hardcode cor em
nenhum widget.

## Estrutura

```
scaleflow/
├── main.py                    # ponto de entrada (login -> dashboard, com logout)
├── requirements.txt
├── app/
│   ├── config.py                # paths e constantes de regras de negócio
│   ├── theme.py                 # paleta, tipografia, QSS global
│   ├── database.py              # schema SQLite + seed + autenticação
│   ├── session.py                # usuário logado em memória (auditoria/permissões)
│   ├── repositories.py           # CRUD de todas as entidades + log de auditoria
│   ├── validacoes.py             # jornada, intervalo, cobertura mínima, conflitos
│   ├── rodizio.py                # motor de rodízio inteligente (índice de justiça)
│   ├── escala_generator.py       # orquestra a geração mensal completa
│   ├── exportacao.py             # exportação PDF (ReportLab) e Excel (OpenPyXL)
│   ├── resources/
│   │   └── logo_mark.svg           # ícone da marca
│   └── ui/
│       ├── login_window.py        # tela de login
│       ├── main_window.py         # sidebar + dashboard
│       ├── dialogs.py             # formulários (funcionário, função, horário, férias, usuário)
│       ├── crud_pages.py          # páginas de Funcionários, Funções, Horários, Férias, Usuários
│       ├── escalas_page.py        # geração + edição manual da escala (grade interativa)
│       ├── historico_page.py      # navegação por escalas já geradas
│       └── configuracoes_page.py  # regras vigentes + log de auditoria
└── data/
    └── scaleflow.db             # criado automaticamente na 1ª execução
```

## Como rodar

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

Usuários criados automaticamente na primeira execução:

| Usuário | Senha | Perfil |
|---|---|---|
| `admin` | `admin123` | Administrador |
| `operador` | `operador123` | Operador |

**Troque essas senhas antes de qualquer deploy real.**

## O que já está funcional (testado ponta a ponta, inclusive em modo headless)

- [x] Schema completo do banco (funcionários, funções, horários, férias,
      escalas, histórico de rodízio, auditoria, configurações)
- [x] Autenticação com senha criptografada (bcrypt) + sessão do usuário logado
- [x] Tela de login com o visual da marca
- [x] Dashboard com indicadores reais (ativos, em férias, escalas geradas, índice de justiça)
- [x] Sidebar com **permissões reais por perfil** (Operador não vê Funções,
      Horários, Usuários e Configurações — igual ao PRD original)
- [x] **CRUD completo**: Funcionários, Funções, Horários, Férias, Usuários
- [x] **Motor de rodízio inteligente**: prioriza sempre o tipo de horário
      (abertura/fechamento/intermediário) menos usado historicamente por
      cada colaborador; dentro do tipo escolhido, também rotaciona pelo
      horário específico menos usado (rodízio fino — evita que a mesma
      pessoa sempre caia no mesmo horário de almoço dentro de uma mesma
      categoria); calcula índice de justiça 0–100
- [x] **Cota fixa pra Técnico de Serviços**: distribui os técnicos ativos da
      semana como H01 (abertura, 1 pessoa), H03 (2), H04 (2) e H05 (almoço
      mais tarde, 1) — nunca H02. H01 e H05, os horários-chave, têm rodízio
      fino garantido pra não sobrecarregar sempre o mesmo colaborador
- [x] **Geração de escala mensal completa**: aplica férias, horário fixo do
      Menor Aprendiz, rodízio para as demais funções, e valida cobertura
      mínima (abertura e intervalo de almoço) dia a dia — reportando avisos
      sem travar a geração
- [x] **Alteração manual** na grade da escala (duplo clique na célula)
- [x] **Troca de horário entre colegas** na mesma semana, com auditoria
- [x] **Histórico** navegável por período, somente leitura
- [x] **Exportação PDF e Excel** com o visual da marca (banner, escala semanal)
- [x] **Log de auditoria** completo (quem fez o quê e quando), visível em Configurações
- [x] **Confirmação interativa antes de gerar** para os cenários do PRD
      ("função com só 2 colaboradores — o restante cobre sozinho?") — pergunta
      prévia (desktop: diálogo Sim/Não; web: tela de confirmação), não avisa
      só depois de já ter gerado

## Próximos passos (roadmap)

1. Tela de edição das regras de negócio (hoje em `app/config.py`)
2. Impressão direta (hoje a exportação PDF cobre o caso de uso)
3. Empacotamento standalone (PyInstaller) pra distribuição sem Python instalado
4. Integração com ponto eletrônico, notificações, app mobile (itens do PRD
   original marcados como futuros)

## Perfis de acesso

- **Administrador**: CRUD completo de funcionários/funções/horários, gera e
  aprova alterações de escala, cadastra férias, exporta e vê histórico.
- **Operador**: gera escala, altera horários, informa férias, exporta,
  imprime e consulta histórico (sem CRUD de cadastros base).
