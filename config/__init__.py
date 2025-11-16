"""Production-grade configuration management for FAI-Farm.

This module provides centralized configuration management with:
- Environment-based configs (dev, staging, production)
- Validation and type checking
- Secrets management
- Configuration reloading
- Auditing
"""

from typing import Dict, Any, Optional
from pathlib import Path
import yaml
import json
import os
from dataclasses import dataclass, field, asdict
from datetime import datetime
import logging


@dataclass
class DatabaseConfig:
    """Database configuration."""
    host: str = "localhost"
    port: int = 5432
    database: str = "fai_farm"
    username: str = "farm_user"
    password: str = ""  # Load from env
    pool_size: int = 10
    max_overflow: int = 20
    echo: bool = False


@dataclass
class RedisConfig:
    """Redis cache configuration."""
    host: str = "localhost"
    port: int = 6379
    db: int = 0
    password: str = ""
    max_connections: int = 50
    socket_timeout: int = 5


@dataclass
class MonitoringConfig:
    """Monitoring and observability configuration."""
    enable_prometheus: bool = True
    prometheus_port: int = 9090
    enable_jaeger: bool = False
    jaeger_host: str = "localhost"
    jaeger_port: int = 6831
    log_level: str = "INFO"
    metrics_interval: int = 10


@dataclass
class SecurityConfig:
    """Security configuration."""
    enable_auth: bool = True
    jwt_secret: str = ""  # Load from env
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    enable_cors: bool = True
    allowed_origins: list = field(default_factory=lambda: ["*"])
    enable_rate_limiting: bool = True
    rate_limit_per_minute: int = 60


@dataclass
class SimulationConfig:
    """Simulation configuration."""
    default_scenario: str = "medium"
    max_steps: int = 1000
    enable_csp: bool = True
    enable_pddl: bool = True
    enable_reasoning: bool = True
    random_seed: Optional[int] = None
    headless: bool = False

    # Performance tuning
    batch_size: int = 10
    async_mode: bool = False
    cache_enabled: bool = True
    cache_ttl: int = 300


@dataclass
class ScenarioConfig:
    """Scenario-specific configuration."""
    grid_size: int = 25
    num_plough: int = 2
    num_sowing: int = 2
    num_watering: int = 2
    num_harvesting: int = 1
    num_drone: int = 1
    resources: Dict[str, int] = field(default_factory=lambda: {"tractors": 2, "water_pumps": 2})
    steps: int = 100


@dataclass
class AppConfig:
    """Main application configuration."""
    app_name: str = "FAI-Farm"
    version: str = "2.0.0"
    environment: str = "production"
    debug: bool = False

    # Component configs
    database: DatabaseConfig = field(default_factory=DatabaseConfig)
    redis: RedisConfig = field(default_factory=RedisConfig)
    monitoring: MonitoringConfig = field(default_factory=MonitoringConfig)
    security: SecurityConfig = field(default_factory=SecurityConfig)
    simulation: SimulationConfig = field(default_factory=SimulationConfig)

    # Scenarios
    scenarios: Dict[str, ScenarioConfig] = field(default_factory=dict)

    # Paths
    data_dir: str = "data"
    logs_dir: str = "logs"
    cache_dir: str = "cache"
    models_dir: str = "models"


class ConfigManager:
    """Centralized configuration manager."""

    _instance: Optional['ConfigManager'] = None
    _config: Optional[AppConfig] = None

    def __new__(cls):
        """Singleton pattern."""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        """Initialize configuration manager."""
        if self._config is None:
            self.logger = logging.getLogger("ConfigManager")
            self._load_config()

    def _load_config(self, config_path: Optional[str] = None) -> None:
        """
        Load configuration from file and environment.

        Args:
            config_path: Path to config file (YAML or JSON)
        """
        # Default configuration
        self._config = AppConfig()

        # Load from file if exists
        if config_path is None:
            config_path = os.getenv("FAI_FARM_CONFIG", "config/production.yaml")

        config_file = Path(config_path)
        if config_file.exists():
            self.logger.info(f"Loading config from {config_path}")

            if config_file.suffix in ['.yaml', '.yml']:
                with open(config_file) as f:
                    file_config = yaml.safe_load(f)
            elif config_file.suffix == '.json':
                with open(config_file) as f:
                    file_config = json.load(f)
            else:
                raise ValueError(f"Unsupported config format: {config_file.suffix}")

            self._merge_config(file_config)

        # Override with environment variables
        self._load_env_overrides()

        # Initialize scenarios
        self._init_scenarios()

        # Validate configuration
        self._validate_config()

        self.logger.info(f"Configuration loaded: {self._config.environment} environment")

    def _merge_config(self, file_config: Dict[str, Any]) -> None:
        """Merge file configuration with default config."""
        # This is simplified - in production, use a proper deep merge
        for key, value in file_config.items():
            if hasattr(self._config, key):
                setattr(self._config, key, value)

    def _load_env_overrides(self) -> None:
        """Load configuration overrides from environment variables."""
        # Database
        if db_pass := os.getenv("DB_PASSWORD"):
            self._config.database.password = db_pass
        if db_host := os.getenv("DB_HOST"):
            self._config.database.host = db_host

        # Redis
        if redis_pass := os.getenv("REDIS_PASSWORD"):
            self._config.redis.password = redis_pass
        if redis_host := os.getenv("REDIS_HOST"):
            self._config.redis.host = redis_host

        # Security
        if jwt_secret := os.getenv("JWT_SECRET"):
            self._config.security.jwt_secret = jwt_secret

        # Environment
        if env := os.getenv("ENVIRONMENT"):
            self._config.environment = env

        # Debug mode
        if debug := os.getenv("DEBUG"):
            self._config.debug = debug.lower() == "true"

    def _init_scenarios(self) -> None:
        """Initialize scenario configurations."""
        self._config.scenarios = {
            "small": ScenarioConfig(
                grid_size=10,
                num_plough=1,
                num_sowing=1,
                num_watering=1,
                num_harvesting=1,
                num_drone=1,
                resources={"tractors": 1, "water_pumps": 1},
                steps=50
            ),
            "medium": ScenarioConfig(
                grid_size=25,
                num_plough=2,
                num_sowing=2,
                num_watering=2,
                num_harvesting=1,
                num_drone=1,
                resources={"tractors": 2, "water_pumps": 2},
                steps=100
            ),
            "large": ScenarioConfig(
                grid_size=50,
                num_plough=3,
                num_sowing=3,
                num_watering=3,
                num_harvesting=2,
                num_drone=2,
                resources={"tractors": 3, "water_pumps": 3},
                steps=150
            )
        }

    def _validate_config(self) -> None:
        """Validate configuration values."""
        assert self._config.app_name, "App name is required"
        assert self._config.version, "Version is required"

        # Validate security config
        if self._config.security.enable_auth:
            assert self._config.security.jwt_secret, "JWT secret is required when auth is enabled"

        # Validate database config
        if self._config.database.password == "":
            self.logger.warning("Database password is empty - this is insecure!")

        # Create required directories
        for dir_path in [
            self._config.data_dir,
            self._config.logs_dir,
            self._config.cache_dir,
            self._config.models_dir
        ]:
            Path(dir_path).mkdir(parents=True, exist_ok=True)

    @property
    def config(self) -> AppConfig:
        """Get current configuration."""
        return self._config

    def get(self, key: str, default: Any = None) -> Any:
        """
        Get configuration value by key.

        Args:
            key: Configuration key (dot notation supported)
            default: Default value if key not found

        Returns:
            Configuration value
        """
        keys = key.split('.')
        value = self._config

        for k in keys:
            if hasattr(value, k):
                value = getattr(value, k)
            else:
                return default

        return value

    def reload(self) -> None:
        """Reload configuration from file."""
        self.logger.info("Reloading configuration...")
        self._load_config()

    def to_dict(self) -> Dict[str, Any]:
        """Convert configuration to dictionary."""
        return asdict(self._config)

    def save(self, filepath: str) -> None:
        """
        Save current configuration to file.

        Args:
            filepath: Output file path
        """
        config_dict = self.to_dict()

        filepath = Path(filepath)
        if filepath.suffix in ['.yaml', '.yml']:
            with open(filepath, 'w') as f:
                yaml.dump(config_dict, f, default_flow_style=False)
        elif filepath.suffix == '.json':
            with open(filepath, 'w') as f:
                json.dump(config_dict, f, indent=2)
        else:
            raise ValueError(f"Unsupported format: {filepath.suffix}")

        self.logger.info(f"Configuration saved to {filepath}")


# Global configuration instance
config_manager = ConfigManager()


def get_config() -> AppConfig:
    """Get global configuration instance."""
    return config_manager.config


def reload_config() -> None:
    """Reload global configuration."""
    config_manager.reload()
