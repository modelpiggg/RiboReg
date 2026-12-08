from __future__ import annotations

import argparse
from pathlib import Path
from alembic import command
from alembic.config import Config
from riboreg_platform_core.infrastructure.database import backup_database, database_path, make_engine, restore_database

ROOT = Path(__file__).resolve().parents[1]

def config_for(path: Path) -> Config:
    config = Config(str(ROOT / "alembic.ini"))
    config.set_main_option("script_location", str(ROOT / "migrations"))
    config.set_main_option("sqlalchemy.url", f"sqlite:///{path.resolve().as_posix()}")
    return config

def main():
    parser = argparse.ArgumentParser(description="RiboReg SQLite database maintenance")
    parser.add_argument("action", choices=["upgrade", "backup", "restore"])
    parser.add_argument("--path", type=Path, default=database_path())
    parser.add_argument("--file", type=Path)
    args = parser.parse_args()
    if args.action == "upgrade":
        args.path.parent.mkdir(parents=True, exist_ok=True)
        command.upgrade(config_for(args.path), "head")
    elif args.action == "backup":
        if not args.file:
            parser.error("backup requires --file")
        backup_database(make_engine(args.path), args.file)
    else:
        if not args.file:
            parser.error("restore requires --file")
        restore_database(args.file, args.path)

if __name__ == "__main__":
    main()
