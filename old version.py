# Do NOT run this!
# This is a legacy version of the script, kept for reference.

# 你不应该运行这个过期脚本，你应该跑最新的版本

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


def bilingual(title_cn: str, title_en: str) -> str:
    return f"{title_cn}\n{title_en}"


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
    Default 模式：直接启动 Unturned.exe，使用 U3DS 默认服务器实例。
    自定义 ServerID：调用 ServerHelper.bat +LanServer/<ServerID>。
    """
    suffix = "SteamNetworking" if use_steam_networking else "DefaultNet"
    bat_name = f"Start_{server_id}_{suffix}.bat"
    bat_path = u3ds_dir / bat_name

    net_arg = "-NetTransport=SteamNetworking" if use_steam_networking else ""

    if server_id.lower() == "default":
        command = f'start "" "%~dp0Unturned.exe" {net_arg}'.rstrip()
    else:
        # 小圈子默认 LanServer。需要 InternetServer 时以后再扩展。
        command = f'start "" "%~dp0ServerHelper.bat" {net_arg} +LanServer/{server_id}'.rstrip()

    content = f"""@echo off
cd /d "%~dp0"
echo Starting Unturned Dedicated Server...
echo 正在启动 Unturned Dedicated Server...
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


def build_commands_dat(
    server_name: str,
    map_name: str,
    max_players: int,
    password: str,
    perspective: str,
    enable_cheats: bool,
    enable_pve: bool,
    owner_steam_id: str,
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

    if enable_pve:
        lines.append("PvE")

    if owner_steam_id:
        lines.append(f"Owner {owner_steam_id}")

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


def choose_perspective() -> str:
    print()
    print("视角 Perspective:")
    print("1. Both  一三人称都允许 / First-person and third-person")
    print("2. First 只允许第一人称 / First-person only")
    print("3. Third 只允许第三人称 / Third-person only")

    choice = ask("请选择视角", "Choose perspective", "1")

    mapping = {
        "1": "Both",
        "2": "First",
        "3": "Third",
        "both": "Both",
        "first": "First",
        "third": "Third",
    }

    return mapping.get(choice.strip().lower(), "Both")


def main() -> None:
    print("=" * 70)
    print("Unturned U3DS 小圈子开服配置助手")
    print("Unturned U3DS Private Server Setup Helper")
    print("=" * 70)

    u3ds_dir = find_u3ds_dir()

    print()
    print("服务器实例 ID / Server ID")
    print("默认用 Default，适合 Steam/U3DS 简单启动方式。")
    print("Use Default for the simple Steam/U3DS launch style.")
    print("如果想单独建一个服务器实例，可以输入 GoodBro / Friends 等英文名。")
    print("For a separate instance, enter a name like GoodBro or Friends.")

    server_id_raw = ask("服务器实例 ID", "Server ID", "Default")
    server_id = sanitize_server_id(server_id_raw)

    if server_id != server_id_raw.strip():
        print(f"Server ID 已清理为 / Server ID sanitized to: {server_id}")

    use_steam_networking = ask_yes_no(
        "是否添加兼容参数 -NetTransport=SteamNetworking？",
        "Add compatibility option -NetTransport=SteamNetworking?",
        default=True,
    )

    start_bat = create_start_bat(u3ds_dir, server_id, use_steam_networking)

    print()
    print(f"已生成启动脚本 / Start script created:")
    print(start_bat)

    first_run = ask_yes_no(
        "这是这个服务器实例第一次运行吗？如果是，建议先启动一次生成目录。",
        "Is this the first run for this server instance? If yes, launch once to generate folders.",
        default=False,
    )

    if first_run:
        run_first_time_setup(start_bat)

    server_dir = u3ds_dir / "Servers" / server_id
    server_config_dir = server_dir / "Server"

    server_config_dir.mkdir(parents=True, exist_ok=True)

    commands_path = server_config_dir / "Commands.dat"
    workshop_path = server_dir / "WorkshopDownloadConfig.json"

    print()
    print("=" * 70)
    print("开始填写服务器配置 / Server configuration")
    print("=" * 70)

    server_name = ask("服务器显示名", "Server display name", "GoodBro Server")
    map_name = ask("地图名，注意这里不是 Workshop ID", "Map name, not Workshop ID", "PEI")
    max_players = ask_int("最大玩家数", "Max players", default=8, min_value=1, max_value=64)
    password = ask("服务器密码，留空表示无密码", "Server password, leave empty for no password", "123456")
    perspective = choose_perspective()

    enable_cheats = ask_yes_no("是否启用 Cheats？", "Enable Cheats?", default=True)
    enable_pve = ask_yes_no("是否启用 PvE？", "Enable PvE?", default=False)

    owner_steam_id = ask(
        "服主 SteamID64，留空则不设置 Owner",
        "Owner SteamID64, leave empty to skip Owner",
        default="",
        allow_empty=True,
    )

    raw_ids = ask(
        "Workshop ID 列表，可粘贴多个 ID 或链接，留空表示不用创意工坊",
        "Workshop ID list, paste IDs or URLs, leave empty for no Workshop",
        default="",
        allow_empty=True,
    )

    workshop_ids = extract_workshop_ids(raw_ids)

    if map_name not in OFFICIAL_MAPS and not workshop_ids:
        print()
        print("警告：你填写的地图不像官方地图，但没有填写 Workshop ID。")
        print("Warning: This map does not look like an official map, but no Workshop ID was provided.")
        print("如果启动后提示 Map not found，通常就是这里的问题。")
        print("If the server says Map not found, this is usually the reason.")

    commands_text = build_commands_dat(
        server_name=server_name,
        map_name=map_name,
        max_players=max_players,
        password=password,
        perspective=perspective,
        enable_cheats=enable_cheats,
        enable_pve=enable_pve,
        owner_steam_id=owner_steam_id,
    )

    workshop_config = build_workshop_config(workshop_ids)

    print()
    print("=" * 70)
    print("即将写入配置 / Ready to write configuration")
    print("=" * 70)
    print()
    print(f"U3DS: {u3ds_dir}")
    print(f"Server ID: {server_id}")
    print(f"Commands.dat: {commands_path}")
    print(f"WorkshopDownloadConfig.json: {workshop_path}")
    print(f"Start bat: {start_bat}")
    print()
    print("Commands.dat 内容预览 / Preview:")
    print("-" * 40)
    print(commands_text)
    print("-" * 40)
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

    print()
    print("=" * 70)
    print("配置完成 / Setup complete")
    print("=" * 70)
    print()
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