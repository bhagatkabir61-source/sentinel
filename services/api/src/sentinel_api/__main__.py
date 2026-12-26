"""Run the API: ``python -m sentinel_api``.

Settings are checked before the server starts. An invalid value prints which
setting is wrong and exits with status 1. Input values are not printed, because
some settings (the database URL) contain secrets.
"""

import sys

import uvicorn
from pydantic import ValidationError

from sentinel_api.main import create_app
from sentinel_common.config import Settings

HOST = "0.0.0.0"  # noqa: S104  # listen on all interfaces inside the container
PORT = 8000


def main() -> None:
    try:
        settings = Settings()  # values come from the env
    except ValidationError as exc:
        print("Invalid configuration; the API will not start:", file=sys.stderr)
        for error in exc.errors():
            name = "SENTINEL_" + "_".join(str(part) for part in error["loc"]).upper()
            print(f"  {name}: {error['msg']}", file=sys.stderr)
        sys.exit(1)

    # log_config=None keeps uvicorn from replacing our logging setup.
    # access_log=False: our request middleware writes one line per request instead.
    uvicorn.run(create_app(settings), host=HOST, port=PORT, log_config=None, access_log=False)


if __name__ == "__main__":
    main()
