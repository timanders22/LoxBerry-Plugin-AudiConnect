#!/bin/bash
# Audi Connect - preupgrade
# command <TEMPFOLDER> <NAME> <FOLDER> <VERSION> <BASEFOLDER>
#
# Vor dem Upgrade: laufenden Dienst anhalten und die Konfiguration ausserhalb
# des Plugin-Ordners sichern. Die Zugangsdaten liegen in einer eigenen Datei
# und werden getrennt gesichert (Rechte 0600 bleiben erhalten).
# [upgrade_daten] Argumente des Installers festhalten - unten sichert der gemeinsame Baustein
# [upgrade_daten] upgrade_daten.sh (neben diesem Skript) den ganzen Datenordner.
UPGD_ORDNER="$3"; UPGD_WURZEL="$5"
[ -f "$(dirname "$0")/upgrade_daten.sh" ] || { echo "<FAIL> Der Baustein upgrade_daten.sh fehlt neben $(basename "$0") - das Paket ist unvollstaendig, nichts angefasst."; exit 2; }
# [upgrade_daten] Einstellungen und Dienstmerker festhalten; nach einem abgebrochenen Update zuerst dessen Stand herstellen.
. "$(dirname "$0")/upgrade_daten.sh" && upgrade_daten_anfang "$UPGD_ORDNER" "$UPGD_WURZEL" "$(dirname "$0")"

ARGV3=$3
ARGV5=$5
PFOLDER="${ARGV3:-audiconnect}"
# 05.11.2026: ein Ordnername mit "/" oder "." waere ein Pfad hinaus (dieselbe Formel wie MGiSmart und Govee).
case "$PFOLDER" in
    ''|.|..|*/*) echo "<FAIL> Unbrauchbarer Ordnername '$PFOLDER' - nichts angefasst."; exit 2 ;;
esac
BASE="${ARGV5:-$LBHOMEDIR}"

# BASE fail-closed. postinstall.sh und uninstall/uninstall haben diese
# Ableitung seit jeher, preupgrade.sh nicht - und ohne sie werden aus den
# Pfaden /config/plugins/... und /data/plugins/..., jedes rm und cp laeuft ins
# Leere, und die Schlusszeile meldete trotzdem <OK>. Der Installer uebergibt
# $5 zwar immer; von Hand aufgerufen fehlt es.
#
# BERICHTIGT IN 0.9.20. Der Rueckfall "$SELF/../.." raet; lag der
# Auspackordner zwei Ebenen unter einem fremden Baum, war dieser die Wurzel.
# In WSL gemessen (Fall h_preupgrade, 24.09.2026): dort entstanden Marke und
# Sicherung, rc=0. Jetzt wird aufwaerts gesucht, und verlangt werden drei
# Nachweise - der dritte, config/system/general.json, unterscheidet eine
# Anlage von einem Rest aus einem frueheren Pruefstand (Regeln/06).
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
if [ -z "$BASE" ] || [ ! -d "$BASE/config/plugins" ] || [ ! -d "$BASE/data/plugins" ] \
   || [ ! -f "$BASE/config/system/general.json" ]; then
    echo "<FAIL> Die LoxBerry-Wurzel liess sich nicht bestimmen (\$5='$ARGV5',"
    echo "<FAIL> LBHOMEDIR='$LBHOMEDIR'). Es wurde NICHTS gesichert und nichts"
    echo "<FAIL> angehalten - lieber ein sichtbarer Abbruch als eine stille"
    echo "<FAIL> Sicherung ins Leere."
    exit 2
fi

PDATA="$BASE/data/plugins/$PFOLDER"
CFGDIR="$BASE/config/plugins/$PFOLDER"
PID="$PDATA/dienst.pid"
SOLL="$PDATA/soll_laufen"
MERKER="$BASE/config/plugins/$PFOLDER.lief_vorher"
RETTUNG="$BASE/data/plugins/$PFOLDER.rettung"
SKRIPT="$BASE/bin/plugins/$PFOLDER/audi.py"
MARKE="$BASE/data/plugins/$PFOLDER.upgrade_laeuft"

# ---------------------------------------------------------------------------
# ZUERST die Marke "Aktualisierung laeuft" - vor jeder Sicherung.
#
# Der Installer legt die Cron-Datei rund eine Minute VOR postinstall.sh neu
# an (Regeln/06, am Geraet 08.09.2026: Cron 03:31:32, postinstall 03:32:24).
# In dieser Luecke sind config/, data/ und bin/ dieses Plugins geloescht.
# In WSL nachgestellt (Pruefung-AudiConnect-0.9.19/Pruefstaende/messe_au_marke.sh):
#   Fall takt        der Minutentakt startet hier NICHTS - der Sollmerker lag
#                    im geloeschten Datenordner (0 Prozesse).
#   Fall knopf       der Knopf "Dienst starten" scheitert unmittelbar nach
#                    purge_installation an der fehlenden virtuellen Umgebung.
#   Fall knopf_venv  sobald postinstall.sh die Umgebung angelegt hat und beim
#                    pip-Lauf steht, startet derselbe Knopf den Dienst -
#                    gemessen rc=0, "gestartet", 1 Prozess, mitten im Upgrade.
# Die Marke liegt NEBEN dem Datenordner; ein "rm -rf <ordner>/" trifft den
# Nachbarn mit dem Punkt nicht. Sie traegt die Unixzeit: bin/dienst.sh nimmt
# sie nur, solange sie juenger als 3600 s ist.
#
# Sie entsteht vor dem Abbruchzweig der Sicherung weiter unten - bricht
# preupgrade.sh ab, laeuft trotzdem eine Installation.
# ---------------------------------------------------------------------------
mkdir -p "$BASE/data/plugins" 2>/dev/null
date +%s > "$MARKE" 2>/dev/null
if [ -s "$MARKE" ]; then
    echo "<OK> Dienststart bis zum Ende der Installation gesperrt."
else
    # I1 (Durchgang 29.09.2026): SEIT 0.9.22 ein Abbruchgrund. Die Marke ist
    # das einzige Zeichen, an dem preinstall.sh und postinstall.sh ein Update
    # von einer Neuinstallation unterscheiden (Entscheidung 1). Ohne sie
    # legte preinstall.sh die eben gesicherten Einstellungen beiseite.
    echo "<FAIL> Die Marke $MARKE liess sich nicht anlegen."
    echo "<FAIL> Ohne sie hielte die Installation das Update fuer eine Neuinstallation und"
    echo "<FAIL> legte Einstellungen und Zugangsdaten beiseite. Das Upgrade wird abgebrochen."
    exit 2
fi
# ---------- Update-Schutz (05.11.2026, Bauart Govee 0.9.34) ----------
# plugininstall.pl bricht nur bei Rueckgabewert >1 vor purge_installation ab. Die Kopie entsteht als <Ziel>.neu.<pid>, traegt 0600,
# BEVOR Inhalt hineinkommt, wird mit cmp verglichen und erst dann per mv an ihren Platz gestellt: eine heile Sicherung bleibt heil.
zs_hinlegen() {   # $1 Quelle, $2 Ziel
    [ -d "$2" ] && return 1
    zs_neu="$2.neu.$$"
    rm -f "$zs_neu" 2>/dev/null
    if { : > "$zs_neu"; } 2>/dev/null && chmod 600 "$zs_neu" 2>/dev/null \
       && cp "$1" "$zs_neu" 2>/dev/null && cmp -s "$1" "$zs_neu" \
       && mv -f "$zs_neu" "$2" 2>/dev/null; then
        return 0
    fi
    rm -f "$zs_neu" 2>/dev/null
    return 1
}

# Gruppe 41 (0.9.30, Bauvorschrift G2): die Befehlsbruecke anhalten, bevor der bin-Ordner ersetzt wird.
# Ihr Waechter in cron.01min startet sie nach dem Update wieder - nur mit dem Haken "Befehle ueber MQTT
# annehmen", und nicht, solange die Marke oben liegt (sie liest dieselbe Datei).
BBSH="$BASE/bin/plugins/$PFOLDER/befehlsbruecke.sh"
if [ -f "$BBSH" ]; then
    if bash "$BBSH" stop >/dev/null 2>&1; then
        echo "<INFO> Befehlsbruecke angehalten (der Waechter startet sie nach dem Update, wenn der Haken gesetzt ist)."
    else
        echo "<INFO> Befehlsbruecke: stop meldete einen Fehler - sie lief vermutlich nicht."
    fi
else
    echo "<INFO> Keine Befehlsbruecke installiert (Fassung vor 0.9.30) - nichts anzuhalten."
fi

# ---------------------------------------------------------------------------
# WAS EIN UPGRADE UEBERLEBT - und was nicht
#
# BERICHTIGT IN 0.9.12, und diesmal mit der Messung dazu. Hier stand bis 0.9.11
# das Gegenteil ("Geloescht werden sie nur in purge_installation (:1604, :1606),
# und die laeuft ausschliesslich im Deinstallations-Zweig (:233)"). Das war
# falsch, und ALLE sechs genannten Zeilennummern waren es auch.
#
# Nachgemessen am 05.09.2026 an sbin/plugininstall.pl selbst - Zweig master,
# 2054 Zeilen, 65 120 Byte, SHA256 009de368e2c0cdb5842cee33a2728dd78ace1418...:
#
#   grep -n purge_installation
#     :233   &purge_installation("all");   <- Deinstallation
#     :886   &purge_installation;          <- im Zweig  if ($isupgrade)  ab :858
#     :1542  sub purge_installation
#
#   sub purge_installation, Block 7 "Delete plugin folders":
#     :1626  if ($pfolder) {               <- KEINE Pruefung auf $option
#     :1629      rm -rfv .../config/plugins/$pfolder/
#     :1631      rm -rfv .../data/plugins/$pfolder/
#
#   Angelegt wird beides erst DANACH: :916/:920 (config), :1021/:1025 (data).
#   Reihenfolge: preupgrade :857 -> purge :886 -> preinstall :890
#                -> postinstall :1316 -> postupgrade :1341
#
# Ein Upgrade raeumt also BEIDE Ordner ab. Was es ueberleben soll, muss NEBEN
# ihnen liegen - ein "rm -rf <ordner>/" trifft den Nachbarn mit dem Punkt
# nicht. Deshalb:
#
#   config/plugins/<ordner>.backup.audi.json     die Konfiguration
#   config/plugins/<ordner>.backup.zugang.json   die Zugangsdaten (0600)
#   config/plugins/<ordner>.lief_vorher          der Startmerker
#   data/plugins/<ordner>.rettung/               Verlauf, Merker, Anmeldemarken
#
# Und der Sollmerker data/plugins/<ordner>/soll_laufen ueberlebt NICHT. Der
# minuetliche Waechter in bin/dienst.sh startet nur, wenn es ihn gibt (:157) -
# er holt den Dienst nach einem Update also NICHT von selbst zurueck. Der
# Merker .lief_vorher ist damit nicht "eine Verkuerzung um 60 Sekunden",
# sondern das Einzige, was den Dienst wieder anwirft.
# ---------------------------------------------------------------------------

# I2 (Durchgang 29.09.2026): ein LIEGENDER Merker bleibt. Er stammt aus einem
# Upgrade, das nicht zu Ende kam - postinstall.sh entfernt ihn erst, wenn es
# den Dienst wieder anwirft. Bis 0.9.21 stand hier "rm -f $MERKER": scheiterte
# ein Upgrade am pip-Lauf, war soll_laufen mit dem Datenordner fort, und das
# wiederholte Upgrade loeschte auch den Merker - danach blieb der Dienst
# dauerhaft aus, ohne Meldung (in WSL gemessen, Installer-Pruefer Fall H).
# Abgeraeumt wird er sonst von preinstall.sh (Neuinstallation), von
# uninstall/uninstall und von "dienst.sh stop" (bewusst angehalten).

# Der Merker haengt am SOLL, nicht am Ist.
#
# BERICHTIGT IN 0.9.12. Bis 0.9.11 entstand er nur, wenn ein Vorgang
# nachweislich lief. War der Dienst zum Zeitpunkt des Upgrades abgestuerzt -
# er SOLL laufen, tut es gerade nicht -, entstand kein Merker, soll_laufen
# wurde mit dem Datenordner geloescht, und der Dienst blieb danach DAUERHAFT
# aus, ohne eine Meldung. Der Sollmerker ist die richtige Frage.
if [ -f "$SOLL" ]; then
    : > "$MERKER"
    echo "<INFO> Der Dienst soll laufen - er wird nach dem Upgrade wieder gestartet."
fi

# Prozesse argumentweise erkennen, nicht per grep ueber die Kommandozeile.
#
# BERICHTIGT IN 0.9.12. Hier stand
#     grep -qa "audi.py" "/proc/$P/cmdline"
# - und das war die letzte Stelle der Linie mit dieser zu weichen Pruefung.
# bin/dienst.sh beschreibt sie seit 0.9.8 als Fehler und ersetzt sie,
# uninstall/uninstall ebenso, webfrontend/html/au_lib.php ebenso. Hier stand
# sie ausgerechnet vor einem kill -9: /proc/<pid>/cmdline traegt ALLE
# Argumente durch Nullbytes getrennt, ein grep darueber trifft auch einen
# Editor mit geoeffneter audi.py - und bei wiederverwendeter Prozessnummer
# haette es einen fremden Prozess hart abgeschossen.
# ERWEITERT IN 0.9.20 auf die volle Probe: argv[0] ist ein Python, argv[1]
# ist zeichengenau unser Skript, ein DRITTES Argument gibt es nicht (sonst
# ist es ein Einmallauf wie --selbsttest), und der Prozess gehoert dem
# Dienstbenutzer. Wortgleich mit bin/dienst.sh und uninstall/uninstall.
DIENSTUID=$(id -u loxberry 2>/dev/null || id -u)
ist_unser_dienst() {
    [ -r "/proc/$1/cmdline" ] || return 1
    [ "$(stat -c %u "/proc/$1" 2>/dev/null)" = "$DIENSTUID" ] || return 1
    ROH=$(cat "/proc/$1/cmdline" 2>/dev/null | tr '\0' '\n')
    [ -n "$ROH" ] || return 1
    A0=$(printf '%s\n' "$ROH" | sed -n '1p')
    A1=$(printf '%s\n' "$ROH" | sed -n '2p')
    A2=$(printf '%s\n' "$ROH" | sed -n '3p')
    [ -n "$A0" ] && [ -n "$A1" ] && [ -z "$A2" ] || return 1
    case "${A0##*/}" in python|python[0-9.]*) ;; *) return 1 ;; esac
    case "$A1" in
        /*) ZIEL=$A1 ;;
        *)  WD=$(readlink "/proc/$1/cwd" 2>/dev/null) || return 1
            ZIEL="${WD% (deleted)}/$A1" ;;
    esac
    [ "$ZIEL" = "$SKRIPT" ]
}
au_dienste_suchen() {
    for au_d in /proc/[0-9]*; do
        ist_unser_dienst "${au_d#/proc/}" && echo "${au_d#/proc/}"
    done
    return 0
}

if [ -f "$PID" ]; then
    P=$(cat "$PID" 2>/dev/null)
    # Frueher: kill, zwei Sekunden, dann BEDINGUNGSLOS kill -9. Zwei Fehler.
    # Erstens sind zwei Sekunden zu knapp: carconnectivity setzt HTTP-Anfragen
    # an myAudi ab, die bei ueberlasteten Servern zehn bis zwanzig Sekunden
    # haengen koennen - ein SIGKILL mittendrin hinterlaesst abgerissene
    # Verbindungen und halbe Dateien. Zweitens ging kill -9 auch dann hinaus,
    # wenn der Prozess laengst weg war; Prozessnummern werden wiederverwendet.
    if [ -n "$P" ] && kill -0 "$P" 2>/dev/null && ist_unser_dienst "$P"; then
        kill "$P" 2>/dev/null || true
        i=0
        while [ $i -lt 15 ] && kill -0 "$P" 2>/dev/null; do
            sleep 1
            i=$((i + 1))
        done
        if kill -0 "$P" 2>/dev/null && ist_unser_dienst "$P"; then
            kill -9 "$P" 2>/dev/null || true
            sleep 1
        fi
        if kill -0 "$P" 2>/dev/null; then
            echo "<INFO> Der Dienst (PID $P) laeuft weiter - er gehoert"
            echo "<INFO> moeglicherweise einem anderen Benutzer: ps -o user= -p $P"
        else
            echo "<INFO> Laufender Dienst angehalten."
        fi
    fi
    rm -f "$PID"
fi

# ---------------------------------------------------------------------------
# DIE WAISENSUCHE - NEU IN 0.9.20.
#
# Der Zweig darueber findet nur, was in der PID-Datei steht. Fehlt sie - weil
# der Dienst von Hand gestartet wurde, weil ein frueheres Upgrade sie mit dem
# Datenordner geloescht hat, weil jemand sie entfernt hat -, dann ueberlebt
# der alte Dienst das Upgrade unsichtbar, und postinstall.sh startet einen
# ZWEITEN daneben. In WSL gemessen (Pruefung-AudiConnect-0.9.19, Fall waise;
# Pruefung-AudiConnect-0.9.20, Fall g_waise_upgrade): 2 Prozesse nach der
# Installation. Beide melden sich bei myAudi an, beide fuehren ihre eigene
# Drosselung, beide schreiben in dieselben Dateien.
#
# Gesucht wird argumentweise ueber /proc, NICHT mit "pgrep -f": pgrep sucht
# ueber die ganze Befehlszeile, und ein "tail -f <pfad>/audi.py" desselben
# Benutzers waere damit ein Treffer (Regeln/06, Sprachsteuerung 0.11.8,
# 18.09.2026). Vor jedem Signal steht die Probe, und nach dem Signal wird
# nachgesehen.
WAISEN=$(au_dienste_suchen)
if [ -n "$WAISEN" ]; then
    kill $WAISEN 2>/dev/null || true
    i=0
    while [ $i -lt 15 ] && [ -n "$(au_dienste_suchen)" ]; do
        sleep 1
        i=$((i + 1))
    done
    REST=$(au_dienste_suchen)
    if [ -n "$REST" ]; then
        kill -9 $REST 2>/dev/null || true
        sleep 1
    fi
    UEBRIG=$(au_dienste_suchen)
    if [ -n "$UEBRIG" ]; then
        echo "<INFO> Ein Abrufdienst laeuft weiter (PID $(echo $UEBRIG)) - er gehoert"
        echo "<INFO> moeglicherweise einem anderen Benutzer: ps -o user= -p $(echo $UEBRIG)"
    else
        echo "<OK> Abrufdienst ohne PID-Datei beendet (PID $(echo $WAISEN))."
    fi
fi

# ---------------------------------------------------------------------------
# Sichern. JEDER Rueckgabewert wird geprueft.
#
# BERICHTIGT IN 0.9.12: der einzige Zweck dieses Skripts war bis 0.9.11 der
# einzige Schritt, dessen Rueckgabewert verworfen wurde ("cp ... || true"),
# und die Schlusszeile meldete danach bedingungslos <OK>. Ein volles
# Dateisystem, fehlende Rechte, ein Schreibfehler - alles endete in "in
# Ordnung", und der Anwender hatte keine Sicherung seiner Zugangsdaten.
#
# NEU IN 0.9.18: DIE SICHERUNG WIRD NICHT MIT EINEM STAND OHNE GEHEIMNIS
# UEBERSCHRIEBEN. Bis dahin ging jede vorhandene audi.json ungefragt ueber die
# Sicherung - auch eine abgeschnittene. Gemessen am 18.09.2026 in WSL/Ubuntu
# (Pruefung-AudiConnect-0.9.18/Pruefstaende/messe_au_klasseA.sh, Fall
# "upgrade"): eine halb geschriebene audi.json machte aus der heilen Sicherung
# eine unlesbare, und danach half auch die Selbstheilung der Oberflaeche nicht
# mehr - es gab nichts mehr, woraus sie haette heilen koennen. Regeln/05:
# "auch in preupgrade.sh: [ -s "$datei" ] heisst nur 'nicht leer' und ist zu
# schwach".
# ---------------------------------------------------------------------------
FEHLER=0

# Traegt DATEI gueltiges JSON mit mindestens einem nichtleeren der genannten
# Schluessel? Rueckgabe 0 = ja.
#
# Es muss ein JSON-Leser sein, kein grep: eine ABGESCHNITTENE Datei enthaelt
# den Text des Tokens noch, ist als Ganzes aber unbrauchbar - genau der Fall,
# um den es hier geht. perl mit JSON::PP ist auf jedem LoxBerry da
# (plugininstall.pl selbst ist Perl und benutzt es). Fehlt es wider Erwarten,
# antwortet die Funktion "nein", die Sicherung wird wie bisher geschrieben,
# und die Zeile darunter sagt, dass nicht geprueft werden konnte.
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
    echo "<INFO> perl fehlt - die Sicherung wird OHNE Inhaltspruefung geschrieben."

for f in audi.json zugang.json; do
    case $f in
        audi.json)   SCHL="aktionstoken schalttoken formgeheimnis" ;;
        zugang.json) SCHL="email passwort spin" ;;
    esac
    ZIEL="$BASE/config/plugins/$PFOLDER.backup.$f"
    if [ -f "$CFGDIR/$f" ]; then
        # Ueber die Oberflaeche geloescht: Eine Zweitschrift brachte die Zugangsdaten sonst zurueck.
        if [ -f "$ZIEL" ] && [ "$(cat "$CFGDIR/$f")" = '{"email":"","passwort":"","spin":""}' ]; then rm -f "$ZIEL"; fi
        if [ -f "$ZIEL" ] && traegt "$ZIEL" $SCHL && ! traegt "$CFGDIR/$f" $SCHL; then
            echo "<INFO> $f traegt kein Geheimnis mehr - die vorhandene Sicherung"
            echo "<INFO> bleibt unveraendert, sie ist der einzige Rueckweg."
            continue
        fi
        if zs_hinlegen "$CFGDIR/$f" "$ZIEL"; then
            echo "<OK> $f gesichert."
        else
            echo "<FAIL> $f liess sich nicht sichern ($CFGDIR/$f)."
            FEHLER=1
        fi
    fi
done
chmod 600 "$BASE/config/plugins/$PFOLDER.backup.zugang.json" 2>/dev/null || true
# C3 (Durchgang 29.09.2026): audi.json traegt Lese- und Schalttoken und das
# Formulargeheimnis - die Zweitschrift bekommt dieselben Rechte 0600.
chmod 600 "$BASE/config/plugins/$PFOLDER.backup.audi.json" 2>/dev/null || true

# Der Datenordner. Was hier nicht gerettet wird, ist nach dem Upgrade fort:
#   verlauf/        Tagesdateien und ladungen.csv - das Einzige, was sich
#                   nicht nachbeschaffen laesst (bis zu 90 Tage Messreihen)
#   merker.json     angefangener Ladevorgang, letzter Verbrauch
#   anmeldung.json  Refresh-Token der Anmeldung bei myAudi; ohne es ist eine
#                   neue Anmeldung im Browser noetig
#   token.json      Anmeldemarken der Bibliothek; ohne sie ist eine neue
#                   Anmeldung noetig, und die kann bei Konten mit
#                   Zwei-Faktor-Bestaetigung nicht von selbst gelingen
#   ladung_mitschrift.json  die offene Mitschrift einer laufenden Ladung (Ladekosten, Gruppe 41).
#                   Ohne sie bekam eine Ladung, ueber die ein Update lief, -1
#                   "mitschrift_fehlt" (Nachtrag 29.10.2026). Der Vorklima-Merker steht
#                   in merker.json.
#   pin_sperre.json  Fehlschlaege der S-PIN und Ende der Sperre (C1) - ohne sie begaenne nach
#                   jedem Update die Zaehlung neu, und das Fahrzeug sperrt die S-PIN selbst
#   anmeldesperre.json  die Anmeldesperre nach abgewiesenen Anmeldungen (C10) - ohne sie meldete
#                   sich der Dienst nach dem Update mit denselben falschen Zugangsdaten wieder an,
#                   bis Audi das Konto sperrt
#   ansage_sperre.json  die Wiederholsperre der Ansagen und Signal-Nachrichten (einmal je Stunde
#                   und Anlass) - sie soll einen Neustart ueberstehen, ein Update ist einer
#                   (alle drei: Nachtrag 3, 29.10.2026, Bestandsaufnahme aller Laufzeitdateien)
# Nicht gerettet werden loxone.json, zustand.json, cache.json und
# bibliothek_cache.json: die entstehen beim naechsten Abruf ohnehin neu.
# Ebenso bewusst nicht: lebenszeichen, dienst.pid, .verlauf_ts_* (Laufzeit des alten
# Prozesses), soll_laufen (dafuer der Merker .lief_vorher), befehle/ und antworten/
# (ein Befehl von vor dem Update soll danach nicht mehr ausgefuehrt werden), aussentemp.json
# (kommt mit dem naechsten Wert ueber die Bruecke), befehlsbremse.json (60 s),
# einmalmeldung.json (120 s), *_letzte.json (Ergebnis der letzten Ansage fuer den Reiter).
# I3 (Durchgang 29.09.2026): angelegt wird die Rettung nur, wenn es etwas zu
# retten gibt. Bis 0.9.21 entstand sie bei jeder nie eingerichteten Anlage
# leer, und postinstall.sh meldete "es kam nichts an" (gemessen, Fall C3;
# am Geraet lag data/plugins/audiconnect.rettung vom 25.09.2026).
# Ein alter Bestand geht vorher weg (Entscheidung 1).
if [ -d "$PDATA" ]; then
    rm -rf "${RETTUNG:?}"
fi
if [ -d "$PDATA" ] && { [ -f "$PDATA/merker.json" ] || [ -f "$PDATA/token.json" ] \
                        || [ -f "$PDATA/anmeldung.json" ] \
                        || [ -d "$PDATA/verlauf" ] || [ -f "$PDATA/ladung_mitschrift.json" ] \
                        || [ -f "$PDATA/pin_sperre.json" ] || [ -f "$PDATA/anmeldesperre.json" ] \
                        || [ -f "$PDATA/ansage_sperre.json" ]; }; then
    if mkdir -p "$RETTUNG"; then
        for f in merker.json token.json anmeldung.json ladung_mitschrift.json pin_sperre.json anmeldesperre.json \
                 ansage_sperre.json; do
            if [ -f "$PDATA/$f" ]; then
                if zs_hinlegen "$PDATA/$f" "$RETTUNG/$f"; then
                    echo "<OK> $f gerettet."
                else
                    echo "<FAIL> $f liess sich nicht retten."
                    FEHLER=1
                fi
            fi
        done
        if [ -d "$PDATA/verlauf" ]; then
            if cp -rp "$PDATA/verlauf" "$RETTUNG/verlauf" && diff -rq "$PDATA/verlauf" "$RETTUNG/verlauf" >/dev/null 2>&1; then
                echo "<OK> Verlauf und Ladeprotokoll gerettet."
            else
                echo "<FAIL> Der Verlauf liess sich nicht retten."
                FEHLER=1
            fi
        fi
        chmod 700 "$RETTUNG" 2>/dev/null || true
        chmod 600 "$RETTUNG/token.json" 2>/dev/null || true
        chmod 600 "$RETTUNG/anmeldung.json" 2>/dev/null || true
    else
        echo "<FAIL> $RETTUNG liess sich nicht anlegen."
        FEHLER=1
    fi
fi

if [ "$FEHLER" -ne 0 ]; then
    echo "<FAIL> preupgrade NICHT vollstaendig - siehe die Zeilen darueber."
    echo "<FAIL> Das Upgrade wird abgebrochen, damit nichts verlorengeht."
    # 05.11.2026: bis hierher exit 1 - fuer plugininstall.pl nur eine Fehlerzeile, der Purge lief weiter.
    rm -f "$MARKE" 2>/dev/null
    exit 2
fi
echo "<OK> preupgrade abgeschlossen."
# befehle/ und antworten/ ueberleben das Update bewusst nicht: die Befehlsbruecke legt befehle/ samt
# Optionsdatei beim Start neu an, postinstall.sh beide Ordner leer (Regeln/06, Entscheidung des Hausherrn
# 15.11.2026). Alles andere im Datenordner traegt der Baustein unten ueber das Update.
UPGD_OHNE="befehle antworten"
# [upgrade_daten] Gemeinsamer Baustein (Werkzeuge/gemeinsam/upgrade_daten.sh): den ganzen Datenordner
# [upgrade_daten] neben den Ordner sichern; misslingt das, bricht die Aktualisierung mit Rueckgabe 2 ab.
if [ -f "$(dirname "$0")/upgrade_daten.sh" ] && . "$(dirname "$0")/upgrade_daten.sh"; then
    upgrade_daten_sichern "$UPGD_ORDNER" "$UPGD_WURZEL" || exit 2
else
    echo "<FAIL> Der Baustein upgrade_daten.sh fehlt neben $(basename "$0") - die Aktualisierung wird abgebrochen,"
    echo "<FAIL> die bisherige Fassung bleibt installiert."
    exit 2
fi
exit 0
