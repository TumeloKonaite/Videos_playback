# BeautyVids VPS infrastructure

This page records the existing VPS services BeautyVids is prepared to use. It separates the confirmed BeautyVids resources from the shared service containers and notes operational details that still need follow-up. Secret values are intentionally kept out of this repository.

## Existing containers

| Service | Image and version | Container DNS name and port | Docker networks | Persistent storage |
|---|---|---|---|---|
| PostgreSQL | `ghcr.io/digib/postgres:18` (PostgreSQL 18, image describes PostGIS 3 and pgvector) | `oxillium-postgres:5432` | `deployment_default`, `bridge`, `beautyvids_net` | Docker volume `oxillium_pgdata`, mounted at `/var/lib/postgresql` |
| RabbitMQ | `rabbitmq:4-management` (RabbitMQ 4) | `rabbitmq:5672` | `deployment_default`, `beautyvids_net` | Docker volume mounted at `/var/lib/rabbitmq` |
| Garage | `dxflrs/garage:v2.2.0` | `garaged:3900` (S3 API); website endpoint on `3902` | `deployment_default`, `bridge`, `beautyvids_net` | `/opt/garage/config/garage.toml` mounted read-only at `/etc/garage.toml`; `/opt/garage/data` and `/opt/garage/meta` mounted read-write |

The names above are the internal Docker endpoints for containers sharing `beautyvids_net`. Container IPs can change and should not be used as connection settings.

## Host ports and proxy routes

PostgreSQL listens on container port `5432`; Docker publishes it only as `127.0.0.1:5433`. It is not published on all host interfaces. RabbitMQ's AMQP port `5672` is not published on the host, and its management UI is bound to `127.0.0.1:15672`.

Garage currently publishes ports `3900` through `3903` on all IPv4 and IPv6 interfaces. Nginx proxies `s3.softwareverse-api.co.za` to `127.0.0.1:3900` and `media.softwareverse-api.co.za` to `127.0.0.1:3902`. The Garage config binds its RPC listener on `3901` to all container interfaces while advertising `127.0.0.1:3901`; port `3903` is the admin API. Neither `3901` nor `3903` has an Nginx proxy in the inspected configuration. The host UFW policy denies incoming traffic by default, but Docker is listening on all interfaces for these published ports and the `DOCKER-USER` chain has no rules. Treat Garage ports `3900`–`3903` as externally exposed until their Docker bindings or an upstream firewall are changed and verified.

UFW is active with inbound rules for SSH, HTTP, and HTTPS. Nginx configuration validation succeeds; it reports existing protocol-option redefinition warnings for port 443.

## Container management

The Docker service is managed by systemd. The three service containers have the Docker restart policy `unless-stopped`. They do not have Docker Compose project labels. `docker compose ls` shows a `deployment` project in `exited(1)` state, but that project is not identified as the owner of these running containers. No launch file was found in the searched `/opt`, `/etc/systemd`, `/home/tumelo`, or deployment directories.

The containers' current network attachments are runtime Docker state. They remain attached on container restarts, but a recreated container must be explicitly attached to `beautyvids_net` again. The mechanism that recreates these containers has not been identified. The repository's `compose.yaml` is for local development and defines its own PostgreSQL, RabbitMQ, and Garage containers; do not use it unchanged for the VPS deployment.

## BeautyVids resources

| Service | Dedicated resource | Credential scope |
|---|---|---|
| PostgreSQL | Database `beautyvids`, owned by login role `beautyvids_app` | Role can log in; it is not a superuser and cannot create roles or databases |
| RabbitMQ | Vhost `beautyvids`; user `beautyvids_app` | Non-administrator user; configure, write, and read patterns are `^video[.]uploads$` within this vhost |
| Garage | Bucket `beautyvids`; key named `beautyvids-app` | Read/write access to the `beautyvids` bucket only; no owner permission was granted |
| Docker | Network `beautyvids_net` | Attached to `oxillium-postgres`, `rabbitmq`, and `garaged`; BeautyVids containers must join it |

Internal connection settings are `oxillium-postgres:5432` for PostgreSQL, `rabbitmq:5672` with vhost `beautyvids` for RabbitMQ, and `http://garaged:3900` for Garage's S3 API. Garage uses region `garage` and bucket `beautyvids`. The browser-facing S3 endpoint is `https://s3.softwareverse-api.co.za` through Nginx.

Passwords and access keys do not belong in this page or in source control. The RabbitMQ credential file exists at `$HOME/.config/beautyvids/rabbitmq.env` on the VPS with mode `0600`. Garage's one-time key output was saved under `$HOME/.config/beautyvids/garage-key-create.txt` on the VPS. A local `$HOME/.config/beautyvids/production.env` was created with mode `0600`; its values and transfer to the VPS have not been independently confirmed. Keep these files readable only by the account that runs the deployment.

## Backups and recovery

No user or root crontab was configured, and the inspected systemd timers showed no PostgreSQL, RabbitMQ, or Garage backup job. The `dpkg-db-backup` timer is for operating-system package data. VPS-provider or external backups have not been checked; backup verification is deferred. The PostgreSQL and RabbitMQ Docker volumes and Garage bind mounts identify where persistent data resides, but do not by themselves provide a backup.

## Deployment status

The dedicated database, RabbitMQ vhost/user, Garage bucket/key, and Docker network have been created without replacing existing service data or configuration. PostgreSQL's host publication is loopback-restricted. Before deployment is considered fully operational, confirm the production credential file contains the real values and decide whether to restrict Garage's public host port bindings. Backup setup remains deferred.

## Production Compose deployment

Use `compose.production.yaml` for the VPS. It defines only the BeautyVids API, outbox publisher, chunker worker, and transcoder API. All four join the pre-existing external Docker network `beautyvids_net`; PostgreSQL, RabbitMQ, and Garage are addressed as `oxillium-postgres:5432`, `rabbitmq:5672`, and `http://garaged:3900`. The file does not define those shared services, their volumes, or their lifecycle. `docker compose down` for this file removes only the four BeautyVids services.

The VPS credential file at `$HOME/.config/beautyvids/production.env` must include real `S3_ACCESS_KEY_ID` and `S3_SECRET_ACCESS_KEY` values and these URLs:

```dotenv
DATABASE_URL=postgresql+psycopg://beautyvids_app:<URL-ENCODED-PASSWORD>@oxillium-postgres:5432/beautyvids
RABBITMQ_URL=amqp://beautyvids_app:<URL-ENCODED-PASSWORD>@rabbitmq:5672/beautyvids
S3_REGION=us-east-1
FRONTEND_ORIGINS=https://<actual-frontend-origin>
```

Set `S3_REGION` to the `s3_region` value in `/opt/garage/config/garage.toml` on the VPS (currently `us-east-1`). This value must match for presigned URLs to work. URL-encode reserved characters in each password. Preserve the production public endpoint setting `S3_PUBLIC_ENDPOINT_URL=https://s3.softwareverse-api.co.za`; Compose also sets it explicitly. Keep the file mode `0600`, and do not commit it.

From the repository directory on the VPS, validate and start the stack:

```sh
docker compose --env-file "$HOME/.config/beautyvids/production.env" -f compose.production.yaml config --quiet
docker compose --env-file "$HOME/.config/beautyvids/production.env" -f compose.production.yaml up --build -d
docker compose --env-file "$HOME/.config/beautyvids/production.env" -f compose.production.yaml ps
```

The API is published only on `127.0.0.1:8080` for a host reverse proxy. API and transcoder HTTP health checks probe their OpenAPI endpoints. Long-running publisher and chunker processes use `unless-stopped` restart policies; they do not have reliable HTTP health endpoints. Logs and lifecycle commands should always use the production file and credential env file. For example, `docker compose --env-file "$HOME/.config/beautyvids/production.env" -f compose.production.yaml down` stops only BeautyVids containers.

The chunker is the repository's RabbitMQ consumer for transcoding; it runs the HLS segmentation work in FFmpeg rather than being an additional standalone chunking implementation. It builds the image from the repository root using `transcoder/docker/Dockerfile`, which installs FFmpeg and `requirements-transcoder.txt`. Its command is `python -m transcoder.worker`. It consumes durable queue `video.uploads`, reads and writes bucket `beautyvids` through `http://garaged:3900`, uses `garage` as the S3 region, emits four-second HLS segments, and uses the `fast` FFmpeg preset. It shares the transcoder's database and RabbitMQ URLs from `production.env`.
