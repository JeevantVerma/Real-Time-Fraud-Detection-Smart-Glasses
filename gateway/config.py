"""Gateway settings: a simple KEY=VALUE env file, overridden by real environment variables."""

import os
import ssl
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Union

HERE = Path(__file__).resolve().parent
DEFAULT_ENV_FILE = HERE / ".env"
DEFAULT_APP_DIST = HERE.parent / "wearer-app" / "dist"
KEYS = ("SERVER_URL", "SERVER_API_KEY", "SERVER_CA_CERT", "SERVER_INSECURE_DEV",
        "DEVICE_TOKEN", "APP_DIST", "HOST", "PORT", "DEV_INJECT")


def read_env_file(path: Path) -> dict:
    """Parse KEY=VALUE lines; '#' starts a comment line; surrounding quotes are stripped."""
    values = {}
    if not path.is_file():
        return values
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "'\"":
            value = value[1:-1]
        values[key.strip()] = value
    return values


def _truthy(value: Optional[str]) -> bool:
    return (value or "").strip().lower() in {"1", "true", "yes", "on"}


@dataclass
class Settings:
    server_url: str = "http://127.0.0.1:8000"
    server_api_key: Optional[str] = None
    server_ca_cert: Optional[str] = None
    server_insecure_dev: bool = False
    device_token: str = ""
    app_dist: Path = DEFAULT_APP_DIST
    host: str = "0.0.0.0"
    port: int = 8080
    dev_inject: bool = False  # DEV ONLY: /dev panel that pushes hand-made verdicts to the app

    def tls_verify(self) -> Union[bool, ssl.SSLContext]:
        """What httpx should use to verify the analysis server's certificate."""
        if self.server_insecure_dev:
            return False
        if self.server_ca_cert:
            return ssl.create_default_context(cafile=self.server_ca_cert)
        return True


def load_settings(env_file: Optional[Path] = None) -> Settings:
    env_path = Path(env_file) if env_file else DEFAULT_ENV_FILE
    raw = read_env_file(env_path)
    raw.update({k: os.environ[k] for k in KEYS if k in os.environ})

    dist = raw.get("APP_DIST") or ""
    if dist:
        dist_path = Path(dist).expanduser()
        if not dist_path.is_absolute():  # relative to the env file's folder
            dist_path = env_path.resolve().parent / dist_path
    else:
        dist_path = DEFAULT_APP_DIST

    ca = raw.get("SERVER_CA_CERT") or None
    if ca and not Path(ca).expanduser().is_absolute():
        ca = str(env_path.resolve().parent / ca)

    return Settings(
        server_url=(raw.get("SERVER_URL") or Settings.server_url).rstrip("/"),
        server_api_key=raw.get("SERVER_API_KEY") or None,
        server_ca_cert=ca,
        server_insecure_dev=_truthy(raw.get("SERVER_INSECURE_DEV")),
        device_token=raw.get("DEVICE_TOKEN") or "",
        app_dist=dist_path.resolve(),
        host=raw.get("HOST") or Settings.host,
        port=int(raw.get("PORT") or Settings.port),
        dev_inject=_truthy(raw.get("DEV_INJECT")),
    )
