# Garage CORS (managed outside this project)

No Garage config lives in this repo. Apply on the bucket (S3 `PutBucketCors`),
using the exact browser origins (no wildcard). Vite commonly uses `http://localhost:5173`; use the actual
origin shown in the browser address bar. Keep one origin per CORS rule: this Garage version can return multiple
origins in one response header when a rule contains several, and browsers reject that header. `localhost:8080`
is the backend API, not the browser origin.

```json
{
  "CORSRules": [
    {
      "AllowedOrigins": ["http://localhost:8081"],
      "AllowedMethods": ["PUT"],
      "AllowedHeaders": ["content-type", "content-length", "x-amz-*"],
      "ExposeHeaders": ["ETag"],
      "MaxAgeSeconds": 3600
    },
    {
      "AllowedOrigins": ["http://localhost:8081"],
      "AllowedMethods": ["GET", "HEAD"],
      "AllowedHeaders": ["range"],
      "ExposeHeaders": ["Content-Length", "Content-Range", "Accept-Ranges", "ETag"],
      "MaxAgeSeconds": 3600
    }
  ]
}
```

Save the JSON above as `cors.json`. Use an AWS CLI profile backed by a Garage key with bucket-owner permission:

```sh
aws --profile garage-owner --endpoint-url http://localhost:3900 s3api put-bucket-cors \
  --bucket beautyvids --cors-configuration file://cors.json
```

The app's Garage key from `.env` is intentionally read/write-only (`owner: false`), so it cannot change bucket
CORS; using it for this command returns `AccessDenied`. Use a separate owner key or temporarily grant owner
permission through Garage's admin API, apply the CORS rules, then restore `owner: false`. Duplicate both rules
for each additional frontend origin, keeping one `AllowedOrigin` in every rule. For example, add a separate rule
for `http://172.30.31.26:8081` if you open the frontend using that WSL IP. WSL IPs can change; using
`http://localhost:8081` avoids that dependency when available. If `.env` overrides `S3_PUBLIC_ENDPOINT_URL` or
`S3_BUCKET`, use those values instead. The second rule is needed only if HLS
manifests/segments are served cross-origin from Garage or a CDN (apply the same on the CDN). The frontend
sends no cookies to Garage, so credentials are not required.
Add any other header your backend signs and returns in `headers` to `AllowedHeaders`.

The API also needs CORS because the browser calls it from a different origin. The backend allows common localhost
origins by default; set `FRONTEND_ORIGINS` to a comma-separated list including the exact browser origin for
deployment. This API setting is separate from Garage bucket CORS.
