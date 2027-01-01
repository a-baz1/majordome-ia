#!/bin/bash
# Côté ordinateur personnel : vient chercher la sauvegarde et la chiffre avec restic.
# C'est l'ordinateur qui tire : un serveur piraté ne peut pas effacer les copies.
#
# Réglages attendus dans l'environnement :
#   SERVEUR                  alias SSH du serveur
#   DOSSIER_AGENT            dossier à sauvegarder sur le serveur
#   RESTIC_REPOSITORY        dépôt local
#   RESTIC_PASSWORD_COMMAND  commande qui lit le mot de passe dans le trousseau du système
set -euo pipefail
: "${SERVEUR:?}" "${DOSSIER_AGENT:?}" "${RESTIC_REPOSITORY:?}" "${RESTIC_PASSWORD_COMMAND:?}"

restic backup --quiet --tag agent --stdin-filename agent.tar --stdin-from-command -- \
  ssh -o BatchMode=yes -o ConnectTimeout=20 "$SERVEUR" "python3 -I sauvegarde/exporter.py '$DOSSIER_AGENT'"
restic forget --quiet --tag agent --keep-daily 7 --keep-weekly 4 --keep-monthly 6 --prune
restic check --quiet --read-data-subset=5%
echo "sauvegarde réussie"
