from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://meetflow:meetflow@localhost:5432/meetflow"
    jwt_secret: str = "change-me-in-production"
    jwt_algorithm: str = "HS256"
    access_token_ttl_minutes: int = 12 * 60

    # Uso interno en un solo equipo: por defecto la app entra sin credenciales.
    # Ponga REQUIRE_AUTH=true para reactivar el login (el código sigue intacto).
    require_auth: bool = False

    cors_origins: str = "http://localhost:5173"

    storage_dir: str = "./data/recordings"
    max_upload_mb: int = 500

    whisper_model: str = "small"
    whisper_device: str = "cpu"
    whisper_compute_type: str = "int8"
    whisper_language: str = "es"
    # beam_size=1 (greedy) es mucho más rápido en CPU; súbalo para más precisión.
    whisper_beam_size: int = 1

    ollama_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.1:8b"
    ollama_timeout_seconds: int = 600

    bootstrap_admin_email: str = "admin@meetflow.corp"
    bootstrap_admin_password: str = "admin1234"
    bootstrap_admin_name: str = "Administrador"

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
