#!/bin/bash
# Audi Connect - postupgrade
# command <TEMPFOLDER> <NAME> <FOLDER> <VERSION> <BASEFOLDER>
#
# Nach dem Upgrade wird dieselbe Einrichtung wie bei der Erstinstallation
# gefahren. postinstall.sh legt die virtuelle Umgebung nur an, wenn sie fehlt
# oder unbrauchbar ist, und stellt die gesicherte Konfiguration zurueck.
# [upgrade_daten] Argumente des Installers festhalten und den Baustein laden; am Ende raeumt er den Stand
# [upgrade_daten] fuer den Abbruchfall ab.
UPGD_ORDNER="$3"; UPGD_WURZEL="$5"
[ -f "$(dirname "$0")/upgrade_daten.sh" ] && . "$(dirname "$0")/upgrade_daten.sh"

SELF=$(cd "$(dirname "$0")" && pwd)
if [ ! -x "$SELF/postinstall.sh" ]; then
    echo "<FAIL> postinstall.sh nicht gefunden - Upgrade unvollstaendig."
    exit 1
fi
"$SELF/postinstall.sh" "$@"
RC=$?
# [upgrade_daten] Alles ist zurueckgespielt: den Stand fuer den Abbruchfall abraeumen.
if command -v upgrade_daten_fertig >/dev/null 2>&1; then upgrade_daten_fertig "$UPGD_ORDNER" "$UPGD_WURZEL"; fi
exit $RC
