import json
from pathlib import Path
from typing import Annotated, Any

from platformdirs import user_config_path, user_documents_path
from pydantic import AfterValidator, Field, TypeAdapter
from pydantic_settings import (
    BaseSettings,
    InitSettingsSource,
    PydanticBaseSettingsSource,
    SettingsConfigDict,
)

ENV_PREFIX = "SYREN_"

# Blender resolves paths from its own working directory, so relative ones would end up elsewhere
LocalPath = Annotated[Path, AfterValidator(lambda path: path.expanduser().absolute())]


def config_path() -> Path:
    return user_config_path("syren", appauthor=False) / "config.json"


def read_config() -> dict[str, Any]:
    path = config_path()
    if not path.is_file():
        return {}
    try:
        return TypeAdapter(dict[str, Any]).validate_json(path.read_bytes())
    except ValueError as exc:
        raise ValueError(f"{path} must hold a json object: {exc}") from exc


def write_config(values: dict[str, Any]) -> Path:
    path = config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(values, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix=ENV_PREFIX)

    assets_dir: LocalPath = Field(default_factory=lambda: config_path().parent / "assets")
    out_dir: LocalPath = Field(default_factory=lambda: config_path().parent / "out")
    profiles_dir: LocalPath = Field(
        default_factory=lambda values: values["assets_dir"] / "camera_profiles"
    )
    projects_dir: LocalPath = Field(default_factory=lambda: user_documents_path() / "Syren")
    layout: str | None = None
    layout_script: LocalPath | None = None
    blender_bin: LocalPath | None = None
    blender_host: str = "localhost"
    blender_port: int = 9876
    blender_timeout: float = 30.0
    render_timeout: float = 600.0

    @classmethod
    def settings_customise_sources(
        cls,
        settings_cls: type[BaseSettings],
        init_settings: PydanticBaseSettingsSource,
        env_settings: PydanticBaseSettingsSource,
        dotenv_settings: PydanticBaseSettingsSource,
        file_secret_settings: PydanticBaseSettingsSource,
    ) -> tuple[PydanticBaseSettingsSource, ...]:
        return init_settings, env_settings, InitSettingsSource(settings_cls, read_config())
