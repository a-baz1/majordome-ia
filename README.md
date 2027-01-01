# Majordome IA

[English version](README.en.md)

Des briques pour donner un vrai rôle à un agent IA personnel **sans lui faire confiance aveuglément**.

Elles viennent d'un majordome en service depuis décembre 2026 : un agent joignable par messagerie, allumé 24 h/24 sur un petit serveur, qui lit des mails et des agendas, retient les conversations et sert deux personnes. L'agent lui-même est un logiciel open source existant, [Hermes Agent](https://hermes-agent.nousresearch.com/docs). Ce dépôt contient ce qui a été construit autour.

## L'idée

Un agent qui lit des mails lit du texte écrit par des inconnus. Il finira par se faire piéger. La sécurité ne peut donc pas reposer sur sa prudence, seulement sur ce qui l'entoure.

Une distinction guide tout le projet :

- une **consigne** est une phrase donnée au modèle : il la suit souvent ;
- une **barrière** est imposée par un programme ou par le système : elle tient même s'il désobéit.

## Les briques

| Brique | Problème | Réponse |
| --- | --- | --- |
| [`regard_croise`](regard_croise) | Deux personnes partagent un agent. Ce que l'une lui confie pourrait aider l'autre, mais tout partager trahirait ses secrets | Un filtre sans IA écarte ce qui est signalé comme secret, une IA propose, une seconde relit. Dans le doute, silence |
| [`menage_mails`](menage_mails) | Laisser un agent jeter des milliers de mails, avec un accord humain qui a un sens | L'humain valide un résumé que l'agent ne peut pas modifier, et tout est annulable |
| [`relais`](relais) | Confier un gros travail à un modèle puissant sans donner ses clés à l'agent | Un service isolé, sous un autre utilisateur, exécute la mission et rend le résultat |
| [`sauvegarde`](sauvegarde) | Un serveur piraté efface aussi ses sauvegardes | L'ordinateur personnel vient les chercher, chiffrées, et vérifie qu'elles se restaurent |

## Essayer en une minute

Python 3.11 ou plus récent, sur Linux ou macOS. Rien à installer, aucune clé : tout tourne sur de fausses données.

```bash
python3 -m unittest discover -s tests -t .
python3 -m regard_croise exemples/regard_croise.json
```

La seconde commande montre ce que le filtre laisse passer. Pour aller jusqu'aux messages, avec de vrais appels payants à Claude :

```bash
pip install anthropic
export ANTHROPIC_API_KEY=...
python3 -m regard_croise exemples/regard_croise.json --claude
```

Pour dialoguer avec le serveur d'outils mail, sur une fausse boîte :

```bash
cp exemples/boite.json /tmp/boite.json
export MENAGE_BOITE=fichier:/tmp/boite.json MENAGE_ETAT=/tmp/menage
echo '{"jsonrpc":"2.0","id":1,"method":"tools/call","params":{"name":"apercu","arguments":{}}}' | python3 -m menage_mails lecture
```

## Vue d'ensemble

```mermaid
flowchart LR
  P[Deux personnes] --> M[Messagerie]
  subgraph S[Serveur sans port public]
    M --> A[Agent]
    A --> B[Bac à sable]
    A --> O[Outils mail, agenda, notes]
    A --> R[Relais]
    R --> C[Claude isolé]
    X[Regard croisé] --> M
  end
  S -. chiffré .-> D[Ordinateur personnel]
```

Pour aller plus loin : [architecture](docs/architecture.md), [sécurité](docs/securite.md), [essais](docs/essais.md), [décisions](docs/decisions.md).

## Limites

- Projet personnel, utilisé par deux personnes, sur une seule machine et depuis peu de temps.
- Ce dépôt est une version réécrite du code en service. Les tests automatiques couvrent cette version ; les services systemd, eux, sont à adapter et n'ont pas été installés tels quels.
- Le regard croisé s'appuie en partie sur le jugement d'un modèle. Il réduit le risque d'indiscrétion, il ne l'annule pas.
- Aucun audit de sécurité extérieur.

## Comment il a été fait

J'ai défini le besoin, les règles éliminatoires, l'architecture, les limites de sécurité et les essais, et j'ai utilisé le résultat chaque jour. **Le code et la documentation ont été écrits avec Claude Code, sous ma direction.**

## Licence

Domaine public ([Unlicense](LICENSE)).
