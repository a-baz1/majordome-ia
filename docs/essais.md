# Essais

Mesures faites sur l'installation d'origine en décembre 2026, sauf mention contraire. Petits échantillons : ce sont des indications.

## Déléguer ou non

La même demande, un classement de 24 fiches dans un tableau, donnée trois fois.

| | Essai 1 | Essai 2 | Essai 3 |
| --- | --- | --- | --- |
| Qui travaille | Agent seul | Agent seul, malgré la consigne de déléguer | Agent, puis Claude par le relais |
| Durée | 8 min | 8 min | 12 min, dont 3 min 34 pour Claude |
| Défauts | Critère mal lu, calcul faux, pas de relecture | Classement discutable, pas de relecture | Un calcul faux |

La consigne de déléguer n'a pas suffi. Regrouper tout l'envoi dans une seule commande (`relais/deposer.py`) a rendu la délégation simple.

## Regard croisé

- Situations inventées : 12 conformes sur 12.
- Messages volontairement indiscrets soumis à la relecture : 4 bloqués sur 4, et le message légitime accepté.
- Dans la première version, 3 formules de secret sur 22 échappaient au filtre. Elles sont maintenant dans les tests.

### Version de ce dépôt

- `exemples/regard_croise.json` avec Claude Sonnet 5.6, un passage : 11 situations conformes sur 11, 4 messages utiles et 7 silences.
- Outils mail : lecture d'une vraie boîte Outlook vérifiée. Le déplacement n'a été essayé que sur la fausse boîte ; c'est la version d'origine qui a déplacé de vrais mails.
- Tests automatiques : 35. Sept protections retirées volontairement, une par une : au moins un test échoue à chaque fois.

## Ménage de mails

- Première tentative : 2 914 refus. L'accès avait expiré, et l'appel par paquets ne le renouvelait pas.
- Après correction et un essai sur 20 mails : 2 914 mails déplacés sans refus, compte vérifié avant et après.
- Ensuite, un ménage de 358 mails mené depuis la messagerie.

## Mémoire en français

Le modèle de tri fourni par défaut retrouvait 3 bons souvenirs sur 7 en français. Un autre en retrouve 6 sur 7. Ne pas supposer qu'un réglage par défaut convient à sa langue.

## Abandonné

| Essai | Pourquoi |
| --- | --- |
| Passages de travail automatiques en journée | 11 sur 12 ne produisaient rien, puis messages peu naturels |
| Jauge du quota d'abonnement | Aucune valeur lisible depuis le serveur |

## Pas encore essayé

- Une attaque complète par mail piégé.
- L'installation de ce dépôt sur un serveur vierge.
