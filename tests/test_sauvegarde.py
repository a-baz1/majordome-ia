import io
import os
import sqlite3
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent / "sauvegarde"))
from exporter import exporter  # noqa: E402


class Exporter(unittest.TestCase):
    def test_base_ouverte_et_non_enregistree_au_propre(self):
        with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as sortie:
            racine = Path(d)
            (racine / "notes.md").write_text("bonjour")
            (racine / "cache").mkdir()
            (racine / "cache" / "inutile").write_text("x")
            os.symlink("/etc/hosts", racine / "lien")
            base = sqlite3.connect(racine / "etat.db")
            self.addCleanup(base.close)
            base.execute("pragma journal_mode=wal")
            base.execute("create table t(x)")
            base.execute("insert into t values (42)")
            base.commit()  # la donnée est encore dans etat.db-wal, pas dans etat.db

            tampon = io.BytesIO()
            self.assertEqual(exporter(d, tampon), 3)
            tampon.seek(0)
            with tarfile.open(fileobj=tampon) as archive:
                self.assertEqual(sorted(archive.getnames()), ["etat.db", "lien", "notes.md"])
                self.assertTrue(archive.getmember("lien").issym())  # jamais suivi
                archive.extract("etat.db", sortie, filter="data")
            copie = sqlite3.connect(Path(sortie) / "etat.db")
            self.addCleanup(copie.close)
            self.assertEqual(copie.execute("select x from t").fetchone(), (42,))


if __name__ == "__main__":
    unittest.main()
