from pathlib import Path

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="BLAB_")

    root: Path = PROJECT_ROOT
    assets_dir: Path | None = None
    out_dir: Path | None = None
    profiles_dir: Path | None = None
    blender_host: str = "localhost"
    blender_port: int = 9876
    blender_timeout: float = 30.0
    render_timeout: float = 600.0

    @model_validator(mode="after")
    def _default_dirs_under_root(self) -> "Settings":
        if self.assets_dir is None:
            self.assets_dir = self.root / "assets"
        if self.out_dir is None:
            self.out_dir = self.root / "out"
        if self.profiles_dir is None:
            self.profiles_dir = self.assets_dir / "profiles"
        return self
