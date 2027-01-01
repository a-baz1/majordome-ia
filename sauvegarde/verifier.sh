#!/bin/bash
# Une sauvegarde jamais restaurée n'est qu'un espoir. Ressort la dernière copie, contrôle ses bases, puis efface tout.
set -euo pipefail
: "${RESTIC_REPOSITORY:?}" "${RESTIC_PASSWORD_COMMAND:?}"
D=$(mktemp -d); trap 'rm -rf "$D"' EXIT; chmod 700 "$D"
restic dump --tag agent latest agent.tar | tar -C "$D" -xf -
echo "fichiers restaurés : $(find "$D" -type f | wc -l)"
find "$D" -type f \( -name '*.db' -o -name '*.sqlite' \) -print0 | while IFS= read -r -d '' base; do
  echo "$(sqlite3 "$base" 'pragma integrity_check' | head -1)  ${base#"$D"/}"
done
