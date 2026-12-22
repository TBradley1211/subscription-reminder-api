# Subscription Reminder API

A Flask backend for tracking subscription payments and managing reminders to help users avoid unexpected charges and overdrafts.

## Setup

Install Git and Docker Desktop with Docker Compose, and start Docker Desktop. The commands below use macOS/Linux terminal syntax. A local Python installation is not required for the Compose setup.

```bash
git clone https://github.com/TBradley1211/subscription-reminder-api.git
cd subscription-reminder-api
cp .env.example .env
```

For an existing checkout, preserve your current `.env` and add any missing settings from `.env.example` instead of copying over it.

## Environment variables

Edit `.env` before starting Compose:

| Variable | Purpose |
| --- | --- |
| `JWT_SECRET_KEY` | Replace `change-me` with a strong random signing secret. |
| `POSTGRES_USER` | Database user; the example uses `subscriptions`. |
| `POSTGRES_PASSWORD` | Replace `change-me` with a strong random database password. |
| `POSTGRES_DB` | Database name; the example uses `subscriptions`. |
| `DATABASE_URL` | Keep `sqlite:///dev.db` for optional local development outside Docker. |

Generate two separate values for `JWT_SECRET_KEY` and `POSTGRES_PASSWORD` by running this twice and copying each result into the appropriate setting:

```bash
openssl rand -hex 32
```

Use the generated hexadecimal database password so it can be embedded in the connection URL without URL encoding. Keep `.env` private and gitignored; `.env.example` contains placeholders only.

Compose explicitly sets the web container's `DATABASE_URL` to `postgresql+psycopg://<user>:<password>@db:5432/<database>`, using the `POSTGRES_*` values. This overrides the SQLite setting in `.env` for that container. `db` is the Compose service hostname, not `localhost`. The app and migration commands use `create_app("production")` inside Docker.

## Run with Docker Compose and PostgreSQL

Build and start both services:

```bash
docker compose up -d --build
docker compose ps
```

Check that PostgreSQL is ready before applying migrations:

```bash
docker compose exec db sh -c 'pg_isready -U "$POSTGRES_USER" -d "$POSTGRES_DB"'
```

If it reports that the server is not accepting connections yet, repeat the readiness check after initialization finishes. `depends_on` controls startup order but does not wait for database readiness.

Apply the existing migrations from the web container:

```bash
docker compose exec web python -m flask \
  --app 'subscription_reminder:create_app("production")' db upgrade
```

Run this after a fresh setup and when new migrations are added. It is safe to rerun when the database is already current. Do not run `db init` or generate new migrations just to start a clone; the migration history is already in this repository and included in the image.

Verify the API and the PostgreSQL tables:

```bash
curl -i http://localhost:8000/health

docker compose exec db sh -c \
  'psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -c "\dt"'
```

The health endpoint returns `200` with `{"status":"ok"}`. The table listing should include `user`, `subscription`, and `alembic_version`. Health checks only confirm the web process is responding; registration and subscription requests exercise database access.

View logs or stop the stack:

```bash
docker compose logs --tail=50 web db
docker compose down
```

PostgreSQL data lives in the named `pg_data` volume and survives normal `down`/`up` runs. Start the stack again with `docker compose up -d`. The `down -v` option deletes the volume and its data, so it is not part of normal shutdown. Changing `POSTGRES_*` in `.env` does not reconfigure a database already initialized in that volume.

## Optional local development with SQLite

Use Python 3.9 and a virtual environment if you want to run Flask outside Docker:

```bash
python3 -m venv venv
source venv/bin/activate
python -m pip install -r requirements.txt
python -m flask --app 'subscription_reminder:create_app("development")' db upgrade
python -m flask --app 'subscription_reminder:create_app("development")' run --port 5005
```

Keep `DATABASE_URL=sqlite:///dev.db` in `.env` for this setup. The local database is `instance/dev.db` and is separate from Compose's PostgreSQL database. Only development has a SQLite fallback when `DATABASE_URL` is missing; testing and production require an explicit URL. Use a separate database for tests.

Verify the local server with `curl -i http://localhost:5005/health`. Stop it with `Ctrl+C`. Reactivate the virtual environment whenever you open a new terminal for local development.

## Database model changes

After changing models, generate and review a new migration in your local development checkout:

```bash
python -m flask --app 'subscription_reminder:create_app("development")' \
  db migrate -m "Describe the schema change"
python -m flask --app 'subscription_reminder:create_app("development")' db upgrade
```

Commit model changes with their migration files. Rebuild the Compose image and run the container's `db upgrade` command to apply the same migration to PostgreSQL. Local database files and `.env` stay out of the image and Git.

## API routes

- Public: `GET /health`, `POST /auth/register`, `POST /auth/login`.
- Current user: `GET /auth/me`, `PATCH /auth/me`.
- Subscriptions: `POST /subscriptions`, paginated `GET /subscriptions`, and `GET`, `PATCH`, `DELETE /subscriptions/<id>`.
- Admin check: `GET /auth/admin/ping`.

Protected requests send `Authorization: Bearer <access_token>` using the JWT returned by login. Subscription routes enforce ownership. Pagination defaults to `page=1&per_page=10`; `per_page` must be between 1 and 50.
