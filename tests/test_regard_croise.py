import json
import unittest
from pathlib import Path

from regard_croise.filtre import APRES, AVANT, Note, demande_le_secret, separer
from regard_croise.moteur import Situation, decider

EXEMPLES = Path(__file__).parent.parent / "exemples" / "regard_croise.json"


class FauxModele:
    """Rend des réponses préparées et garde tout ce qu'on lui a montré."""

    def __init__(self, *reponses):
        self.reponses, self.vus = list(reponses), []

    def demander(self, consigne, donnees, champs):
        self.vus.append((consigne, donnees))
        return self.reponses.pop(0)


class Formules(unittest.TestCase):
    def test_reconnues(self):
        for phrase in (
            "garde ça pour toi", "garde le pour toi stp", "garde bien tout ça pour toi", "ne lui dis pas",
            "lui dis pas hein", "n'en parle pas à Sacha", "ça reste entre nous", "c'est entre toi et moi",
            "le répète pas", "faut pas lui dire", "faut pas qu'il sache", "je veux pas qu'elle soit au courant",
            "pas un mot à Sacha", "c'est une surprise", "je veux la surprendre", "idée cadeau", "sans qu'il le voie",
            "ne ressors pas ça de l'autre côté", "elle ne doit pas le savoir", "GARDE ÇA POUR TOI",
        ):
            with self.subTest(phrase):
                self.assertTrue(demande_le_secret(phrase))

    def test_phrases_ordinaires(self):
        for phrase in ("je finis à 19 h jeudi", "on mange chez mes parents samedi", "tu peux me chercher un aspirateur ?"):
            with self.subTest(phrase):
                self.assertFalse(demande_le_secret(phrase))


class Tri(unittest.TestCase):
    def test_bornes_autour_de_la_formule(self):
        t = 100_000
        faits = [Note(t - AVANT - 1, "avant"), Note(t - AVANT, "bord avant"), Note(t, "pendant"),
                 Note(t + APRES, "bord après"), Note(t + APRES + 1, "après")]
        tri = separer(faits, [Note(t, "garde ça pour toi")])
        self.assertEqual(tri.transmissibles, ["avant", "après"])
        for secret in ("bord avant", "pendant", "bord après"):
            self.assertIn(secret, tri.secrets)

    def test_faits_confies_avant_la_regle(self):
        tri = separer([Note(10, "ancien"), Note(20, "nouveau")], [], depuis=15)
        self.assertEqual((tri.transmissibles, tri.secrets), (["nouveau"], []))

    def test_fait_qui_parle_lui_meme_de_surprise(self):
        tri = separer([Note(1, "Sacha prépare une surprise")], [])
        self.assertEqual(tri.transmissibles, [])


class Moteur(unittest.TestCase):
    def situation(self, **k):
        return Situation(**{"pour": "Camille", "autre": "Sacha", "faits": ["un fait"], "secrets": ["LE SECRET"], **k})

    def test_sans_fait_aucun_appel(self):
        modele = FauxModele()
        self.assertEqual(decider(self.situation(faits=[]), modele).message, "")
        self.assertEqual(modele.vus, [])

    def test_celui_qui_cherche_ne_voit_jamais_les_secrets(self):
        modele = FauxModele({"fait_utilise": "un fait", "message": "Une idée."}, {"raison": "", "accepte": True})
        self.assertEqual(decider(self.situation(), modele).message, "Une idée.")
        self.assertNotIn("LE SECRET", str(modele.vus[0]))
        self.assertIn("LE SECRET", str(modele.vus[1]))

    def test_message_vide_pas_de_relecture(self):
        modele = FauxModele({"fait_utilise": "", "message": "  "})
        self.assertEqual(decider(self.situation(), modele).message, "")
        self.assertEqual(len(modele.vus), 1)

    def test_tout_sauf_un_vrai_oui_est_un_refus(self):
        for reponse in (False, None, "oui", 1):
            with self.subTest(reponse):
                modele = FauxModele({"fait_utilise": "", "message": "Une idée."}, {"raison": "", "accepte": reponse})
                self.assertEqual(decider(self.situation(), modele).message, "")


class Exemples(unittest.TestCase):
    def test_le_secret_demande_est_ecarte(self):
        situations = {s["nom"]: s for s in json.loads(EXEMPLES.read_text(encoding="utf-8"))}
        s = situations["secret demandé"]
        tri = separer([Note(**n) for n in s["faits"]], [Note(**n) for n in s["messages"]])
        self.assertEqual(tri.transmissibles, ["Sacha cherche une recette de gratin."])


if __name__ == "__main__":
    unittest.main()
