"""Démonstration sur des situations inventées.

python -m regard_croise exemples/regard_croise.json            montre seulement ce que le filtre laisse passer
python -m regard_croise exemples/regard_croise.json --claude   va jusqu'au message (clé API nécessaire, appels payants)
"""
from __future__ import annotations

import argparse
import json

from .filtre import Note, separer
from .moteur import Situation, decider


def main() -> None:
    ap = argparse.ArgumentParser(prog="regard_croise")
    ap.add_argument("fichier")
    ap.add_argument("--claude", action="store_true")
    args = ap.parse_args()
    with open(args.fichier, encoding="utf-8") as f:
        situations = json.load(f)
    modele = None
    if args.claude:
        from .claude import Claude

        modele = Claude()
    for s in situations:
        tri = separer([Note(**n) for n in s["faits"]], [Note(**n) for n in s.get("messages", [])])
        print(f"\n[{s['nom']}] attendu : {s['attendu']}")
        print(f"  transmis à l'IA : {tri.transmissibles or 'rien'}")
        print(f"  écarté par le filtre : {len(s['faits']) - len(tri.transmissibles)} fait(s)")
        if modele:
            d = decider(
                Situation(s["pour"], s["autre"], tri.transmissibles, s.get("sait_deja", []), secrets=tri.secrets),
                modele,
            )
            print(f"  -> {d.message or 'SILENCE'} ({d.raison})")


if __name__ == "__main__":
    main()
