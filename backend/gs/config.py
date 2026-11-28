import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Settings:
    data_dir: Path
    web_dir: Path
    host_dir: Path

    @property
    def db_path(self) -> Path:
        return self.data_dir / "db.sqlite"

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            data_dir=Path(os.environ.get("GS_DATA_DIR", "/data")),
            web_dir=Path(os.environ.get("GS_WEB_DIR", "/app/web")),
            host_dir=Path(os.environ.get("GS_HOST_DIR", "/host")),
        )
