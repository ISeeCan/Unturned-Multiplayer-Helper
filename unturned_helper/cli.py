from getpass import getpass
from pathlib import Path

from .core import (
    CLEAR_VALUES,
    OFFICIAL_MAPS,
    ServerConfig,
    build_commands_dat,
    build_server_paths,
    build_workshop_config,
    create_start_bat,
    extract_workshop_ids,
    find_first_u3ds_dir,
    is_u3ds_dir,
    list_existing_server_ids,
    parse_commands_dat,
    read_workshop_config,
    run_start_bat,
    sanitize_server_id,
    write_server_config,
)
from .i18n import DEFAULT_LANGUAGE, Translator


def choose_language() -> Translator:
    print("=" * 72)
    print("Unturned U3DS Setup Helper")
    print("=" * 72)
    print("1. 中文")
    print("2. English")
    raw = input("请选择语言 / Choose language [1]: ").strip()

    if raw in {"2", "en", "en_us", "english"}:
        return Translator("en_US")

    return Translator(DEFAULT_LANGUAGE)


def print_section(tr: Translator, key: str) -> None:
    print()
    print("=" * 72)
    print(tr.t(key))
    print("=" * 72)


def ask(
    tr: Translator,
    prompt_key: str,
    default: str | None = None,
    allow_empty: bool = True,
) -> str:
    prompt = tr.t(prompt_key)
    if default is not None:
        full_prompt = tr.t("prompt_with_default", prompt=prompt, default=default)
    else:
        full_prompt = tr.t("prompt_plain", prompt=prompt)

    while True:
        value = input(full_prompt).strip()
        if not value and default is not None:
            return default
        if value or allow_empty:
            return value
        print(tr.t("error_required"))


def ask_value(
    tr: Translator,
    prompt_key: str,
    default: str = "",
    allow_clear: bool = False,
) -> str:
    if allow_clear:
        print(tr.t("tip_keep_or_clear"))

    while True:
        value = input(tr.t("prompt_with_default", prompt=tr.t(prompt_key), default=default)).strip()

        if not value:
            return default

        if allow_clear and value.lower() in CLEAR_VALUES:
            return ""

        return value


def ask_optional_value(
    tr: Translator,
    prompt_key: str,
    default: str = "",
    allow_clear: bool = True,
) -> str:
    if default:
        return ask_value(tr, prompt_key, default, allow_clear=allow_clear)

    value = input(tr.t("prompt_optional", prompt=tr.t(prompt_key))).strip()
    if allow_clear and value.lower() in CLEAR_VALUES:
        return ""
    return value


def ask_optional_secret(
    tr: Translator,
    prompt_key: str,
    default: str = "",
) -> str:
    if default:
        print(tr.t("secret_value_is_set"))

    value = getpass(tr.t("prompt_optional", prompt=tr.t(prompt_key))).strip()
    if not value:
        return default
    if value.lower() in CLEAR_VALUES:
        return ""
    return value


def ask_yes_no(tr: Translator, prompt_key: str, default: bool = False) -> bool:
    default_text = "Y/n" if default else "y/N"

    while True:
        value = input(tr.t("prompt_yes_no", prompt=tr.t(prompt_key), default=default_text)).strip().lower()

        if not value:
            return default

        if value in {"y", "yes", "是", "对", "好", "1"}:
            return True

        if value in {"n", "no", "否", "不", "0"}:
            return False

        print(tr.t("error_yes_no"))


def ask_int(
    tr: Translator,
    prompt_key: str,
    default: int,
    min_value: int,
    max_value: int,
) -> int:
    while True:
        value = ask(tr, prompt_key, str(default))

        try:
            number = int(value)
        except ValueError:
            print(tr.t("error_integer"))
            continue

        if min_value <= number <= max_value:
            return number

        print(tr.t("error_integer_range", min=min_value, max=max_value))


def ask_optional_int(
    tr: Translator,
    prompt_key: str,
    default: str,
    min_value: int,
    max_value: int,
) -> str:
    while True:
        value = ask_optional_value(tr, prompt_key, default)

        if not value:
            return ""

        try:
            number = int(value)
        except ValueError:
            print(tr.t("error_integer"))
            continue

        if min_value <= number <= max_value:
            return str(number)

        print(tr.t("error_integer_range", min=min_value, max=max_value))


def find_u3ds_dir(tr: Translator) -> Path:
    print()
    print(tr.t("searching_u3ds"))

    detected = find_first_u3ds_dir()
    if detected is not None:
        print(tr.t("found_u3ds", path=detected))
        return detected

    print()
    print(tr.t("u3ds_not_found"))
    print(r"C:\Program Files (x86)\Steam\steamapps\common\U3DS")

    while True:
        raw = input(tr.t("prompt_plain", prompt=tr.t("u3ds_path"))).strip().strip('"')
        path = Path(raw)

        if is_u3ds_dir(path):
            return path

        print(tr.t("error_invalid_u3ds"))


def ask_server_id(tr: Translator, u3ds_dir: Path) -> str:
    print_section(tr, "section_server_id")
    print(tr.t("server_id_help"))

    existing_ids = list_existing_server_ids(u3ds_dir)
    if existing_ids:
        print()
        print(tr.t("existing_servers"))
        for idx, name in enumerate(existing_ids, start=1):
            print(f"  {idx}. {name}")
        print(tr.t("server_id_choice_help"))

        raw = ask(tr, "server_id_or_number", existing_ids[0])
        if raw.isdigit():
            idx = int(raw)
            if 1 <= idx <= len(existing_ids):
                return sanitize_server_id(existing_ids[idx - 1])
        return sanitize_server_id(raw)

    return sanitize_server_id(ask(tr, "server_id", "Default"))


def choose_perspective(tr: Translator, default: str = "Both") -> str:
    print()
    print(tr.t("perspective_help"))
    print("1. Both")
    print("2. First")
    print("3. Third")
    print("4. Vehicle")

    default_map = {
        "both": "1",
        "first": "2",
        "third": "3",
        "vehicle": "4",
    }
    default_choice = default_map.get(default.strip().lower(), "1")
    choice = ask(tr, "choose_perspective", default_choice)

    mapping = {
        "1": "Both",
        "2": "First",
        "3": "Third",
        "4": "Vehicle",
        "both": "Both",
        "first": "First",
        "third": "Third",
        "vehicle": "Vehicle",
    }

    return mapping.get(choice.strip().lower(), mapping.get(default_choice, "Both"))


def choose_game_mode(tr: Translator, default_pve: bool = False) -> str:
    print()
    print(tr.t("game_mode_help"))
    print("1. PvP")
    print("2. PvE")

    default_choice = "2" if default_pve else "1"
    choice = ask(tr, "choose_game_mode", default_choice)

    mapping = {
        "1": "PvP",
        "2": "PvE",
        "pvp": "PvP",
        "pve": "PvE",
    }

    return mapping.get(choice.strip().lower(), "PvE" if default_pve else "PvP")


def choose_difficulty(tr: Translator, default: str = "") -> str:
    print()
    print(tr.t("difficulty_help"))
    print(tr.t("optional_blank_keeps_game_default"))
    print("1. Easy")
    print("2. Normal")
    print("3. Hard")

    default_map = {
        "easy": "1",
        "normal": "2",
        "hard": "3",
    }
    default_choice = default_map.get(default.strip().lower(), default)
    choice = ask_optional_value(tr, "choose_difficulty", default_choice)

    mapping = {
        "1": "Easy",
        "2": "Normal",
        "3": "Hard",
        "easy": "Easy",
        "normal": "Normal",
        "hard": "Hard",
    }

    return mapping.get(choice.strip().lower(), "")


def ask_workshop_ids(tr: Translator, existing_ids: list[int]) -> list[int]:
    print()
    print(tr.t("workshop_help"))
    print("  https://steamcommunity.com/sharedfiles/filedetails/?id=3707778928")
    print("  Workshop ID = 3707778928")

    default_text = ", ".join(str(x) for x in existing_ids)
    raw = ask(tr, "workshop_ids", default_text, allow_empty=True)

    if raw.strip().lower() in CLEAR_VALUES:
        return []

    return extract_workshop_ids(raw)


def print_existing_summary(tr: Translator, commands, workshop_ids: list[int]) -> None:
    print()
    print(tr.t("existing_config"))
    print("-" * 72)
    print(tr.t("summary_name", value=commands.values.get("name", tr.t("not_set"))))
    print(tr.t("summary_map", value=commands.values.get("map", tr.t("not_set"))))
    print(tr.t("summary_max_players", value=commands.values.get("maxplayers", tr.t("not_set"))))
    print(tr.t("summary_password", value=commands.values.get("password", tr.t("none_value"))))
    print(tr.t("summary_perspective", value=commands.values.get("perspective", tr.t("not_set"))))
    print(
        tr.t(
            "summary_mode",
            value=commands.values.get("difficulty", tr.t("game_default")),
        )
    )
    print(tr.t("summary_port", value=commands.values.get("port", tr.t("game_default"))))
    print(tr.t("summary_welcome", value=commands.values.get("welcome", tr.t("game_default"))))
    print(tr.t("summary_max_ping", value=commands.values.get("maxping", tr.t("game_default"))))
    print(tr.t("summary_game_mode", value="PvE" if "pve" in commands.flags else "PvP"))
    print(tr.t("summary_cheats", value=tr.t("enabled") if "cheats" in commands.flags else tr.t("disabled")))
    print(tr.t("summary_owner", value=commands.values.get("owner", tr.t("not_set"))))
    print(
        tr.t(
            "summary_gslt",
            value=tr.t("set_value") if commands.values.get("gslt") else tr.t("not_set"),
        )
    )
    ids = ", ".join(str(x) for x in workshop_ids) if workshop_ids else tr.t("none_value")
    print(tr.t("summary_workshop", value=ids))
    if commands.other_lines:
        print(tr.t("summary_custom_lines", count=len(commands.other_lines)))
    print("-" * 72)


def run_first_time_setup(tr: Translator, start_bat: Path) -> None:
    print()
    print(tr.t("first_run_help"))
    print()
    print("    Shutdown")
    print()

    try:
        run_start_bat(start_bat)
    except OSError as error:
        print(tr.t("start_failed", error=error))
        print(start_bat)

    input(tr.t("press_enter_after_first_run"))


def main() -> None:
    tr = choose_language()

    print_section(tr, "app_title")

    u3ds_dir = find_u3ds_dir(tr)
    server_id = ask_server_id(tr, u3ds_dir)

    use_steam_networking = ask_yes_no(tr, "use_steam_networking", default=True)
    start_bat = create_start_bat(u3ds_dir, server_id, use_steam_networking)

    print()
    print(tr.t("start_script_created", path=start_bat))

    paths = build_server_paths(u3ds_dir, server_id)

    first_run_default = not paths.server_dir.exists()
    first_run = ask_yes_no(tr, "first_run_question", default=first_run_default)

    if first_run:
        run_first_time_setup(tr, start_bat)

    paths.server_config_dir.mkdir(parents=True, exist_ok=True)

    existing_commands = parse_commands_dat(paths.commands_path)
    existing_workshop_ids = read_workshop_config(paths.workshop_path)

    if paths.commands_path.exists() or paths.workshop_path.exists():
        print_existing_summary(tr, existing_commands, existing_workshop_ids)
    else:
        print()
        print(tr.t("no_existing_config"))

    print_section(tr, "section_server_config")
    print(tr.t("keep_default_note"))

    default_server_name = existing_commands.values.get("name", "GoodBro Server")
    default_map_name = existing_commands.values.get("map", "PEI")
    default_max_players_text = existing_commands.values.get("maxplayers", "8")
    default_password = existing_commands.values.get("password", "123456")
    default_perspective = existing_commands.values.get("perspective", "Both")
    default_owner = existing_commands.values.get("owner", "")
    default_difficulty = existing_commands.values.get("difficulty", "")
    default_port = existing_commands.values.get("port", "")
    default_welcome = existing_commands.values.get("welcome", "")
    default_max_ping = existing_commands.values.get("maxping", "")
    default_gslt = existing_commands.values.get("gslt", "")
    default_cheats = "cheats" in existing_commands.flags if paths.commands_path.exists() else True
    default_pve = "pve" in existing_commands.flags

    print()
    print(tr.t("server_name_help"))
    server_name = ask_value(tr, "server_name", default_server_name)

    print()
    print(tr.t("map_name_help"))
    map_name = ask_value(tr, "map_name", default_map_name)

    try:
        default_max_players = int(default_max_players_text)
    except ValueError:
        default_max_players = 8
    max_players = ask_int(tr, "max_players", default=default_max_players, min_value=1, max_value=64)

    print()
    print(tr.t("password_help"))
    password = ask_value(tr, "password", default_password, allow_clear=True)

    perspective = choose_perspective(tr, default_perspective)
    game_mode = choose_game_mode(tr, default_pve)

    enable_cheats = ask_yes_no(tr, "enable_cheats", default=default_cheats)

    print()
    print(tr.t("owner_help"))
    owner_steam_id = ask_value(tr, "owner", default_owner, allow_clear=True)

    print_section(tr, "section_optional_config")
    print(tr.t("optional_config_help"))
    difficulty_mode = choose_difficulty(tr, default_difficulty)
    port = ask_optional_int(tr, "port", default_port, min_value=1, max_value=65535)
    welcome = ask_optional_value(tr, "welcome", default_welcome)
    max_ping = ask_optional_int(tr, "max_ping", default_max_ping, min_value=1, max_value=9999)
    gslt = ask_optional_secret(tr, "gslt", default_gslt)

    workshop_ids = ask_workshop_ids(tr, existing_workshop_ids)

    if map_name not in OFFICIAL_MAPS and not workshop_ids:
        print()
        print(tr.t("warning_custom_map_without_workshop"))

    preserve_unknown = True
    if existing_commands.other_lines:
        preserve_unknown = ask_yes_no(tr, "preserve_unknown", default=True)

    config = ServerConfig(
        server_name=server_name,
        map_name=map_name,
        max_players=max_players,
        password=password,
        perspective=perspective,
        enable_cheats=enable_cheats,
        game_mode=game_mode,
        owner_steam_id=owner_steam_id,
        difficulty_mode=difficulty_mode,
        port=port,
        welcome=welcome,
        max_ping=max_ping,
        gslt=gslt,
        preserved_lines=existing_commands.other_lines if preserve_unknown else None,
    )
    commands_text = build_commands_dat(config)
    workshop_config = build_workshop_config(workshop_ids)

    print_section(tr, "section_ready")
    print(tr.t("preview_u3ds", path=u3ds_dir))
    print(tr.t("preview_server_id", value=server_id))
    print(tr.t("preview_server_name", value=server_name))
    print(tr.t("preview_commands_path", path=paths.commands_path))
    print(tr.t("preview_workshop_path", path=paths.workshop_path))
    print(tr.t("preview_start_bat", path=start_bat))
    print()
    print(tr.t("commands_preview"))
    print("-" * 72)
    print(commands_text)
    print("-" * 72)
    print(tr.t("workshop_preview", value=workshop_ids if workshop_ids else tr.t("none_value")))

    confirm = ask_yes_no(tr, "confirm_write", default=True)
    if not confirm:
        print(tr.t("cancelled"))
        return

    backups = write_server_config(paths, commands_text, workshop_config)

    for backup_path in backups:
        print(tr.t("backed_up", path=backup_path))

    print_section(tr, "section_complete")
    print(tr.t("next_steps", start_bat=start_bat))

    input(tr.t("press_enter_exit"))


if __name__ == "__main__":
    main()
