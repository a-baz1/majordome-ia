"""Préparer une liste, la faire valider, l'exécuter, l'annuler.

Le verrou : l'humain valide un résumé écrit par ce programme. Si l'agent en présente un autre,
même à un caractère près, rien ne bouge. Il ne peut donc pas annoncer 50 mails et en jeter 5 000.
"""
from __future__ import annotations

import collections
import datetime
import fcntl
import json
import os
import re
import secrets
import time
from collections.abc import Iterator
from contextlib import contextmanager

from .boite import CORBEILLE, Boite, Mail

MAXIMUM = 5000
VALIDITE = 24 * 3600
PAQUET = 200
DOSSIERS = {"reception": "boîte de réception", "indesirables": "indésirables"}

IMPORTANT = re.compile(
    r"factur|commande|contrat|confirm|re[cç]u\b|paiement|pr[ée]l[èe]vement|rembours|billet|r[ée]servation"
    r"|mot de passe|password|livraison|garantie|r[ée]sili|[ée]ch[ée]ance|order|invoice|receipt|payment|ticket"
    r"|convocation|dossier|attestation|s[ée]curit[ée]|security|connexion|cl[ôo]ture|entretien|candidature"
    r"|bulletin|imp[ôo]t|cessation|important",
    re.IGNORECASE,
)
MESSAGERIES_PERSONNELLES = {
    "gmail.com", "hotmail.com", "hotmail.fr", "outlook.com", "outlook.fr", "live.fr", "live.com", "icloud.com",
    "yahoo.fr", "yahoo.com", "orange.fr", "free.fr", "laposte.net", "protonmail.com", "proton.me", "bluewin.ch",
}


class Refus(ValueError):
    """Demande refusée, avec une raison que l'agent peut lire."""


class Menage:
    def __init__(self, boite: Boite, etat: str) -> None:
        self._boite = boite
        self._etat = etat
        os.makedirs(etat, mode=0o700, exist_ok=True)

    # --- Lecture seule -------------------------------------------------------

    def apercu(self, dossier: str = "reception", minimum: int = 5) -> list[dict]:
        groupes: dict[str, list[Mail]] = collections.defaultdict(list)
        for m in self._boite.lister():
            if m.dossier == dossier:
                groupes[m.adresse].append(m)
        gros = sorted((g for g in groupes.values() if len(g) >= minimum), key=len, reverse=True)
        return [
            {"adresse": g[0].adresse, "nom": g[0].nom, "mails": len(g), "dernier": max(m.date for m in g),
             "peut_etre_importants": sum(bool(IMPORTANT.search(m.objet)) for m in g)}
            for g in gros[:60]
        ]

    def preparer(self, expediteurs: list[str], avant: str = "", dossier: str = "reception",
                 inclure_importants: bool = False) -> dict:
        """Calcule une liste et son résumé. Rien n'est déplacé."""
        if dossier not in DOSSIERS:
            raise Refus("dossier inconnu")
        voulus = [e.strip().lower() for e in expediteurs if e.strip()]
        if not voulus and dossier != "indesirables":
            raise Refus("donner au moins un expéditeur")
        for e in voulus:
            if "@" not in e:
                raise Refus("un expéditeur est une adresse exacte, ou @domaine.fr")
            if e.startswith("@") and e[1:] in MESSAGERIES_PERSONNELLES:
                raise Refus("messagerie personnelle : donner les adresses exactes")
        if avant:
            datetime.date.fromisoformat(avant)

        pris, importants, suivis = [], 0, 0
        for m in self._boite.lister():
            if m.dossier != dossier or (avant and m.date >= avant):
                continue
            if voulus and not any(_correspond(m.adresse, e) for e in voulus):
                continue
            if m.suivi:
                suivis += 1
            elif IMPORTANT.search(m.objet) and not inclure_importants:
                importants += 1
            else:
                pris.append(m)
        if len(pris) > MAXIMUM:
            raise Refus(f"{len(pris)} mails : {MAXIMUM} au plus par liste")
        if not pris:
            return {"mails": 0, "ecartes_importants": importants, "ecartes_suivis": suivis}

        numero = secrets.token_hex(4)
        resume = _resumer(pris, dossier, inclure_importants)
        self._ecrire(numero, {"resume": resume, "cree": time.time(), "etat": "prête",
                              "origine": {m.id: m.dossier for m in pris}, "faits": []})
        return {"liste": numero, "mails": len(pris), "resume": resume,
                "ecartes_importants": importants, "ecartes_suivis": suivis}

    def etat(self, numero: str) -> dict:
        d = self._lire(numero)
        return {"etat": d["etat"], "a_la_corbeille": len(d["faits"]), "total": len(d["origine"])}

    # --- Actions, après validation humaine -----------------------------------

    def autoriser(self, numero: str, resume: str, annuler: bool = False) -> None:
        """Vérifie que ce qui a été validé est exactement ce qui sera fait, et réserve la liste."""
        with self._verrou():  # deux demandes simultanées ne peuvent pas prendre la même liste
            d = self._lire(numero)
            if resume.strip() != d["resume"]:
                raise Refus("le résumé ne correspond pas à la liste")
            if annuler:
                if not d["faits"]:
                    raise Refus("rien à remettre pour cette liste")
            elif d["etat"] != "prête":
                raise Refus("liste déjà utilisée : en préparer une nouvelle")
            elif time.time() - d["cree"] > VALIDITE:
                raise Refus("liste de plus de 24 h : en préparer une nouvelle")
            d["etat"] = "en cours"
            self._ecrire(numero, d)

    def executer(self, numero: str, annuler: bool = False) -> dict:
        d = self._lire(numero)
        if d["etat"] != "en cours":
            raise Refus("liste non autorisée")
        faits = set(d["faits"])
        a_faire = [i for i in d["origine"] if (i in faits) == annuler]
        for k in range(0, len(a_faire), PAQUET):
            lot = a_faire[k:k + PAQUET]
            deplaces = self._boite.deplacer({i: d["origine"][i] if annuler else CORBEILLE for i in lot})
            faits = faits - deplaces if annuler else faits | deplaces
            d["faits"] = sorted(faits)
            self._ecrire(numero, d)  # après chaque paquet : une coupure ne perd pas le compte
        complet = not faits if annuler else len(faits) == len(d["origine"])
        d["etat"] = ("remise en place" if annuler else "finie") if complet else "incomplète"
        self._ecrire(numero, d)
        return self.etat(numero)

    # --- Fichiers ------------------------------------------------------------

    def _chemin(self, numero: str) -> str:
        if not re.fullmatch(r"[0-9a-f]{8}", numero):
            raise Refus("numéro de liste inconnu")
        return os.path.join(self._etat, numero + ".json")

    def _lire(self, numero: str) -> dict:
        try:
            with open(self._chemin(numero), encoding="utf-8") as f:
                return json.load(f)
        except FileNotFoundError:
            raise Refus("liste inconnue : la préparer d'abord") from None

    def _ecrire(self, numero: str, donnees: dict) -> None:
        chemin = self._chemin(numero)
        fd = os.open(chemin + ".tmp", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(donnees, f, ensure_ascii=False)
        os.replace(chemin + ".tmp", chemin)

    @contextmanager
    def _verrou(self) -> Iterator[None]:
        with open(os.path.join(self._etat, "verrou"), "w") as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            yield


def _correspond(adresse: str, voulu: str) -> bool:
    if not voulu.startswith("@"):
        return adresse == voulu
    return adresse.endswith(voulu) or adresse.endswith("." + voulu[1:])


def _resumer(mails: list[Mail], dossier: str, avec_importants: bool) -> str:
    """Le texte que l'humain valide. Les noms d'expéditeurs viennent d'inconnus : ils sont nettoyés."""
    compte = collections.Counter(re.sub(r"[^\w &.@-]", "", m.nom or m.adresse)[:30].strip() for m in mails)
    tete = compte.most_common(12)
    texte = (f"{len(mails)} mails ({DOSSIERS[dossier]}), du {min(m.date for m in mails)} au {max(m.date for m in mails)} : "
             + ", ".join(f"{nom} {n}" for nom, n in tete))
    if len(compte) > len(tete):
        texte += f", et {len(compte) - len(tete)} autres expéditeurs ({len(mails) - sum(n for _, n in tete)} mails)"
    if avec_importants and any(IMPORTANT.search(m.objet) for m in mails):
        texte += ". Y COMPRIS factures, commandes et comptes"
    return texte
