# Welcome to your Lovable project

This project was built with [Lovable](https://lovable.dev).

## Build with Lovable

Open your project in the [Lovable editor](https://lovable.dev) and keep building.

- **Ship faster**: describe what you want to build and Lovable handles the code.
- **Stay in sync**: connect the project to GitHub and every change made in Lovable is committed straight to your repository.
- **Full ownership**: this code is yours. Push to your repository and your changes sync back into Lovable, ready for your next prompt.

## Development

Use Bun for local development. This project has a committed `bun.lock`; install Bun using the
[official Linux instructions](https://bun.sh/docs/installation). On WSL, install `unzip` first if needed:

```sh
sudo apt install unzip
curl -fsSL https://bun.com/install | bash
```

If the installer cannot reach GitHub to download the binary, use the npm distribution instead:

```sh
npm install --global bun
```

Then, from this directory, install the exact locked dependencies and start the frontend against the local API:

```sh
bun install --frozen-lockfile
VITE_API_BASE_URL=http://localhost:8080 bun run dev
```

The upload UI uses its mock API when `VITE_API_BASE_URL` is unset.

The frontend normally runs at `http://localhost:5173`; if Vite or the preview
uses port `8081`, configure that actual browser origin in both the backend's
`FRONTEND_ORIGINS` setting and Garage bucket CORS. See [`docs/garage-cors.md`](docs/garage-cors.md).

## Built with

- TanStack Start
- TypeScript
- React
- Tailwind CSS
