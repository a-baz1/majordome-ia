# Sécurité

## Hypothèse

Un texte lu par l'agent (mail, page web, document) peut contenir des instructions cachées. On suppose que l'agent les suivra un jour. La question devient : **que peut-il faire alors ?**

## Barrières de ce dépôt

| Menace | Barrière | Test |
| --- | --- | --- |
| Résumé mensonger présenté à l'humain | Le résumé doit être identique à celui calculé | `test_un_faux_resume_ne_deplace_rien` |
| Nom d'expéditeur conçu pour tromper le lecteur | Caractères filtrés, longueur limitée | `test_un_nom_d_expediteur_ne_peut_pas_deguiser_le_resume` |
| Rejouer une validation | Une liste ne sert qu'une fois, 24 h au plus | `test_aller_et_retour`, `test_liste_perimee` |
| Perte définitive | Corbeille seulement, retour au dossier d'origine | `test_les_indesirables_reviennent_dans_les_indesirables` |
| Annoncer un succès qui n'en est pas un | L'état vient du nombre réellement déplacé | `test_panne_en_route` |
| Options glissées dans une mission | Modèle choisi dans une liste fermée | `test_l_agent_ne_choisit_pas_les_options` |
| Lien symbolique vers un fichier privé | Liens refusés à la lecture comme à l'écriture | `test_briefs_refuses`, `test_reponse_posee_en_lien` |
| Réglages cachés dans le dossier de mission | Mission refusée | `test_briefs_refuses` |
| Fuite du jeton | Absent des réponses et du journal | `test_le_jeton_n_est_ni_dans_la_reponse_ni_dans_le_journal` |
| Secret répété à l'autre personne | Écarté avant l'IA, puis relecture | `test_celui_qui_cherche_ne_voit_jamais_les_secrets` |

## Barrières de l'installation d'origine

Elles ne sont pas dans ce dépôt, mais comptent autant :

- aucun port ouvert sur Internet, administration par réseau privé ;
- agent sous un utilisateur sans privilèges, commandes dans un conteneur Docker rootless ;
- droit d'envoyer un mail **jamais demandé** au fournisseur : l'agent ne peut pas envoyer, même piégé ;
- lecture et écriture séparées, validation humaine pour les écritures sensibles ;
- tâches programmées avec moins de droits qu'une conversation, faute de personne pour valider.

## Risques qui restent

- Un script lancé par Claude dans le relais tourne sous le même utilisateur que lui : il pourrait lire le jeton de ce service. Utiliser un jeton dédié et révocable.
- Le relais a accès à Internet : le contenu d'une mission pourrait en sortir. Ne rien y mettre de sensible.
- Un secret confié sans formule reconnue n'est arrêté que par le jugement d'un modèle.
- Les listes à valider sont des fichiers sur le serveur (`MENAGE_ETAT`). Le verrou tient seulement si l'agent ne peut pas y écrire ni lancer `python -m menage_mails` lui-même : garder ce dossier et ce programme hors de son bac à sable.
- Les noms de marques dans un résumé viennent des mails : un expéditeur peut toujours usurper un nom.
- La liste des mots « importants » est imparfaite : elle évite les pertes évidentes, pas toutes.

## Signaler un problème

Ouvrir une issue sans donnée personnelle ni secret.
