import importlib.util
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location(
    "probe", Path(__file__).parents[1] / "tools" / "probe.py")
probe = importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)


class Privacy(unittest.TestCase):
    def test_secrets_and_user_names_hidden(self):
        argv = [r"Z:\home\someone\g\a.exe", "-AUTH_PASSWORD=hunter2", "+login", "bob",
                "x://y?code=abc.exe", "AppId=5"]
        out = " ".join(probe.clean(argv))
        for private in ("someone", "hunter2", "bob", "code=abc"):
            self.assertNotIn(private, out)
        self.assertIn("AppId=5", out)


if __name__ == "__main__":
    unittest.main()
