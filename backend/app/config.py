from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "VidscenAi API"
    environment: str = "development"
    frontend_origins: str = "http://localhost:5173"
    max_upload_mb: int = 200
    max_youtube_download_mb: int = 200
    youtube_socket_timeout_seconds: int = 20
    youtube_download_timeout_seconds: int = 300
    youtube_js_runtime: str = "deno"
    youtube_deno_path: str = ""
    youtube_remote_components: str = "ejs:github"
    youtube_verbose_logs: bool = True
    transcription_timeout_seconds: int = 900
    transcription_chunk_seconds: int = 600
    transcription_stream_threshold_mb: int = 25
    upload_dir: str = "./uploads"
    mistral_api_key: str = ""
    mistral_model: str = "mistral-small-latest"
    mistral_embed_model: str = "mistral-embed"
    whisper_backend: str = "faster-whisper"
    whisper_model: str = "base"
    whisper_device: str = "cpu"
    whisper_compute_type: str = "int8"
    rag_chunk_size: int = 1200
    rag_chunk_overlap: int = 200
    rag_top_k: int = 5
    sarvam_api_key: str = ""

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    @property
    def allowed_origins(self) -> list[str]:
        return [origin.strip() for origin in self.frontend_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
