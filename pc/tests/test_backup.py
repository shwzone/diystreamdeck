import json
import tempfile
import unittest
from pathlib import Path

from PIL import Image

from deck import config
from deck.app import App
from deck.webui import Api


class BackupTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.path = Path(self.dir.name) / "config.json"

    def tearDown(self):
        self.dir.cleanup()

    def write(self, name):
        config.save(self.path, config.normalize({"profiles": [config.new_profile(name)]}))

    def test_backup_skips_unchanged_and_keeps_limit(self):
        self.write("a")
        config.backup(self.path)
        config.backup(self.path)
        self.assertEqual(len(config.backups(self.path)), 1)
        folder = self.path.parent / "backups"
        for number in range(15):
            (folder / f"config-20200101-0000{number:02d}.json").write_text("{}")
        self.write("b")
        config.backup(self.path)
        self.assertEqual(len(config.backups(self.path)), config.BACKUPS)

    def test_broken_file_falls_back_to_backup(self):
        self.write("살아남을 설정")
        config.backup(self.path)
        self.path.write_text("{ 깨진 파일", encoding="utf-8")
        loaded = config.load(self.path)
        self.assertEqual(loaded["profiles"][0]["name"], "살아남을 설정")
        self.assertEqual(len(list(self.path.parent.glob("config.broken-*.json"))), 1)

    def test_broken_file_without_backup_starts_fresh(self):
        self.path.write_text("[1, 2", encoding="utf-8")
        self.assertEqual(config.load(self.path)["profiles"][0]["name"], "기본")

    def test_export_and_import_carry_icons(self):
        self.write("보낼 설정")
        app = App(self.path)
        api = Api(app)
        picture = Path(self.dir.name) / "p.png"
        Image.new("RGB", (300, 300), "red").save(picture)
        icon = api._library.add_file(picture)
        app.cfg["profiles"][0]["keys"][0]["icon"] = icon["id"]
        bundle = Path(self.dir.name) / "out.zip"
        api.export_file(bundle)

        other = Path(self.dir.name) / "other" / "config.json"
        target = Api(App(other))
        self.assertTrue(target.import_file(bundle))
        self.assertEqual(json.loads(other.read_text(encoding="utf-8"))["profiles"][0]["name"], "보낼 설정")
        self.assertTrue((other.parent / "icons" / icon["id"]).is_file())
        self.assertFalse(target.import_file(picture))


if __name__ == "__main__":
    unittest.main()
