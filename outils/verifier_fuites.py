#!/usr/bin/env python3
"""Cherche des secrets ou des données personnelles avant de publier. Code 1 s'il trouve quelque chose.

    python3 outils/verifier_fuites.py [--mots ../mots-prives.txt]

La liste de mots privés (prénoms, lieux, nom du serveur…) reste hors du dépôt : elle est elle-même une fuite.
"""
from __future__ import annotations

import argparse
import re
import sys
import unicodedata
from pathlib import Path

RACINE = Path(__file__).resolve().parent.parent
MOTIFS = {
    "clé ou jeton": r"sk-ant-[\w-]{8,}|gh[pousr]_\w{20,}|ntn_\w{20,}|secret_\w{20,}|AKIA[0-9A-Z]{16}|\b\d{8,10}:[\w-]{35}\b",
    "clé privée": r"-----BEGIN [A-Z ]*PRIVATE KEY-----",
    "identifiant": r"\b[0-9a-f]{8}-?[0-9a-f]{4}-?[0-9a-f]{4}-?[0-9a-f]{4}-?[0-9a-f]{12}\b",
    "adresse IP": r"\b(?:\d{1,3}\.){3}\d{1,3}\b",
    "adresse mail": r"\b[\w.+-]+@[\w-]+(?:\.[\w-]+)+\b",
    "dossier personnel": r"/(?:Users|home)/(?!AGENT\b)\w+",
}
PERMIS = re.compile(
    r"^(127\.0\.0\.\d+|10\.0\.0\.0|172\.16\.0\.0|192\.168\.0\.0|100\.64\.0\.0)$"  # plages privées documentées
    r"|@([\w-]+\.)*example$|@(news\.)?(faux)?exemple\.ch$|@domaine\.fr$"
)


def simplifier(texte: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", texte.lower()) if not unicodedata.combining(c))


def chercher(racine: Path, mots: list[str]) -> list[str]:
    trouves = []
    prives = re.compile(r"\b(" + "|".join(map(re.escape, mots)) + r")\b") if mots else None
    for fichier in sorted(racine.rglob("*")):
        relatif = fichier.relative_to(racine)
        if not fichier.is_file() or {".git", "__pycache__", ".venv"} & set(relatif.parts):
            continue
        try:
            texte = fichier.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            trouves.append(f"{relatif} : fichier illisible, à regarder à la main")
            continue
        for n, ligne in enumerate([str(relatif), *texte.splitlines()]):  # ligne 0 : le nom du fichier
            for genre, motif in MOTIFS.items():
                trouves += [f"{relatif}:{n} : {genre}" for m in re.finditer(motif, ligne) if not PERMIS.search(m[0])]
            if prives and prives.search(simplifier(ligne)):
                trouves.append(f"{relatif}:{n} : mot privé")
    return trouves


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mots", type=Path)
    args = ap.parse_args()
    mots = []
    if args.mots:
        mots = [simplifier(m.strip()) for m in args.mots.read_text(encoding="utf-8").splitlines() if m.strip()]
    trouves = chercher(RACINE, mots)
    print("\n".join(trouves) or "rien trouvé")  # jamais la valeur : ce journal peut devenir public
    sys.exit(1 if trouves else 0)


if __name__ == "__main__":
    main()
