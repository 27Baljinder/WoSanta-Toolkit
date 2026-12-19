import contextlib
import io
from pathlib import Path
import sqlite3
import tempfile
import unittest
import botdb

class ToolkitTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "test.sqlite"
        with sqlite3.connect(self.path) as con:
            con.execute("CREATE TABLE players (id INTEGER)")
            con.execute("INSERT INTO players VALUES (5)")

    def test_check(self):
        self.assertEqual(botdb.inspect(self.path)["table_count"], 1)
        self.assertTrue(botdb.inspect(self.path, full=True)["ok"])

    def test_readonly(self):
        with botdb.connect_readonly(self.path) as db:
            with self.assertRaises(sqlite3.OperationalError):
                db.execute("DELETE FROM players")

    def test_snapshot(self):
        out = self.path.with_name("backup.sqlite")
        result = botdb.snapshot(self.path, out)
        self.assertEqual(result["sha256"], botdb.sha256(out))
        with sqlite3.connect(out) as con:
            self.assertEqual(con.execute("SELECT id FROM players").fetchone(), (5,))

    def test_live_wal_snapshot(self):
        out = self.path.with_name("wal-backup.sqlite")
        with sqlite3.connect(self.path) as con:
            con.execute("PRAGMA journal_mode=WAL")
            con.execute("INSERT INTO players VALUES (8)")
            con.commit()
            botdb.snapshot(self.path, out)
        with sqlite3.connect(out) as con:
            self.assertEqual(con.execute("SELECT count(*) FROM players").fetchone(), (2,))

    def test_no_overwrite(self):
        with self.assertRaises(FileExistsError):
            botdb.snapshot(self.path, self.path)

    def test_corrupt_database(self):
        bad = self.path.with_name("bad.sqlite")
        bad.write_bytes(b"not SQLite")
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(botdb.main(["check", str(bad)]), 1)

    def test_missing_database_not_created(self):
        missing = self.path.with_name("missing.sqlite")
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(botdb.main(["check", str(missing)]), 1)
        self.assertFalse(missing.exists())

    def test_verify_hash(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(botdb.main(["verify", str(self.path), botdb.sha256(self.path)]),0)
            self.assertEqual(botdb.main(["verify", str(self.path),"0"*64]),1)

if __name__ == "__main__":
    unittest.main()
