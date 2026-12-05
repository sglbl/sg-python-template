# Docker & MLOps Infrastructure Rules

## 1. MLflow Tracking Server & Artifact Proxying
- **Never use direct container filesystem paths for artifacts without proxying**:
  - Running `mlflow server --default-artifact-root /mlflow/artifacts` instructs remote/host clients to write directly to `/mlflow/artifacts`.
  - On macOS, this triggers `[Errno 30] Read-only file system: '/mlflow'` because APFS root `/` is immutable.
  - **Always enable artifact streaming proxy**:
    ```yaml
    command: mlflow server --backend-store-uri sqlite:////mlflow/mlflow.db --artifacts-destination /mlflow/artifacts --serve-artifacts --host 0.0.0.0
    ```
  - This ensures all clients upload and download artifacts via HTTP using the `mlflow-artifacts:/` scheme.

## 2. MLflow Client & Server Compatibility
- **API Endpoint Version Parity**:
  - When the Python environment has MLflow 3.x and the Docker image runs MLflow 2.x (e.g. `v2.15.0`), high-level convenience functions like `mlflow.register_model()` will query 3.x-only endpoints like `/api/2.0/mlflow/logged-models/search` resulting in `404 Not Found`.
  - Prefer using direct client methods such as `client.create_model_version(...)` which work identically across 2.x and 3.x servers.

## 3. Container Rebuild Rules
- **Services with `build:` contexts (`api`, `ui`, `marimo`)**:
  - Application source code is baked into the Docker image via `COPY . .`.
  - Changes to files in `src/` or configuration are **not** live-reloaded inside containers unless explicitly rebuilt with `docker compose up -d --build <service>`.
- **Prebuilt services with `image:` (`mlflow`, `rustfs`, `postgres`)**:
  - Configuration updates in `compose.yaml` (ports, commands, environment variables) are applied with `docker compose up -d` without `--build`.
- **Host Execution Separation**:
  - Host execution scripts (e.g., `./run train`, `./run ingest`) execute against the local `.venv` on the host machine and only use Docker containers as external network services (ports 5100, 9010, 5433).

## 4. Autonomous Execution Constraints
- **Never Run Long Docker Commands**: Never run `docker compose build`, `docker build`, or multi-container restarts autonomously. Always output the command for the user to run.
