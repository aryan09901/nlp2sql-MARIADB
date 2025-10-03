from pydantic_settings import BaseSettings
from typing import Optional

class Settings(BaseSettings):
    # MariaDB Configuration
    MARIADB_HOST: str = "localhost"
    MARIADB_PORT: int = 3306 
    MARIADB_USER: str = "root" 
    MARIADB_PASSWORD: str = "password"
    MARIADB_DB: str = "testdb"
    
    # LLM Provider Configuration
    LLM_PROVIDER: str = "openai"  # "openai" or "hf"
    OPENAI_API_KEY: Optional[str] = None 
    
    # Hugging Face Configuration (optional)
    HF_MODEL: str = "google/flan-t5-small"
    HF_API_KEY: Optional[str] = None
    
    # Security Configuration
    SECRET_KEY: str = "your-secret-key-change-in-production"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    
    # Application Settings
    MAX_ROWS_RETURN: int = 200 
    QUERY_TIMEOUT: int = 30
    ENABLE_ANALYTICS: bool = True
    LOG_LEVEL: str = "INFO"
    
    # Performance Settings
    MAX_QUERY_LENGTH: int = 10000
    MAX_QUESTION_LENGTH: int = 1000
    DEFAULT_LIMIT: int = 100
    
    # CORS Settings
    CORS_ORIGINS: list = ["http://localhost:3000", "http://127.0.0.1:3000"]
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False
        extra = "ignore"

# Global settings instance
settings = Settings()