import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import spolszczenie as s

SRC = {"$id": "1", "strings": {
    "a": {"Offset": 0, "Text": "Open"},
    "b": {"Offset": 1, "Text": "Open"},
    "c": {"Offset": 2, "Text": "{g|Encyclopedia:Attack}Attack{/g} <b>{name}</b>"},
    "d": {"Offset": 3, "Text": "You are ready."},
}}


class Tools(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.d = Path(d.name)
        self.old = s.PL_DIR, s.BACKUP_DIR, s.ROOT
        self.addCleanup(lambda: (setattr(s, "PL_DIR", self.old[0]), setattr(s, "BACKUP_DIR", self.old[1]),
                                 setattr(s, "ROOT", self.old[2])))
        s.PL_DIR, s.BACKUP_DIR, s.ROOT = self.d / "pl", self.d / "kopia", self.d
        self.loc = self.d / "gra/Wrath.app/Contents/Resources/Data/StreamingAssets/Localization"
        self.src = self.loc / "enGB.json"
        s.save(self.src, SRC)
        (self.loc / s.SLOT).write_text("ORYGINAL")

    def translate(self, **pl):
        work = {k: {"en": SRC["strings"][k]["Text"], "pl": v} for k, v in pl.items()}
        s.save(self.d / "w.json", work)
        return s.main(["import", str(self.src), str(self.d / "w.json"), "--to", "ui"])

    def test_tokens(self):
        en = SRC["strings"]["c"]["Text"]
        self.assertEqual(s.problems(en, "<b>{name}</b> {g|Encyclopedia:Attack}Atak{/g}"), [])
        self.assertTrue(s.problems(en, "Atak"))
        self.assertEqual(s.problems("Ready", "{mf|Gotowy|Gotowa}"), [])
        self.assertTrue(s.problems("Ready", "{mf|Gotowy}"))

    def test_import_fills_duplicates_and_rejects_broken(self):
        self.assertEqual(self.translate(a="Otwórz", c="Atak"), 1)
        self.assertEqual(set(s.translations()), {"a", "b"})

    def test_install_twice_then_restore(self):
        self.translate(a="Otwórz")
        game = str(self.d / "gra")
        s.main(["install", game])
        s.main(["install", game])
        out = json.loads((self.loc / s.SLOT).read_text(encoding="utf-8"))
        self.assertEqual(out["strings"]["b"], {"Offset": 1, "Text": "Otwórz"})
        self.assertEqual(out["strings"]["d"]["Text"], "You are ready.")
        s.main(["restore", game])
        self.assertEqual((self.loc / s.SLOT).read_text(), "ORYGINAL")

    def test_changed_source_is_stale(self):
        self.translate(a="Otwórz")
        good, stale, _ = s.evaluate({"a": "Open it", "b": "Open"}, s.translations())
        self.assertEqual((list(good), stale), (["b"], ["a"]))

    def test_todo_skips_done_and_duplicates(self):
        self.translate(d="{mf|Jesteś gotowy|Jesteś gotowa}.")
        s.main(["todo", str(self.src), "-o", str(self.d / "t.json")])
        self.assertEqual(set(s.load(self.d / "t.json")), {"a", "c"})


if __name__ == "__main__":
    unittest.main()
