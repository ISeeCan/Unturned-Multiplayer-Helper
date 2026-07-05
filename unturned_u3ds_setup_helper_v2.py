import json
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

try:
    import winreg
except ImportError:
    winreg = None


# =========================
# Unturned U3DS Lazy Setup
# 小圈子朋友联机懒人配置脚本
# =========================

# 对于加州2 物品包 3711646503
# 地图 3707778928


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
}

KNOWN_FLAG_COMMANDS = {
    "cheats": "Cheats",
    "pve": "PvE",
}


class ExistingCommands:
    def __init__(self) -> None:
        self.values: dict[str, str] = {}
        self.flags: set[str] = set()
        self.other_lines: list[str] = []


def bilingual(title_cn: str, title_en: str) -> str:
    return f"{title_cn}\n{title_en}"


def print_section(title_cn: str, title_en: str) -> None:
    print()
    print("=" * 72)
    print(title_cn)
    print(title_en)
    print("=" * 72)


def ask(
    prompt_cn: str,
    prompt_en: str,
    default: str | None = None,
    allow_empty: bool = True,
) -> str:
    if default is not None:
        full_prompt = f"{prompt_cn} / {prompt_en} [默认 Default: {default}]: "
    else:
        full_prompt = f"{prompt_cn} / {prompt_en}: "

    while True:
        value = input(full_prompt).strip()
        if not value and default is not None:
            return default
        if value or allow_empty:
            return value
        print("不能为空，请重新输入。 / This field cannot be empty. Please try again.")


def ask_value(
    prompt_cn: str,
    prompt_en: str,
    default: str,
    allow_clear: bool = False,
) -> str:
    """
    配置字段专用输入：
    - 直接回车：保留默认值
    - 输入 !clear：清空该字段，例如去掉 Password / Owner
    """
    if allow_clear:
        print("提示：直接回车保留当前/默认值；输入 !clear 可清空该项。")
        print("Tip: Press Enter to keep current/default value; type !clear to clear this field.")

    while True:
        value = input(f"{prompt_cn} / {prompt_en} [默认 Default: {default}]: ").strip()

        if not value:
            return default

        if allow_clear and value.lower() in {"!clear", "clear", "none", "无", "空"}:
            return ""

        return value


def ask_yes_no(prompt_cn: str, prompt_en: str, default: bool = False) -> bool:
    default_text = "Y/n" if default else "y/N"

    while True:
        value = input(f"{prompt_cn} / {prompt_en} [{default_text}]: ").strip().lower()

        if not value:
            return default

        if value in {"y", "yes", "是", "对", "好", "1"}:
            return True

        if value in {"n", "no", "否", "不", "0"}:
            return False

        print("请输入 y 或 n。 / Please enter y or n.")


def ask_int(prompt_cn: str, prompt_en: str, default: int, min_value: int, max_value: int) -> int:
    while True:
        value = ask(prompt_cn, prompt_en, str(default))

        try:
            number = int(value)
        except ValueError:
            print("请输入整数。 / Please enter an integer.")
            continue

        if min_value <= number <= max_value:
            return number

        print(
            f"请输入 {min_value} 到 {max_value} 之间的数字。 / "
            f"Please enter a number between {min_value} and {max_value}."
        )


def sanitize_server_id(server_id: str) -> str:
    server_id = server_id.strip()

    if not server_id:
        return "Default"

    # ServerID 尽量只用英文、数字、下划线、短横线，避免路径和启动参数出问题。
    cleaned = re.sub(r"[^A-Za-z0-9_-]", "_", server_id)

    if not cleaned:
        return "Default"

    return cleaned


def extract_workshop_ids(raw: str) -> list[int]:
    """
    支持输入：
    1753134636
    1753134636, 1753131903
    https://steamcommunity.com/sharedfiles/filedetails/?id=1753134636
    """
    if not raw.strip():
        return []

    raw_lower = raw.strip().lower()
    if raw_lower in {"!clear", "clear", "none", "无", "空"}:
        return []

    ids = []

    # 先抓 id=xxxx
    for match in re.findall(r"id=(\d+)", raw):
        ids.append(int(match))

    # 再抓独立长数字
    for match in re.findall(r"\b\d{6,}\b", raw):
        ids.append(int(match))

    # 去重，保持顺序
    result = []
    seen = set()
    for item in ids:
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
    """
    简单解析 Steam libraryfolders.vdf。
    不依赖第三方库，只抓 path 字段。
    """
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
    candidates = []

    current = Path.cwd()
    candidates.append(current)

    common_paths = [
        Path(r"C:\Program Files (x86)\Steam\steamapps\common\U3DS"),
        Path(r"C:\Program Files\Steam\steamapps\common\U3DS"),
    ]

    for p in common_paths:
        candidates.append(p)

    steam_path = read_steam_path_from_registry()
    if steam_path:
        for library in parse_steam_libraries(steam_path):
            candidates.append(library / "steamapps" / "common" / "U3DS")

    # 去重
    unique = []
    seen = set()
    for p in candidates:
        resolved = str(p).lower()
        if resolved not in seen:
            unique.append(p)
            seen.add(resolved)

    return unique


def is_u3ds_dir(path: Path) -> bool:
    if not path.exists() or not path.is_dir():
        return False

    has_unturned_exe = (path / "Unturned.exe").exists()
    has_server_helper = (path / "ServerHelper.bat").exists()
    has_servers_or_can_create = (path / "Servers").exists() or path.exists()

    return has_unturned_exe and has_server_helper and has_servers_or_can_create


def find_u3ds_dir() -> Path:
    print()
    print("正在查找 U3DS 目录... / Searching for U3DS directory...")

    for p in candidate_u3ds_paths():
        if is_u3ds_dir(p):
            print(f"已找到 U3DS：{p}")
            print(f"Found U3DS: {p}")
            return p

    print()
    print("没有自动找到 U3DS。 / Could not auto-detect U3DS.")
    print("请手动输入 U3DS 文件夹路径，例如：")
    print(r"Please enter U3DS folder path, for example:")
    print(r"C:\Program Files (x86)\Steam\steamapps\common\U3DS")

    while True:
        raw = input("U3DS 路径 / U3DS path: ").strip().strip('"')
        path = Path(raw)

        if is_u3ds_dir(path):
            return path

        print("这个目录看起来不是 U3DS，请确认里面有 Unturned.exe 和 ServerHelper.bat。")
        print("This folder does not look like U3DS. Please check Unturned.exe and ServerHelper.bat.")


def backup_file(path: Path) -> None:
    if not path.exists():
        return

    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    backup_path = path.with_name(f"{path.name}.bak.{timestamp}")
    shutil.copy2(path, backup_path)
    print(f"已备份 / Backed up: {backup_path}")


def create_start_bat(u3ds_dir: Path, server_id: str, use_steam_networking: bool = True) -> Path:
    """
    统一使用 ServerHelper.bat 启动，显式指定 +LanServer/<ServerID>。
    这样 Default 和自定义 ServerID 的逻辑一致，也更适合脚本管理。
    """
    suffix = "SteamNetworking" if use_steam_networking else "DefaultNet"
    bat_name = f"Start_{server_id}_{suffix}.bat"
    bat_path = u3ds_dir / bat_name

    net_arg = "-NetTransport=SteamNetworking" if use_steam_networking else ""
    command = f'start "" "%~dp0ServerHelper.bat" {net_arg} +LanServer/{server_id}'.rstrip()

    content = f"""@echo off
cd /d "%~dp0"
echo Starting Unturned Dedicated Server...
echo 正在启动 Unturned Dedicated Server...
echo Server folder ID: {server_id}
echo 服务器文件夹名：{server_id}
{command}
"""

    bat_path.write_text(content, encoding="utf-8")
    return bat_path


def run_first_time_setup(start_bat: Path) -> None:
    print()
    print("即将启动 U3DS，让它生成默认服务器目录。")
    print("U3DS will be launched once to generate default server folders.")
    print()
    print("看到 Loading level: 100% 后，在服务器窗口输入：")
    print("When you see Loading level: 100%, type this in the server window:")
    print()
    print("    Shutdown")
    print()
    print("服务器关闭后，回到这个窗口按 Enter 继续。")
    print("After the server closes, return here and press Enter to continue.")
    print()

    try:
        os.startfile(str(start_bat))
    except OSError as e:
        print(f"启动失败 / Failed to start: {e}")
        print(f"你可以手动双击这个文件 / You can double-click this file manually:")
        print(start_bat)

    input("完成第一次启动并关闭服务器后，按 Enter 继续 / Press Enter after first launch and shutdown...")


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

        # 保留注释/无法识别行。Unturned Commands.dat 不强调注释，但用户可能自己写了。
        if line.startswith("#") or line.startswith("//") or line.startswith(";"):
            result.other_lines.append(raw_line)
            continue

        parts = line.split(maxsplit=1)
        key_lower = parts[0].lower()
        value = parts[1].strip() if len(parts) > 1 else ""

        if key_lower in KNOWN_VALUE_COMMANDS:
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

    # 去重，保持顺序
    result = []
    seen = set()
    for item in ids:
        if item not in seen:
            result.append(item)
            seen.add(item)

    return result


def print_existing_summary(commands: ExistingCommands, workshop_ids: list[int]) -> None:
    print()
    print("检测到的已有配置 / Existing configuration detected:")
    print("-" * 72)
    print(f"服务器显示名 / In-game server name: {commands.values.get('name', '(未设置 / not set)')}")
    print(f"地图名 / Map name: {commands.values.get('map', '(未设置 / not set)')}")
    print(f"最大玩家数 / Max players: {commands.values.get('maxplayers', '(未设置 / not set)')}")
    print(f"服务器密码 / Password: {commands.values.get('password', '(无 / none)')}")
    print(f"视角 / Perspective: {commands.values.get('perspective', '(未设置 / not set)')}")
    print(f"玩法 / Game mode: {'PvE' if 'pve' in commands.flags else 'PvP'}")
    print(f"Cheats: {'启用 Enabled' if 'cheats' in commands.flags else '关闭 Disabled'}")
    print(f"服主 SteamID64 / Owner: {commands.values.get('owner', '(未设置 / not set)')}")
    print(f"Workshop IDs: {', '.join(str(x) for x in workshop_ids) if workshop_ids else '(无 / none)'}")
    if commands.other_lines:
        print(f"其他未识别/自定义命令 / Other custom lines preserved: {len(commands.other_lines)}")
    print("-" * 72)


def build_commands_dat(
    server_name: str,
    map_name: str,
    max_players: int,
    password: str,
    perspective: str,
    enable_cheats: bool,
    game_mode: str,
    owner_steam_id: str,
    preserved_lines: list[str] | None = None,
) -> str:
    lines = [
        f"Name {server_name}",
        f"Map {map_name}",
        f"MaxPlayers {max_players}",
        f"Perspective {perspective}",
    ]

    if password:
        lines.append(f"Password {password}")

    if enable_cheats:
        lines.append("Cheats")

    if game_mode == "PvE":
        lines.append("PvE")

    if owner_steam_id:
        lines.append(f"Owner {owner_steam_id}")

    if preserved_lines:
        cleaned_preserved = [line for line in preserved_lines if line.strip()]
        if cleaned_preserved:
            lines.append("")
            lines.append("# Preserved custom/unknown commands from previous Commands.dat")
            lines.append("# 以下为旧配置中未被本工具识别的自定义命令，已尽量保留")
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


def choose_perspective(default: str = "Both") -> str:
    print()
    print("视角 Perspective：决定玩家能用第一人称、第三人称，还是都可以。")
    print("Perspective controls whether players can use first-person, third-person, or both.")
    print("1. Both  一三人称都允许 / First-person and third-person")
    print("2. First 只允许第一人称 / First-person only")
    print("3. Third 只允许第三人称 / Third-person only")

    default_map = {
        "both": "1",
        "first": "2",
        "third": "3",
    }
    default_choice = default_map.get(default.strip().lower(), "1")
    choice = ask("请选择视角", "Choose perspective", default_choice)

    mapping = {
        "1": "Both",
        "2": "First",
        "3": "Third",
        "both": "Both",
        "first": "First",
        "third": "Third",
    }

    return mapping.get(choice.strip().lower(), mapping.get(default_choice, "Both"))


def choose_game_mode(default_pve: bool = False) -> str:
    print()
    print("玩法模式 Game mode：")
    print("1. PvP：玩家之间可以互相伤害，默认生存服常用。")
    print("   PvP: players can damage each other. Common default survival mode.")
    print("2. PvE：玩家之间不能互相伤害，更适合朋友养老/合作探索。")
    print("   PvE: players cannot damage each other. Better for co-op/private casual play.")

    default_choice = "2" if default_pve else "1"
    choice = ask("请选择 PvP 还是 PvE", "Choose PvP or PvE", default_choice)

    mapping = {
        "1": "PvP",
        "2": "PvE",
        "pvp": "PvP",
        "pve": "PvE",
    }

    return mapping.get(choice.strip().lower(), "PvE" if default_pve else "PvP")


def ask_workshop_ids(existing_ids: list[int]) -> list[int]:
    print()
    print("Workshop ID：Steam 创意工坊页面链接里的数字 id，不是地图名。")
    print("Workshop ID is the numeric id in the Steam Workshop URL, not the map name.")
    print("例如 / Example:")
    print("  https://steamcommunity.com/sharedfiles/filedetails/?id=3707778928")
    print("  Workshop ID = 3707778928")
    print("可以粘贴多个 ID 或多个链接；直接回车保留已有列表；输入 !clear 清空。")
    print("Paste multiple IDs or URLs; press Enter to keep existing list; type !clear to clear.")

    default_text = ", ".join(str(x) for x in existing_ids)
    raw = ask(
        "Workshop ID 列表",
        "Workshop ID list",
        default_text,
        allow_empty=True,
    )

    if raw.strip().lower() in {"!clear", "clear", "none", "无", "空"}:
        return []

    return extract_workshop_ids(raw)


def list_existing_server_ids(u3ds_dir: Path) -> list[str]:
    servers_dir = u3ds_dir / "Servers"
    if not servers_dir.exists() or not servers_dir.is_dir():
        return []

    server_ids = []
    for item in servers_dir.iterdir():
        if item.is_dir():
            server_ids.append(item.name)

    return sorted(server_ids, key=lambda x: x.lower())


def ask_server_id(u3ds_dir: Path) -> str:
    print_section("选择服务器文件夹名", "Choose server folder ID")
    print("这里问的不是游戏里显示的服务器名字。")
    print("This is NOT the in-game server display name.")
    print()
    print("服务器文件夹名 / Server folder ID：")
    print("  用途：决定配置和存档放在哪个文件夹，例如 U3DS\\Servers\\WithLHR")
    print("  Purpose: decides where config/save files are stored, e.g. U3DS\\Servers\\WithLHR")
    print("  建议：只用英文、数字、下划线、短横线，不要中文和空格。")
    print("  Recommendation: use letters, numbers, underscore, or hyphen. Avoid spaces/Chinese.")
    print()
    print("游戏内服务器名称 / In-game server name：")
    print("  稍后会再问。它是玩家看到的名字，可以有空格和中文。")
    print("  Asked later. It is what players see, and can contain spaces/Chinese.")

    existing_ids = list_existing_server_ids(u3ds_dir)
    if existing_ids:
        print()
        print("检测到已有服务器实例 / Existing server instances:")
        for idx, name in enumerate(existing_ids, start=1):
            print(f"  {idx}. {name}")
        print("你可以输入序号选择已有配置，也可以直接输入新的文件夹名。")
        print("Enter a number to choose existing config, or type a new folder ID.")

        raw = ask("服务器文件夹名或序号", "Server folder ID or number", existing_ids[0])
        if raw.isdigit():
            idx = int(raw)
            if 1 <= idx <= len(existing_ids):
                return sanitize_server_id(existing_ids[idx - 1])
        return sanitize_server_id(raw)

    return sanitize_server_id(ask("服务器文件夹名", "Server folder ID", "Default"))


def main() -> None:
    print("=" * 72)
    print("Unturned U3DS 小圈子开服配置助手")
    print("Unturned U3DS Private Server Setup Helper")
    print("=" * 72)

    u3ds_dir = find_u3ds_dir()
    server_id = ask_server_id(u3ds_dir)

    use_steam_networking = ask_yes_no(
        "是否添加兼容参数 -NetTransport=SteamNetworking？推荐保留开启。",
        "Add compatibility option -NetTransport=SteamNetworking? Recommended to keep enabled.",
        default=True,
    )

    start_bat = create_start_bat(u3ds_dir, server_id, use_steam_networking)

    print()
    print(f"已生成启动脚本 / Start script created:")
    print(start_bat)

    server_dir = u3ds_dir / "Servers" / server_id
    server_config_dir = server_dir / "Server"
    commands_path = server_config_dir / "Commands.dat"
    workshop_path = server_dir / "WorkshopDownloadConfig.json"

    first_run_default = not server_dir.exists()
    first_run = ask_yes_no(
        "这是这个服务器文件夹第一次运行吗？如果是，建议先启动一次生成目录。",
        "Is this the first run for this server folder? If yes, launch once to generate folders.",
        default=first_run_default,
    )

    if first_run:
        run_first_time_setup(start_bat)

    server_config_dir.mkdir(parents=True, exist_ok=True)

    existing_commands = parse_commands_dat(commands_path)
    existing_workshop_ids = read_workshop_config(workshop_path)

    if commands_path.exists() or workshop_path.exists():
        print_existing_summary(existing_commands, existing_workshop_ids)
    else:
        print()
        print("未检测到已有 Commands.dat 或 WorkshopDownloadConfig.json，将使用默认值创建新配置。")
        print("No existing Commands.dat or WorkshopDownloadConfig.json detected. New config will be created.")

    print_section("开始填写服务器配置", "Server configuration")
    print("说明：每一项都可以直接回车保留当前值/默认值。")
    print("Note: press Enter to keep current/default value for each field.")

    default_server_name = existing_commands.values.get("name", "GoodBro Server")
    default_map_name = existing_commands.values.get("map", "PEI")
    default_max_players_text = existing_commands.values.get("maxplayers", "8")
    default_password = existing_commands.values.get("password", "123456")
    default_perspective = existing_commands.values.get("perspective", "Both")
    default_owner = existing_commands.values.get("owner", "")
    default_cheats = "cheats" in existing_commands.flags if commands_path.exists() else True
    default_pve = "pve" in existing_commands.flags

    print()
    print("服务器显示名：玩家在游戏里看到的服务器名字，不影响文件夹名。")
    print("Server display name: the name players see in game. It does not affect folder paths.")
    server_name = ask_value("服务器显示名", "Server display name", default_server_name)

    print()
    print("地图名：Commands.dat 里的 Map 值，不是 Workshop ID。")
    print("Map name: the Map value in Commands.dat, not the Workshop ID.")
    print("例如 California 2 的地图名通常是 California2，而不是 3707778928。")
    print("For example, California 2 usually uses map name California2, not 3707778928.")
    map_name = ask_value("地图名", "Map name", default_map_name)

    try:
        default_max_players = int(default_max_players_text)
    except ValueError:
        default_max_players = 8
    max_players = ask_int("最大玩家数", "Max players", default=default_max_players, min_value=1, max_value=64)

    print()
    print("服务器密码：朋友进服时需要输入。想取消密码，输入 !clear。")
    print("Server password: required when friends join. Type !clear to remove password.")
    password = ask_value("服务器密码", "Server password", default_password, allow_clear=True)

    perspective = choose_perspective(default_perspective)

    game_mode = choose_game_mode(default_pve)

    enable_cheats = ask_yes_no(
        "是否启用 Cheats？启用后管理员可以使用部分管理/刷物品命令。",
        "Enable Cheats? Allows admins to use some admin/spawn commands.",
        default=default_cheats,
    )

    print()
    print("服主 SteamID64：把某个玩家设为 Owner/管理员。留空则不设置；输入 !clear 可清空。")
    print("Owner SteamID64: grants Owner/admin to a player. Leave empty to skip; type !clear to clear.")
    owner_steam_id = ask_value(
        "服主 SteamID64",
        "Owner SteamID64",
        default_owner,
        allow_clear=True,
    )

    workshop_ids = ask_workshop_ids(existing_workshop_ids)

    if map_name not in OFFICIAL_MAPS and not workshop_ids:
        print()
        print("警告：你填写的地图不像官方地图，但没有填写 Workshop ID。")
        print("Warning: This map does not look like an official map, but no Workshop ID was provided.")
        print("如果启动后提示 Map not found，通常就是这里的问题。")
        print("If the server says Map not found, this is usually the reason.")

    preserve_unknown = True
    if existing_commands.other_lines:
        preserve_unknown = ask_yes_no(
            "检测到旧配置里有本工具不认识的自定义命令，是否保留？",
            "Unknown/custom commands were found in old config. Preserve them?",
            default=True,
        )

    commands_text = build_commands_dat(
        server_name=server_name,
        map_name=map_name,
        max_players=max_players,
        password=password,
        perspective=perspective,
        enable_cheats=enable_cheats,
        game_mode=game_mode,
        owner_steam_id=owner_steam_id,
        preserved_lines=existing_commands.other_lines if preserve_unknown else None,
    )

    workshop_config = build_workshop_config(workshop_ids)

    print_section("即将写入配置", "Ready to write configuration")
    print(f"U3DS: {u3ds_dir}")
    print(f"服务器文件夹名 / Server folder ID: {server_id}")
    print(f"游戏内服务器名 / In-game server name: {server_name}")
    print(f"Commands.dat: {commands_path}")
    print(f"WorkshopDownloadConfig.json: {workshop_path}")
    print(f"Start bat: {start_bat}")
    print()
    print("Commands.dat 内容预览 / Preview:")
    print("-" * 72)
    print(commands_text)
    print("-" * 72)
    print("Workshop IDs:", workshop_ids if workshop_ids else "None / 无")

    confirm = ask_yes_no("确认写入这些配置吗？", "Write these settings now?", default=True)
    if not confirm:
        print("已取消。 / Cancelled.")
        return

    backup_file(commands_path)
    backup_file(workshop_path)

    commands_path.write_text(commands_text, encoding="utf-8")

    workshop_path.write_text(
        json.dumps(workshop_config, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )

    print_section("配置完成", "Setup complete")
    print("下一步 / Next steps:")
    print()
    print(f"1. 双击启动脚本 / Double-click the start script:")
    print(f"   {start_bat}")
    print()
    print("2. 等待服务器窗口出现 / Wait for:")
    print("   Loading level: 100%")
    print()
    print("3. 如果要复制 Server Code，在服务器窗口输入 / To copy Server Code, type:")
    print("   CopyServerCode")
    print()
    print("4. 发给朋友，让他们在 Connect Directly 里输入 Server Code。")
    print("   Send it to friends and ask them to enter it in Connect Directly.")
    print()
    print("5. 关闭服务器时不要直接叉窗口，输入 / To close safely, type:")
    print("   Shutdown")
    print()

    input("按 Enter 退出 / Press Enter to exit...")


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print()
        print("用户取消。 / Cancelled by user.")
        sys.exit(1)
