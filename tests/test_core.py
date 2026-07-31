import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from unturned_helper.core import (
    ServerConfig,
    build_commands_dat,
    extract_workshop_ids,
    parse_commands_dat,
    sanitize_server_id,
)


class CoreTests(unittest.TestCase):
    def test_optional_commands_are_omitted_when_blank(self) -> None:
        config = ServerConfig(
            server_name="GoodBro Server",
            map_name="PEI",
            max_players=8,
            password="",
            perspective="Both",
            enable_cheats=True,
            game_mode="PvP",
        )

        text = build_commands_dat(config)

        self.assertIn("Name GoodBro Server\n", text)
        self.assertIn("Map PEI\n", text)
        self.assertIn("Cheats\n", text)
        self.assertNotIn("Difficulty ", text)
        self.assertNotIn("Port ", text)
        self.assertNotIn("Welcome ", text)
        self.assertNotIn("MaxPing ", text)
        self.assertNotIn("Password ", text)
        self.assertNotIn("Owner ", text)
        self.assertNotIn("GSLT ", text)

    def test_optional_commands_are_written_when_set(self) -> None:
        config = ServerConfig(
            server_name="GoodBro Server",
            map_name="PEI",
            max_players=8,
            password="123456",
            perspective="Both",
            enable_cheats=False,
            game_mode="PvE",
            owner_steam_id="76561198000000000",
            difficulty_mode="Hard",
            port="27015",
            welcome="Have fun",
            max_ping="300",
            gslt="EXAMPLE_TOKEN",
        )

        text = build_commands_dat(config)

        self.assertIn("Difficulty Hard\n", text)
        self.assertIn("Port 27015\n", text)
        self.assertIn("Welcome Have fun\n", text)
        self.assertIn("MaxPing 300\n", text)
        self.assertIn("Password 123456\n", text)
        self.assertIn("Owner 76561198000000000\n", text)
        self.assertIn("GSLT EXAMPLE_TOKEN\n", text)
        self.assertIn("PvE\n", text)
        self.assertNotIn("Cheats\n", text)

    def test_cheats_is_a_standalone_flag(self) -> None:
        config = ServerConfig(
            server_name="Test",
            map_name="PEI",
            max_players=8,
            password="",
            perspective="Both",
            enable_cheats=True,
            game_mode="PvP",
        )

        text = build_commands_dat(config)

        self.assertIn("\nCheats\n", text)
        self.assertNotIn("Cheats Enable", text)

    def test_legacy_mode_is_loaded_as_difficulty(self) -> None:
        with TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "Commands.dat"
            path.write_text("Mode Hard\nCheats Enable\n", encoding="utf-8")

            commands = parse_commands_dat(path)

        self.assertEqual(commands.values["difficulty"], "Hard")
        self.assertNotIn("mode", commands.values)
        self.assertIn("cheats", commands.flags)

    def test_workshop_ids_are_extracted_and_deduped(self) -> None:
        ids = extract_workshop_ids(
            "https://steamcommunity.com/sharedfiles/filedetails/?id=3707778928, 3707778928 3711646503"
        )

        self.assertEqual(ids, [3707778928, 3711646503])

    def test_server_id_is_sanitized(self) -> None:
        self.assertEqual(sanitize_server_id("朋友 服务器!"), "_______")
        self.assertEqual(sanitize_server_id("WithLHR-01"), "WithLHR-01")


if __name__ == "__main__":
    unittest.main()
