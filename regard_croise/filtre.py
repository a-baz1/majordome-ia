"""Premier filtre : un programme, pas une IA.

Ce qui entoure une formule comme « garde ça pour toi » est écarté ici. Le modèle qui cherche
les idées ne reçoit donc jamais ces faits : il ne peut pas les laisser échapper.
Le filtre préfère écarter trop que pas assez.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

AVANT = 15 * 60  # secondes écartées avant la formule : elle vise souvent le message précédent
APRES = 10 * 60  # et après : un fait est parfois enregistré avec un peu de retard

FORMULES = re.compile(
    r"""
      \bgarde[sz]?\b.{0,25}\b(pour|entre)\s+(toi|nous|moi)\b
    | \bentre\s+(nous|toi\s+et\s+moi)\b
    | \bpas\s+un\s+mot\b | \bmotus\b | \bdiscr[eè]t | \bsecr[eè]t
    | \bsurpr(is|en) | \bcadeau | \bconfiden
    | \b(dis|dit|dites|dire|parle[rsz]?|r[eé]p[eè]te[rsz]?|raconte[rsz]?|montre[rsz]?|note[rsz]?|transmet\w*|ressor\w*)
      \b.{0,20}\b(pas|rien|jamais)\b
    | \b(pas|rien|jamais)\s+(le\s+|lui\s+|en\s+|à\s+)*(dire|parler|r[eé]p[eé]ter|raconter|montrer|transmettre)\b
    | \b(sache|savoir|courant)\b.{0,12}\bpas\b
    | \bne\b.{0,12}\b(sache|savoir)\b
    | \bsans\s+qu.?(il|elle)\b
    | \bpas\b.{0,25}\b(sache|savoir|au\s+courant)\b
    """,
    re.IGNORECASE | re.VERBOSE,
)


@dataclass(frozen=True)
class Note:
    """Un fait retenu ou un message reçu, avec son instant en secondes."""

    instant: float
    texte: str


@dataclass
class Tri:
    transmissibles: list[str] = field(default_factory=list)
    secrets: list[str] = field(default_factory=list)


def demande_le_secret(texte: str) -> bool:
    return FORMULES.search(texte) is not None


def separer(faits: list[Note], messages: list[Note], depuis: float = 0) -> Tri:
    """Sépare ce qui peut passer de l'autre côté des secrets.

    Un fait antérieur à `depuis` n'est ni transmis ni traité comme un secret : il a été confié
    avant que la personne connaisse la règle.
    """
    alertes = [m.instant for m in messages if demande_le_secret(m.texte)]
    tri = Tri()
    for fait in faits:
        protege = any(a - AVANT <= fait.instant <= a + APRES for a in alertes)
        if protege or demande_le_secret(fait.texte):
            tri.secrets.append(fait.texte)
        elif fait.instant >= depuis:
            tri.transmissibles.append(fait.texte)
    for alerte in alertes:
        tri.secrets += [m.texte[:500] for m in messages if alerte - AVANT <= m.instant <= alerte + 120]
    tri.secrets = list(dict.fromkeys(tri.secrets))
    return tri
