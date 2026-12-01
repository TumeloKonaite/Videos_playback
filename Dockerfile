FROM python:3.12-slim
WORKDIR /app
# The repository currently contains no app source or dependency manifest.
# Keep a runnable placeholder service until the app is added.
EXPOSE 8000
CMD ["python", "-m", "http.server", "8000", "--bind", "0.0.0.0"]
