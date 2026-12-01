# BeautyVids local development

This Compose setup runs the BeautyVids app container, PostgreSQL, and Garage S3-compatible object storage. PostgreSQL and Garage data live in named Docker volumes and remain available when containers restart.

On the first Garage start, Compose assigns its single node to a local `dc1` zone and applies the initial ring layout. The `garage-init` one-shot service uses Garage's admin API, repeats safely on later starts, and leaves an existing layout in place.

## Start

From the repository root, run:

```sh
docker compose up --build
```

The app placeholder is available at <http://localhost:8080> by default, PostgreSQL at `localhost:5432`, and Garage's S3 API at <http://localhost:3900>. If port 8080 is in use, set `APP_PORT` in `.env` to another free host port. Stop with Ctrl+C. Use `docker compose down` to remove containers while retaining data. Use `docker compose down -v` only when you intend to delete the local database and object data.

## Environment

Compose reads optional overrides from `.env` in the repository root. Start with `cp .env.example .env`; `.env` is ignored by Git. Defaults in Compose and `.env.example` are for local development only and must not be used as production credentials.

| Variable | Default | Purpose |
|---|---|---|
| `POSTGRES_DB` | `beautyvids` | PostgreSQL database |
| `POSTGRES_USER` | `beautyvids` | PostgreSQL user |
| `POSTGRES_PASSWORD` | `dev-only-db-password` | Local PostgreSQL password |
| `APP_PORT` | `8080` | Host port for the app container (container port is 8000) |
| `DATABASE_URL` | derived by Compose | App's PostgreSQL connection string |
| `S3_ENDPOINT_URL` | `http://garage:3900` | Garage endpoint used inside Compose |
| `S3_REGION` | `garage` | S3 signing region |
| `S3_BUCKET` | `beautyvids` | Local bucket name |
| `S3_ACCESS_KEY_ID` | `local-access-key` | Local Garage access key |
| `S3_SECRET_ACCESS_KEY` | `local-secret-key-change-me` | Local Garage secret key |

The app container receives `DATABASE_URL` and the S3 settings through its environment. Set matching values in `.env` when overriding credentials or the bucket name. Garage's `s3_region` in `garage.toml` must match `S3_REGION` used by the app.
