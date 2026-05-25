import json
import logging
from pathlib import Path
from typing import Any, Dict, List
from dataclasses import dataclass, asdict

from .services import ServiceInfo, COMMON_SERVICES

logger = logging.getLogger(__name__)

@dataclass
class AppConfig:
    custom_services: List[Dict[str, Any]]
    scan_timeout: float
    scan_threads: int
    use_privileged_scan: bool
    auto_detect_network: bool
    ping_timeout: float
    ping_attempts: int
    hostname_timeout: float
    discovery_threads: int
    language: str                          # "en" or "id"
    connection_monitor_interval: float    # seconds between auto-refresh
    additional_settings: Dict[str, Any]

    @classmethod
    def default(cls) -> "AppConfig":
        return cls(
            custom_services=[],
            scan_timeout=1.0,
            scan_threads=130,
            use_privileged_scan=False,
            auto_detect_network=True,
            ping_timeout=1.0,
            ping_attempts=2,
            hostname_timeout=0.5,
            discovery_threads=130,
            language="",                   # empty = auto-detect from locale
            connection_monitor_interval=2.0,
            additional_settings={"show_welcome_on_startup": True},
        )

class ConfigManager:
    CONFIG_DIR_NAME = "sibernet"

    def __init__(self) -> None:
        self.config_dir = Path.home() / ".config" / self.CONFIG_DIR_NAME
        self.config_file = self.config_dir / "config.json"
        self.config = self._load_config()
        self._additional_settings: Dict[str, Any] = {}
        self._load_additional_settings()

        # Apply persisted language override if present
        if self.config.language:
            from ..gui.translation import set_language
            set_language(self.config.language)

    def _ensure_dir(self) -> None:
        self.config_dir.mkdir(parents=True, exist_ok=True)

    def _load_config(self) -> AppConfig:
        if not self.config_file.exists():
            return AppConfig.default()
        try:
            with open(self.config_file) as fh:
                data = json.load(fh)
        except (OSError, json.JSONDecodeError) as exc:
            logger.warning("Cannot load config (%s), using defaults.", exc)
            return AppConfig.default()

        if not isinstance(data, dict):
            return AppConfig.default()

        defaults = asdict(AppConfig.default())
        merged = {k: data.get(k, defaults[k]) for k in defaults}
        try:
            return AppConfig(**merged)
        except TypeError as exc:
            logger.warning("Config shape mismatch (%s), using defaults.", exc)
            return AppConfig.default()

    def save_config(self) -> None:
        try:
            self._ensure_dir()
            data = asdict(self.config)
            data["additional_settings"] = self._additional_settings
            with open(self.config_file, "w") as fh:
                json.dump(data, fh, indent=2)
        except Exception as exc:
            logger.error("Failed to save config: %s", exc)

    def _load_additional_settings(self) -> None:
        try:
            if self.config_file.exists():
                with open(self.config_file) as fh:
                    data = json.load(fh)
                self._additional_settings = data.get("additional_settings", {})
        except (OSError, json.JSONDecodeError):
            self._additional_settings = {}

    def get_setting(self, key: str, default: Any = None) -> Any:
        return self._additional_settings.get(key, default)

    def set_setting(self, key: str, value: Any) -> None:
        self._additional_settings[key] = value

    def set_language(self, lang_code: str) -> None:
        self.config.language = lang_code
        from ..gui.translation import set_language
        set_language(lang_code)
        self.save_config()

    def get_all_services(self) -> List[ServiceInfo]:
        services = list(COMMON_SERVICES)
        for d in self.config.custom_services:
            try:
                services.append(ServiceInfo(
                    name=d["name"], port=d["port"], protocol=d["protocol"],
                    description=d["description"], access_method=d.get("access_method", ""),
                ))
            except KeyError:
                continue
        return services

    def get_custom_services(self) -> List[ServiceInfo]:
        result = []
        for d in self.config.custom_services:
            try:
                result.append(ServiceInfo(
                    name=d["name"], port=d["port"], protocol=d["protocol"],
                    description=d["description"], access_method=d.get("access_method", ""),
                ))
            except KeyError:
                continue
        return result

    def add_custom_service(self, service: ServiceInfo) -> bool:
        for existing in self.config.custom_services:
            if existing["port"] == service.port and existing["protocol"] == service.protocol:
                return False
        self.config.custom_services.append({
            "name": service.name, "port": service.port,
            "protocol": service.protocol, "description": service.description,
            "access_method": service.access_method,
        })
        self.save_config()
        return True

    def remove_custom_service(self, port: int, protocol: str) -> bool:
        for i, s in enumerate(self.config.custom_services):
            if s["port"] == port and s["protocol"] == protocol:
                del self.config.custom_services[i]
                self.save_config()
                return True
        return False

    def update_custom_service(
        self, old_port: int, old_protocol: str, new_service: ServiceInfo
    ) -> bool:
        for i, s in enumerate(self.config.custom_services):
            if s["port"] == old_port and s["protocol"] == old_protocol:
                self.config.custom_services[i] = {
                    "name": new_service.name, "port": new_service.port,
                    "protocol": new_service.protocol, "description": new_service.description,
                    "access_method": new_service.access_method,
                }
                self.save_config()
                return True
        return False

    def is_port_in_use(
        self, port: int, protocol: str, exclude_service: ServiceInfo = None
    ) -> bool:
        for s in COMMON_SERVICES:
            if s.port == port and s.protocol == protocol and s != exclude_service:
                return True
        for d in self.config.custom_services:
            if d["port"] == port and d["protocol"] == protocol:
                if exclude_service is None:
                    return True
                if d["port"] != exclude_service.port or d["protocol"] != exclude_service.protocol:
                    return True
        return False

    def reset_custom_services(self) -> None:
        self.config.custom_services = []
        self.save_config()

    def export_custom_services(self, file_path: str) -> bool:
        try:
            with open(file_path, "w") as fh:
                json.dump({"version": "1.0", "custom_services": self.config.custom_services}, fh, indent=2)
            return True
        except Exception:
            return False

    def import_custom_services(self, file_path: str, replace: bool = False) -> tuple[bool, int]:
        try:
            with open(file_path) as fh:
                data = json.load(fh)
            if replace:
                self.config.custom_services = []
            count = 0
            for d in data.get("custom_services", []):
                try:
                    svc = ServiceInfo(
                        name=d["name"], port=d["port"], protocol=d["protocol"],
                        description=d["description"], access_method=d.get("access_method", ""),
                    )
                    if not self.is_port_in_use(svc.port, svc.protocol):
                        if self.add_custom_service(svc):
                            count += 1
                except KeyError:
                    continue
            return True, count
        except Exception:
            return False, 0
