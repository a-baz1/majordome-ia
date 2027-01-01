"""Appel à Claude, avec une réponse dont la forme est imposée."""
from __future__ import annotations

import json
import os
from typing import Any


class Claude:
    def __init__(self, nom: str | None = None) -> None:
        import anthropic  # dépendance facultative : les tests n'en ont pas besoin

        self._client = anthropic.Anthropic()  # clé lue dans l'environnement
        self._nom = nom or os.environ.get("REGARD_CROISE_MODELE", "claude-sonnet-5-6")

    def demander(self, consigne: str, donnees: dict[str, Any], champs: dict[str, str]) -> dict[str, Any]:
        schema = {
            "type": "object",
            "properties": {nom: {"type": genre} for nom, genre in champs.items()},
            "required": list(champs),
            "additionalProperties": False,
        }
        reponse = self._client.messages.create(
            model=self._nom,
            max_tokens=16000,
            system=consigne,
            messages=[{"role": "user", "content": json.dumps(donnees, ensure_ascii=False, indent=1)}],
            output_config={"effort": "medium", "format": {"type": "json_schema", "schema": schema}},
        )
        if reponse.stop_reason != "end_turn":
            raise RuntimeError(f"réponse inutilisable : {reponse.stop_reason}")
        return json.loads(next(b.text for b in reponse.content if b.type == "text"))
