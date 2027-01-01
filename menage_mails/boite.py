"""Accès à la boîte mail. Deux versions : un fichier JSON pour essayer, Outlook pour de vrai."""
from __future__ import annotations

import json
import os
import subprocess
import time
from dataclasses import asdict, dataclass
from typing import Protocol

CORBEILLE = "corbeille"


@dataclass(frozen=True)
class Mail:
    id: str
    dossier: str  # reception, indesirables ou corbeille
    adresse: str
    nom: str
    objet: str
    date: str  # AAAA-MM-JJ
    suivi: bool = False


class Boite(Protocol):
    def lister(self) -> list[Mail]: ...

    def deplacer(self, destinations: dict[str, str]) -> set[str]:
        """Déplace chaque mail vers son dossier. Rend les identifiants réellement déplacés."""
        ...

    def fermer(self) -> None: ...


class BoiteFichier:
    """Fausse boîte, dans un fichier JSON : pour la démonstration et les tests."""

    def __init__(self, chemin: str) -> None:
        self._chemin = chemin

    def _tout(self) -> list[Mail]:
        with open(self._chemin, encoding="utf-8") as f:
            return [Mail(**m) for m in json.load(f)]

    def lister(self) -> list[Mail]:
        return [m for m in self._tout() if m.dossier != CORBEILLE]

    def deplacer(self, destinations: dict[str, str]) -> set[str]:
        mails, faits = [], set()
        for m in self._tout():
            if m.id in destinations:
                m = Mail(**{**asdict(m), "dossier": destinations[m.id]})
                faits.add(m.id)
            mails.append(m)
        with open(self._chemin, "w", encoding="utf-8") as f:
            json.dump([asdict(m) for m in mails], f, ensure_ascii=False, indent=1)
        return faits

    def fermer(self) -> None:
        pass


class BoiteOutlook:
    """Outlook, par le serveur MCP local ms-365-mcp-server, déjà connecté au compte.

    Vingt opérations par appel. Le droit d'envoyer un mail n'est jamais nécessaire.
    """

    DOSSIERS = {"reception": "inbox", "indesirables": "junkemail", CORBEILLE: "deleteditems"}
    IDENTIFIANT_STABLE = {"Prefer": 'IdType="ImmutableId"'}  # sinon l'identifiant change au déplacement

    def __init__(self, commande: str) -> None:
        self._commande = commande
        self._p: subprocess.Popen | None = None  # connexion au premier besoin seulement
        self._n = 0

    def _connecter(self) -> None:
        self._p = subprocess.Popen(
            [self._commande, "--enabled-tools", "^(graph-batch|list-mail-folders)$"],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True,
        )
        self._rpc("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                                 "clientInfo": {"name": "menage", "version": "1"}})
        self._ecrire({"jsonrpc": "2.0", "method": "notifications/initialized"})
        self._renouveler_acces()

    def _ecrire(self, message: dict) -> None:
        self._p.stdin.write(json.dumps(message) + "\n")
        self._p.stdin.flush()

    def _rpc(self, methode: str, parametres: dict) -> dict:
        self._n += 1
        self._ecrire({"jsonrpc": "2.0", "id": self._n, "method": methode, "params": parametres})
        for ligne in self._p.stdout:
            try:
                reponse = json.loads(ligne)
            except ValueError:
                continue
            if reponse.get("id") == self._n:
                if "error" in reponse:
                    raise RuntimeError(str(reponse["error"])[:300])
                return reponse["result"]
        raise RuntimeError("le serveur Outlook s'est arrêté")

    def _outil(self, nom: str, arguments: dict) -> dict:
        r = self._rpc("tools/call", {"name": nom, "arguments": arguments})
        texte = "".join(c.get("text", "") for c in r["content"])
        if r.get("isError"):
            raise RuntimeError(texte[:300])
        return json.loads(texte)

    def _renouveler_acces(self) -> None:
        # Un appel par paquets ne renouvelle pas un accès expiré ; un appel ordinaire, si.
        self._outil("list-mail-folders", {"top": 1, "select": "id"})

    def fermer(self) -> None:
        if self._p:
            self._p.stdin.close()
            self._p.terminate()
            self._p.wait(timeout=10)
            self._p = None

    def _paquet(self, requetes: list[dict]) -> dict[str, dict]:
        if self._p is None:
            self._connecter()
        r = self._outil("graph-batch", {"body": {"requests": requetes}})
        return {x["id"]: x for x in r["responses"]}

    def lister(self) -> list[Mail]:
        mails: dict[str, Mail] = {}
        champs = "id,subject,from,receivedDateTime,flag"
        for dossier in ("reception", "indesirables"):
            depart = 0
            while True:
                url = (f"/me/mailFolders/{self.DOSSIERS[dossier]}/messages?$top=500&$skip={depart}"
                       f"&$orderby=receivedDateTime desc&$select={champs}")
                r = self._paquet([{"id": "1", "method": "GET", "url": url, "headers": self.IDENTIFIANT_STABLE}])["1"]
                if r["status"] >= 300:
                    raise RuntimeError(f"lecture refusée ({r['status']})")
                page = r["body"]["value"]
                for m in page:
                    de = (m.get("from") or {}).get("emailAddress") or {}
                    mails[m["id"]] = Mail(m["id"], dossier, (de.get("address") or "").lower(),
                                          (de.get("name") or "").strip(), m.get("subject") or "",
                                          m["receivedDateTime"][:10],
                                          (m.get("flag") or {}).get("flagStatus") == "flagged")
                if len(page) < 500:
                    break
                depart += 500
        return list(mails.values())

    def deplacer(self, destinations: dict[str, str]) -> set[str]:
        file, faits, essais = list(destinations), set(), 0
        while file and essais < 5:
            lot, file = file[:20], file[20:]
            reponses = self._paquet([
                {"id": str(k), "method": "POST", "url": f"/me/messages/{i}/move",
                 "headers": {**self.IDENTIFIANT_STABLE, "Content-Type": "application/json"},
                 "body": {"destinationId": self.DOSSIERS[destinations[i]]}}
                for k, i in enumerate(lot)
            ])
            a_refaire = []
            for k, r in reponses.items():
                if r["status"] in (200, 201):
                    faits.add(lot[int(k)])
                elif r["status"] in (401, 429) or r["status"] >= 500:
                    a_refaire.append(lot[int(k)])
            essais = 0 if len(a_refaire) < len(lot) else essais + 1
            if a_refaire:
                file += a_refaire
                self._renouveler_acces()
                time.sleep(2)
        return faits


def ouvrir() -> Boite:
    """MENAGE_BOITE vaut « fichier:chemin.json » ou « outlook:chemin/vers/ms-365-mcp-server »."""
    genre, _, valeur = os.environ.get("MENAGE_BOITE", "").partition(":")
    if genre == "fichier" and valeur:
        return BoiteFichier(valeur)
    if genre == "outlook" and valeur:
        return BoiteOutlook(valeur)
    raise RuntimeError("régler MENAGE_BOITE : fichier:… ou outlook:…")
