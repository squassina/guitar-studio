"""Maintenance commands. Usage: docker compose exec app python -m gs.cli reset-password"""

import argparse

from gs import auth
from gs.config import Settings
from gs.db import connect


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["reset-password"])
    parser.parse_args(argv)
    conn = connect(Settings.from_env().db_path)
    try:
        auth.reset(conn)
    finally:
        conn.close()
    print("Senha removida. Abra o Guitar Studio no navegador para criar uma nova.")


if __name__ == "__main__":
    main()
