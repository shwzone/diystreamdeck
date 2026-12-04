import tempfile
import unittest
from pathlib import Path

from PIL import Image

from deck.webui import Library


class LibraryTest(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.root = Path(self.dir.name)
        self.library = Library(self.root / "icons")

    def tearDown(self):
        self.dir.cleanup()

    def photo(self, name, color):
        path = self.root / name
        Image.effect_noise((2000, 1500), 60).convert("RGB").save(path, quality=95)
        return path

    def test_import_shrinks_and_converts(self):
        source = self.photo("big photo.jpg", "red")
        item = self.library.add_file(source)
        stored = self.library.folder / item["id"]
        self.assertEqual(stored.suffix, ".png")
        self.assertEqual(item["name"], "big photo")
        with Image.open(stored) as image:
            self.assertLessEqual(max(image.size), 120)
        self.assertLess(stored.stat().st_size, source.stat().st_size / 20)

    def test_same_image_is_stored_once(self):
        source = self.photo("a.jpg", "red")
        first = self.library.add_file(source)
        second = self.library.add_file(source)
        self.assertEqual(first["id"], second["id"])
        self.assertEqual(len(self.library.items()), 1)

    def test_remove_only_touches_library_folder(self):
        outside = self.photo("keep.jpg", "blue")
        item = self.library.add_file(outside)
        self.library.remove(str(outside))
        self.library.remove(item["id"])
        self.assertTrue(outside.exists())
        self.assertEqual(self.library.items(), [])

    def test_not_an_image_is_ignored(self):
        path = self.root / "note.png"
        path.write_text("not an image")
        self.assertIsNone(self.library.add_file(path))


if __name__ == "__main__":
    unittest.main()
