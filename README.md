<div align="center">

# 🚀 NEXUS WORKSPACE

### Plataforma web de gestão administrativa e financeira para coworkings

[![CI](https://github.com/jptragino-dev/nexus-workspace/actions/workflows/ci.yml/badge.svg)](https://github.com/jptragino-dev/nexus-workspace/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/Python-3.12+-3776AB?style=flat-square&logo=python&logoColor=white)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![SQLAlchemy](https://img.shields.io/badge/SQLAlchemy_2-D71F00?style=flat-square&logo=sqlalchemy&logoColor=white)](https://www.sqlalchemy.org/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-4169E1?style=flat-square&logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![Docker](https://img.shields.io/badge/Docker-2496ED?style=flat-square&logo=docker&logoColor=white)](https://www.docker.com/)
[![Ruff](https://img.shields.io/badge/code%20style-ruff-261230?style=flat-square)](https://docs.astral.sh/ruff/)

</div>

---

## 📌 Sobre o projeto

O **Nexus Workspace** centraliza a operação financeira de um coworking: cadastro de clientes (PF e PJ), planos, contratos, geração automática de cobranças mensais, registro de pagamentos e um dashboard com receita, inadimplência e próximos vencimentos.

É uma aplicação full stack: **API REST em FastAPI** com **SQLAlchemy 2.0**, interface web em **HTML, CSS e JavaScript puro**, banco **SQLite** (desenvolvimento) ou **PostgreSQL** (Docker), com testes automatizados e CI rodando nos dois bancos.

> ⚠️ Projeto de portfólio. Todos os dados exibidos são fictícios e gerados pelo script de seed.

---

## ✨ Funcionalidades

| Módulo | O que faz |
|---|---|
| **Dashboard** | Recebido no mês e no total, valores a receber e em atraso, clientes inadimplentes, receita dos últimos 12 meses, contratos por plano e próximos vencimentos |
| **Clientes** | Cadastro de PF/PJ com **validação real de CPF e CNPJ** (dígitos verificadores), busca por nome ou documento, ativação/inativação e exportação em CSV |
| **Planos** | Catálogo de planos com nomes únicos; planos desativados não podem ser contratados |
| **Contratos** | Ao criar um contrato, as cobranças mensais são geradas automaticamente; o cancelamento encerra as cobranças futuras e **mantém a dívida já vencida** |
| **Cobranças** | Filtros por status (pendente, paga, atrasada, cancelada); o pagamento exige **valor exato** e **ID de transação único**, o que impede baixa em duplicidade |

---

## 🖥️ Demonstração

### 📊 Dashboard
![Dashboard Administrativo](screenshots/dashboard.png)

### 👥 Clientes
![Gestão de Clientes](screenshots/clientes.png)

### 💳 Cobranças
![Gestão de Cobranças](screenshots/cobrancas.png)

---

## 🏗️ Arquitetura

```text
nexus-workspace/
├── app/
│   ├── main.py            # cria a aplicação, registra os routers e serve o front-end
│   ├── db.py              # engine e sessão do SQLAlchemy (DATABASE_URL configurável)
│   ├── models.py          # modelos ORM
│   ├── schemas.py         # validação de entrada (Pydantic)
│   ├── billing.py         # regras de cobrança, sem dependência de HTTP
│   ├── validators.py      # validação de CPF/CNPJ
│   ├── catalog.py         # tabela de planos (fonte única para seed e sincronização)
│   ├── seed.py            # popula o banco com dados fictícios
│   ├── sync_plans.py      # sincroniza os planos do banco com o catálogo
│   ├── routers/           # um módulo por recurso da API
│   │   ├── plans.py  clients.py  contracts.py  charges.py  dashboard.py
│   └── static/index.html  # interface web (SPA em JavaScript puro)
├── tests/                 # pytest: regras puras + fluxos via API
├── .github/workflows/     # CI: lint, testes (SQLite e PostgreSQL) e build Docker
├── Dockerfile
└── docker-compose.yml     # API + PostgreSQL 16
```

As rotas cuidam só da camada HTTP. As regras de negócio que não dependem de requisição (cálculo de vencimentos, status de atraso) ficam em `billing.py` e são testadas de forma isolada.

### Modelo de dados

```mermaid
erDiagram
    CLIENT ||--o{ CONTRACT : assina
    PLAN ||--o{ CONTRACT : define
    CONTRACT ||--|{ CHARGE : gera
    CHARGE ||--o| PAYMENT : "quitada por"

    CLIENT {
        int id PK
        string person_type "PF | PJ"
        string document UK "CPF/CNPJ só dígitos"
        string name
        bool active
    }
    PLAN {
        int id PK
        string name UK
        decimal price
        bool active
    }
    CONTRACT {
        int id PK
        decimal price "preço congelado na contratação"
        date start_date
        int due_day "1 a 28"
        string status "active | ended | cancelled"
    }
    CHARGE {
        int id PK
        date due_date
        decimal amount
        string status "pending | paid | cancelled"
    }
    PAYMENT {
        int id PK
        string transaction_id UK
        string method
        decimal amount
        date paid_at
    }
```

---

## 🧠 Decisões técnicas

- **Dinheiro em `Decimal`/`Numeric(10,2)`**, nunca `float`, para não ter erros de arredondamento.
- **"Atrasada" é um status derivado, não gravado.** Uma cobrança `pending` com vencimento passado é exibida como `overdue`. Assim nenhum job precisa atualizar status todo dia. A mesma regra existe em Python (`charge_status`) e em SQL (`status_filter`), para filtrar direto no banco.
- **Idempotência no pagamento.** `transaction_id` e `charge_id` são únicos em `payments`, então reenviar o mesmo PIX nunca gera baixa em dobro: o banco garante, não só a aplicação.
- **Preço congelado no contrato.** Reajustar um plano não altera contratos existentes.
- **Vencimentos em meses curtos.** O dia de vencimento é limitado a 1–28 e `add_months` ajusta para o último dia do mês quando necessário (testado com fevereiro e ano bissexto).
- **Sem N+1.** As listagens usam `selectinload`/`joinedload`, e o dashboard calcula os indicadores com agregações SQL (`SUM`, `COUNT DISTINCT`, `GROUP BY`) em vez de carregar tabelas inteiras.

---

## 🔌 Endpoints

A documentação interativa (Swagger) fica em **`/docs`**.

| Método | Rota | Descrição |
|---|---|---|
| `GET` | `/dashboard` | Indicadores financeiros agregados |
| `GET` / `POST` | `/plans` | Lista planos ativos / cria plano |
| `GET` / `POST` | `/clients` | Lista (`?q=` nome ou documento, `?active=`) / cadastra cliente |
| `PATCH` | `/clients/{id}/active?active=` | Ativa ou inativa cliente |
| `GET` | `/clients/export.csv` | Exporta clientes em CSV |
| `POST` | `/contracts` | Cria contrato e gera as cobranças |
| `POST` | `/contracts/{id}/cancel` | Cancela contrato e cobranças futuras |
| `GET` | `/charges?status=` | Lista cobranças (`pending`, `paid`, `overdue`, `cancelled`) |
| `POST` | `/charges/{id}/payments` | Registra pagamento |
| `GET` | `/health` | Health check |

---

## ⚙️ Como executar

### Com Docker (API + PostgreSQL)

```bash
docker compose up --build
docker compose exec api python -m app.seed   # dados de demonstração
```

Acesse **http://localhost:8000** (interface) e **http://localhost:8000/docs** (API).

### Localmente (SQLite)

Requer Python 3.12 ou superior.

```bash
git clone https://github.com/jptragino-dev/nexus-workspace.git
cd nexus-workspace
python -m venv .venv
.venv\Scripts\activate          # Windows  (Linux/macOS: source .venv/bin/activate)
pip install -r requirements-dev.txt
python -m app.seed              # cria NexusWorkspace.db com dados fictícios
uvicorn app.main:app --reload
```

Acesse **http://localhost:8000**.

### Testes e qualidade

```bash
pytest --cov          # 30 testes, ~98% de cobertura
ruff check . && ruff format --check .
```

O CI (GitHub Actions) roda o lint, executa a suíte contra **SQLite e PostgreSQL** e valida o build da imagem Docker a cada push.

---

## 🛣️ Próximos passos

- [ ] Autenticação JWT com perfis (administrador / operador)
- [ ] Migrations com Alembic
- [ ] Paginação nas listagens
- [ ] Notificação de vencimentos próximos por e-mail
- [ ] Integração com gateway de pagamento (webhook de PIX)
- [ ] Deploy público da demonstração

---

## 👨‍💻 Desenvolvedor

**João Pedro Moreira**, estudante de Análise e Desenvolvimento de Sistemas (ADS), com interesse em desenvolvimento full stack, automação de processos e construção de soluções web.

**GitHub:** [@jptragino-dev](https://github.com/jptragino-dev)
