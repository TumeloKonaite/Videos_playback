# BeautyVids local development

BeautyVids accepts direct video uploads to Garage, records upload metadata in PostgreSQL, and automatically queues completed uploads for HLS transcoding through RabbitMQ.

## Prerequisites

- Docker Desktop with Docker Compose, or Docker Engine with the Compose plugin
- A browser for Swagger and RabbitMQ's management page
- For upload examples from WSL: the video file available under `/mnt/c/...`

## Start the stack

From the repository root:

```sh
cp .env.example .env   # optional: defaults are suitable for local development
docker compose up --build -d
docker compose ps
```

Wait for PostgreSQL and RabbitMQ to show `healthy`, and for `app`, `transcoder`, `transcoder-worker`, and `outbox-publisher` to show `running`. The API applies its Alembic migrations at startup. The transcoder applies its independent migrations before starting.

| Service | Local address or purpose |
|---|---|
| Upload API and Swagger | <http://localhost:8080/docs> |
| Transcoder API and Swagger | <http://localhost:8001/docs> |
| RabbitMQ management | <http://localhost:15672> |
| Garage S3 API | <http://localhost:3900> |
| PostgreSQL | `localhost:5432` |

RabbitMQ's default local login is `beautyvids` / `dev-only-rabbit-password`. Change the password in `.env` for non-local use.

Follow service logs with:

```sh
docker compose logs -f app outbox-publisher transcoder-worker
```

Press Ctrl+C to stop following logs. To stop the stack while keeping its data:

```sh
docker compose down
```

The database, RabbitMQ, and Garage use persistent Docker volumes. To delete all local data and start fresh, run `docker compose down -v`; this removes uploaded videos and generated HLS output too.

## Run the frontend

The frontend lives in `frontend/video-to-playback` and uses Bun. From the repository root, install dependencies and start the development server:

```sh
cd frontend/video-to-playback
bun install --frozen-lockfile
bun run dev
```

Open <http://localhost:5173> in your browser. The upload UI uses its mock API when `VITE_API_BASE_URL` is unset. To use the local upload API, first start the Docker Compose stack from the repository root, then run the frontend with the same-origin development proxy:

```sh
VITE_API_BASE_URL=/api bun run dev -- --host 0.0.0.0 --port 8082
```

Open the address Vite prints (for example, `http://172.30.31.26:8082`). The browser calls `/api/...` on that same origin, and Vite forwards those requests to `http://127.0.0.1:8080`; the browser never connects directly to the API. This avoids API CORS and works when the browser uses a WSL/LAN IP. A refused connection means the API is not listening on port 8080; check `docker compose ps` and `docker compose logs app`.

If the API runs on the Windows host rather than inside WSL, set `VITE_API_PROXY_TARGET` to its reachable host address and port before starting Vite. For example: `VITE_API_PROXY_TARGET="http://$(ip route | awk '/default/ {print $3}'):18080"`.

See [`frontend/video-to-playback/README.md`](frontend/video-to-playback/README.md) for frontend-specific setup details.

## Upload and process a video

The upload API is documented in Swagger at <http://localhost:8080/docs>. The workflow has three steps: request an upload URL, PUT the video bytes to that URL, then confirm the upload. Swagger handles the JSON API calls; use `curl` (or another HTTP client that sends a binary PUT) for the file transfer.

### 1. Request an upload URL

In Swagger, expand **POST `/uploads`**, click **Try it out**, and submit metadata such as:

```json
{
  "filename": "sample-20s.mp4",
  "content_type": "video/mp4",
  "file_size": 11815175
}
```

`file_size` is the exact file size in bytes. The response includes an `upload_id`, a presigned `url`, required headers, and `expires_in` (300 seconds by default). Keep the upload ID and full URL. The URL is temporary and its query string must be kept intact.

Supported content types default to `video/mp4`, `video/quicktime`, and `video/webm`. The default maximum file size is 500 MiB.

### 2. PUT the video to Garage

Use the URL and headers from the response. For WSL, update the path to your Windows username and video filename:

```sh
FILE="/mnt/c/Users/<windows-user>/Downloads/sample-20s.mp4"
SIZE=$(wc -c < "$FILE")

curl -i -X PUT 'PASTE_THE_FULL_PRESIGNED_URL_HERE' \
  -H 'Content-Type: video/mp4' \
  -H "Content-Length: $SIZE" \
  --data-binary "@$FILE"
```

Keep the presigned URL in single quotes because it contains `&` characters. Send the exact `Content-Type` and `Content-Length` values returned by the API. A successful Garage upload returns `200 OK`.

### 3. Complete the upload in Swagger

In Swagger, expand **POST `/uploads/{upload_id}/complete`**, click **Try it out**, paste the `upload_id`, and click **Execute**. The API checks the Garage object’s size and content type. A successful response reports `"status": "uploaded"`.

The completion transaction changes the upload state and adds one `upload.completed` event to PostgreSQL's `upload_outbox`. The outbox publisher sends it to RabbitMQ's durable `video.uploads` queue. The transcoder worker consumes the event and starts HLS processing automatically.

Watch the worker:

```sh
docker compose logs -f transcoder-worker
```

On success, the worker logs `status: published` and the HLS `master_key`. The `video_uploads` row will show `processing_status = 'published'`. HLS output is stored in the configured Garage output bucket under `hls/<upload_id>/`. The master playlist key is `hls/<upload_id>/master.m3u8`.

The output bucket is private by default. `GET /videos/{upload_id}/playback` checks that the upload and HLS processing are complete, then returns a short-lived signed URL for a rewritten master playlist. The API signs every rendition playlist and segment URL in the HLS tree; the browser fetches media bytes directly from Garage. Rewritten playlists are stored as private per-request objects in the HLS prefix. Their URLs and every media URL expire after `PLAYBACK_URL_EXPIRES_SECONDS` (300 seconds by default); request a fresh playback URL after expiry. The playback route currently has no authentication or ownership check, as requested, so anyone who knows an upload ID can mint a temporary playback URL. Keep this API private until authentication is added. The bucket itself remains private.

## Verify each stage

Use the `upload_id` returned by **POST `/uploads`**.

Check the upload and transcoding state:

```sh
docker compose exec postgres psql -U beautyvids -d beautyvids \
  -c "SELECT id, status, uploaded_at, processing_status, hls_bucket, hls_master_key FROM video_uploads WHERE id = '<upload_id>';"
```

Check that one outbox event was created and RabbitMQ confirmed it:

```sh
docker compose exec postgres psql -U beautyvids -d beautyvids \
  -c "SELECT id, upload_id, event_type, created_at, sent_at FROM upload_outbox WHERE upload_id = '<upload_id>';"
```

A populated `sent_at` means RabbitMQ confirmed delivery. In the management UI, open **Queues and Streams → `video.uploads`**. Messages may already have been consumed and acknowledged by the transcoder worker, so an empty queue can mean processing completed successfully.

## API reference

### Upload API

- `POST /uploads` — create a pending upload and return a Garage presigned PUT URL.
- `POST /uploads/{upload_id}/complete` — verify the stored object, mark it uploaded, and create its outbox event.

Completion requests are safe to repeat: an already uploaded record does not create another event. Typical errors include `415` for unsupported media type, `413` for a file over the configured limit, `409` when the object is missing or its metadata does not match, and `503` when a dependency is unavailable.

### Discovery API

- `GET /videos` — returns all upload records, newest first, including filename, size, upload status, processing status, and timestamps. Pending and failed records are included so clients can show their current state. Returns `503` if the database cannot be read.

To discover videos:

```sh
curl -s "http://localhost:8080/videos"
```

### Playback API

- `GET /videos/{upload_id}/playback` — returns `{ "upload_id", "url", "expires_in", "content_type" }` for a completed video. Returns `404` when the video does not exist, `409` while upload/transcoding is incomplete or failed, and `503` if Garage cannot serve or sign the playlist. This route is unauthenticated for now; knowing an upload ID grants temporary playback access.

To verify playback locally, use the upload steps above and wait until `processing_status` is `published`. Then request a playback URL:

```sh
curl -s "http://localhost:8080/videos/<upload_id>/playback"
```

Open the returned `url` in an HLS-capable player such as VLC, or use it as the HLS source in a browser player. Seek to a later point to confirm segment access works. The master playlist URL, rewritten rendition playlist URLs, and segment URLs are all signed separately against the browser-facing Garage endpoint. They expire after the configured lifetime; verify expiry by waiting past it and confirming a Garage request receives an authorization error, then request a fresh playback response. The API uses the internal Garage endpoint for object operations and `S3_PUBLIC_ENDPOINT_URL` only to produce browser-reachable signed URLs.

### Transcoder API

Swagger is at <http://localhost:8001/docs>. The manual endpoint remains available:

```sh
curl -X POST "http://localhost:8001/process/<upload_id>"
```

It returns the bucket, HLS prefix, and master playlist key. Automatic queue processing is preferred for normal uploads.

## How queue delivery works

The outbox makes upload confirmation and event creation one PostgreSQL transaction. `outbox-publisher` publishes persistent JSON messages with RabbitMQ publisher confirms and marks the outbox row sent only after confirmation. Delivery is at least once: if the publisher crashes after RabbitMQ accepts a message but before the database records `sent_at`, that event can be delivered again.

The transcoder worker acknowledges an event only after processing succeeds. Failed processing is requeued after a short delay. A PostgreSQL advisory lock serializes attempts per upload, and already published uploads return their existing result on redelivery. Consumers should use the AMQP message ID (outbox event ID) or `upload_id` for deduplication.

## Configuration

Compose reads optional overrides from `.env` in the repository root. `.env` is ignored by Git. Defaults are for local development only.

| Variable | Default | Purpose |
|---|---|---|
| `POSTGRES_DB` | `beautyvids` | PostgreSQL database name |
| `POSTGRES_USER` | `beautyvids` | PostgreSQL user |
| `POSTGRES_PASSWORD` | `dev-only-db-password` | Local PostgreSQL password |
| `DATABASE_URL` | derived by Compose | PostgreSQL connection string shared by the API, publisher, and transcoder |
| `APP_PORT` | `8080` | Host port for the upload API |
| `TRANSCODER_PORT` | `8001` | Host port for the transcoder API |
| `S3_BUCKET` | `beautyvids` | Private Garage source bucket |
| `OUTPUT_BUCKET` | `S3_BUCKET` | Bucket for generated HLS output |
| `S3_ENDPOINT_URL` | `http://garage:3900` | Garage endpoint used by containers for S3 requests |
| `S3_PUBLIC_ENDPOINT_URL` | `http://localhost:3900` | Endpoint embedded in browser-facing presigned URLs; change it when clients cannot reach localhost |
| `S3_REGION` | `garage` | Garage signing region; keep it consistent with `garage.toml` |
| `S3_ACCESS_KEY_ID` | local development key | Garage bucket access key |
| `S3_SECRET_ACCESS_KEY` | local development secret | Garage bucket secret |
| `MAX_UPLOAD_SIZE_BYTES` | `524288000` | Maximum upload size (500 MiB) |
| `ALLOWED_VIDEO_CONTENT_TYPES` | `video/mp4,video/quicktime,video/webm` | Comma-separated upload types |
| `FRONTEND_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173,http://localhost:8081,http://127.0.0.1:8081` | Exact local browser origins allowed to call the API; comma-separated |
| `PRESIGNED_URL_EXPIRES_SECONDS` | `300` | Presigned PUT URL lifetime |
| `PLAYBACK_URL_EXPIRES_SECONDS` | `300` | Lifetime for signed playback playlist and segment URLs |
| `RABBITMQ_URL` | derived by Compose | AMQP connection URL used by the publisher and worker |
| `RABBITMQ_PASSWORD` | `dev-only-rabbit-password` | Local RabbitMQ password |
| `RABBITMQ_QUEUE` | `video.uploads` | Durable upload-event queue name |
| `OUTBOX_POLL_SECONDS` | `1` | Publisher idle polling interval |
| `OUTBOX_RETRY_SECONDS` | `5` | Publisher delay after queue delivery failures |
| `RABBITMQ_RETRY_SECONDS` | `5` | Worker delay before requeued message is retried |
| `HLS_SEGMENT_SECONDS` | `4` | HLS segment duration |
| `FFMPEG_PRESET` | `fast` | FFmpeg encoding preset |
| `FFMPEG_BINARY` | `ffmpeg` | FFmpeg executable name; can be set in the container environment |

If a custom RabbitMQ password contains URL-reserved characters, URL-encode it when setting `RABBITMQ_URL`.

## Migrations and running services manually

The upload API applies the backend Alembic migration chain at startup. The transcoder applies its independent migration chain at startup, using `transcoder_alembic_version` so its processing schema stays separate from the backend's `alembic_version`.

To apply migrations manually from the repository root:

```sh
alembic upgrade head
alembic -c transcoder/alembic.ini upgrade head
```

To start only selected Compose services, include their dependencies or start the full stack first. The standalone transcoder API can be run locally with `requirements-transcoder.txt`, FFmpeg installed, the database and storage environment configured, and:

```sh
uvicorn transcoder.app:app --host 0.0.0.0 --port 8001
```

## Troubleshooting

**`POST /uploads` returns 503:** inspect API and storage setup with `docker compose logs --tail=100 app`. Confirm PostgreSQL is healthy, `garage-init` completed, and the Garage credential volume is mounted.

**The Garage PUT fails:** use a fresh URL if it expired, keep the URL intact and quoted, and send the exact content type and length used to create it. The client must be able to reach `S3_PUBLIC_ENDPOINT_URL`.

**The upload is `uploaded` but not yet `published`:** inspect `docker compose logs -f outbox-publisher transcoder-worker`. Check that RabbitMQ is healthy and that publisher and worker use the same `RABBITMQ_QUEUE`. Check the outbox row's `sent_at`; a null value means it is still awaiting successful queue delivery.

**The worker keeps retrying:** inspect its log for the processing or storage error. Failed messages remain available for retry; fix the dependency or input problem before clearing the queue.

## Garage bucket initialization

`garage-init` assigns the local Garage node to its initial layout, creates the configured bucket as private, and provisions bucket-scoped credentials. The app and transcoder receive active credentials through a private Docker volume. Garage's admin API is not exposed on the host. Replace local development credentials and the admin token before using this setup outside local development.
