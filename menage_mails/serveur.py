"""Serveur MCP minimal (stdio, bibliothèque standard), en deux moitiés à déclarer séparément à l'agent.

python -m menage_mails lecture     voir et préparer : peut être appelé librement
python -m menage_mails corbeille   déplacer ou annuler : doit exiger une validation humaine à chaque appel
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import Any

from .boite import ouvrir
from .listes import DOSSIERS, Menage, Refus

ETAT = os.environ.get("MENAGE_ETAT", os.path.expanduser("~/.local/state/menage-mails"))


@contextmanager
def menage() -> Iterator[Menage]:
    boite = ouvrir()
    try:
        yield Menage(boite, ETAT)
    finally:
        boite.fermer()


def _lire(nom: str, **arguments: Any) -> Any:
    with menage() as m:
        return getattr(m, nom)(**arguments)


def _lancer(numero: str, resume: str, annuler: bool) -> dict:
    with menage() as m:
        m.autoriser(numero, resume, annuler)
    # En arrière-plan : quelques milliers de mails dépassent le délai d'un appel d'outil.
    subprocess.Popen([sys.executable, "-m", "menage_mails", "travail", numero, "annuler" if annuler else "corbeille"],
                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                     start_new_session=True)
    return {"etat": "en cours", "info": "vérifier avec l'outil etat avant d'annoncer que c'est fini"}


_TEXTE = {"type": "string"}
_DOSSIER = {"type": "string", "enum": list(DOSSIERS)}
_LISTE = {"liste": _TEXTE, "resume": {**_TEXTE, "description": "Le résumé rendu par preparer, à l'identique"}}

Outil = tuple[str, dict, list[str], Callable[..., Any]]
OUTILS: dict[str, dict[str, Outil]] = {
    "lecture": {
        "apercu": ("Expéditeurs classés par nombre de mails. Ne modifie rien.",
                   {"dossier": _DOSSIER, "minimum": {"type": "integer", "minimum": 1}}, [],
                   lambda **a: _lire("apercu", **a)),
        "preparer": ("Prépare une liste à jeter, sans rien déplacer. Mails suivis et importants écartés.",
                     {"expediteurs": {"type": "array", "items": _TEXTE, "maxItems": 300},
                      "avant": {**_TEXTE, "description": "AAAA-MM-JJ, exclu"}, "dossier": _DOSSIER,
                      "inclure_importants": {"type": "boolean"}}, ["expediteurs"],
                     lambda **a: _lire("preparer", **a)),
        "etat": ("Avancement d'une liste.", {"liste": _TEXTE}, ["liste"],
                 lambda liste: _lire("etat", numero=liste)),
    },
    "corbeille": {
        "mettre_corbeille": ("Met une liste préparée à la corbeille. Récupérable.", _LISTE, ["liste", "resume"],
                             lambda liste, resume: _lancer(liste, resume, False)),
        "remettre": ("Remet chaque mail d'une liste dans son dossier d'origine.", _LISTE, ["liste", "resume"],
                     lambda liste, resume: _lancer(liste, resume, True)),
    },
}


def _decrire(mode: str) -> list[dict]:
    return [{"name": nom, "description": d,
             "inputSchema": {"type": "object", "properties": p, "required": r, "additionalProperties": False},
             "annotations": {"readOnlyHint": mode == "lecture", "destructiveHint": mode != "lecture"}}
            for nom, (d, p, r, _) in OUTILS[mode].items()]


def repondre(mode: str, methode: str, parametres: dict) -> dict:
    if methode == "initialize":
        return {"protocolVersion": parametres.get("protocolVersion", "2025-06-18"), "capabilities": {"tools": {}},
                "serverInfo": {"name": "menage-" + mode, "version": "1"}}
    if methode == "ping":
        return {}
    if methode == "tools/list":
        return {"tools": _decrire(mode)}
    if methode == "tools/call" and parametres.get("name") in OUTILS[mode]:
        try:
            r = OUTILS[mode][parametres["name"]][3](**(parametres.get("arguments") or {}))
            return {"content": [{"type": "text", "text": json.dumps(r, ensure_ascii=False)}]}
        except Refus as e:
            texte = f"Refusé : {e}"
        except Exception as e:  # noqa: BLE001 - le détail pourrait contenir une donnée privée
            texte = f"Erreur : {type(e).__name__}"
        return {"content": [{"type": "text", "text": texte}], "isError": True}
    raise LookupError(methode)


def servir(mode: str) -> None:
    for ligne in sys.stdin:
        try:
            demande = json.loads(ligne)
        except ValueError:
            continue
        if "id" not in demande:
            continue
        reponse: dict[str, Any] = {"jsonrpc": "2.0", "id": demande["id"]}
        try:
            reponse["result"] = repondre(mode, demande.get("method", ""), demande.get("params") or {})
        except LookupError:
            reponse["error"] = {"code": -32601, "message": "méthode inconnue"}
        print(json.dumps(reponse, ensure_ascii=False), flush=True)
