import json
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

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
from .i18n import DEFAULT_LANGUAGE, SUPPORTED_LANGUAGES, Translator


LANGUAGE_CODE_BY_NAME = {name: code for code, name in SUPPORTED_LANGUAGES.items()}


class SetupGui:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.tr = Translator(DEFAULT_LANGUAGE)
        self.translated_widgets: list[tuple[tk.Widget, str]] = []
        self.loaded_other_lines: list[str] = []
        self.loaded_server_key: tuple[str, str] | None = None

        self.language_var = tk.StringVar(value=SUPPORTED_LANGUAGES[DEFAULT_LANGUAGE])
        self.u3ds_var = tk.StringVar()
        self.server_id_var = tk.StringVar(value="Default")
        self.server_name_var = tk.StringVar(value="GoodBro Server")
        self.map_name_var = tk.StringVar(value="PEI")
        self.max_players_var = tk.StringVar(value="8")
        self.password_var = tk.StringVar()
        self.perspective_var = tk.StringVar()
        self.game_mode_var = tk.StringVar()
        self.cheats_var = tk.BooleanVar(value=False)
        self.owner_var = tk.StringVar()
        self.difficulty_var = tk.StringVar()
        self.port_var = tk.StringVar()
        self.welcome_var = tk.StringVar()
        self.max_ping_var = tk.StringVar()
        self.gslt_var = tk.StringVar()
        self.steam_networking_var = tk.BooleanVar(value=True)
        self.preserve_unknown_var = tk.BooleanVar(value=True)
        self.status_var = tk.StringVar()

        self.perspective_choices: dict[str, str] = {}
        self.game_mode_choices: dict[str, str] = {}
        self.difficulty_choices: dict[str, str] = {}

        self._configure_window()
        self._build_layout()
        self._apply_language(DEFAULT_LANGUAGE, initial=True)
        self._detect_u3ds(show_result=False)

    def _configure_window(self) -> None:
        self.root.geometry("820x840")
        self.root.minsize(700, 620)
        self.root.columnconfigure(0, weight=1)
        self.root.rowconfigure(1, weight=1)

        default_font = ("Microsoft YaHei UI", 10)
        self.root.option_add("*Font", default_font)

        style = ttk.Style(self.root)
        style.configure("TButton", padding=(10, 6))
        style.configure("TLabelframe", padding=10)
        style.configure("TLabelframe.Label", font=("Microsoft YaHei UI", 10, "bold"))
        style.configure("Status.TLabel", padding=(10, 7))

    def _register_text(self, widget: tk.Widget, key: str) -> tk.Widget:
        self.translated_widgets.append((widget, key))
        return widget

    def _label(
        self,
        parent: tk.Widget,
        key: str,
        *,
        info: bool = False,
        wraplength: int | None = None,
    ) -> ttk.Label:
        label = ttk.Label(parent)
        if info:
            label.configure(foreground="#5f6368")
        if wraplength is not None:
            label.configure(wraplength=wraplength, justify="left")
        self._register_text(label, key)
        return label

    def _button(self, parent: tk.Widget, key: str, command) -> ttk.Button:
        button = ttk.Button(parent, command=command)
        self._register_text(button, key)
        return button

    def _section(self, parent: tk.Widget, key: str) -> ttk.LabelFrame:
        section = ttk.LabelFrame(parent)
        section.columnconfigure(1, weight=1)
        self._register_text(section, key)
        return section

    def _build_layout(self) -> None:
        toolbar = ttk.Frame(self.root, padding=(14, 10))
        toolbar.grid(row=0, column=0, sticky="ew")
        toolbar.columnconfigure(0, weight=1)

        self.title_label = ttk.Label(
            toolbar,
            font=("Microsoft YaHei UI", 15, "bold"),
        )
        self._register_text(self.title_label, "app_title")
        self.title_label.grid(row=0, column=0, sticky="w")

        self.language_label = self._label(toolbar, "gui_language")
        self.language_label.grid(row=0, column=1, padx=(12, 6))
        self.language_combo = ttk.Combobox(
            toolbar,
            textvariable=self.language_var,
            values=tuple(SUPPORTED_LANGUAGES.values()),
            state="readonly",
            width=10,
        )
        self.language_combo.grid(row=0, column=2, sticky="e")
        self.language_combo.bind("<<ComboboxSelected>>", self._on_language_changed)

        canvas_frame = ttk.Frame(self.root)
        canvas_frame.grid(row=1, column=0, sticky="nsew")
        canvas_frame.columnconfigure(0, weight=1)
        canvas_frame.rowconfigure(0, weight=1)

        self.canvas = tk.Canvas(canvas_frame, highlightthickness=0)
        scrollbar = ttk.Scrollbar(canvas_frame, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=scrollbar.set)
        self.canvas.grid(row=0, column=0, sticky="nsew")
        scrollbar.grid(row=0, column=1, sticky="ns")

        self.content = ttk.Frame(self.canvas, padding=(14, 4, 14, 14))
        self.canvas_window = self.canvas.create_window((0, 0), window=self.content, anchor="nw")
        self.content.columnconfigure(0, weight=1)
        self.content.bind("<Configure>", self._update_scroll_region)
        self.canvas.bind("<Configure>", self._resize_canvas_content)
        self.canvas.bind_all("<MouseWheel>", self._on_mousewheel)

        self._build_location_section()
        self._build_basic_section()
        self._build_optional_section()
        self._build_workshop_section()
        self._build_action_bar()

        status = ttk.Label(
            self.root,
            textvariable=self.status_var,
            style="Status.TLabel",
            relief="sunken",
            anchor="w",
        )
        status.grid(row=2, column=0, sticky="ew")

    def _build_location_section(self) -> None:
        section = self._section(self.content, "gui_section_location")
        section.grid(row=0, column=0, sticky="ew", pady=(0, 10))

        self._label(section, "u3ds_path").grid(row=0, column=0, sticky="w", padx=(0, 8), pady=4)
        ttk.Entry(section, textvariable=self.u3ds_var).grid(row=0, column=1, sticky="ew", pady=4)
        self._button(section, "gui_browse", self._browse_u3ds).grid(
            row=0, column=2, padx=(8, 4), pady=4
        )
        self._button(section, "gui_detect", self._detect_u3ds).grid(
            row=0, column=3, padx=(4, 0), pady=4
        )

        self._label(section, "server_id").grid(row=1, column=0, sticky="w", padx=(0, 8), pady=4)
        self.server_combo = ttk.Combobox(
            section,
            textvariable=self.server_id_var,
            state="normal",
        )
        self.server_combo.grid(row=1, column=1, sticky="ew", pady=4)
        self._button(section, "gui_refresh", self._refresh_servers).grid(
            row=1, column=2, padx=(8, 4), pady=4
        )
        self._button(section, "gui_load", self._load_existing).grid(
            row=1, column=3, padx=(4, 0), pady=4
        )

        networking = ttk.Checkbutton(
            section,
            variable=self.steam_networking_var,
        )
        self._register_text(networking, "gui_steam_networking")
        networking.grid(row=2, column=1, columnspan=3, sticky="w", pady=(6, 2))

        self._label(section, "server_id_help", info=True, wraplength=650).grid(
            row=3, column=0, columnspan=4, sticky="ew", pady=(5, 0)
        )

    def _build_basic_section(self) -> None:
        section = self._section(self.content, "section_server_config")
        section.columnconfigure(3, weight=1)
        section.grid(row=1, column=0, sticky="ew", pady=(0, 10))

        self._label(section, "server_name").grid(row=0, column=0, sticky="w", padx=(0, 8), pady=4)
        ttk.Entry(section, textvariable=self.server_name_var).grid(
            row=0, column=1, columnspan=3, sticky="ew", pady=4
        )

        self._label(section, "map_name").grid(row=1, column=0, sticky="w", padx=(0, 8), pady=4)
        self.map_combo = ttk.Combobox(
            section,
            textvariable=self.map_name_var,
            values=tuple(sorted(OFFICIAL_MAPS)),
            state="normal",
        )
        self.map_combo.grid(row=1, column=1, sticky="ew", pady=4)

        self._label(section, "max_players").grid(
            row=1, column=2, sticky="w", padx=(16, 8), pady=4
        )
        ttk.Spinbox(
            section,
            textvariable=self.max_players_var,
            from_=1,
            to=64,
            width=10,
        ).grid(row=1, column=3, sticky="ew", pady=4)

        self._label(section, "password").grid(row=2, column=0, sticky="w", padx=(0, 8), pady=4)
        ttk.Entry(section, textvariable=self.password_var, show="*").grid(
            row=2, column=1, sticky="ew", pady=4
        )

        self._label(section, "owner").grid(row=2, column=2, sticky="w", padx=(16, 8), pady=4)
        ttk.Entry(section, textvariable=self.owner_var).grid(
            row=2, column=3, sticky="ew", pady=4
        )

        self._label(section, "choose_perspective").grid(
            row=3, column=0, sticky="w", padx=(0, 8), pady=4
        )
        self.perspective_combo = ttk.Combobox(
            section,
            textvariable=self.perspective_var,
            state="readonly",
        )
        self.perspective_combo.grid(row=3, column=1, sticky="ew", pady=4)

        self._label(section, "choose_game_mode").grid(
            row=3, column=2, sticky="w", padx=(16, 8), pady=4
        )
        self.game_mode_combo = ttk.Combobox(
            section,
            textvariable=self.game_mode_var,
            state="readonly",
        )
        self.game_mode_combo.grid(row=3, column=3, sticky="ew", pady=4)

        cheats = ttk.Checkbutton(section, variable=self.cheats_var)
        self._register_text(cheats, "gui_enable_cheats")
        cheats.grid(row=4, column=0, columnspan=4, sticky="w", pady=(8, 2))

    def _build_optional_section(self) -> None:
        section = self._section(self.content, "section_optional_config")
        section.columnconfigure(3, weight=1)
        section.grid(row=2, column=0, sticky="ew", pady=(0, 10))

        self._label(section, "optional_config_help", info=True, wraplength=650).grid(
            row=0, column=0, columnspan=4, sticky="ew", pady=(0, 7)
        )

        self._label(section, "choose_difficulty").grid(
            row=1, column=0, sticky="w", padx=(0, 8), pady=4
        )
        self.difficulty_combo = ttk.Combobox(
            section,
            textvariable=self.difficulty_var,
            state="readonly",
        )
        self.difficulty_combo.grid(row=1, column=1, sticky="ew", pady=4)

        self._label(section, "port").grid(row=1, column=2, sticky="w", padx=(16, 8), pady=4)
        ttk.Entry(section, textvariable=self.port_var, width=12).grid(
            row=1, column=3, sticky="ew", pady=4
        )

        self._label(section, "welcome").grid(row=2, column=0, sticky="w", padx=(0, 8), pady=4)
        ttk.Entry(section, textvariable=self.welcome_var).grid(
            row=2, column=1, sticky="ew", pady=4
        )

        self._label(section, "max_ping").grid(
            row=2, column=2, sticky="w", padx=(16, 8), pady=4
        )
        ttk.Entry(section, textvariable=self.max_ping_var, width=12).grid(
            row=2, column=3, sticky="ew", pady=4
        )

        self._label(section, "gslt").grid(row=3, column=0, sticky="w", padx=(0, 8), pady=4)
        ttk.Entry(section, textvariable=self.gslt_var, show="*").grid(
            row=3, column=1, columnspan=3, sticky="ew", pady=4
        )
        self._label(section, "gui_gslt_help", info=True, wraplength=650).grid(
            row=4, column=0, columnspan=4, sticky="ew", pady=(2, 5)
        )

        preserve = ttk.Checkbutton(section, variable=self.preserve_unknown_var)
        self._register_text(preserve, "gui_preserve_unknown")
        preserve.grid(row=5, column=0, columnspan=4, sticky="w", pady=(6, 2))

    def _build_workshop_section(self) -> None:
        section = self._section(self.content, "gui_section_workshop")
        section.grid(row=3, column=0, sticky="ew", pady=(0, 10))

        self._label(section, "workshop_help", info=True, wraplength=650).grid(
            row=0, column=0, sticky="ew", pady=(0, 7)
        )
        self.workshop_text = tk.Text(section, height=4, wrap="word", undo=True)
        self.workshop_text.grid(row=1, column=0, sticky="ew")

    def _build_action_bar(self) -> None:
        action_bar = ttk.Frame(self.content)
        action_bar.grid(row=4, column=0, sticky="ew")
        action_bar.columnconfigure(0, weight=1)

        self._button(action_bar, "gui_preview", self._show_preview).grid(
            row=0, column=1, padx=(6, 0)
        )
        self._button(action_bar, "gui_save", self._save_config).grid(
            row=0, column=2, padx=(6, 0)
        )
        self._button(
            action_bar,
            "gui_save_and_start",
            lambda: self._save_config(start_after=True),
        ).grid(row=0, column=3, padx=(6, 0))

    def _update_scroll_region(self, _event=None) -> None:
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def _resize_canvas_content(self, event) -> None:
        self.canvas.itemconfigure(self.canvas_window, width=event.width)

    def _on_mousewheel(self, event) -> None:
        if event.widget.winfo_toplevel() is not self.root or isinstance(event.widget, tk.Text):
            return
        self.canvas.yview_scroll(int(-event.delta / 120), "units")

    def _on_language_changed(self, _event=None) -> None:
        code = LANGUAGE_CODE_BY_NAME.get(self.language_var.get(), DEFAULT_LANGUAGE)
        self._apply_language(code)

    def _choice_value(self, display: str, choices: dict[str, str], fallback: str) -> str:
        return choices.get(display, fallback)

    def _apply_language(self, language: str, *, initial: bool = False) -> None:
        if initial:
            perspective = "Both"
            game_mode = "PvP"
            difficulty = ""
        else:
            perspective = self._choice_value(
                self.perspective_var.get(), self.perspective_choices, "Both"
            )
            game_mode = self._choice_value(
                self.game_mode_var.get(), self.game_mode_choices, "PvP"
            )
            difficulty = self._choice_value(
                self.difficulty_var.get(), self.difficulty_choices, ""
            )

        self.tr = Translator(language)
        self.root.title(self.tr.t("gui_window_title"))

        for widget, key in self.translated_widgets:
            widget.configure(text=self.tr.t(key))

        self._configure_choice_boxes(perspective, game_mode, difficulty)
        self.status_var.set(self.tr.t("gui_status_ready"))

    def _configure_choice_boxes(
        self,
        perspective: str,
        game_mode: str,
        difficulty: str,
    ) -> None:
        perspective_pairs = [
            ("Both", self.tr.t("gui_perspective_both")),
            ("First", self.tr.t("gui_perspective_first")),
            ("Third", self.tr.t("gui_perspective_third")),
            ("Vehicle", self.tr.t("gui_perspective_vehicle")),
        ]
        game_mode_pairs = [
            ("PvP", self.tr.t("gui_game_mode_pvp")),
            ("PvE", self.tr.t("gui_game_mode_pve")),
        ]
        difficulty_pairs = [
            ("", self.tr.t("gui_game_default_omit")),
            ("Easy", self.tr.t("gui_difficulty_easy")),
            ("Normal", self.tr.t("gui_difficulty_normal")),
            ("Hard", self.tr.t("gui_difficulty_hard")),
        ]

        self.perspective_choices = {display: value for value, display in perspective_pairs}
        self.game_mode_choices = {display: value for value, display in game_mode_pairs}
        self.difficulty_choices = {display: value for value, display in difficulty_pairs}

        self.perspective_combo.configure(values=[display for _, display in perspective_pairs])
        self.game_mode_combo.configure(values=[display for _, display in game_mode_pairs])
        self.difficulty_combo.configure(values=[display for _, display in difficulty_pairs])

        self.perspective_var.set(self._display_for_value(perspective_pairs, perspective, "Both"))
        self.game_mode_var.set(self._display_for_value(game_mode_pairs, game_mode, "PvP"))
        self.difficulty_var.set(self._display_for_value(difficulty_pairs, difficulty, ""))

    @staticmethod
    def _display_for_value(
        pairs: list[tuple[str, str]],
        value: str,
        fallback: str,
    ) -> str:
        lookup = {canonical.lower(): display for canonical, display in pairs}
        return lookup.get(value.strip().lower(), lookup[fallback.lower()])

    def _browse_u3ds(self) -> None:
        current = Path(self.u3ds_var.get().strip().strip('"'))
        initial_dir = current if current.exists() else Path.cwd()
        selected = filedialog.askdirectory(
            title=self.tr.t("gui_choose_u3ds"),
            initialdir=initial_dir,
        )
        if not selected:
            return

        self.u3ds_var.set(selected)
        if is_u3ds_dir(Path(selected)):
            self._refresh_servers(show_result=False)
            self.status_var.set(self.tr.t("gui_status_path_selected", path=selected))
        else:
            messagebox.showerror(
                self.tr.t("gui_error_title"),
                self.tr.t("error_invalid_u3ds"),
            )

    def _detect_u3ds(self, _event=None, *, show_result: bool = True) -> None:
        detected = find_first_u3ds_dir()
        if detected is None:
            if show_result:
                messagebox.showinfo(
                    self.tr.t("gui_info_title"),
                    self.tr.t("gui_detect_not_found"),
                )
            self.status_var.set(self.tr.t("gui_status_not_detected"))
            return

        self.u3ds_var.set(str(detected))
        self._refresh_servers(show_result=False)
        self.status_var.set(self.tr.t("found_u3ds", path=detected))
        if show_result:
            messagebox.showinfo(
                self.tr.t("gui_info_title"),
                self.tr.t("found_u3ds", path=detected),
            )

    def _u3ds_path(self) -> Path:
        raw = self.u3ds_var.get().strip().strip('"')
        path = Path(raw)
        if not raw or not is_u3ds_dir(path):
            raise ValueError(self.tr.t("error_invalid_u3ds"))
        return path

    def _server_id(self) -> str:
        raw = self.server_id_var.get().strip()
        if not raw:
            raise ValueError(self.tr.t("gui_error_server_id_required"))

        cleaned = sanitize_server_id(raw)
        if cleaned != raw:
            raise ValueError(self.tr.t("gui_error_server_id_chars"))
        return cleaned

    def _refresh_servers(self, _event=None, *, show_result: bool = True) -> None:
        try:
            u3ds_dir = self._u3ds_path()
        except ValueError as error:
            if show_result:
                messagebox.showerror(self.tr.t("gui_error_title"), str(error))
            return

        server_ids = list_existing_server_ids(u3ds_dir)
        self.server_combo.configure(values=server_ids)
        if show_result:
            self.status_var.set(
                self.tr.t("gui_status_servers_found", count=len(server_ids))
            )

    def _reset_form_defaults(self) -> None:
        self.server_name_var.set("GoodBro Server")
        self.map_name_var.set("PEI")
        self.max_players_var.set("8")
        self.password_var.set("")
        self.owner_var.set("")
        self.cheats_var.set(False)
        self.port_var.set("")
        self.welcome_var.set("")
        self.max_ping_var.set("")
        self.gslt_var.set("")
        self.preserve_unknown_var.set(True)
        self.loaded_other_lines = []
        self.loaded_server_key = None
        self._set_choice(self.perspective_var, self.perspective_choices, "Both", "Both")
        self._set_choice(self.game_mode_var, self.game_mode_choices, "PvP", "PvP")
        self._set_choice(self.difficulty_var, self.difficulty_choices, "", "")
        self._set_workshop_ids([])

    @staticmethod
    def _set_choice(
        variable: tk.StringVar,
        choices: dict[str, str],
        value: str,
        fallback: str,
    ) -> None:
        for display, canonical in choices.items():
            if canonical.lower() == value.strip().lower():
                variable.set(display)
                return
        for display, canonical in choices.items():
            if canonical.lower() == fallback.lower():
                variable.set(display)
                return

    @staticmethod
    def _server_key(u3ds_dir: Path, server_id: str) -> tuple[str, str]:
        return str(u3ds_dir.resolve()).casefold(), server_id.casefold()

    def _set_workshop_ids(self, ids: list[int]) -> None:
        self.workshop_text.delete("1.0", "end")
        if ids:
            self.workshop_text.insert("1.0", "\n".join(str(item) for item in ids))

    def _load_existing(self) -> None:
        try:
            u3ds_dir = self._u3ds_path()
            server_id = self._server_id()
        except ValueError as error:
            messagebox.showerror(self.tr.t("gui_error_title"), str(error))
            return

        paths = build_server_paths(u3ds_dir, server_id)
        if not paths.commands_path.exists() and not paths.workshop_path.exists():
            self._reset_form_defaults()
            self.status_var.set(self.tr.t("gui_status_new_server", value=server_id))
            messagebox.showinfo(
                self.tr.t("gui_info_title"),
                self.tr.t("gui_no_existing_for_server", value=server_id),
            )
            return

        commands = parse_commands_dat(paths.commands_path)
        workshop_ids = read_workshop_config(paths.workshop_path)

        self.server_name_var.set(commands.values.get("name", "GoodBro Server"))
        self.map_name_var.set(commands.values.get("map", "PEI"))
        self.max_players_var.set(commands.values.get("maxplayers", "8"))
        self.password_var.set(commands.values.get("password", ""))
        self.owner_var.set(commands.values.get("owner", ""))
        self.cheats_var.set("cheats" in commands.flags)
        self.port_var.set(commands.values.get("port", ""))
        self.welcome_var.set(commands.values.get("welcome", ""))
        self.max_ping_var.set(commands.values.get("maxping", ""))
        self.gslt_var.set(commands.values.get("gslt", ""))
        self.loaded_other_lines = commands.other_lines
        self.loaded_server_key = self._server_key(u3ds_dir, server_id)
        self.preserve_unknown_var.set(bool(commands.other_lines))

        self._set_choice(
            self.perspective_var,
            self.perspective_choices,
            commands.values.get("perspective", "Both"),
            "Both",
        )
        self._set_choice(
            self.game_mode_var,
            self.game_mode_choices,
            "PvE" if "pve" in commands.flags else "PvP",
            "PvP",
        )
        self._set_choice(
            self.difficulty_var,
            self.difficulty_choices,
            commands.values.get("difficulty", ""),
            "",
        )
        self._set_workshop_ids(workshop_ids)
        self.status_var.set(self.tr.t("gui_status_loaded", value=server_id))

    def _parse_required_int(
        self,
        raw: str,
        label_key: str,
        minimum: int,
        maximum: int,
    ) -> int:
        label = self.tr.t(label_key)
        try:
            value = int(raw.strip())
        except ValueError as error:
            raise ValueError(self.tr.t("gui_error_integer_field", field=label)) from error

        if not minimum <= value <= maximum:
            raise ValueError(
                self.tr.t(
                    "gui_error_range_field",
                    field=label,
                    min=minimum,
                    max=maximum,
                )
            )
        return value

    def _parse_optional_int(
        self,
        raw: str,
        label_key: str,
        minimum: int,
        maximum: int,
    ) -> str:
        if not raw.strip():
            return ""
        return str(self._parse_required_int(raw, label_key, minimum, maximum))

    def _collect_configuration(self):
        u3ds_dir = self._u3ds_path()
        server_id = self._server_id()

        server_name = self.server_name_var.get().strip()
        map_name = self.map_name_var.get().strip()
        if not server_name:
            raise ValueError(self.tr.t("gui_error_required_field", field=self.tr.t("server_name")))
        if not map_name:
            raise ValueError(self.tr.t("gui_error_required_field", field=self.tr.t("map_name")))

        max_players = self._parse_required_int(
            self.max_players_var.get(), "max_players", 1, 64
        )
        port = self._parse_optional_int(self.port_var.get(), "port", 1, 65535)
        max_ping = self._parse_optional_int(self.max_ping_var.get(), "max_ping", 1, 9999)

        workshop_raw = self.workshop_text.get("1.0", "end").strip()
        workshop_ids = extract_workshop_ids(workshop_raw)
        if (
            workshop_raw
            and workshop_raw.lower() not in CLEAR_VALUES
            and not workshop_ids
        ):
            raise ValueError(self.tr.t("gui_error_workshop_ids"))

        config = ServerConfig(
            server_name=server_name,
            map_name=map_name,
            max_players=max_players,
            password=self.password_var.get().strip(),
            perspective=self._choice_value(
                self.perspective_var.get(), self.perspective_choices, "Both"
            ),
            enable_cheats=self.cheats_var.get(),
            game_mode=self._choice_value(
                self.game_mode_var.get(), self.game_mode_choices, "PvP"
            ),
            owner_steam_id=self.owner_var.get().strip(),
            difficulty_mode=self._choice_value(
                self.difficulty_var.get(), self.difficulty_choices, ""
            ),
            port=port,
            welcome=self.welcome_var.get().strip(),
            max_ping=max_ping,
            gslt=self.gslt_var.get().strip(),
            preserved_lines=(
                self.loaded_other_lines
                if (
                    self.preserve_unknown_var.get()
                    and self.loaded_other_lines
                    and self.loaded_server_key == self._server_key(u3ds_dir, server_id)
                )
                else None
            ),
        )
        return u3ds_dir, server_id, config, workshop_ids

    def _configuration_materials(self):
        u3ds_dir, server_id, config, workshop_ids = self._collect_configuration()
        paths = build_server_paths(u3ds_dir, server_id)
        commands_text = build_commands_dat(config)
        workshop_config = build_workshop_config(workshop_ids)
        return u3ds_dir, server_id, config, workshop_ids, paths, commands_text, workshop_config

    def _show_preview(self) -> None:
        try:
            (
                u3ds_dir,
                server_id,
                _config,
                _workshop_ids,
                paths,
                commands_text,
                workshop_config,
            ) = self._configuration_materials()
        except ValueError as error:
            messagebox.showerror(self.tr.t("gui_error_title"), str(error))
            return

        preview = tk.Toplevel(self.root)
        preview.title(self.tr.t("gui_preview_title"))
        preview.geometry("720x560")
        preview.minsize(560, 400)
        preview.transient(self.root)
        preview.columnconfigure(0, weight=1)
        preview.rowconfigure(1, weight=1)

        details = self.tr.t(
            "gui_preview_paths",
            u3ds=u3ds_dir,
            server_id=server_id,
            commands=paths.commands_path,
            workshop=paths.workshop_path,
        )
        ttk.Label(
            preview,
            text=details,
            padding=10,
            justify="left",
            wraplength=680,
        ).grid(row=0, column=0, sticky="ew")

        notebook = ttk.Notebook(preview)
        notebook.grid(row=1, column=0, sticky="nsew", padx=10, pady=(0, 10))
        self._add_preview_tab(notebook, "Commands.dat", commands_text)
        self._add_preview_tab(
            notebook,
            "WorkshopDownloadConfig.json",
            json.dumps(workshop_config, indent=2, ensure_ascii=False),
        )
        self.status_var.set(self.tr.t("gui_status_preview_ready"))

    @staticmethod
    def _add_preview_tab(notebook: ttk.Notebook, title: str, content: str) -> None:
        frame = ttk.Frame(notebook)
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(0, weight=1)
        text = tk.Text(frame, wrap="none", font=("Consolas", 10))
        vertical = ttk.Scrollbar(frame, orient="vertical", command=text.yview)
        horizontal = ttk.Scrollbar(frame, orient="horizontal", command=text.xview)
        text.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
        text.grid(row=0, column=0, sticky="nsew")
        vertical.grid(row=0, column=1, sticky="ns")
        horizontal.grid(row=1, column=0, sticky="ew")
        text.insert("1.0", content)
        text.configure(state="disabled")
        notebook.add(frame, text=title)

    def _save_config(self, *, start_after: bool = False) -> None:
        try:
            (
                u3ds_dir,
                server_id,
                config,
                workshop_ids,
                paths,
                commands_text,
                workshop_config,
            ) = self._configuration_materials()
        except ValueError as error:
            messagebox.showerror(self.tr.t("gui_error_title"), str(error))
            return

        if config.map_name not in OFFICIAL_MAPS and not workshop_ids:
            proceed = messagebox.askyesno(
                self.tr.t("gui_warning_title"),
                self.tr.t("warning_custom_map_without_workshop")
                + "\n\n"
                + self.tr.t("gui_continue_anyway"),
            )
            if not proceed:
                return

        try:
            start_bat = create_start_bat(
                u3ds_dir,
                server_id,
                self.steam_networking_var.get(),
            )
            backups = write_server_config(paths, commands_text, workshop_config)
        except OSError as error:
            messagebox.showerror(
                self.tr.t("gui_error_title"),
                self.tr.t("gui_write_failed", error=error),
            )
            return

        self._refresh_servers(show_result=False)
        self.loaded_other_lines = config.preserved_lines or []
        self.loaded_server_key = self._server_key(u3ds_dir, server_id)
        self.status_var.set(
            self.tr.t(
                "gui_status_saved",
                value=server_id,
                backups=len(backups),
            )
        )

        if start_after:
            try:
                run_start_bat(start_bat)
            except OSError as error:
                messagebox.showerror(
                    self.tr.t("gui_error_title"),
                    self.tr.t("start_failed", error=error) + f"\n{start_bat}",
                )
                return

            messagebox.showinfo(
                self.tr.t("gui_success_title"),
                self.tr.t("gui_saved_and_started", path=start_bat),
            )
            return

        messagebox.showinfo(
            self.tr.t("gui_success_title"),
            self.tr.t(
                "gui_saved_success",
                commands=paths.commands_path,
                workshop=paths.workshop_path,
                start_bat=start_bat,
                backups=len(backups),
            ),
        )


def main() -> None:
    root = tk.Tk()
    SetupGui(root)
    root.mainloop()


if __name__ == "__main__":
    main()
