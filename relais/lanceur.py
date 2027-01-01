#!/usr/bin/python3
"""Lance UNE mission Claude Code pour un agent, sous un autre utilisateur du système.

L'agent dépose <missions>/<nom>/brief.md, puis crée <missions>/<nom>.pret.
Le lanceur écrit <missions>/<nom>.termine.json.
L'agent ne choisit ni les outils, ni les droits, ni les options, et ne voit jamais le jeton.

Le dossier des missions est écrit par un agent qui a pu être piégé : tout ce qui s'y trouve est
une donnée hostile. Liens symboliques, fichiers spéciaux et réglages cachés sont refusés.
"""
from __future__ import annotations

import datetime
import fcntl
import json
import os
import re
import signal
import stat
import subprocess
import sys
import time

MISSIONS = os.environ.get("RELAIS_MISSIONS", "/srv/missions")
ETAT = os.environ.get("RELAIS_ETAT", "/var/lib/missions")
CLAUDE = os.environ.get("RELAIS_CLAUDE", "/opt/relais/claude/node_modules/.bin/claude")
CONSIGNES = os.environ.get("RELAIS_CONSIGNES", "/opt/relais/consignes.md")
DUREE_MAX = int(os.environ.get("RELAIS_DUREE_MAX", "1800"))
PAR_JOUR = int(os.environ.get("RELAIS_PAR_JOUR", "5"))
SOURCE = os.environ.get("RELAIS_SOURCE", "")  # chemin réel attendu du dossier monté

NOM = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,79}")
MODELES = {"": "opus", "opus": "opus", "sonnet": "sonnet"}
OUTILS = "Read,Write,Edit,Glob,Grep,WebSearch,WebFetch,Bash"
AUTORISES = ["Read", "Write", "Edit", "Glob", "Grep", "WebSearch", "WebFetch", "Bash(python3 *)", "Bash(soffice *)"]
TRANSMIS = ("CLAUDE_CODE_OAUTH_TOKEN", "ANTHROPIC_API_KEY", "HOME", "TZ")
PROMPT = ("Ta mission est décrite dans brief.md, dans le dossier courant. Lis-le en entier, "
          "fais le travail dans ce dossier, puis termine par resultat.md.")


def montage_attendu() -> bool:
    """Faux si le dossier monté a été détourné par un lien symbolique avant le démarrage du service."""
    if not SOURCE:
        return True
    with open("/proc/self/mountinfo", encoding="utf-8") as f:
        racines = [ligne.split()[3] for ligne in f if ligne.split()[4] == MISSIONS]
    return bool(racines) and racines[-1] == SOURCE


def lire(chemin: str, limite: int) -> str:
    fd = os.open(chemin, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as f:
        if not stat.S_ISREG(os.fstat(f.fileno()).st_mode):
            raise OSError("pas un fichier ordinaire")
        return f.read(limite).decode("utf-8", "replace")


def ecrire(chemin: str, texte: str) -> None:
    """Recrée le fichier au lieu de l'ouvrir : un lien posé à sa place n'est jamais suivi."""
    try:
        os.unlink(chemin)
    except FileNotFoundError:
        pass
    fd = os.open(chemin, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o666)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(texte)


def lancees(jour: str) -> int:
    try:
        with open(os.path.join(ETAT, "journal.tsv"), encoding="utf-8") as f:
            return sum(1 for ligne in f if ligne.startswith(jour) and "\tREFUS\t" not in ligne)
    except FileNotFoundError:
        return 0


def journaliser(*colonnes: object) -> None:
    propre = [re.sub(r"\s+", " ", str(c))[:200] for c in colonnes]
    with open(os.path.join(ETAT, "journal.tsv"), "a", encoding="utf-8") as f:
        f.write("\t".join(propre) + "\n")


def raison_de_refus(dossier: str, deja_lancees: int) -> str | None:
    if deja_lancees >= PAR_JOUR:
        return f"déjà {PAR_JOUR} missions aujourd'hui"
    if os.path.islink(dossier) or not os.path.isdir(dossier):
        return "le dossier de la mission n'existe pas"
    if any(os.path.lexists(os.path.join(dossier, x)) for x in (".claude", ".mcp.json")):
        return "le dossier contient des réglages Claude Code"
    try:
        if not lire(os.path.join(dossier, "brief.md"), 200_000).strip():
            return "brief.md est vide"
    except OSError:
        return "brief.md est absent ou illisible"
    return None


def executer(dossier: str, modele: str) -> tuple[bool, str]:
    env = {k: os.environ[k] for k in TRANSMIS if k in os.environ}  # rien d'autre de l'environnement
    env.update(PATH="/usr/bin:/bin", LANG="C.UTF-8", DISABLE_AUTOUPDATER="1", ENABLE_CLAUDEAI_MCP_SERVERS="false",
               CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC="1")
    commande = [CLAUDE, "-p", "--model", modele, "--permission-mode", "dontAsk", "--tools", OUTILS,
                "--setting-sources", "user", "--strict-mcp-config", "--no-session-persistence",
                "--append-system-prompt-file", CONSIGNES, "--output-format", "stream-json", "--verbose",
                "--allowedTools", *AUTORISES]
    p = subprocess.Popen(commande, cwd=dossier, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                         stderr=subprocess.DEVNULL, text=True, start_new_session=True)
    try:
        sortie, _ = p.communicate(PROMPT, timeout=DUREE_MAX)
    except subprocess.TimeoutExpired:
        os.killpg(p.pid, signal.SIGKILL)  # tout le groupe : Claude et ce qu'il a lancé
        p.communicate()
        return False, f"mission arrêtée après {DUREE_MAX} secondes ; les fichiers déjà écrits restent"
    fin: dict = {}
    for ligne in sortie.splitlines():
        try:
            evenement = json.loads(ligne)
        except ValueError:
            continue
        if isinstance(evenement, dict) and evenement.get("type") == "result":
            fin = evenement
    if p.returncode or fin.get("is_error") or fin.get("subtype") != "success":
        return False, "Claude Code a échoué : " + str(fin.get("result") or fin.get("subtype") or "aucune réponse")[-500:]
    resultat = os.path.join(dossier, "resultat.md")
    if not os.path.isfile(resultat):
        ecrire(resultat, str(fin.get("result", "")) + "\n")
    return True, "mission terminée : lire resultat.md"


def ouvrir_droits(dossier: str) -> None:
    """L'agent doit pouvoir lire et effacer ce que cet utilisateur a créé."""
    for racine, _, fichiers in os.walk(dossier):
        for chemin in [racine, *(os.path.join(racine, f) for f in fichiers)]:
            s = os.lstat(chemin)
            if s.st_uid == os.getuid() and not stat.S_ISLNK(s.st_mode):
                os.chmod(chemin, 0o777 if stat.S_ISDIR(s.st_mode) else 0o666)


def main() -> None:
    if not montage_attendu():
        sys.exit("dossier des missions inattendu : rien n'est lancé")
    prets = sorted((f for f in os.listdir(MISSIONS) if f.endswith(".pret")),
                   key=lambda f: os.lstat(os.path.join(MISSIONS, f)).st_mtime)
    if not prets:
        return
    nom, marqueur = prets[0].removesuffix(".pret"), os.path.join(MISSIONS, prets[0])
    try:
        choix = lire(marqueur, 50).strip().lower()
    except OSError:
        choix = ""
    os.unlink(marqueur)
    if not NOM.fullmatch(nom):
        sys.exit("nom de mission refusé")

    dossier, debut, maintenant = os.path.join(MISSIONS, nom), time.time(), datetime.datetime.now()
    modele = MODELES.get(choix, "opus")
    with open(os.path.join(ETAT, "verrou"), "a", encoding="utf-8") as verrou:
        try:
            fcntl.flock(verrou, fcntl.LOCK_EX | fcntl.LOCK_NB)
            refus = raison_de_refus(dossier, lancees(maintenant.strftime("%Y-%m-%d")))
        except BlockingIOError:
            refus = "une autre mission est en cours"
        if refus:
            reussi, message, statut = False, "refusé : " + refus, "REFUS"
        else:
            try:
                reussi, message = executer(dossier, modele)
            except Exception as e:  # noqa: BLE001 - l'agent attend toujours une réponse
                reussi, message = False, f"erreur du lanceur : {type(e).__name__}"
            ouvrir_droits(dossier)
            statut = "OK" if reussi else "ECHEC"
        duree = round(time.time() - debut)
        journaliser(maintenant.strftime("%Y-%m-%d %H:%M"), statut, nom, f"{duree}s", modele, message)
    ecrire(os.path.join(MISSIONS, nom + ".termine.json"),
           json.dumps({"reussi": reussi, "message": message, "modele": modele, "duree_s": duree},
                      ensure_ascii=False, indent=1) + "\n")


if __name__ == "__main__":
    main()
