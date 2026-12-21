# Subscription Reminder API

A Flask backend for tracking subscription payments and managing reminders to help users avoid unexpected charges and overdrafts.

## Setup

Install Python 3.9 or newer and Git. These commands use macOS/Linux terminal syntax.

```bash
git clone https://github.com/TBradley1211/subscription-reminder-api.git
cd subscription-reminder-api
python3 -m venv venv
source venv/bin/activate
python -m pip install -r requirements.txt
```

Activate the virtual environment again whenever you open a new terminal for this project.

## Environment variables

Copy the example file to create your local settings:

```bash
cp .env.example .env
```

Open `.env` and fill in these values:

- `JWT_SECRET_KEY`: Replace `change-me` with a strong random secret. Generate one with `python -c "import secrets; print(secrets.token_hex(32))"` and copy the result into `.env`.
- `DATABASE_URL`: Keep `sqlite:///dev.db` for local development. Flask-SQLAlchemy stores this database in `instance/dev.db`.

The application loads `.env` automatically. Only development falls back to `sqlite:///dev.db` if `DATABASE_URL` is missing; testing and production need an explicit database URL. Use a separate database for testing.

Keep real secrets in `.env`, which Git ignores. Commit only placeholder values in `.env.example`.

## Run locally

From the project root with the virtual environment active, run:

```bash
python -m flask --app 'subscription_reminder:create_app("development")' run
```

Open `http://127.0.0.1:5000`. There are no API routes yet, so a 404 response at `/` is expected. Stop the server with `Ctrl+C`. This command uses development settings and is for local use.

## Database & migrations

Flask-Migrate is configured, but models and migration files have not been created yet. The following commands are for the later database step.

Once models exist and are imported by the application, initialize migration support once if the repository does not already contain a `migrations/` directory:

```bash
python -m flask --app 'subscription_reminder:create_app("development")' db init
```

Generate a migration after adding or changing models:

```bash
python -m flask --app 'subscription_reminder:create_app("development")' db migrate -m "Create initial tables"
```

Review the generated migration, then apply it:

```bash
python -m flask --app 'subscription_reminder:create_app("development")' db upgrade
```

Commit the `migrations/` directory with model changes. Once migrations are included in the repository, someone cloning the project only needs `db upgrade` after setup; they should not repeat `db init` or generate new migrations just to run the app. Local database files stay out of Git.
