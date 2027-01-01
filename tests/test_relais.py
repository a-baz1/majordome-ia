import json
import os
import stat
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

RELAIS = Path(__file__).parent.parent / "relais"
JETON = "jeton-de-test"

FAUX_CLAUDE = """\
#!{python}
import json, os, sys, time
prompt = sys.stdin.read()
brief = open("brief.md").read()
json.dump({{"args": sys.argv[1:], "env": sorted(os.environ)}}, open("vu.json", "w"))
if "DORS" in brief: time.sleep(60)
if "ECHOUE" in brief: print(json.dumps({{"type": "result", "subtype": "error", "is_error": True, "result": "limite atteinte"}})); sys.exit(1)
print("ligne qui n'est pas du JSON")
print(json.dumps({{"type": "result", "subtype": "success", "result": "fait"}}))
"""


class Relais(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.racine = Path(temp.name)
        self.missions, self.etat = self.racine / "missions", self.racine / "etat"
        self.missions.mkdir()
        self.etat.mkdir()
        claude = self.racine / "claude"
        claude.write_text(textwrap.dedent(FAUX_CLAUDE).format(python=sys.executable))
        claude.chmod(0o755)
        self.env = {"PATH": "/usr/bin:/bin", "RELAIS_MISSIONS": str(self.missions), "RELAIS_ETAT": str(self.etat),
                    "RELAIS_CLAUDE": str(claude), "RELAIS_CONSIGNES": str(RELAIS / "consignes.md"),
                    "CLAUDE_CODE_OAUTH_TOKEN": JETON, "AUTRE_SECRET": "x"}

    def deposer(self, nom, brief="Fais un tableau.", modele=""):
        (self.missions / nom).mkdir()
        if brief is not None:
            (self.missions / nom / "brief.md").write_text(brief)
        (self.missions / f"{nom}.pret").write_text(modele)

    def lancer(self, **env):
        return subprocess.run([sys.executable, "-I", str(RELAIS / "lanceur.py")], env={**self.env, **env},
                              capture_output=True, text=True, timeout=30)

    def fin(self, nom):
        return json.loads((self.missions / f"{nom}.termine.json").read_text())

    def test_mission_reussie(self):
        self.deposer("m1", modele="sonnet")
        self.lancer()
        self.assertTrue(self.fin("m1")["reussi"])
        self.assertEqual((self.missions / "m1" / "resultat.md").read_text(), "fait\n")
        self.assertFalse((self.missions / "m1.pret").exists())
        vu = json.loads((self.missions / "m1" / "vu.json").read_text())
        self.assertEqual(vu["args"][vu["args"].index("--model") + 1], "sonnet")
        self.assertNotIn("AUTRE_SECRET", vu["env"])

    def test_l_agent_ne_choisit_pas_les_options(self):
        self.deposer("m1", modele="opus --dangerously-skip-permissions")
        self.lancer()
        vu = json.loads((self.missions / "m1" / "vu.json").read_text())
        self.assertEqual(vu["args"][vu["args"].index("--model") + 1], "opus")
        self.assertNotIn("--dangerously-skip-permissions", vu["args"])

    def test_le_jeton_n_est_ni_dans_la_reponse_ni_dans_le_journal(self):
        self.deposer("m1")
        r = self.lancer()
        ecrits = (self.missions / "m1.termine.json").read_text() + (self.etat / "journal.tsv").read_text()
        self.assertNotIn(JETON, ecrits + r.stdout + r.stderr)

    def test_echec_annonce_comme_echec(self):
        self.deposer("m1", "ECHOUE")
        self.lancer()
        self.assertFalse(self.fin("m1")["reussi"])
        self.assertIn("limite atteinte", self.fin("m1")["message"])

    def test_mission_trop_longue(self):
        self.deposer("m1", "DORS")
        self.lancer(RELAIS_DUREE_MAX="1")
        self.assertIn("arrêtée", self.fin("m1")["message"])

    def test_limite_par_jour(self):
        for i in range(3):
            self.deposer(f"m{i}")
            self.lancer(RELAIS_PAR_JOUR="2")
        self.assertEqual([self.fin(f"m{i}")["reussi"] for i in range(3)], [True, True, False])

    def test_briefs_refuses(self):
        self.deposer("sans-brief", None)
        self.deposer("reglages")
        (self.missions / "reglages" / ".claude").mkdir()
        self.deposer("lien", None)
        secret = self.racine / "secret"
        secret.write_text("contenu privé")
        (self.missions / "lien" / "brief.md").symlink_to(secret)
        for _ in range(3):
            self.lancer()
        for nom in ("sans-brief", "reglages", "lien"):
            with self.subTest(nom):
                self.assertIn("refusé", self.fin(nom)["message"])

    def test_dossier_de_mission_en_lien(self):
        ailleurs = self.racine / "ailleurs"
        ailleurs.mkdir()
        (ailleurs / "brief.md").write_text("x")
        (self.missions / "m1").symlink_to(ailleurs)
        (self.missions / "m1.pret").write_text("")
        self.lancer()
        self.assertFalse(self.fin("m1")["reussi"])

    def test_reponse_posee_en_lien(self):
        cible = self.racine / "cible"
        cible.write_text("intact")
        self.deposer("m1")
        (self.missions / "m1.termine.json").symlink_to(cible)
        self.lancer()
        self.assertEqual(cible.read_text(), "intact")
        self.assertTrue(self.fin("m1")["reussi"])

    def test_nom_refuse(self):
        (self.missions / "..pret").write_text("")
        r = self.lancer()
        self.assertNotEqual(r.returncode, 0)

    def test_deposer_puis_lancer(self):
        joint = self.racine / "donnees.csv"
        joint.write_text("a,b\n")
        code = ("import sys; sys.path.insert(0, sys.argv[1]); import deposer; "
                "print(deposer.deposer('Mon essai !', 'Une demande', [sys.argv[2]]))")
        r = subprocess.run([sys.executable, "-c", code, str(RELAIS), str(joint)], env=self.env,
                           capture_output=True, text=True, check=True)
        dossier = Path(r.stdout.strip())
        self.assertTrue(dossier.name.endswith("_Mon-essai"))
        self.assertIn("- donnees.csv", (dossier / "brief.md").read_text())
        self.assertTrue(stat.S_IMODE(os.stat(dossier).st_mode) & 0o002)  # l'autre utilisateur doit pouvoir écrire
        self.lancer()
        self.assertTrue(self.fin(dossier.name)["reussi"])


if __name__ == "__main__":
    unittest.main()
