import json
import os
import re
import shutil
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

try:
    import winreg
except ImportError:
    winreg = None


OFFICIAL_MAPS = {
    "PEI",
    "Washington",
    "Yukon",
    "Russia",
    "Germany",
    "Hawaii",
    "Greece",
    "France",
    "Belgium",
    "Ireland",
    "Carpat",
    "Arid",
    "Elver",
    "Buak",
    "Escalation",
    "A6 Polaris",
    "California2",
}

KNOWN_VALUE_COMMANDS = {
    "name": "Name",
    "map": "Map",
    "maxplayers": "MaxPlayers",
    "password": "Password",
    "perspective": "Perspective",
    "owner": "Owner",
    "difficulty": "Difficulty",
    "mode": "Mode",
    "port": "Port",
    "welcome": "Welcome",
    "maxping": "MaxPing",
    "gslt": "GSLT",
}

KNOWN_FLAG_COMMANDS = {
    "cheats": "Cheats",
    "pve": "PvE",
}

CLEAR_VALUES = {"!clear", "clear", "none", "无", "空"}


@dataclass
class ExistingCommands:
    values: dict[str, str] = field(default_factory=dict)
    flags: set[str] = field(default_factory=set)
    other_lines: list[str] = field(default_factory=list)


@dataclass
class ServerConfig:
    server_name: str
    map_name: str
    max_players: int
    password: str
    perspective: str
    enable_cheats: bool
    game_mode: str
    owner_steam_id: str = ""
    difficulty_mode: str = ""
    port: str = ""
    welcome: str = ""
    max_ping: str = ""
    gslt: str = ""
    preserved_lines: list[str] | None = None


@dataclass
class ServerPaths:
    server_dir: Path
    server_config_dir: Path
    commands_path: Path
    workshop_path: Path


def sanitize_server_id(server_id: str) -> str:
    server_id = server_id.strip()

    if not server_id:
        return "Default"

    cleaned = re.sub(r"[^A-Za-z0-9_-]", "_", server_id)

    if not cleaned:
        return "Default"

    return cleaned


def extract_workshop_ids(raw: str) -> list[int]:
    if not raw.strip():
        return []

    raw_lower = raw.strip().lower()
    if raw_lower in CLEAR_VALUES:
        return []

    ids = []

    for match in re.findall(r"id=(\d+)", raw):
        ids.append(int(match))

    for match in re.findall(r"\b\d{6,}\b", raw):
        ids.append(int(match))

    return dedupe_preserving_order(ids)


def dedupe_preserving_order(items: list[int]) -> list[int]:
    result = []
    seen = set()
    for item in items:
        if item not in seen:
            result.append(item)
            seen.add(item)
    return result


def read_steam_path_from_registry() -> Path | None:
    if winreg is None:
        return None

    registry_candidates = [
        (winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam"),
        (winreg.HKEY_LOCAL_MACHINE, r"Software\WOW6432Node\Valve\Steam"),
        (winreg.HKEY_LOCAL_MACHINE, r"Software\Valve\Steam"),
    ]

    for root, subkey in registry_candidates:
        try:
            with winreg.OpenKey(root, subkey) as key:
                value, _ = winreg.QueryValueEx(key, "SteamPath")
                path = Path(value)
                if path.exists():
                    return path
        except OSError:
            continue

    return None


def parse_steam_libraries(steam_path: Path) -> list[Path]:
    libraries = []

    if steam_path.exists():
        libraries.append(steam_path)

    vdf_path = steam_path / "steamapps" / "libraryfolders.vdf"

    if not vdf_path.exists():
        return libraries

    try:
        text = vdf_path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return libraries

    for match in re.findall(r'"path"\s+"([^"]+)"', text):
        path = Path(match.replace("\\\\", "\\"))
        if path.exists() and path not in libraries:
            libraries.append(path)

    return libraries


def candidate_u3ds_paths() -> list[Path]:
    candidates = [
        Path.cwd(),
        Path(r"C:\Program Files (x86)\Steam\steamapps\common\U3DS"),
        Path(r"C:\Program Files\Steam\steamapps\common\U3DS"),
    ]

    steam_path = read_steam_path_from_registry()
    if steam_path:
        for library in parse_steam_libraries(steam_path):
            candidates.append(library / "steamapps" / "common" / "U3DS")

    unique = []
    seen = set()
    for path in candidates:
        resolved = str(path).lower()
        if resolved not in seen:
            unique.append(path)
            seen.add(resolved)

    return unique


def is_u3ds_dir(path: Path) -> bool:
    if not path.exists() or not path.is_dir():
        return False

    has_unturned_exe = (path / "Unturned.exe").exists()
    has_server_helper = (path / "ServerHelper.bat").exists()
    has_servers_or_can_create = (path / "Servers").exists() or path.exists()

    return has_unturned_exe and has_server_helper and has_servers_or_can_create


def find_first_u3ds_dir() -> Path | None:
    for path in candidate_u3ds_paths():
        if is_u3ds_dir(path):
            return path
    return None


def build_server_paths(u3ds_dir: Path, server_id: str) -> ServerPaths:
    server_dir = u3ds_dir / "Servers" / server_id
    server_config_dir = server_dir / "Server"
    return ServerPaths(
        server_dir=server_dir,
        server_config_dir=server_config_dir,
        commands_path=server_config_dir / "Commands.dat",
        workshop_path=server_dir / "WorkshopDownloadConfig.json",
    )


def list_existing_server_ids(u3ds_dir: Path) -> list[str]:
    servers_dir = u3ds_dir / "Servers"
    if not servers_dir.exists() or not servers_dir.is_dir():
        return []

    server_ids = []
    for item in servers_dir.iterdir():
        if item.is_dir():
            server_ids.append(item.name)

    return sorted(server_ids, key=lambda x: x.lower())


def backup_file(path: Path) -> Path | None:
    if not path.exists():
        return None

    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    backup_path = path.with_name(f"{path.name}.bak.{timestamp}")
    shutil.copy2(path, backup_path)
    return backup_path


def create_start_bat(u3ds_dir: Path, server_id: str, use_steam_networking: bool = True) -> Path:
    suffix = "SteamNetworking" if use_steam_networking else "DefaultNet"
    bat_name = f"Start_{server_id}_{suffix}.bat"
    bat_path = u3ds_dir / bat_name

    net_arg = "-NetTransport=SteamNetworking" if use_steam_networking else ""
    command = f'start "" "%~dp0ServerHelper.bat" {net_arg} +LanServer/{server_id}'.rstrip()

    content = f"""@echo off
cd /d "%~dp0"
echo Starting Unturned Dedicated Server...
echo Server folder ID: {server_id}
{command}
"""

    bat_path.write_text(content, encoding="utf-8")
    return bat_path


def run_start_bat(start_bat: Path) -> None:
    os.startfile(str(start_bat))


def parse_commands_dat(path: Path) -> ExistingCommands:
    result = ExistingCommands()

    if not path.exists():
        return result

    try:
        text = path.read_text(encoding="utf-8-sig", errors="ignore")
    except OSError:
        return result

    for raw_line in text.splitlines():
        line = raw_line.strip()

        if not line:
            result.other_lines.append(raw_line)
            continue

        if line.startswith("#") or line.startswith("//") or line.startswith(";"):
            result.other_lines.append(raw_line)
            continue

        parts = line.split(maxsplit=1)
        key_lower = parts[0].lower()
        value = parts[1].strip() if len(parts) > 1 else ""

        if key_lower == "mode":
            # Older configurations used Mode; current U3DS documentation uses Difficulty.
            result.values["difficulty"] = value
        elif key_lower in KNOWN_VALUE_COMMANDS:
            result.values[key_lower] = value
        elif key_lower in KNOWN_FLAG_COMMANDS:
            result.flags.add(key_lower)
        else:
            result.other_lines.append(raw_line)

    return result


def read_workshop_config(path: Path) -> list[int]:
    if not path.exists():
        return []

    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, json.JSONDecodeError):
        return []

    raw_ids = data.get("File_IDs", [])
    ids = []

    if isinstance(raw_ids, list):
        for item in raw_ids:
            try:
                ids.append(int(item))
            except (TypeError, ValueError):
                continue

    return dedupe_preserving_order(ids)


def build_commands_dat(config: ServerConfig) -> str:
    lines = [
        f"Name {config.server_name}",
        f"Map {config.map_name}",
        f"MaxPlayers {config.max_players}",
        f"Perspective {config.perspective}",
    ]

    optional_values = [
        ("Difficulty", config.difficulty_mode),
        ("Port", config.port),
        ("Welcome", config.welcome),
        ("MaxPing", config.max_ping),
        ("Password", config.password),
        ("Owner", config.owner_steam_id),
        ("GSLT", config.gslt),
    ]

    for key, value in optional_values:
        if value:
            lines.append(f"{key} {value}")

    if config.enable_cheats:
        lines.append("Cheats")

    if config.game_mode == "PvE":
        lines.append("PvE")

    if config.preserved_lines:
        cleaned_preserved = [line for line in config.preserved_lines if line.strip()]
        if cleaned_preserved:
            lines.append("")
            lines.append("# Preserved custom/unknown commands from previous Commands.dat")
            lines.append("# The helper did not recognize these old lines, so they were kept here.")
            lines.extend(cleaned_preserved)

    return "\n".join(lines) + "\n"


def build_workshop_config(file_ids: list[int]) -> dict:
    return {
        "File_IDs": file_ids,
        "Ignore_Children_File_IDs": [],
        "Query_Cache_Max_Age_Seconds": 600,
        "Max_Query_Retries": 2,
        "Use_Cached_Downloads": True,
        "Should_Monitor_Updates": True,
        "Shutdown_Update_Detected_Timer": 600,
        "Shutdown_Update_Detected_Message": "Workshop file update detected, shutdown in: {0}",
        "Shutdown_Kick_Message": "Shutdown for Workshop file update.",
    }


def write_server_config(
    paths: ServerPaths,
    commands_text: str,
    workshop_config: dict,
) -> list[Path]:
    paths.server_config_dir.mkdir(parents=True, exist_ok=True)
    paths.server_dir.mkdir(parents=True, exist_ok=True)

    backups = []
    for path in [paths.commands_path, paths.workshop_path]:
        backup_path = backup_file(path)
        if backup_path is not None:
            backups.append(backup_path)

    paths.commands_path.write_text(commands_text, encoding="utf-8")
    paths.workshop_path.write_text(
        json.dumps(workshop_config, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    return backups
