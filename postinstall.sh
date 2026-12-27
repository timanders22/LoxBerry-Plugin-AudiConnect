#!/bin/bash
# Audi Connect - postinstall
# command <TEMPFOLDER> <NAME> <FOLDER> <VERSION> <BASEFOLDER>
#
# Legt an: Konfigurations-, Daten- und Logordner, die Zugangsdatei mit Rechten
# 0600 und die virtuelle Python-Umgebung samt der Bibliothek carconnectivity
# und ihrem Audi-Connector.
#
# ZWEI HERKUENFTE, EINE VENV:
#   carconnectivity                  das Geruest, von Till Steinbach
#   carconnectivity-connector-audi   der Audi-Teil, von Achim Fischer
# Der Audi-Connector ist deutlich juenger als der fuer Volkswagen (erste
# Fassung 28.09.2025). Deshalb sind BEIDE Fassungen festgenagelt - ein
# stillschweigendes Update koennte hier mehr veraendern als anderswo.
#
# WICHTIG (PEP 668): Debian 12/13 kennzeichnen die System-Python-Umgebung als
# extern verwaltet. Ein systemweites "pip3 install" wird mit
# "error: externally-managed-environment" abgewiesen - auch mit --user, auch
# als root. Deshalb eine eigene venv, und der Shebang der Skripte zeigt direkt
# darauf. JEDER Rueckgabewert wird geprueft: eine Installation, die "ALLES
# ERLEDIGT" meldet, obwohl die venv fehlschlug, ist schlimmer als ein Abbruch.
#
# Python: carconnectivity verlangt 3.9 oder neuer. Das erfuellt jeder LoxBerry,
# den es heute gibt (Debian 12 liefert 3.11, Debian 13 liefert 3.13).

# [upgrade_daten] Gemeinsamer Baustein (Werkzeuge/gemeinsam/upgrade_daten.sh): vor allem anderen den Datenordner
# [upgrade_daten] aus der Sicherung von preupgrade.sh zurueckspielen, ohne eine Datei der neuen Installation zu
# [upgrade_daten] ueberschreiben. Ohne Sicherung (Neuinstallation) geschieht still nichts.
if [ -f "$(dirname "$0")/upgrade_daten.sh" ] && . "$(dirname "$0")/upgrade_daten.sh"; then
    upgrade_daten_zurueck "$3" "$5" "$(dirname "$0")" || :
else
    echo "<WARNING> Der Baustein upgrade_daten.sh fehlt neben $(basename "$0") - der Datenordner wurde nicht zurueckgespielt."
fi

ARGV3=$3
ARGV5=$5
PFOLDER="${ARGV3:-audiconnect}"
BASE="${ARGV5:-$LBHOMEDIR}"
# Dritter Rueckfall: die Aufwaertssuche vom eigenen Ablageort - LoxBerry::System
# taugt hier nicht, weil es den Pluginordner aus dem Aufrufort ableitet und
# aus postinstall.sh heraus ueberall Leerstring liefert.
#
# BERICHTIGT IN 0.9.20. Hier stand "$SELF/../.." ohne jeden Nachweis; lag der
# Auspackordner zwei Ebenen unter einem fremden Baum, war dieser die Wurzel.
# In WSL gemessen (Fall h_postinstall, 24.09.2026): Konfigurations- und
# Datenordner entstanden dort, rc=0. Verlangt werden jetzt drei Nachweise,
# und der dritte - config/system/general.json - ist der entscheidende: die
# beiden Ordner entstehen auf jedem Rechner, auf dem einmal ein Pruefstand
# ohne LBHOMEDIR lief (Regeln/06, Raumklima 0.11.3).
au_wurzel_suchen() {
    au_v=$(cd "$(dirname "$0")" 2>/dev/null && pwd)
    au_i=0
    while [ -n "$au_v" ] && [ "$au_v" != "/" ] && [ "$au_i" -lt 8 ]; do
        if [ -d "$au_v/config/plugins" ] && [ -d "$au_v/data/plugins" ] \
           && [ -f "$au_v/config/system/general.json" ]; then
            echo "$au_v"
            return 0
        fi
        au_v=$(dirname "$au_v")
        au_i=$((au_i + 1))
    done
    return 1
}
if [ -z "$BASE" ] || [ ! -d "$BASE" ]; then
    BASE=$(au_wurzel_suchen) || BASE=""
fi

# Fail-closed wie in uninstall/uninstall: sieht die Lage nicht wie ein
# LoxBerry aus, wird nichts angelegt. Ohne diese Zeile war BASE nach einem
# fehlgeschlagenen cd leer, und der Installer legte als root /data/plugins,
# /log/plugins und /config/plugins im Wurzelverzeichnis an - mit Erfolg,
# weil root das darf, und mit einer Installation, die Erfolg meldet.
if [ -z "$BASE" ] || [ ! -d "$BASE/config/plugins" ] || [ ! -d "$BASE/data/plugins" ] \
   || [ ! -f "$BASE/config/system/general.json" ]; then
    echo "<FAIL> '$BASE' sieht nicht wie ein LoxBerry aus (config/plugins,"
    echo "<FAIL> data/plugins und config/system/general.json muessen dort"
    echo "<FAIL> liegen). Es wurde nichts angelegt."
    exit 1
fi

PBIN="$BASE/bin/plugins/$PFOLDER"
PDATA="$BASE/data/plugins/$PFOLDER"
PLOG="$BASE/log/plugins/$PFOLDER"
PCONFIG="$BASE/config/plugins/$PFOLDER"
VENV="$PBIN/venv"
MARKE="$BASE/data/plugins/$PFOLDER.upgrade_laeuft"
# I1 (Durchgang 29.09.2026, Entscheidung 1): eingespielt wird aus
# Zweitschriften, Rettung und Startmerker NUR bei einer Aktualisierung - und
# die erkennt dieses Skript allein an der Marke, die preupgrade.sh als Erstes
# anlegt (kein Altersvergleich). Festgehalten wird es hier, bevor der trap oder
# die Zeile vor dem Dienststart die Marke entfernt. Den zweiten Lauf ueber
# postupgrade.sh sieht es ohne Marke: dann ist schon eingespielt.
UPGRADE=0
[ -f "$MARKE" ] && UPGRADE=1
# Ist der erste Lauf gescheitert (Python, venv, pip), ist auch der zweite aus postupgrade.sh eine Aktualisierung.
KENNUNG="$(basename "${1:-ohne-tempordner}")|${4:-ohne-fassung}"
UPDATE="$PDATA/.postinstall_update"
[ "$(cat "$UPDATE" 2>/dev/null)" = "$KENNUNG" ] && UPGRADE=1

# Die Marke faellt ueber einen trap, nicht erst am Dateiende.
#
# Dieses Skript steigt an sieben Stellen mit "exit 1" aus (Ordner, Python,
# venv, pip, Bibliothek, Connector, Rechte). Ohne trap bliebe der
# Dienststart nach einer gescheiterten Installation eine Stunde gesperrt,
# ohne dass irgendwo stuende, warum. Eine Kommandoersetzung und eine
# Unterschale loesen den EXIT-Trap nicht aus (Regeln/06, bash 5.2 gemessen)
# - die Marke faellt also nicht zu frueh.
#
# Der Trap ist nur das Netz. Entfernt wird sie ausdruecklich VOR dem
# Dienststart am Ende dieser Datei: bin/dienst.sh verweigert den Start,
# solange sie liegt, und dieses Skript ist es, das den Dienst wieder
# anwirft. Das letzte Hakenskript dieser Linie ist postupgrade.sh - es ruft
# nur diese Datei auf. Wuerde die Marke erst nach dem Start fallen, bliebe
# der Dienst nach jedem Upgrade aus: in WSL gemessen, indem genau diese
# Zeile zurueckgebaut wurde (Pruefung-AudiConnect-0.9.19, Eichung
# "postinstall_rm", Fall grundprobe: 0 Dienste statt 1).
trap 'rm -f "$MARKE" 2>/dev/null' EXIT

KERN="0.11.10"
CONNECTOR="0.3.2"

mkdir -p "$PDATA" "$PLOG" "$PCONFIG" "$PDATA/befehle" "$PDATA/antworten" || {
    echo "<FAIL> Ordner konnten nicht angelegt werden."
    exit 1
}
chmod 755 "$PDATA" "$PLOG" "$PCONFIG" 2>/dev/null
[ "$UPGRADE" = 1 ] && printf '%s' "$KENNUNG" 2>/dev/null > "$UPDATE"
# Die Rechte gleich hier setzen, nicht erst am Ende. Zwischen dem Anlegen
# und dem chown am Dateiende liegen sieben Abbruchstellen, und eine davon
# sagt ausdruecklich "Das Plugin bleibt installiert". Nach so einem
# Abbruch gehoerten die Ordner und die frisch angelegte zugang.json dem
# Benutzer root; die Oberflaeche laeuft als loxberry und koennte die
# Zugangsdaten dann nicht speichern. Am Ende wird es wiederholt, weil die
# venv erst dort steht.
chown -R loxberry:loxberry "$PDATA" "$PLOG" "$PCONFIG" 2>/dev/null || true

# ---------- Konfiguration ----------
[ -f "$PCONFIG/audi.json" ] || echo '{}' > "$PCONFIG/audi.json"
# C3 (Durchgang 29.09.2026): audi.json traegt Lese- und Schalttoken und das
# Formulargeheimnis - 0600 wie zugang.json. Apache und Dienst laufen als
# loxberry (am Geraet gemessen 30.09.2026) und lesen sie weiterhin.
chmod 600 "$PCONFIG/audi.json"
if [ ! -f "$PCONFIG/zugang.json" ]; then
    echo '{}' > "$PCONFIG/zugang.json"
fi
chmod 600 "$PCONFIG/zugang.json"

# Sicherung zurueckspielen (uebersteht Update UND Neuinstallation)
#
# NEU IN 0.9.18: entschieden wird nach INHALT, nicht nach FORM. Bis dahin
# stand hier [ ! -s "$CF" ] || [ "$INHALT" = "{}" ] - eine ABGESCHNITTENE
# audi.json ist weder das eine noch das andere und blieb deshalb liegen,
# obwohl die Sicherung daneben lag. Gemessen am 18.09.2026 in WSL/Ubuntu
# (Pruefung-AudiConnect-0.9.18/Pruefstaende/messe_au_klasseA.sh, Fall
# "postinst"). Die neue Bedingung deckt die alte vollstaendig ab: eine leere
# Datei und "{}" tragen kein Geheimnis.
#
# traegt() wie in preupgrade.sh - beide Hakenskripte laufen getrennt, es gibt
# keine gemeinsame Datei, die sie beide einbinden koennten.
traegt() {
    d=$1; shift
    [ -f "$d" ] || return 1
    perl -MJSON::PP -e '
        my $f = shift; local $/;
        open my $fh, "<", $f or exit 1;
        my $d = eval { JSON::PP->new->decode(scalar <$fh>) };
        exit 1 unless ref $d eq "HASH";
        for my $k (@ARGV) {
            my $v = $d->{$k};
            next if !defined $v || ref $v;
            $v =~ s/^\s+|\s+$//g;
            exit 0 if $v ne "";
        }
        exit 1;
    ' "$d" "$@" 2>/dev/null
}
command -v perl >/dev/null 2>&1 || \
    echo "<INFO> perl fehlt - es wird nur eine leere Konfiguration zurueckgespielt."

# I1: nur bei einer Aktualisierung (Marke). Bei einer Neuinstallation hat
# preinstall.sh liegengebliebene Zweitschriften nach .alt gelegt; liegt
# trotzdem eine da, wird sie NICHT eingespielt.
if [ "$UPGRADE" = 1 ]; then
    for f in audi.json zugang.json; do
        case $f in
            audi.json)   SCHL="aktionstoken schalttoken formgeheimnis" ;;
            zugang.json) SCHL="email passwort spin" ;;
        esac
        BK="$BASE/config/plugins/$PFOLDER.backup.$f"
        CF="$PCONFIG/$f"
        if [ -f "$BK" ]; then
            INHALT=$(cat "$CF" 2>/dev/null)
            if ! traegt "$CF" $SCHL || [ ! -s "$CF" ] || [ "$INHALT" = "{}" ]; then
                # Nur eine Zweitschrift MIT Inhalt (dieselbe Pruefung traegt()).
                # Bis 0.9.20 wurde auch "{}" kopiert und als "wiederhergestellt"
                # gemeldet (gemessen 24.09.2026, Pruefung-AudiConnect-0.9.21,
                # Fall c) - eine Erfolgsmeldung ueber nichts. Ohne perl laesst
                # sich der Inhalt nicht pruefen; dann wird wie bisher kopiert.
                if command -v perl >/dev/null 2>&1 && ! traegt "$BK" $SCHL; then
                    echo "<INFO> $f: Sicherung ohne Einstellungen - nichts zurueckgespielt."
                elif cp -p "$BK" "$CF"; then
                    echo "<OK> $f aus Sicherung wiederhergestellt."
                else
                    echo "<FAIL> $f liess sich nicht wiederherstellen ($BK)."
                fi
            fi
        fi
    done
fi
chmod 600 "$PCONFIG/zugang.json"
chmod 600 "$PCONFIG/audi.json"
# Eine Zweitschrift aus lauter leeren Werten hielte der Healthcheck fuer verlorene Zugangsdaten.
ZWZ="$BASE/config/plugins/$PFOLDER.backup.zugang.json"
if [ -f "$ZWZ" ] && tr -d ' \t\r\n' < "$ZWZ" | grep -Eq '^\{("[a-z_]+":"",?)+\}$'; then
    rm -f "$ZWZ"
fi

# ---------- endpunkt_ein beim Update (Gruppe 41, 0.9.30, Bauvorschrift G3) ----------
# Neue Anlagen nehmen das MQTT-Gateway V2 und die Befehlsbruecke; dort ist der HTTP-Endpunkt ab Werk
# aus (au_vorgaben()). Eine Anlage, die von einer Fassung vor 0.9.30 kommt, nutzt ihn vermutlich - fehlt
# der Schluessel in der zurueckgespielten Konfiguration, wird er auf 1 gesetzt, in audi.json und in der
# Zweitschrift. Ein vorhandener Wert bleibt (auch 0). Unteilbar (Nebendatei, Rechte vor dem Umbenennen).
if [ "$UPGRADE" = 1 ] && command -v perl >/dev/null 2>&1; then
    for f in "$PCONFIG/audi.json" "$BASE/config/plugins/$PFOLDER.backup.audi.json"; do
        [ -s "$f" ] || continue
        perl -MJSON::PP -e '
            my $f = shift; local $/;
            open my $fh, "<", $f or exit 1; my $r = <$fh>; close $fh;
            my $d = eval { JSON::PP->new->decode($r) };
            exit 1 unless ref $d eq "HASH";
            exit 3 if exists $d->{endpunkt_ein};
            $d->{endpunkt_ein} = 1;
            my $mode = (stat $f)[2] & 07777;
            my $t = "$f.g41.$$";
            umask 077;
            open my $o, ">", $t or exit 1;
            (print $o JSON::PP->new->pretty->canonical->encode($d)) or exit 1;
            close $o or exit 1;
            chmod $mode, $t;
            rename $t, $f or exit 1;
            exit 0;
        ' "$f"
        case $? in
            0) echo "<OK> $(basename "$f"): HTTP-Endpunkt bleibt eingeschaltet (endpunkt_ein = 1, Bestand)." ;;
            3) ;;
            *) echo "<INFO> $(basename "$f"): endpunkt_ein liess sich nicht ergaenzen - der Endpunkt ist aus,"
               echo "<INFO> bis er im Reiter MQTT eingeschaltet wird." ;;
        esac
    done
fi
chmod 600 "$PCONFIG/audi.json" 2>/dev/null

# ---------- Den Datenordner zurueckholen ----------
#
# NEU IN 0.9.12. Ein Upgrade raeumt data/plugins/<ordner>/ ab - nachgemessen
# am 05.09.2026 an sbin/plugininstall.pl (Einzelheiten im Kopf von
# preupgrade.sh). Bis 0.9.11 stand hier das Gegenteil, und mit jedem Update
# gingen der Verlauf, das Ladeprotokoll, der Merker und die Anmeldemarken
# verloren, ohne dass irgendwo etwas davon stand.
#
# Zurueckgespielt wird nur, was fehlt: eine Neuinstallation neben einer
# alten Rettung soll den frischen Stand nicht ueberschreiben.
RETTUNG="$BASE/data/plugins/$PFOLDER.rettung"
# I1: nur bei einer Aktualisierung (Marke) - bei einer Neuinstallation liegt
# eine fruehere Rettung als .alt daneben (preinstall.sh).
if [ "$UPGRADE" = 1 ] && [ -d "$RETTUNG" ]; then
    # I3 (Durchgang 29.09.2026): "es kam nichts an" nur, wenn etwas ERWARTET
    # war, und entschieden wird an dem, was aus der Rettung angekommen ist -
    # nicht mehr am Datenordner allein.
    ERWARTET=0
    ANGEKOMMEN=0
    # ladung_mitschrift.json: offene Ladekosten-Mitschrift (Nachtrag 29.10.2026), wie in preupgrade.sh.
    # pin_sperre.json, anmeldesperre.json, ansage_sperre.json: Nachtrag 3 (29.10.2026), wie in preupgrade.sh.
    for f in merker.json token.json anmeldung.json ladung_mitschrift.json pin_sperre.json anmeldesperre.json \
             ansage_sperre.json; do
        if [ -f "$RETTUNG/$f" ]; then
            ERWARTET=1
            if [ -s "$PDATA/$f" ]; then
                ANGEKOMMEN=1
            elif cp -p "$RETTUNG/$f" "$PDATA/$f"; then
                echo "<OK> $f zurueckgespielt."
                ANGEKOMMEN=1
            else
                echo "<FAIL> $f liess sich nicht zurueckspielen."
            fi
        fi
    done
    if [ -d "$RETTUNG/verlauf" ]; then
        ERWARTET=1
        if [ -d "$PDATA/verlauf" ]; then
            ANGEKOMMEN=1
        elif cp -rp "$RETTUNG/verlauf" "$PDATA/verlauf"; then
            echo "<OK> Verlauf und Ladeprotokoll zurueckgespielt."
            ANGEKOMMEN=1
        else
            echo "<FAIL> Der Verlauf liess sich nicht zurueckspielen."
        fi
    fi
    # Erst wegraeumen, wenn wirklich etwas angekommen ist - sonst waere ein
    # fehlgeschlagenes Zurueckspielen ein endgueltiger Verlust. Eine leere
    # Rettung geht still weg.
    if [ "$ERWARTET" = 0 ] || [ "$ANGEKOMMEN" = 1 ]; then
        rm -rf "${RETTUNG:?}"
    else
        echo "<INFO> $RETTUNG bleibt liegen - es kam nichts an."
    fi
fi
chmod 600 "$PDATA/token.json" 2>/dev/null || true
chmod 600 "$PDATA/anmeldung.json" 2>/dev/null || true

# ---------- Python suchen ----------
PY=""
for k in python3.13 python3.12 python3.11 python3.10 python3.9; do
    if command -v "$k" >/dev/null 2>&1; then PY="$k"; break; fi
done
if [ -z "$PY" ] && command -v python3 >/dev/null 2>&1; then
    if python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3,9) else 1)'; then
        PY="python3"
    fi
fi
if [ -z "$PY" ]; then
    HAVE=$(python3 -V 2>&1 || echo "kein python3")
    echo "<FAIL> Es wurde kein Python 3.9 oder neuer gefunden (gefunden: $HAVE)."
    echo "<FAIL> Die Bibliothek carconnectivity setzt Python >= 3.9 voraus."
    echo "<FAIL> Das Plugin bleibt installiert, der Dienst kann aber nicht starten."
    exit 1
fi
echo "<INFO> Verwendetes Python: $PY ($($PY -V 2>&1))"

# ---------- virtuelle Umgebung ----------
BRAUCHBAR=0
if [ -x "$VENV/bin/python3" ]; then
    if "$VENV/bin/python3" -c 'import sys; sys.exit(0 if sys.version_info >= (3,9) else 1)' 2>/dev/null; then
        BRAUCHBAR=1
    fi
fi
if [ "$BRAUCHBAR" -eq 0 ]; then
    rm -rf "$VENV"
    if ! "$PY" -m venv "$VENV"; then
        echo "<FAIL> Virtuelle Umgebung konnte nicht angelegt werden ($VENV)."
        echo "<FAIL> Fehlt das Paket python3-venv? (apt install python3-venv)"
        exit 1
    fi
    echo "<OK> Virtuelle Umgebung angelegt: $VENV"
fi
if [ ! -x "$VENV/bin/python3" ]; then
    echo "<FAIL> $VENV/bin/python3 fehlt - Abbruch."
    exit 1
fi

timeout 900 "$VENV/bin/python3" -m pip install --disable-pip-version-check --upgrade pip setuptools wheel >/dev/null 2>&1 || \
    echo "<INFO> pip liess sich nicht aktualisieren - wird mit der vorhandenen Fassung versucht."

echo "<INFO> Installiere carconnectivity $KERN und den Audi-Connector $CONNECTOR"
echo "<INFO> (benoetigt eine Internetverbindung) ..."
if ! timeout 2400 "$VENV/bin/python3" -m pip install --disable-pip-version-check --no-cache-dir \
        "carconnectivity==$KERN" "carconnectivity-connector-audi==$CONNECTOR"; then
    echo "<INFO> Feste Fassungen nicht installierbar - versuche die neuesten."
    # BEIDE Pakete nennen, nicht nur den Connector.
    #
    # Frueher stand hier allein "carconnectivity-connector-audi". pip haette
    # dann die neueste Fassung geholt und als Abhaengigkeit gleich die neueste
    # carconnectivity mitgezogen - genau das Geruest, dessen Fassung oben mit
    # KERN festgenagelt wird. Der Ersatzweg haette die Festlegung also
    # ausgehebelt, ohne dass es jemand merkt.
    if ! timeout 2400 "$VENV/bin/python3" -m pip install --disable-pip-version-check --no-cache-dir --prefer-binary \
            "carconnectivity" "carconnectivity-connector-audi"; then
        echo "<FAIL> carconnectivity konnte nicht installiert werden."
        echo "<FAIL> Haeufigste Ursachen: keine Internetverbindung, oder PyPI war"
        echo "<FAIL> nicht erreichbar."
        exit 1
    fi
    # Ersatzweg gegangen - und angezeigt, sonst wird aus dem Ersatz unbemerkt
    # der Normalfall. Beim Audi-Connector faellt das besonders ins Gewicht: er
    # ist jung, und zwischen 0.1.3 und 0.3.2 lagen acht Fassungen in neun
    # Monaten.
    echo "<INFO> ERSATZWEG: Es wurden die neuesten Fassungen statt $KERN / $CONNECTOR"
    echo "<INFO> installiert. Falls Werte leer bleiben, im Reiter Test"
    echo "<INFO> 'Rohdaten als JSON ansehen' aufrufen und vergleichen."
fi

# ---------- paho-mqtt fuer den Mithoerer ----------
#
# NEU IN 0.9.8. Gebraucht wird es nur, wenn die Vorklimatisierung am
# Abfahrtsassistenten oder die Ladeempfehlung aus einem fremden Thema benutzt
# wird - beide sind ab Werk AUS. Deshalb ist ein Fehlschlag hier KEIN Grund
# abzubrechen: das Plugin ist ohne paho voll brauchbar, nur diese beiden
# Zusatzfunktionen bleiben wirkungslos. Gesagt wird es trotzdem, und die
# Selbstpruefung im Reiter Test nennt es ebenfalls.
#
# carconnectivity bringt paho NICHT mit - nachgesehen, nicht angenommen: der
# Kern hat keine MQTT-Abhaengigkeit, die steckt allein im Zusatzplugin
# carconnectivity-plugin-mqtt, das dieses Plugin nicht benutzt.
if "$VENV/bin/python3" -c 'import paho.mqtt.client' 2>/dev/null; then
    echo "<OK> paho-mqtt ist bereits vorhanden."
# Die Ausgabe wird gefangen, nicht verworfen. Bis 0.9.11 stand hier
# ">/dev/null 2>&1", und damit war der GRUND fort - kein Netz, PyPI nicht
# erreichbar, kein passendes Rad fuer die Architektur, ein Proxy. Die vier
# INFO-Zeilen nannten die Folge und nie die Ursache. Der Hauptaufruf weiter
# oben macht es richtig: dort ist die Ausgabe sichtbar.
elif PAHO_AUSGABE=$(timeout 900 "$VENV/bin/python3" -m pip install --disable-pip-version-check --no-cache-dir \
        --prefer-binary "paho-mqtt" 2>&1) \
     && "$VENV/bin/python3" -c 'import paho.mqtt.client' 2>/dev/null; then
    echo "<OK> paho-mqtt installiert (fuer Vorklimatisierung und Ladeempfehlung)."
else
    echo "<INFO> paho-mqtt liess sich nicht installieren. Das Plugin laeuft trotzdem;"
    echo "<INFO> nur die Vorklimatisierung am Abfahrtsassistenten und die"
    echo "<INFO> Ladeempfehlung aus einem fremden MQTT-Thema bleiben wirkungslos."
    echo "<INFO> Beide sind ab Werk ausgeschaltet."
    if [ -n "$PAHO_AUSGABE" ]; then
        echo "<INFO> pip meldete: $(echo "$PAHO_AUSGABE" | tail -n 3 | tr '\n' ' ')"
    fi
fi

# Rueckgabewert allein genuegt nicht - es wird nachgesehen, ob sich beide
# Pakete auch laden lassen.
if ! "$VENV/bin/python3" -c 'from carconnectivity.carconnectivity import CarConnectivity' 2>/dev/null; then
    echo "<FAIL> carconnectivity ist installiert, laesst sich aber nicht laden."
    exit 1
fi
if ! "$VENV/bin/python3" -c 'import carconnectivity_connectors.audi.connector' 2>/dev/null; then
    echo "<FAIL> Der Audi-Connector ist installiert, laesst sich aber nicht laden."
    exit 1
fi
IST=$("$VENV/bin/python3" -c 'import importlib.metadata as m; print(m.version("carconnectivity"), m.version("carconnectivity-connector-audi"))' 2>/dev/null || echo "unbekannt")
echo "<OK> carconnectivity geladen, Fassungen: $IST"
if ! PASST=$("$VENV/bin/python3" -B "$PBIN/au_anmeldung.py" passt 2>/dev/null); then
    echo "<WARNING> Die Anmeldung bei myAudi passt nicht zum installierten Connector: ${PASST##*ZUSATZ=}"
fi

# ---------- Rechte ----------
# JEDER Rueckgabewert wird geprueft - das verspricht der Kopf dieser Datei,
# und der Rechte-Block war bis 0.9.11 der einzige, der es nicht tat: fuenf
# Aufrufe, alle mit unterdrueckter Fehlerausgabe, keiner geprueft, und
# unmittelbar danach "<OK> Installation abgeschlossen." Fehlt der Benutzer
# loxberry, kann der Dienst spaeter weder Protokoll noch Daten schreiben.
chmod 755 "$PBIN/audi.py" 2>/dev/null || echo "<INFO> chmod auf audi.py nicht moeglich."
chmod 755 "$PBIN/au_anmeldung.py" 2>/dev/null || echo "<INFO> chmod auf au_anmeldung.py nicht moeglich."
chmod 755 "$PBIN/dienst.sh" 2>/dev/null || echo "<INFO> chmod auf dienst.sh nicht moeglich."
if ! chown -R loxberry:loxberry "$PBIN" "$PDATA" "$PLOG" "$PCONFIG" 2>/dev/null; then
    echo "<FAIL> Die Dateien liessen sich nicht dem Benutzer loxberry zuordnen."
    echo "<FAIL> Gibt es den Benutzer? (id loxberry). Ohne die richtigen Rechte"
    echo "<FAIL> kann der Dienst weder Daten noch Protokoll schreiben."
    exit 1
fi
chmod 600 "$PCONFIG/zugang.json" || echo "<INFO> chmod 600 auf zugang.json nicht moeglich."
chmod 600 "$PCONFIG/audi.json" || echo "<INFO> chmod 600 auf audi.json nicht moeglich."
chmod 600 "$PDATA/token.json" 2>/dev/null || true
chmod 600 "$PDATA/anmeldung.json" 2>/dev/null || true

# ---------- Dienst wieder starten, wenn er vor dem Upgrade lief ----------
#
# Der Merker entsteht nur in preupgrade.sh und nur dann, wenn dort ein
# laufender Vorgang angehalten wurde. Bei einer Erstinstallation gibt es
# ihn nicht, und dann passiert hier nichts.
#
# BERICHTIGT IN 0.9.12. Hier stand, der Sollmerker unter data/ ueberlebe
# das Upgrade und der Cron-Waechter hole den Dienst ohnehin binnen einer
# Minute zurueck; dieser Start sei nur eine Verkuerzung.
#
# Beides ist falsch. Nachgemessen am 05.09.2026 an sbin/plugininstall.pl
# (Einzelheiten im Kopf von preupgrade.sh): das Upgrade raeumt
# data/plugins/<ordner>/ ab, und damit ist soll_laufen fort. bin/dienst.sh
# startet im Waechterzweig NUR, wenn es diese Datei gibt. Der Waechter holt
# den Dienst also NICHT zurueck - dieser Merker ist das Einzige, was ihn
# wieder anwirft. Deshalb haengt er seit 0.9.12 am Sollmerker und nicht
# mehr daran, ob gerade ein Vorgang lief: ein zum Upgrade-Zeitpunkt
# abgestuerzter Dienst waere sonst dauerhaft aus geblieben.
#
# Er wird IN JEDEM FALL entfernt, auch wenn der Start scheitert. Ein
# liegengebliebener Merker startete den Dienst bei einer spaeteren
# Installation ungefragt - auch dann, wenn er absichtlich abgeschaltet
# worden war.
#
# Abgeraeumt wird er an ZWEI Stellen: hier und im Deinstallationsskript,
# das es seit 0.9.7 gibt. Beide braucht es: nach einem abgebrochenen
# Upgrade laeuft keins von beiden, und dann startet die naechste
# Installation den Dienst einmal - der sich ohne Zugangsdaten selbst
# abweist. Nachgesehen, nicht angenommen.
MERKER="$BASE/config/plugins/$PFOLDER.lief_vorher"
# Die Marke VOR dem Start entfernen - sonst verweigert bin/dienst.sh ihn.
# Erst hier und nicht frueher: bis zu dieser Zeile laeuft die Installation,
# und bis hierher soll kein anderer Weg (Knopf der Oberflaeche, Minutentakt)
# einen Dienst gegen eine halb eingerichtete Umgebung anwerfen.
rm -f "$MARKE" 2>/dev/null
# I1: der Startmerker gilt nur bei einer Aktualisierung (Marke). Eine
# Neuinstallation hat ihn in preinstall.sh entfernt. Ohne Marke bleibt er
# liegen - das ist der zweite Lauf ueber postupgrade.sh, oder ein erster
# Lauf, der vorher scheiterte (I2: der Merker bleibt, bis ein Upgrade ganz
# gelungen ist).
if [ "$UPGRADE" = 1 ] && [ -f "$MERKER" ]; then
    rm -f "$MERKER"
    if [ ! -x "$PBIN/dienst.sh" ]; then
        echo "<INFO> $PBIN/dienst.sh fehlt - der Dienst wurde nicht gestartet."
    else
        # Als loxberry und nicht als root: der Dienst schreibt in data/
        # und log/. Was root dort anlegt, kann die Oberflaeche danach
        # nicht mehr ueberschreiben.
        if [ "$(id -u)" = "0" ]; then
            AUSGABE=$(su -s /bin/bash -c "$PBIN/dienst.sh start" loxberry 2>&1)
        else
            AUSGABE=$("$PBIN/dienst.sh" start 2>&1)
        fi
        case "$AUSGABE" in
            *gestartet*|*laeuft*)
                echo "<OK> Dienst wieder gestartet: $AUSGABE" ;;
            *)
                echo "<INFO> Der Dienst liess sich nicht wieder starten: $AUSGABE"
                echo "<INFO> Reiter Einstellungen, Knopf 'Dienst starten'." ;;
        esac
    fi
fi

# ---------- Abschluss: Erstanleitung nur ohne Anmeldung ----------
# Dieses Skript laeuft auch bei jedem Upgrade (postupgrade.sh ruft es auf).
# Entschieden wird nach dem Inhalt von anmeldung.json, nicht nach der Upgrade-Marke.
#
# Kein Satz zum Dienst hier: postupgrade.sh ruft dieses Skript ein zweites
# Mal, dann ist der Merker schon fort - ob der Dienst laeuft, meldet der
# erste Lauf weiter oben.
if grep -q '"refresh_token": *"[^"]' "$PDATA/anmeldung.json" 2>/dev/null; then
    echo "<OK> Aktualisierung abgeschlossen, Einstellungen uebernommen."
else
    echo "<OK> Installation abgeschlossen."
    echo "<INFO> Die Anmeldung bei myAudi fehlt: bitte in der Plugin-Oberflaeche, Reiter"
    echo "<INFO> Einstellungen, einmal im Browser anmelden und danach den Dienst starten."
    echo "<INFO> E-Mail und Passwort allein nimmt Audi nicht mehr an."
fi
rm -f "$UPDATE"
exit 0
