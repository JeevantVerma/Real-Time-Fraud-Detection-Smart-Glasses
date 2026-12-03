"""Run the phone gateway.

    python main.py                       (reads gateway/.env)
    python main.py --env-file other.env
"""

import argparse
import logging
import sys

import uvicorn

from app import create_app
from config import load_settings


def main():
    parser = argparse.ArgumentParser(description="Smart-glasses phone gateway")
    parser.add_argument("--env-file", help="settings file (default: .env next to this script)")
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s",
                        datefmt="%H:%M:%S")
    settings = load_settings(args.env_file)
    if not settings.device_token:
        sys.exit("DEVICE_TOKEN is not set. Copy config.example.env to .env and fill it in.")
    if settings.server_insecure_dev:
        logging.warning("SERVER_INSECURE_DEV is on: the server's TLS certificate is NOT checked. Dev only.")
    if settings.dev_inject:
        logging.warning("DEV_INJECT is on: anyone on this network can push SIMULATED verdicts to the app "
                        "from http://<this device's IP>:%d/dev. Dev only; turn it off for the demo.", settings.port)

    print(f"gateway on http://{settings.host}:{settings.port}  ->  server {settings.server_url}"
          f"  (API key {'set' if settings.server_api_key else 'not set'})")
    print(f"wearer app from {settings.app_dist}"
          f"{'' if (settings.app_dist / 'index.html').is_file() else '  (not built yet: run npm run build)'}")
    # access_log off: request lines would only add noise; nothing sensitive is in URLs anyway.
    uvicorn.run(create_app(settings), host=settings.host, port=settings.port, access_log=False)


if __name__ == "__main__":
    main()
