import json
import unittest
from pathlib import Path


LOCALES_DIR = Path(__file__).resolve().parents[1] / "unturned_helper" / "locales"


class LocaleTests(unittest.TestCase):
    def test_locale_files_have_same_keys(self) -> None:
        zh_keys = set(json.loads((LOCALES_DIR / "zh_CN.json").read_text(encoding="utf-8")).keys())
        en_keys = set(json.loads((LOCALES_DIR / "en_US.json").read_text(encoding="utf-8")).keys())

        self.assertEqual(zh_keys, en_keys)


if __name__ == "__main__":
    unittest.main()
