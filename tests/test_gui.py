import unittest

from unturned_helper import gui


class GuiTests(unittest.TestCase):
    def test_gui_module_has_entry_point(self) -> None:
        self.assertTrue(callable(gui.main))
        self.assertTrue(callable(gui.SetupGui))


if __name__ == "__main__":
    unittest.main()
