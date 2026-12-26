"""Centralized configuration management."""

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

# Browser origins used by the local Vite / embedded WebView frontend.
LOCAL_FRONTEND_ORIGINS = (
    "http://localhost:3000",
    "http://127.0.0.1:3000",
    "http://localhost:5173",
    "http://127.0.0.1:5173",
)


class Settings(BaseSettings):
    """Application settings with environment variable support."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Core Application Settings
    app_name: str = "interview-assistant"
    app_version: str = "0.1.0"
    app_env: Literal["development", "production", "test"] = Field(
        default="development",
        alias="APP_ENV",
    )
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = Field(
        default="INFO",
        alias="LOG_LEVEL",
    )
    app_host: str = Field(default="127.0.0.1", alias="APP_HOST")
    app_port: int = Field(default=8000, alias="APP_PORT")

    # Future Component Configuration Placeholders (Optional in Step 1)
    nvidia_api_key: str | None = Field(default=None, alias="NVIDIA_API_KEY")
    nvidia_base_url: str = Field(
        default="https://integrate.api.nvidia.com/v1",
        alias="NVIDIA_BASE_URL",
    )
    nvidia_asr_model: str = Field(
        default="nemotron-asr-streaming",
        alias="NVIDIA_ASR_MODEL",
    )
    nvidia_asr_function_id: str = Field(
        default="bb0837de-8c7b-481f-9ec8-ef5663e9c1fa",
        alias="NVIDIA_ASR_FUNCTION_ID",
    )
    nvidia_asr_server: str = Field(
        default="grpc.nvcf.nvidia.com:443",
        alias="NVIDIA_ASR_SERVER",
    )
    # Turn Detection & EOU Configuration (Step 5)
    turn_detection_strategy: Literal["speech_timeout", "asr_endpoint", "vad_turn_stop"] = Field(
        default="speech_timeout",
        alias="TURN_DETECTION_STRATEGY",
    )
    turn_user_speech_timeout: float = Field(
        default=0.6,
        alias="TURN_USER_SPEECH_TIMEOUT",
    )
    turn_min_words: int = Field(
        default=2,
        alias="TURN_MIN_WORDS",
    )
    nvidia_llm_model: str = Field(
        default="z-ai/glm-5.3-flash",
        alias="NVIDIA_LLM_MODEL",
    )
    nvidia_llm_temperature: float = Field(
        default=0.2,
        alias="NVIDIA_LLM_TEMPERATURE",
    )
    nvidia_llm_max_tokens: int = Field(
        default=1024,
        alias="NVIDIA_LLM_MAX_TOKENS",
    )
    nvidia_llm_timeout_seconds: float = Field(
        default=30.0,
        alias="NVIDIA_LLM_TIMEOUT_SECONDS",
    )
    exa_api_key: str | None = Field(default=None, alias="EXA_API_KEY")
    exa_base_url: str = Field(default="https://api.exa.ai", alias="EXA_BASE_URL")
    exa_max_results: int = Field(default=5, alias="EXA_MAX_RESULTS")
    exa_timeout_seconds: float = Field(default=10.0, alias="EXA_TIMEOUT_SECONDS")
    freshness_router_enabled: bool = Field(default=True, alias="FRESHNESS_ROUTER_ENABLED")

    # Audio Input Settings
    audio_device_index: int | None = Field(default=None, alias="AUDIO_DEVICE_INDEX")
    audio_sample_rate: int = Field(default=16000, alias="AUDIO_SAMPLE_RATE")
    audio_channels: int = Field(default=1, alias="AUDIO_CHANNELS")
    audio_chunk_duration_ms: int = Field(default=50, alias="AUDIO_CHUNK_DURATION_MS")
    audio_queue_max_size: int = Field(default=50, alias="AUDIO_QUEUE_MAX_SIZE")

    # Latency and Observability Baseline
    latency_target_ms: int = Field(default=1500, alias="LATENCY_TARGET_MS")
    enable_performance_logging: bool = Field(
        default=True,
        alias="ENABLE_PERFORMANCE_LOGGING",
    )

    @property
    def is_development(self) -> bool:
        """Check if running in development mode."""
        return self.app_env == "development"

    @property
    def is_production(self) -> bool:
        """Check if running in production mode."""
        return self.app_env == "production"

    @property
    def is_test(self) -> bool:
        """Check if running in test mode."""
        return self.app_env == "test"

    def get_service_status(self) -> dict[str, str]:
        """Return explicit configuration status for external services.

        Does not fake credentials or connection status.
        """
        return {
            "nvidia_api": "configured" if bool(self.nvidia_api_key) else "not_configured",
            "search_api": "configured" if bool(self.exa_api_key) else "not_configured",
        }


@lru_cache
def get_settings() -> Settings:
    """Retrieve cached application settings instance."""
    return Settings()
