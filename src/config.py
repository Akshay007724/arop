from __future__ import annotations
from typing import Set
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env")

    # MCP server URLs
    mcp_agent_tools_url: str = "http://mcp-agent-tools:8011"
    mcp_logs_url: str = "http://mcp-logs-server:8012"
    mcp_data_url: str = "http://mcp-data-server:8013"

    # Storage
    sqlite_path: str = "/data/arop.db"

    # Thresholds
    failure_score_threshold: float = 0.65
    risk_score_threshold: float = 0.75
    max_tool_calls: int = 3
    max_retries: int = 2

    # Tool whitelist (comma-separated)
    allowed_tools: str = "get_user,search,summarize,get_weather,list_files,read_file"

    @property
    def allowed_tools_set(self) -> Set[str]:
        return {t.strip() for t in self.allowed_tools.split(",")}


settings = Settings()
