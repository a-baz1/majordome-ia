# Relais

`deposer.py` tourne chez l'agent, `lanceur.py` sous un autre utilisateur du système.

## Installer (Linux avec systemd)

Exemple à adapter, à relire avant de l'exécuter. Il n'a pas été essayé tel quel sur un serveur vierge.

1. Créer l'utilisateur `relais`, sans mot de passe ni shell, et ses dossiers `/var/lib/relais` et `/var/lib/missions`.
2. Installer Claude Code dans une **version fixée** sous `/opt/relais/claude`, puis copier `lanceur.py` et `consignes.md` dans `/opt/relais`, propriété de root.
3. Écrire le jeton dans `/etc/relais/jeton.env`, en 600, propriété de root :
   `CLAUDE_CODE_OAUTH_TOKEN=…` (abonnement personnel) ou `ANTHROPIC_API_KEY=…`.
4. Remplacer `AGENT` et `ADRESSE_PUBLIQUE` dans `systemd/`, puis activer `relais.path`.

Un abonnement Claude est personnel. **Pour servir plusieurs personnes, utiliser une clé API.**

## Réglages

| Variable | Défaut | Rôle |
| --- | --- | --- |
| `RELAIS_MISSIONS` | `/srv/missions` | Dossier d'échange |
| `RELAIS_ETAT` | `/var/lib/missions` | Journal et verrou |
| `RELAIS_CLAUDE` | `/opt/relais/claude/…` | Programme Claude Code |
| `RELAIS_CONSIGNES` | `/opt/relais/consignes.md` | Consignes ajoutées |
| `RELAIS_DUREE_MAX` | `1800` | Secondes par mission |
| `RELAIS_PAR_JOUR` | `5` | Missions par jour |
| `RELAIS_SOURCE` | vide | Chemin réel attendu du dossier monté |
