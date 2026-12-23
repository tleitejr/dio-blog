# Swiftbank API (educacional)

API bancária REST assíncrona com FastAPI, SQLAlchemy 2, PostgreSQL, Alembic, JWT e Argon2. O saldo é armazenado em `accounts.balance` como `NUMERIC(18, 2)` e atualizado na mesma transação que acrescenta um lançamento imutável. Operações de conta usam `SELECT ... FOR UPDATE` no PostgreSQL.

> Projeto exclusivamente educacional. Não foi auditado, não é segurado e não deve movimentar dinheiro real.

## Estrutura

```text
src/
  config.py database.py main.py security.py
  controllers/ account.py auth.py
  models/ account.py transaction.py user.py
  schemas/ account.py auth.py transaction.py
  services/ banking.py
migrations/ env.py versions/09f7da264602_add_initial_tables.py
tests/ conftest.py test_api.py
Dockerfile docker-compose.yml .env.example pyproject.toml
```

## Executar localmente

Requisitos: Python 3.12+, Poetry e Docker com Compose.

```sh
cp .env.example .env
# Troque JWT_SECRET por um valor aleatório local com pelo menos 32 bytes.
docker compose up -d db
poetry install
poetry run alembic upgrade head
poetry run uvicorn src.main:app --reload
```

Ou inicie banco e API juntos com `docker compose up --build`. A API ficará em `http://localhost:8000`, a documentação em `/docs` e o health check em `/health`.

Os testes usam um banco SQLite temporário isolado; não precisam do PostgreSQL:

```sh
poetry run pytest
```

Migrações são obrigatórias; a aplicação não cria tabelas automaticamente. Para conectar a API executada no host ao banco do Compose, use a URL `localhost` do `.env`; dentro do Compose, o serviço sobrescreve a URL para o hostname `db`.

## Endpoints

| Método | Caminho | Acesso |
|---|---|---|
| `POST` | `/api/v1/auth/register` | Público |
| `POST` | `/api/v1/auth/login` | Público, OAuth2 form |
| `POST` | `/api/v1/accounts` | JWT |
| `GET` | `/api/v1/accounts` | JWT |
| `GET` | `/api/v1/accounts/{account_id}` | JWT, própria conta |
| `POST` | `/api/v1/accounts/{account_id}/deposits` | JWT |
| `POST` | `/api/v1/accounts/{account_id}/withdrawals` | JWT |
| `GET` | `/api/v1/accounts/{account_id}/transactions?limit=20&offset=0` | JWT, própria conta |
| `GET` | `/health` | Público |

Contas alheias e inexistentes retornam o mesmo `404`. Valores devem ser maiores que zero e ter no máximo duas casas decimais; saque sem saldo retorna `409`.

## Exemplos

Cadastro:

```sh
curl -X POST http://localhost:8000/api/v1/auth/register \
  -H 'Content-Type: application/json' \
  -d '{"email":"ana@example.com","password":"uma-senha-forte-123"}'
```

Resposta: `{"id":1,"email":"ana@example.com","created_at":"2026-12-22T12:00:00Z"}`. Login usa formulário OAuth2 (`username` é o email), compatível com **Authorize** no Swagger:

```sh
curl -X POST http://localhost:8000/api/v1/auth/login \
  -H 'Content-Type: application/x-www-form-urlencoded' \
  -d 'username=ana%40example.com&password=uma-senha-forte-123'
```

Resposta: `{"access_token":"<jwt>","token_type":"bearer"}`. Envie `Authorization: Bearer <jwt>`.

Criar conta retorna saldo inicial zero e UUID público:

```json
{"id":"a07c0f64-2e55-4b44-933b-59aebc2044ce","balance":"0.00","currency":"USD","created_at":"2026-12-22T12:01:00Z"}
```

Depósito e saque recebem `{"amount":"25.50"}`. Resposta de depósito:

```json
{"id":1,"account_id":"a07c0f64-2e55-4b44-933b-59aebc2044ce","type":"deposit","amount":"25.50","balance_after":"25.50","created_at":"2026-12-22T12:02:00Z"}
```

Um saque de `10.00` retorna o mesmo formato com `type: "withdraw"` e `balance_after: "15.50"`. Extrato paginado retorna uma lista, mais recentes primeiro:

```json
[{"id":2,"account_id":"a07c0f64-2e55-4b44-933b-59aebc2044ce","type":"withdraw","amount":"10.00","balance_after":"15.50","created_at":"2026-12-22T12:03:00Z"}]
```
