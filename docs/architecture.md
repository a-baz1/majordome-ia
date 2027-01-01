# Architecture

## Qui fait quoi

| Pièce | Rôle | Modèle |
| --- | --- | --- |
| Agent | Parle, comprend, choisit, relit, rend le résultat | Moyen |
| Tâches programmées, tri, résumés | Routine | Petit |
| Claude, par le relais | Gros travaux : recherche, tableaux, documents | Grand |
| Transport, surveillance, contrôles | Tout ce qui doit arriver à coup sûr | **Aucun** |

Deux principes : le bon modèle au bon endroit, et pas de modèle quand un programme suffit.

## Une mission confiée au relais

```mermaid
sequenceDiagram
  participant A as Agent (bac à sable)
  participant D as Dossier des missions
  participant R as Relais (autre utilisateur)
  participant C as Claude Code
  A->>D: brief.md, puis nom.pret
  D-->>R: systemd détecte nom.pret
  R->>R: vérifie nom, dossier, limites
  R->>C: lance avec des outils et droits fixés
  C->>D: fichiers et resultat.md
  R->>D: nom.termine.json
  D-->>A: lit le résultat
```

- L'agent choisit le contenu de la demande et, au plus, entre deux modèles. Rien d'autre.
- Le jeton est lu par systemd dans un fichier que l'agent ne peut pas ouvrir.
- Le service ne voit que le dossier des missions, et ne joint pas le réseau privé.
- Une mission à la fois, une durée maximale et un nombre par jour : une boucle ne vide pas le quota.

## Un ménage de mails

```mermaid
sequenceDiagram
  participant H as Humain
  participant A as Agent
  participant L as Outils « lecture »
  participant C as Outils « corbeille »
  A->>L: preparer(expéditeurs)
  L-->>A: numéro et résumé calculé
  A->>C: mettre_corbeille(numéro, résumé)
  C-->>H: demande de validation, avec le résumé
  H->>C: accord
  C->>C: résumé identique ? sinon refus
  C-->>A: en cours, puis état réel
```

Les deux moitiés sont deux serveurs distincts. L'agent appelle librement la première. La seconde doit être déclarée comme exigeant une validation à chaque appel : **c'est l'application de l'agent qui pose la question, pas ce dépôt**.

## Le regard croisé

1. **Filtre, sans IA.** Autour d'une formule comme « garde ça pour toi », tout est écarté : 15 minutes avant, 10 minutes après.
2. **Recherche.** Un modèle cherche une idée utile dans les faits restants. Il ne reçoit pas ce que le filtre a écarté.
3. **Relecture.** Un second appel compare le message aux secrets et refuse dans le doute.
4. **Livraison** à une seule personne. Le plus souvent, il n'y a rien à dire.

Dans l'installation d'origine, seuls les faits confiés après l'accord des deux personnes peuvent passer. C'est le rôle du paramètre `depuis`.
