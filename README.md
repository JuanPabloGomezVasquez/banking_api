# Banking API

REST API for banking client and financial operations management built with Python, Django, and PostgreSQL.

---

## Stack

| Layer | Technology |
|---|---|
| Language | Python 3.11 |
| Framework | Django 4.2 + Django REST Framework 3.15 |
| Database | PostgreSQL 15 |
| API Docs | drf-spectacular (OpenAPI / Swagger) |
| Container | Docker + docker-compose |
| Dependencies | uv |

---

## Architectural Decisions

### 1. Clean Layered Architecture
The system is divided into four layers with dependencies pointing inward:

```
View (entry) → Serializer (validation) → Service (business logic) → Model (data access) → PostgreSQL
```

Business logic lives exclusively in `services.py`. Views contain no business rules. Models contain no orchestration.

### 2. Abstract BaseModel
All domain entities inherit from `core.models.BaseModel`, which provides:
- `id`: UUID primary key (non-guessable, distribution-ready)
- `is_active`: logical deletion flag
- `created_at` / `updated_at`: automatic audit timestamps
- `deleted_at`: timestamp of soft deletion
- `soft_delete()`: centralized method for logical deletion

### 3. Race Condition Prevention
Concurrent withdrawals and transfers on the same accounts are serialized at the database level using PostgreSQL `SELECT FOR UPDATE`. Both accounts in a transfer are locked in deterministic order (sorted by `id`) to prevent circular deadlocks.

```
Account A → B  and  B → A (concurrent)
Both sort by id → same lock acquisition order → serialized, no deadlock
```

### 4. Atomic Transactions
Every financial operation (`WithdrawalService`, `TransferService`) runs inside `django.db.transaction.atomic()`. If any step fails, the entire operation is rolled back — balance debits, credits, and success audit logs are never left in a partial state.

### 5. Audit Log Strategy
- **Success logs**: written inside the `atomic()` block — rolled back only if the operation itself fails (unexpected error).
- **Failure logs**: written in the `except` block, **outside** the atomic context — never rolled back, always persisted even when the business operation fails.

### 6. Soft Delete
`Customer.destroy()` sets `is_active=False` and `deleted_at=now()`. The customer's accounts are simultaneously set to `BLOCKED` to prevent orphaned financial operations.

---

## Patterns Used

| Pattern | Where | Why |
|---|---|---|
| Service Layer | `transactions/services.py` | Isolates atomic business logic from the HTTP layer |
| Repository (via Django ORM) | All models | Decouples data access from business rules |
| Strategy (implicit) | `WithdrawalService`, `TransferService` | Interchangeable operation types sharing the same interface |
| Template Method (soft delete) | `BaseModel.soft_delete()` | Centralized, consistent logical deletion across all entities |
| Observer (audit) | `AuditService` | Decoupled logging that does not affect the main transaction |

---

## Setup and Execution

### Prerequisites
- Docker and docker-compose installed
- [uv](https://docs.astral.sh/uv/getting-started/installation/) installed locally

### Steps

```bash
# 1. Clone the repository
git clone <repository-url>
cd banking_api

# 2. Generate the lock file (required before the first Docker build)
uv sync

# 3. Create the .env file from the example
cp .env.example .env
# Edit SECRET_KEY with a secure value (min 50 characters)

# 4. Build and start the services
docker-compose up --build

# The app is available at http://localhost:8000
# Migrations run automatically on startup
```

> **Note:** Commit `uv.lock` to version control so Docker builds are fully reproducible.

### Local development (without Docker)

```bash
# Install uv (if not already installed)
# macOS/Linux:
curl -LsSf https://astral.sh/uv/install.sh | sh
# Windows (PowerShell):
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"

# Create virtual environment and install dependencies
uv sync

# Set environment variables
cp .env.example .env
# Edit DATABASE_URL to point to your local PostgreSQL

# Run migrations
uv run python manage.py makemigrations
uv run python manage.py migrate

# Start development server
uv run python manage.py runserver
```

---

## Testing

The test suite uses **pytest** + **pytest-django** and runs against an in-memory SQLite database (no PostgreSQL required).

### Run all tests

```bash
uv run pytest tests/
```

### Run with coverage report

```bash
uv run pytest tests/ --cov=apps --cov=core --cov-report=term-missing
```

### Test structure

```
tests/
├── conftest.py                      # Shared fixtures (customer, accounts, api_client)
├── test_core/
│   ├── test_models.py               # BaseModel.soft_delete() behaviour
│   ├── test_exceptions.py           # Exception classes and custom exception handler
│   └── test_pagination.py           # StandardPagination config and integration
├── test_customers/
│   └── test_api.py                  # CRUD + soft delete + account blocking
├── test_accounts/
│   └── test_api.py                  # Create, list, and retrieve accounts
├── test_transactions/
│   ├── test_services.py             # Unit tests for WithdrawalService / TransferService
│   └── test_api.py                  # Withdraw, transfer, and history endpoints
└── test_audit/
    └── test_services.py             # AuditService success/failure/resilience
```

> **Coverage:** 97% across all business logic modules (`apps/`, `core/`).

---

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/api/v1/health/` | Health check |
| POST | `/api/v1/customers/` | Create customer |
| GET | `/api/v1/customers/` | List customers |
| GET | `/api/v1/customers/{id}/` | Get customer detail |
| PUT | `/api/v1/customers/{id}/` | Full update |
| PATCH | `/api/v1/customers/{id}/` | Partial update |
| DELETE | `/api/v1/customers/{id}/` | Soft delete customer |
| POST | `/api/v1/customers/{id}/accounts/` | Create account |
| GET | `/api/v1/customers/{id}/accounts/` | List customer accounts |
| GET | `/api/v1/accounts/{id}/` | Account detail |
| POST | `/api/v1/accounts/{id}/deposit/` | Deposit funds |
| POST | `/api/v1/accounts/{id}/withdraw/` | Withdrawal |
| POST | `/api/v1/transfers/` | Transfer between accounts |
| GET | `/api/v1/customers/{id}/withdrawals/` | Withdrawal history (paginated) |
| GET | `/api/v1/customers/{id}/transfers/` | Transfer history (paginated) |

---

## API Documentation

Swagger UI is available at: `http://localhost:8000/api/docs/`

OpenAPI schema (JSON): `http://localhost:8000/api/schema/`

---

## Postman Collection

Import `postman/banking_api.postman_collection.json` into Postman.

The collection includes collection-level variables:

| Variable | Description |
|---|---|
| `base_url` | API base URL (default: `http://localhost:8000`) |
| `customer_id` | Auto-populated after "Create Customer" |
| `account_id` | Auto-populated after "Create Account" |
| `destination_account_id` | Auto-populated after "Create Second Account" |

**Recommended execution order:**
1. Create Customer → `customer_id` is set automatically
2. Create Account → `account_id` is set automatically
3. Create Second Account → `destination_account_id` is set automatically
4. **Deposit — success (main account)** → funds the main account (required before withdrawal/transfer)
5. **Deposit — success (destination account)** → funds the destination account
6. Use Withdrawal and Transfer endpoints
7. Check History endpoints

---

## Idempotency

Financial operations (`deposit`, `withdraw`, `transfer`) support an optional `Idempotency-Key` header to prevent duplicate execution on network retries.

```http
POST /api/v1/accounts/{id}/withdraw/
Idempotency-Key: 550e8400-e29b-41d4-a716-446655440000
Content-Type: application/json

{"amount": "500.00"}
```

**Behavior:**

| Scenario | Result |
|---|---|
| First request with key K | Executes operation, caches response for 24 h |
| Duplicate request (same key + same payload) | Returns cached response — operation is NOT re-executed |
| Same key + different payload | `422 IDEMPOTENCY_MISMATCH` |
| Key is in-flight (concurrent duplicate) | `409 IDEMPOTENCY_CONFLICT` |
| Expired key (> 24 h) | Treated as a new key; operation executes normally |
| Failed request with key K | Key is deleted; client may retry with the same key |
| No header | Operation executes normally without deduplication |

---

## Error Format

All errors follow a consistent structure:

```json
{
  "error": "ERROR_CODE",
  "message": "Human-readable description"
}
```

| Code | HTTP | Description |
|---|---|---|
| `INVALID_AGE` | 400 | Customer age below 18 |
| `INVALID_AMOUNT` | 400 | Amount zero or negative |
| `SAME_ACCOUNT_TRANSFER` | 400 | Source equals destination |
| `CUSTOMER_NOT_FOUND` | 404 | Customer does not exist |
| `ACCOUNT_NOT_FOUND` | 404 | Account does not exist |
| `ACCOUNT_BLOCKED` | 409 | Account is operationally blocked |
| `INSUFFICIENT_BALANCE` | 409 | Balance below requested amount |
| `IDEMPOTENCY_CONFLICT` | 409 | Request with this key is currently being processed |
| `IDEMPOTENCY_MISMATCH` | 422 | Payload differs from original request for this key |
| `INTERNAL_ERROR` | 500 | Unexpected server error |

---

## Django Admin

Access at `http://localhost:8000/admin/`. Create a superuser:

```bash
docker-compose exec app python manage.py createsuperuser
```

The admin exposes read-only views for `AuditLog` and `Transaction` (records are immutable by policy).
