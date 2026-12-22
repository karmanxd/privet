import os

os.environ["QT_QPA_PLATFORM"] = "offscreen"
import unittest, tempfile, sqlite3
from pathlib import Path
from unittest.mock import patch
import db, main


class FWD(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.path = Path(cls.tmp.name) / "base.db"
        cls.base = db.connect(cls.path)
        cls.app = main.QApplication.instance() or main.QApplication([])

    @classmethod
    def tearDownClass(cls):
        cls.base.close()
        cls.tmp.cleanup()

    def setUp(self):
        self.c = sqlite3.connect(":memory:")
        self.c.row_factory = sqlite3.Row
        self.c.execute("PRAGMA foreign_keys=ON")
        self.c.create_function("fold", 1, str.casefold)
        self.base.backup(self.c)
        self.addCleanup(self.c.close)
        self.q = self.c.execute

    def fail_sql(self, s):
        with self.assertRaises(sqlite3.IntegrityError):
            self.q(s)

    def test_01(self):
        self.assertEqual(len(db.journal(self.c)), 50)
        self.assertFalse(self.q("PRAGMA foreign_key_check").fetchall())

    def test_02(self):
        self.q(
            "INSERT INTO surveys(point_id,engineer_id,device_id,opened) VALUES(11,1,1,'2026-06-01')"
        )
        db.measure(self.c, 51, [50, 19, 440, 210, 120])
        db.close_survey(self.c, 51, "2026-06-01")
        self.assertEqual(
            tuple(self.q("select state,bli,mli from journal where id=51").fetchone()),
            ("Закрыто", 230, 90),
        )

    def test_03(self):
        path = Path(self.tmp.name) / "reopen.db"
        c = db.connect(path)
        with c:
            c.execute("UPDATE points SET meter=100 WHERE id=11")
        c.close()
        c = db.connect(path)
        self.assertEqual(c.execute("SELECT meter FROM points WHERE id=11").fetchone()[0], 100)
        c.close()

    def test_04(self):
        self.fail_sql("INSERT INTO points(road_id,lane) VALUES(1,1)")
        self.fail_sql("UPDATE points SET lane=7 WHERE id=11")

    def test_05(self):
        self.fail_sql("INSERT INTO points(road_id,meter,lane) VALUES(1,25000,1)")
        self.fail_sql("UPDATE points SET road_id=99 WHERE id=11")

    def test_06(self):
        self.q("DELETE FROM points WHERE id=11")
        self.assertEqual(len(db.points(self.c, True)), 1)
        self.fail_sql("DELETE FROM points WHERE id=1")

    def test_07(self):
        rows = db.journal(self.c, "коваль", "Закрыто", "М-1", 1)
        self.assertTrue(rows)
        self.assertEqual(
            [x["bli"] for x in rows], sorted([x["bli"] for x in rows], reverse=True)
        )
        self.assertFalse(db.journal(self.c, "несуществующий"))

    def test_08(self):
        self.assertEqual(len(db.report(self.c, 0, "2026-05-29", "2026-05-29")), 10)

    def test_09(self):
        self.assertEqual(
            tuple(db.report(self.c, 1, "2026-05-01", "2026-05-31")[0]),
            ("М-1", 50, 15, 372, 174, 84, 265),
        )

    def test_10(self):
        for threshold, n in [(230, 12), (231, 6), (266, 0)]:
            self.assertEqual(
                len(db.report(self.c, 2, "2026-05-01", "2026-05-31", threshold)), n
            )

    def test_11(self):
        self.q(
            "CREATE TEMP TRIGGER stop BEFORE INSERT ON events BEGIN SELECT RAISE(ABORT,'Стоп'); END"
        )
        with self.assertRaises(sqlite3.IntegrityError):
            db.measure(self.c, 45, [50, 10, 200, 100, 70])
        self.assertEqual(
            tuple(self.q("SELECT state,d0 FROM journal WHERE id=45").fetchone()), ("План", None)
        )

    def test_12(self):
        with self.assertRaises(sqlite3.OperationalError):
            db.connect(self.tmp.name)
        c = db.connect(self.path)
        self.assertEqual(c.execute("PRAGMA integrity_check").fetchone()[0], "ok")
        c.close()

    def test_13(self):
        with self.assertRaises(sqlite3.IntegrityError):
            db.close_survey(self.c, 39, "2026-05-21")
        self.fail_sql("UPDATE surveys SET state='Закрыто',closed='2026-06-01' WHERE id=45")
        self.fail_sql("UPDATE surveys SET opened='2026-02-30' WHERE id=45")

    def test_14(self):
        with self.assertRaises(sqlite3.IntegrityError):
            db.measure(self.c, 45, [50, 10, 100, 200, 90])
        db.measure(self.c, 39, [50, 10, 500, 200, 100])
        self.assertEqual(self.q("SELECT bli FROM journal WHERE id=39").fetchone()[0], 300)
        self.fail_sql("UPDATE readings SET d0=600 WHERE survey_id=1")

    def test_15(self):
        with self.assertRaises(ValueError):
            db.login(self.c, "eng1", "bad")
        db.login(self.c, "eng1", "eng1-FWD")
        self.assertEqual(len(db.journal(self.c)), 25)
        self.fail_sql("UPDATE surveys SET engineer_id=2 WHERE id=45")
        self.fail_sql("UPDATE readings SET d0=500 WHERE survey_id=40")
        db.measure(self.c, 45, [50, 20, 300, 200, 100])
        self.assertEqual(len(db.report(self.c, 2, "2026-05-01", "2026-05-31", 230)), 6)

    def test_16(self):
        w = main.Window(self.c, db.login(self.c, "director", "director-FWD"))
        w.tabs.setCurrentIndex(2)
        w.kind.setCurrentIndex(2)
        f = Path(self.tmp.name) / "export.csv"
        with patch.object(main.QFileDialog, "getSaveFileName", return_value=(str(f), "")):
            w.export()
        lines = f.read_text(encoding="utf-8-sig").splitlines()
        self.assertEqual(len(lines), 14)
        self.assertIn("230", lines[0])
        w.close()
