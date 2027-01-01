#!/usr/bin/env python3
"""Côté serveur : envoie sur la sortie standard une archive cohérente du dossier de l'agent.

Copier un fichier SQLite pendant qu'il sert peut donner une base abîmée. Les bases passent donc par
la fonction de sauvegarde de SQLite, sont contrôlées, puis remplacent les originaux dans l'archive.
"""
from __future__ import annotations

import os
import sqlite3
import sys
import tarfile
import tempfile
from typing import BinaryIO

ENTETE = b"SQLite format 3\x00"
IGNORES = {"cache", "node_modules", "venv", "__pycache__"}
ANNEXES = ("-wal", "-shm", "-journal")


def est_sqlite(chemin: str) -> bool:
    try:
        with open(chemin, "rb") as f:
            return f.read(16) == ENTETE
    except OSError:
        return False


def copier_base(source: str, cible: str) -> None:
    a = sqlite3.connect(f"file:{source}?mode=ro", uri=True, timeout=30)
    b = sqlite3.connect(cible)
    try:
        a.backup(b)
        etat = b.execute("pragma quick_check").fetchone()[0]
    finally:
        a.close()
        b.close()
    if etat != "ok":
        raise RuntimeError(f"base abîmée : {source}")


def exporter(racine: str, sortie: BinaryIO) -> int:
    """Écrit l'archive et rend le nombre de fichiers. Les liens symboliques sont gardés, jamais suivis."""
    n = 0
    with tarfile.open(fileobj=sortie, mode="w|") as archive, tempfile.TemporaryDirectory() as temporaire:
        for dossier, sous, fichiers in os.walk(racine):
            sous[:] = sorted(d for d in sous if d not in IGNORES)
            for nom in sorted(fichiers):
                chemin = os.path.join(dossier, nom)
                relatif = os.path.relpath(chemin, racine)
                if any(nom.endswith(a) and est_sqlite(chemin[: -len(a)]) for a in ANNEXES):
                    continue
                if not os.path.islink(chemin) and est_sqlite(chemin):
                    copie = os.path.join(temporaire, "base")
                    copier_base(chemin, copie)
                    archive.add(copie, arcname=relatif)
                    os.unlink(copie)
                elif os.path.islink(chemin) or os.path.isfile(chemin):
                    archive.add(chemin, arcname=relatif, recursive=False)
                else:
                    continue
                n += 1
    return n


if __name__ == "__main__":
    if len(sys.argv) != 2 or not os.path.isdir(sys.argv[1]):
        sys.exit("usage : exporter.py <dossier>")
    exporter(sys.argv[1], sys.stdout.buffer)
