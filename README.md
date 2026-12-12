# ALX Backend GraphQL CRM

A Django and Graphene-Django CRM backend exposing a GraphQL API for customers, products, and orders, paired with Celery Beat and cron-driven background jobs.

**Stack:** Python · Django 5.2 · Graphene-Django · SQLite · Celery & `django-celery-beat` (Redis) · `django-crontab` · `gql`

## What this demonstrates

- **Relational CRM modeling with validation** ([`crm/models.py`](crm/models.py)): Defines `Customer` (unique email, regex-validated phone), `Product` (`MinValueValidator(0.01)` price, stock tracking), and `Order` (many-to-many `products` with `calculate_total()` updating `total_amount` on save).
- **GraphQL schema and atomic mutations** ([`crm/schema.py`](crm/schema.py), [`alx_backend_graphql_crm/urls.py`](alx_backend_graphql_crm/urls.py)): Exposes `/graphql` (with GraphiQL enabled) for querying `customers`, `products`, and `orders`, plus `createCustomer`, `bulkCreateCustomers` (atomic with per-item error collection), `createProduct`, `createOrder` (atomic), and `updateLowStockProducts`.
- **Scheduled reporting via Celery & Celery Beat** ([`crm/celery.py`](crm/celery.py), [`crm/tasks.py`](crm/tasks.py), [`crm/settings.py`](crm/settings.py)): Configures a Redis-backed Celery app (`crm`) and a weekly `generate_crm_report` task (Mondays at 06:00 UTC) that queries `/graphql` and appends summaries to `/tmp/crm_report_log.txt`.
- **Periodic maintenance via `django-crontab` and system cron** ([`crm/cron.py`](crm/cron.py), [`crm/cron_jobs/`](crm/cron_jobs/)): Runs `log_crm_heartbeat` (every 5 minutes) and `update_low_stock` (every 12 hours via GraphQL mutation), alongside standalone shell/Python cron scripts (`clean_inactive_customers.sh`, `send_order_reminders.py`) and sample crontab definitions.
- **Database seeding script** ([`seed_db.py`](seed_db.py)): Standalone script that initializes Django and seeds sample `Customer` and `Product` records.

## Architecture

```mermaid
flowchart LR
    Client["Client / GraphiQL"] -->|POST /graphql| API["Django + Graphene (crm/schema.py)"]
    API -->|ORM| DB[("SQLite (db.sqlite3)")]

    Beat["Celery Beat (crm/settings.py)"] -->|Weekly schedule| Redis[("Redis Broker (6379/0)")]
    Redis --> Worker["Celery Worker (crm/tasks.py)"]
    Worker -->|gql HTTP query| API
    Worker -->|Append| Logs["/tmp/*_log.txt"]

    Cron["django-crontab & System Cron (crm/cron.py, crm/cron_jobs/)"] -->|gql HTTP / manage.py shell| API
    Cron -->|Append| Logs
```

## Local Setup & Run

### Prerequisites

- Python 3.10+
- Redis running locally on `localhost:6379` (required for Celery worker/beat)
- Note: `requirements.txt` includes `mysqlclient==2.2.7`, which may require system MySQL client development headers when installing via `pip`.

### 1. Install dependencies and migrate

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python manage.py migrate
```

### 2. Seed sample data (optional)

```bash
python seed_db.py
```

### 3. Run the Django development server

`manage.py` defaults to `alx_backend_graphql_crm.settings` (where `GRAPHENE["SCHEMA"]` points to `alx_backend_graphql_crm.schema.schema`, while the schema is defined in `crm/schema.py`). To run with `crm/settings.py` (which also includes Celery and `update_low_stock` cron configuration):

```bash
python manage.py runserver --settings=crm.settings
```

GraphiQL is available at `http://localhost:8000/graphql`.

### 4. Run Celery worker and Beat (separate terminals)

[`crm/celery.py`](crm/celery.py) is preconfigured to use `crm.settings`:

```bash
celery -A crm worker -l info
celery -A crm beat -l info
```

### 5. Register `django-crontab` jobs (optional)

```bash
python manage.py crontab add --settings=crm.settings
python manage.py crontab show --settings=crm.settings
```

## Design decisions and trade-offs

- **Background jobs act as GraphQL clients over HTTP (`gql`)**: `crm/tasks.py`, `crm/cron.py`, and `crm/cron_jobs/send_order_reminders.py` call `http://localhost:8000/graphql` instead of importing ORM models directly. This exercises the GraphQL API contract end-to-end, at the cost of requiring the web server to be running whenever jobs execute.
- **Multiple scheduling mechanisms side by side**: The project pairs `django-crontab` (heartbeat and low-stock restocking), Celery Beat + Redis (weekly CRM report), and standalone crontab scripts in `crm/cron_jobs/` (inactive customer cleanup and order reminders) to demonstrate each pattern, rather than standardizing on a single scheduler.
- **SQLite and synchronous `Order.save()` total calculation**: Using SQLite (`db.sqlite3`) and computing `total_amount` inside `Order.save()` keeps local setup zero-config, though production deployments with concurrent writes would benefit from PostgreSQL/MySQL and explicit service-layer transactions.
- **Separate `alx_backend_graphql_crm/settings.py` and `crm/settings.py`**: Celery configuration and the `update_low_stock` cron job were added to `crm/settings.py`, while `manage.py` defaults to `alx_backend_graphql_crm.settings`. Consolidating these into one settings module would eliminate configuration drift.

**My role:** Backend developer — implemented the Django models, Graphene-Django schema and mutations, Celery/Beat reporting task, database seed script, and cron automation jobs.
