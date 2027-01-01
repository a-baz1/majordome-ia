import sys

from .serveur import OUTILS, menage, servir

if len(sys.argv) == 2 and sys.argv[1] in OUTILS:
    servir(sys.argv[1])
elif len(sys.argv) == 4 and sys.argv[1] == "travail":
    with menage() as m:
        m.executer(sys.argv[2], annuler=sys.argv[3] == "annuler")
else:
    sys.exit("usage : python -m menage_mails lecture | corbeille")
