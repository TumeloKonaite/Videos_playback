# BeautyVids local development

This Compose setup runs the BeautyVids app container, PostgreSQL, and Garage S3-compatible object storage. PostgreSQL and Garage data live in named Docker volumes and remain available when containers restart.

On the first Garage start, Compose assigns its single node to a local `dc1` zone and applies the initial ring layout. The `garage-init` one-shot service then creates the configured bucket (private by default) and a development key with read/write permission for that bucket only. It repeats safely on later starts and leaves an existing layout in place.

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
| `S3_ENDPOINT_URL` | `http://garage:3900` | Garage endpoint used by the backend inside Compose |
| `S3_PUBLIC_ENDPOINT_URL` | `http://localhost:3900` | Garage endpoint embedded in presigned URLs returned to the browser; use a hostname reachable by your browser if accessing from another device |
| `S3_REGION` | `garage` | S3 signing region |
| `S3_BUCKET` | `beautyvids` | Local bucket name |
| `S3_ACCESS_KEY_ID` | `GK000000000000000000000000` | Local Garage access key ID (`GK` plus 24 hexadecimal characters) |
| `S3_SECRET_ACCESS_KEY` | 64 zeroes | Local Garage secret key (64 hexadecimal characters) |

The app container receives `DATABASE_URL` and the S3 settings through its environment. Set matching values in `.env` when overriding credentials or the bucket name. Garage's `s3_region` in `garage.toml` must match `S3_REGION` used by the app.

## Bucket and credentials

The initializer uses Garage's admin API to create `S3_BUCKET` as a private bucket and import the configured access key and secret. The `beautyvids-development` key receives only `read` and `write` permission on that bucket, which lets the backend sign `PutObject` uploads and check them with `HeadObject`. Presigned URLs use `S3_PUBLIC_ENDPOINT_URL`, while backend S3 calls use the internal `S3_ENDPOINT_URL`.

To create or reset the local bucket and credentials:

1. Set `S3_BUCKET`, `S3_ACCESS_KEY_ID`, `S3_SECRET_ACCESS_KEY`, and `S3_PUBLIC_ENDPOINT_URL` in `.env`. Keep the public endpoint reachable from the browser (the default works on the same computer).
2. Run `docker compose up --build`. The app waits for `garage-init` to complete before starting.

To reinitialize from scratch, run `docker compose down -v` and then `docker compose up --build`. This deletes the local Garage objects and PostgreSQL data as well as the bucket/key state. If only the credentials need to change, choose a fresh `S3_ACCESS_KEY_ID` and secret and reset the Garage volume so the initializer can import them; the initializer refuses to silently replace an existing development key with a different ID.

Garage's admin API is intentionally not published to the host. The configured admin token and credentials are local development defaults; replace them before any non-local use.
