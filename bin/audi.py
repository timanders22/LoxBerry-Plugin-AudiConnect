#!REPLACELBPBINDIR/venv/bin/python3
"""Audi Connect - Abrufdienst fuer LoxBerry.

Holt die Werte der myAudi-Schnittstelle ueber die freie Bibliothek
"carconnectivity" samt ihrem Audi-Connector, legt sie als
JSON-Zwischenspeicher ab, gibt sie auf Wunsch ueber das LoxBerry-MQTT-Gateway
weiter und arbeitet Schreibbefehle aus einer Warteschlange ab, die der
Loxone-Endpunkt fuellt.

Zwei Bibliotheken, zwei Herkuenfte - das ist wichtig zu wissen:
  carconnectivity                        das Geruest, von Till Steinbach
  carconnectivity-connector-audi         der Audi-Teil, von Achim Fischer,
                                         aufbauend auf diesem Geruest

Der Audi-Connector ist deutlich juenger als der fuer Volkswagen (erste
Fassung 28.09.2025, aktuell 0.3.2) und hat einen anderen Betreuer. Technisch
ist er baugleich: dieselben Befehlsklassen, dieselben Attribute, dieselbe
Untergrenze von 180 Sekunden. Wo dieses Plugin auf etwas baut, das nur der
Connector liefern kann, steht der Vorbehalt dabei.

Drei Aufgaben, drei Dateien - dieses Skript ist der Dienst. Die Oberflaeche
(webfrontend/htmlauth/index.php) und der Miniserver-Endpunkt
(webfrontend/html/index.php) rufen es nie direkt auf, sondern lesen den
Zwischenspeicher beziehungsweise legen Befehle ab.

=============================================================================
WAS AM AUDI-CONNECTOR 0.3.2 GEMESSEN IST (20.08.2026)
=============================================================================
Gegen den Quelltext des Tags v0.3.2 gemessen - also gegen genau die Fassung,
die postinstall.sh festnagelt. Der Stand von "main" ist byteweise derselbe
(cmp ueber connector.py).

SECHS ATTRIBUTE GIBT ES IM KERNMODELL, DER AUDI-CONNECTOR FUELLT SIE NIE:
    software.version, license_plate, model_year, parking_brake,
    battery.total_capacity, CombustionDrive.oil_level
Gemessen: keiner dieser Namen kommt im Connector auch nur vor (Volltextsuche
ueber connector.py, vehicle.py, climatization.py, charging.py, capability.py).

BERICHTIGT IN 0.9.12: hier standen SIEBEN, mit "manufacturer" darunter.
Der Connector setzt es sehr wohl - vehicle.py Zeile 138,
"self.manufacturer._set_value(value='Audi')", auf der Einrueckungsebene
von __init__ und damit fuer JEDES Fahrzeug. An einem echten AudiVehicle
nachgemessen: v.manufacturer.value ergibt "Audi". Die uebrigen sechs sind
bestaetigt.
Das Plugin liest sie weiterhin - eine spaetere Connector-Fassung koennte sie
fuellen -, aber die Oberflaeche und die Feldtabellen BENENNEN sie als nicht
belegt. Ein Feld, das dauerhaft leer bleibt und nicht sagt warum, ist ein
Versprechen, das das Plugin nicht halten kann.

ZWEI BEFEHLE SIND VORHANDEN, ABER UNBRAUCHBAR BEZIEHUNGSWEISE SCHADHAFT:
  - wake-sleep mit "sleep": der Connector wirft dafuer ausdruecklich
    CommandError("Sleep command not supported by vehicle...") (Z. 3423).
    Deshalb bietet dieses Plugin nur "wake" an.
  - honk-flash: der else-Zweig haengt am try/except statt am if (Z. 3487-3490).
    Nach einem ERFOLGREICHEN POST wird deshalb CommandError("Unknown command
    ...") geworfen. Das Plugin wertet genau diese Meldung als Erfolg - der
    Ausnahmezweig ist nur erreichbar, wenn der POST 200/204 ergab. Derselbe
    Fehler steckt im Volkswagen-Connector (Z. 1920).

DER ORTSDIENST LAEUFT OHNE ZUTUN: carconnectivity.py registriert
OSMLocationService und GeofenceLocationService fest (Z. 333-340). Strasse und
Ort entstehen also von selbst, sobald eine Position vorliegt.

Aufrufe:
    audi.py                 Dienst (Dauerbetrieb)
    audi.py --einmal        ein einzelner Abruf, dann Ende
    audi.py --selbsttest    Pruefungen ohne Netz, Ausgabe als Klartext
    audi.py --themen        die MQTT-Themen des Sendecodes als JSON (Reiter Test)
    audi.py --mqtt-leeren   zurueckbehaltene Themen des Plugins am Broker
                            abraeumen (Deinstallation)
    audi.py --anmeldung-fehlt  meldet, dass die Anmeldung bei myAudi fehlt (bin/dienst.sh)
Jeder andere Schalter wird abgewiesen (C11, Durchgang 29.09.2026).
"""

from __future__ import annotations

import json
import au_anmeldung
import meld_merker
import uhrabgleich  # gemeinsames Uhrmodul (Frage 95), Abschrift bin/uhrabgleich.py
import logging
import math
import os
import re
import signal
import socket
import subprocess
import sys
import threading
import time
from datetime import datetime, timezone
from logging.handlers import RotatingFileHandler
from pathlib import Path


def lb_wurzel_ermitteln():
    """Den LoxBerry-Wurzelordner ohne festen Systempfad bestimmen.

    Vom eigenen Ablageort aufwaerts, bis ein Verzeichnis gefunden ist, das
    config/plugins, data/plugins UND config/system/general.json traegt.

    BERICHTIGT IN 0.9.20. Bis dahin genuegten config/plugins und
    webfrontend. Beides entsteht auf jedem Rechner, auf dem einmal ein
    Pruefstand ohne LBHOMEDIR gelaufen ist - und dann gilt ein Rest als
    Wurzel (Regeln/06, Raumklima 0.11.3: der Eichlauf loeschte in
    C:\\data\\plugins). Eine Anlage hat immer eine general.json, ein solcher
    Rest hat sie nie. In WSL gemessen (Fall h_py): ohne den dritten Nachweis
    legte ein Lauf in einem fremden Baum dessen data/plugins/audiconnect an.
    """
    d = os.path.dirname(os.path.abspath(__file__))
    for _ in range(8):
        if os.path.isdir(os.path.join(d, "config", "plugins")) \
                and os.path.isdir(os.path.join(d, "data", "plugins")) \
                and os.path.isfile(os.path.join(d, "config", "system", "general.json")):
            return d
        eltern = os.path.dirname(d)
        if eltern == d:
            break
        d = eltern
    return ""


def mqtt_wert_saeubern(wert):
    """Einen Wert fuer den UDP-Eingang des MQTT-Gateways unschaedlich machen.

    Das Gateway liest zeilenweise. Ein Zeilenumbruch im Wert zerlegt die
    Uebertragung, und aus den Bruchstuecken bildet das Gateway erfundene
    Themen. Ein Tabulator schadet ebenso, weil Leerzeichen Thema und Wert
    trennt.
    """
    text = str(wert)
    for zeichen in ("\r\n", "\r", "\n", "\t"):
        text = text.replace(zeichen, " ")
    while "  " in text:
        text = text.replace("  ", " ")
    return text.strip()


# ---------------------------------------------------------------------------
# Pfade aus dem EIGENEN Ablageort ableiten.
#
# Nicht ueber LoxBerry::System: das leitet den Pluginordner aus dem Aufrufort
# ab und liefert bei einem Start aus postinstall.sh oder aus dem Cron ueberall
# Leerstring. Sichtbare Folge waere ein Dienst, der gegen /-Pfade werkelt und
# trotzdem Erfolg meldet.
# ---------------------------------------------------------------------------
SELF = Path(__file__).resolve().parent            # <home>/bin/plugins/<ordner>


def _pname_bestimmen():
    """Der Ordnername, unter dem LoxBerry das Plugin fuehrt.

    Installiert ist SELF.name richtig (bin/plugins/<ordner>), und bei einer
    Zweitinstallation haengt LoxBerry _01 an - auch das traegt der Name.
    Im entpackten Archiv heisst SELF aber "bin", und dann zeigte PNAME bis
    0.9.11 auf einen Ordner "bin". LBPPLUGINDIR bekommt deshalb den
    Vorrang; webfrontend/html/au_lib.php macht es in au_paths() genauso.
    """
    umgebung = (os.environ.get("LBPPLUGINDIR") or "").strip()
    if umgebung:
        return os.path.basename(umgebung.rstrip("/"))
    # BERICHTIGT IN 0.9.20: hier stand ein Rueckfall auf den festen Namen
    # "audiconnect", sobald SELF "bin" hiess (Archivbau). Er ist fort - nicht
    # weil er schadete, sondern weil er einen Namen RAET. Der Archivfall
    # kommt seit 0.9.20 gar nicht mehr hierher: _lbhome_bestimmen() steigt
    # vorher aus, wenn keine Wurzel zu finden ist.
    return SELF.name


PNAME = _pname_bestimmen()


def _lbhome_bestimmen():
    """Die LoxBerry-Wurzel - LBHOMEDIR zuerst, dann der eigene Ablageort.

    BERICHTIGT IN 0.9.12. Hier stand
        if len(SELF.parents) >= 3: LBHOME = SELF.parents[2]
        else: LBHOME = Path(os.environ.get("LBHOMEDIR") or ...)
    - und weil ein Pfad fast immer drei Elternebenen hat, wurde LBHOMEDIR
    in der Praxis NIE gelesen. Installiert ist die Ableitung richtig
    (<home>/bin/plugins/<ordner> -> parents[2] = <home>). Im entpackten
    Archiv ist sie es nicht: dort heisst SELF "bin", und parents[2] zeigt
    auf das Verzeichnis UEBER dem Plugin. Gemessen: ein Lauf aus dem
    Archivbau legte data/plugins/bin/ neben dem Arbeitsordner an und
    schrieb loxone.json und cache.json hinein - ausserhalb jedes Plugins.

    Jetzt hat LBHOMEDIR den Vorrang, und der abgeleitete Pfad wird gegen
    das Bild eines LoxBerry gehalten (config/plugins und data/plugins
    muessen dort liegen), bevor er gilt.
    """
    umgebung = os.environ.get("LBHOMEDIR")
    if umgebung:
        k = Path(umgebung)
        if (k / "config" / "plugins").is_dir() and (k / "data" / "plugins").is_dir():
            return k.resolve()
    wurzel = lb_wurzel_ermitteln()
    if wurzel:
        return Path(wurzel)
    # BERICHTIGT IN 0.9.20. Hier standen zwei weitere Stufen: erst
    # SELF.parents[2] (drei Ebenen ueber dem Ablageort), dann SELF.parent
    # ("neben dem Plugin arbeiten"). Beide RATEN. Die zweite legte in einem
    # fremden Baum dessen data/plugins/<ordner> an - in WSL gemessen
    # (Fall h_py, 24.09.2026). Ohne brauchbare Wurzel wird jetzt gar nichts
    # getan (Regeln/06: warnen statt vollziehen).
    return None


LBHOME = _lbhome_bestimmen()
if LBHOME is None:
    sys.stderr.write(
        "FEHLER: Es wurde kein LoxBerry-Wurzelverzeichnis gefunden.\n"
        "        $LBHOMEDIR ist nicht gesetzt oder zeigt nicht auf eine Anlage,\n"
        "        und oberhalb von %s traegt kein Verzeichnis config/plugins,\n"
        "        data/plugins und config/system/general.json.\n"
        "        Es wurde nichts angelegt und nichts geschrieben.\n" % SELF)
    sys.exit(1)
# Die Gegenprobe zum Ordnernamen, VOR dem ersten Schreiben: liegt dieses
# Skript nicht im bin-Ordner der Anlage, und ist <ordner> dort auch kein
# eingerichtetes Plugin, dann kommt der Aufruf aus einem ausgepackten Archiv
# oder einem Pruefordner - dann wird nichts angelegt (NEU IN 0.9.20).
if SELF != LBHOME / "bin" / "plugins" / PNAME \
        and not (LBHOME / "config" / "plugins" / PNAME).is_dir():
    if "--selbsttest" in sys.argv:
        # Der Selbsttest misst die EINRICHTUNG (Konfiguration, Zugang,
        # Datenordner). Aus einem Archiv heraus gibt es nichts zu messen -
        # das sagt eine [INFO]-Zeile statt eines Abbruchs, damit die
        # Freigabepruefung "nicht feststellbar" melden kann statt "keine
        # auswertbare Ausgabe" (30.09.2026; bis 0.9.21 Abbruch mit rc 1).
        print("[INFO] Kein eingerichtetes Plugin '%s' unter %s - der Selbsttest "
              "prueft eine eingerichtete Anlage, hier ist nichts zu messen." % (PNAME, LBHOME))
        sys.exit(0)
    sys.stderr.write(
        "FEHLER: '%s' ist unter %s kein eingerichtetes Plugin, und %s ist\n"
        "        nicht dessen bin-Ordner. Es wurde nichts angelegt.\n"
        % (PNAME, LBHOME, SELF))
    sys.exit(1)

PDATA = LBHOME / "data" / "plugins" / PNAME
PLOG = LBHOME / "log" / "plugins" / PNAME
PCONFIG = LBHOME / "config" / "plugins" / PNAME

DATEI_CONFIG = PCONFIG / "audi.json"
DATEI_ZUGANG = PCONFIG / "zugang.json"
DATEI_CACHE = PDATA / "cache.json"
DATEI_LOXONE = PDATA / "loxone.json"
DATEI_ZUSTAND = PDATA / "zustand.json"
DATEI_TOKEN = PDATA / "token.json"          # Anmeldemarken der Bibliothek
DATEI_ZWISCHEN = PDATA / "bibliothek_cache.json"
DATEI_MERKER = PDATA / "merker.json"        # ueberlebt einen Neustart
DATEI_PIN = PDATA / "pin_sperre.json"       # C1: Fehlschlaege der S-PIN (0600)
DATEI_ANMELDESPERRE = PDATA / "anmeldesperre.json"   # C10 (0600)
DATEI_LEBEN = PDATA / "lebenszeichen"       # C12: liest der Waechter in dienst.sh
DATEI_GEMELDET = PDATA / "gemeldet.json"    # gemeldete Stoerungen, uebersteht Neustart und Update
DATEI_SOLL = PDATA / "soll_laufen"          # legt dienst.sh an; der Waechter braucht ihn
DATEI_GESCHEITERT = PDATA / "start_gescheitert"     # wie in dienst.sh: der Start ist gescheitert
ORDNER_BEFEHLE = PDATA / "befehle"
ORDNER_ANTWORTEN = PDATA / "antworten"
ORDNER_VERLAUF = PDATA / "verlauf"
DATEI_LADUNGEN = ORDNER_VERLAUF / "ladungen.csv"
DATEI_LOG = PLOG / "audi.log"
SKRIPT_MELDEN = SELF / "au_notify.php"
DATEI_THEMEN = SELF / "au_themen.json"      # M1/M7: die eine Themen-Tabelle
DATEI_ABO = PCONFIG / "mqtt_subscriptions.cfg"   # M10: liest das Gateway V1

# Muessen zu au_vorgaben() in webfrontend/html/au_lib.php passen.
#
# Der Takt hat eine harte Untergrenze von 180 Sekunden: der Connector wirft
# darunter beim Anlegen einen ValueError ("Intervall must be at least 180
# seconds"). Der Wert wird deshalb schon hier gekappt, nicht erst dort.
VORGABEN = {
    "intervall": 300,
    "takt_wartung": 12,
    "mqtt_ein": 0,
    "mqtt_topic": "audi",
    "steuerung_ein": 0,
    "temp_min": 16,
    "temp_max": 29,
    "verlauf_tage": 8,
    # --- Eingreifende Befehle: ZWEITER Haken, ab Werk aus -------------------
    # Ver- und Entriegeln, Hupe und Lichthupe wirken auf ein Fahrzeug, das
    # irgendwo im oeffentlichen Raum steht. Sie haengen deshalb nicht am
    # allgemeinen Steuerungshaken, sondern an einem eigenen, der ZUSAETZLICH
    # gesetzt sein muss. Der Vorbehalt steht in der Oberflaeche daneben.
    "gefahr_ein": 0,
    "probe_ein": 0,
    "gps_ein": 1,
    "melden_ein": 1,
    # --- Drosselung --------------------------------------------------------
    "abruf_abstand": 60,
    "befehle_stunde": 30,
    "strom_abstand": 300,
    # --- Gerechnete Groessen. Leer heisst: der Wert entsteht nicht. --------
    "kapazitaet": 0,
    "heim_breite": "",
    "heim_laenge": "",
    "heim_radius": 150,
    # --- Vorklimatisierung am Abfahrtsassistenten - ab Werk AUS ------------
    "abfahrt_ein": 0,
    "abfahrt_praefix": "abfahrt",
    "abfahrt_vorlauf": 20,
    "abfahrt_temp": 21,
    "abfahrt_alter": 300,
    "abfahrt_fahrzeug": 1,
    # --- Ladeempfehlung aus einem fremden Thema - ab Werk AUS --------------
    "ladeempf_ein": 0,
    "ladeempf_thema": "",
    "ladeempf_grenze": 0,
    "ladeempf_unter": 1,
    "ladeempf_alter": 900,
    # --- Gruppe 41 (0.9.30): Hausform - dieselben Werte wie in au_vorgaben(), alles ab Werk aus ---
    # Zweite Quelle der Ladeempfehlung: "thema" (wie bisher) oder "haus" (haus/strompreis/aktuell).
    "ladeempf_quelle": "thema",
    # Haus-Themen (Regeln/07 Nr. 15) ueber die Dauerverbindung des Horchers.
    "haus_abfahrt_ein": 0,
    "vorklima_anwesend_ein": 0,
    "vorklima_wetter_ein": 0,
    "vorklima_kalt_unter": 5,
    "vorklima_heiss_ueber": 25,
    "ankunft_ein": 0,
    "ankunft_quelle": "",
    "haus_strompreis_ein": 0,
    # Meldungen an SignalBot (E9): Hauptschalter aus, je Ereignis abwaehlbar.
    "signal_ein": 0,
    "signal_praefix": "signalbot",
    "signal_laden_fertig": 1,
    "signal_laden_abbruch": 1,
    "signal_offen": 1,
    "signal_ausfall": 1,
    "signal_vorklima": 1,
    # Sammelthemen und Kabel-Warnung (0.9.32, Regeln/07): dieselben Werte wie die PHP-Vorgaben.
    "haus_fahrzeug_ein": 1,
    "kabel_soc": 30,
    "kabel_uhr": "20:00",
    "kabel_abfahrt_min": 60,
    "signal_kabel": 1,
    "vorklima_min_soc": 20,
    "vorklima_nur_kabel": 0,
    "ansage_kabel_vergessen": 1,
    # --- Nr. 36 b (seit 0.9.25): Ansageanlaesse - dieselben Werte wie in au_vorgaben().
    # Der Block tts gehoert der Bruecke (bin/au_ansage.php).
    "ansage_laden_fertig": 1,
    "ansage_laden_abbruch": 1,
    "ansage_offen": 1,
    "ansage_licht": 1,
    "ansage_klima": 1,
    "ansage_ausfall": 1,
}

TAKT_MIN = 180

# Zustaende, die Loxone als Zahl braucht. Ein unbekannter Zustand wird zu None
# (am Endpunkt ein Strich), NICHT zu 0 - eine 0 waere eine stille
# Falschaussage: "Tueren zu", obwohl niemand es weiss.
OFFEN_ZU = {"closed": 0, "open": 1, "ajar": 1}
AN_AUS = {"off": 0, "on": 1}
VERRIEGELT = {"locked": 1, "unlocked": 0}
KLIMA_AN = {"off": 0, "heating": 1, "cooling": 1, "ventilation": 1}
# Der Klartext dahinter, als Stufe fuer Loxone: 0 aus, 1 heizen, 2 kuehlen,
# 3 luefteln. KLIMA bildet alle drei auf 1 ab - wer den Unterschied braucht,
# liest KLIMAART.
KLIMA_ART = {"off": 0, "heating": 1, "cooling": 2, "ventilation": 3}
LADEN_AN = {"charging": 1, "off": 0, "ready_for_charging": 0, "conservation": 0,
            "error": 0, "discharging": 0}
# Auch hier der Klartext als Stufe: LAEDT bildet fuenf Zustaende auf 0 ab.
LADE_STUFE = {"off": 0, "charging": 1, "ready_for_charging": 2,
              "conservation": 3, "discharging": 4, "error": 5}
KABEL = {"connected": 1, "disconnected": 0}
STECKER = {"locked": 1, "unlocked": 0}
# Gemessen am Kern (charging_connector.py Z. 83-88).
EXTERNE_KRAFT = {"unavailable": 0, "available": 1, "active": 2}
# Gemessen am Kern (charging.py Z. 178-182).
LADESTROMART = {"off": 0, "ac": 1, "dc": 2}
# Gemessen am Kern (position.py Z. 86-89): der Wert heisst "parking", nicht
# "parked". Ein geratener Name waere hier still falsch gewesen.
POSITIONSART = {"parking": 1, "driving": 2, "invalid": 0}
# Fahrzeugzustand als Stufe: je hoeher, desto "wacher".
FAHRZEUGZUSTAND = {"offline": 0, "parked": 1, "ignition_on": 2, "driving": 3}
ERREICHBAR = {"online": 1, "reachable": 1, "connected": 1,
              "offline": 0, "disconnected": 0, "error": 0}
HEIZQUELLE = {"electric": 1}

# Ladestrom: der Connector nimmt nur diese Stufen an. Fahrzeuge, die den Strom
# in Ampere fuehren, koennen 5/10/13/32; die uebrigen kennen nur "reduziert"
# (6) und "maximal" (16). Welches von beidem, weiss nur das Fahrzeug - deshalb
# werden hier alle sechs zugelassen und die Ablehnung der Bibliothek
# weitergereicht, statt vorher zu raten.
LADESTROM_STUFEN = (5, 6, 10, 13, 16, 32)

# ---------------------------------------------------------------------------
# Fehlerklassen als ZAHL.
#
# Bis 0.9.7 hat der Endpunkt versucht, aus dem Fehlertext eine Klasse zu
# raten - er suchte nach "429", "timeout", "too many". Im Text steht aber die
# DEUTSCHE Fassung, die fehlertext() weiter unten erzeugt. Von vierzehn
# Meldungen trafen genau zwei, und die nur zufaellig, weil sie das Wort
# "Zugangsdaten" enthalten. Ausgerechnet die beiden Faelle, wegen derer es die
# Klasse gibt - "Konto gedrosselt" gegen "Audi gestoert" -, waren
# unerreichbar.
#
# Die Klasse entsteht jetzt HIER, an der Ausnahme selbst, und wandert als Zahl
# in zustand.json und loxone.json. Der Endpunkt liest sie, statt zu raten.
# ---------------------------------------------------------------------------
CODE_OK = 0
CODE_NIE = 1
CODE_ANMELDUNG = 2
CODE_GEDROSSELT = 3
CODE_UNERREICHBAR = 4
CODE_STOERUNG = 5
CODE_KEIN_FAHRZEUG = 6
CODE_ZUGANG_FEHLT = 7
CODE_EINRICHTUNG = 8
CODE_UNBEKANNT = 9

_LAUF = True
_LOG = logging.getLogger("audi")
VERFALL_BEFEHL = 300
_LETZTE_MELDUNG: dict = {}
_LETZTE_NOTIZ: dict = {}


class WachsameRotation(RotatingFileHandler):
    """Umlaufender Protokollhandler, der eine geloeschte Datei neu oeffnet.

    `log/plugins` liegt auf einer Ramdisk (zram). Wird sie geleert, raeumt
    LoxBerrys `log_maint` auf, oder loescht jemand die Datei von Hand, dann
    schreibt ein einmal geoeffneter Handler bis zum Prozessende in einen
    Inode, den es nicht mehr gibt - ohne Fehlermeldung, ohne Datei, ohne
    Hinweis. Am Geraet gemessen (06.09.2026, Python 3.13.5): FileHandler und
    RotatingFileHandler verlieren die Zeile, WatchedFileHandler nicht.

    Die Standardbibliothek hat den WatchedFileHandler, aber nicht zusammen
    mit dem Umlauf. Deshalb hier beides: vor jeder Zeile Geraetenummer und
    Inode vergleichen, bei Abweichung neu oeffnen, nach jedem Umlauf die
    Kennung nachfuehren.
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._kennung = self._kennung_lesen()

    def _kennung_lesen(self):
        """(Geraetenummer, Inode) der Datei - None, wenn es sie nicht gibt."""
        try:
            s = os.stat(self.baseFilename)
        except OSError:
            return None
        return (s.st_dev, s.st_ino)

    def _nachfassen(self):
        """Neu oeffnen, wenn unter dem offenen Deskriptor eine andere (oder
        gar keine) Datei mehr liegt."""
        if self._kennung_lesen() == self._kennung:
            return
        if self.stream is not None:
            try:
                self.stream.flush()
            finally:
                self.stream.close()
                self.stream = None
        self.stream = self._open()
        self._kennung = self._kennung_lesen()

    def emit(self, record):
        try:
            self._nachfassen()
        except Exception:
            # Ein Fehlschlag beim Nachfassen darf die Zeile nicht kosten:
            # lieber in den alten Deskriptor schreiben als gar nicht.
            pass
        super().emit(record)

    def doRollover(self):
        super().doRollover()
        self._kennung = self._kennung_lesen()


# ---------------------------------------------------------------------------
# Protokollierung
#
# Ausschliesslich in die Datei. Das Startskript leitet die Ausgabe des Dienstes
# ohnehin in dieselbe Datei um - ein zweiter Kanal nach stdout schriebe jede
# Zeile doppelt hinein.
# ---------------------------------------------------------------------------
def log_einrichten() -> None:
    PLOG.mkdir(parents=True, exist_ok=True)
    _LOG.setLevel(logging.INFO)
    try:
        h = WachsameRotation(DATEI_LOG, maxBytes=512000, backupCount=1, encoding="utf-8")
    except OSError as err:
        h = logging.StreamHandler(sys.stderr)
        print(f"Logdatei nicht beschreibbar ({err}) - schreibe nach stderr.", file=sys.stderr)
    h.setFormatter(logging.Formatter("[%(asctime)s] %(levelname)s %(message)s", "%Y-%m-%d %H:%M:%S"))
    _LOG.handlers = [h]
    _LOG.propagate = False
    # Die Bibliothek protokolliert reichlich und in den eigenen Wurzel-Logger.
    # Ohne diesen Umweg landet nichts davon in der Plugin-Logdatei, und mit
    # DEBUG wuerde sie unlesbar.
    wurzel = logging.getLogger("carconnectivity")
    wurzel.handlers = [h]
    wurzel.setLevel(logging.WARNING)
    wurzel.propagate = False
    for fremd in ("requests", "urllib3", "oauthlib", "requests_oauthlib", "paho"):
        logging.getLogger(fremd).setLevel(logging.WARNING)


def melde_gebremst(schluessel: str, text: str, sekunden: int = 3600) -> None:
    """Dieselbe Meldung hoechstens einmal je Zeitfenster - sonst wird die
    Logdatei durch eine Dauerstoerung unlesbar."""
    jetzt = time.time()
    if not 0 <= jetzt - _LETZTE_MELDUNG.get(schluessel, 0) < sekunden:
        _LETZTE_MELDUNG[schluessel] = jetzt
        _LOG.warning(text)


GEMELDET_MAX_S = 30 * 86400


def gemeldet_lesen() -> dict:
    jetzt = time.time()
    aus = {}
    for k, v in merker_json(DATEI_GEMELDET).items():
        ts = zahl(v.get("ts")) if isinstance(v, dict) else None
        if ts and (v.get("offen") or abs(jetzt - ts) < GEMELDET_MAX_S):
            aus[k] = dict(v, ts=ts)
    return aus


def gemeldet_erledigt(schluessel: str, vergessen: bool = False) -> None:
    """Die Stoerung ist vorbei. Eine neue darf gemeldet werden, wenn die Sperrzeit seit der
    letzten Meldung um ist - mit vergessen=True sofort."""
    if vergessen:
        _LETZTE_NOTIZ.pop(schluessel, None)
    g = gemeldet_lesen()
    if schluessel not in g:
        return
    if vergessen:
        del g[schluessel]
    elif g[schluessel].get("offen"):
        g[schluessel]["offen"] = 0
    else:
        return
    merker_json_schreiben(DATEI_GEMELDET, g)


def melden(schluessel: str, schwere: int, text: str, sekunden: int = 21600,
           stoerung: bool = False) -> bool:
    """Eine Meldung in den Benachrichtigungsbereich des LoxBerry legen.

    Fuer Python gibt es dafuer keine LoxBerry-Schnittstelle, deshalb der Umweg
    ueber bin/au_notify.php. Schlaegt er fehl, ist das KEIN Fehler des
    Abrufs - es wird vermerkt und weitergearbeitet.

    Gebremst wie das Protokoll: eine Dauerstoerung darf den
    Benachrichtigungsbereich nicht zuschuetten. stoerung=True: einmal, bis
    gemeldet_erledigt() die Stoerung schliesst - auch ueber einen Neustart.
    Ausgeschaltet gilt sie als nicht gemeldet; den Ausfall fuehrt ausfall_glocke().
    False, wenn sie sich nicht ablegen liess; dann gilt sie als nicht gemeldet.
    Bricht die Zeitgrenze erst nach "ABLEGEN" ab, gilt sie als abgelegt.
    """
    if not config().get("melden_ein"):
        if stoerung and schluessel != "abruf":
            gemeldet_erledigt(schluessel, True)
        return True
    jetzt = time.time()
    if 0 <= jetzt - _LETZTE_NOTIZ.get(schluessel, 0) < sekunden:
        return True
    if stoerung:
        alt = gemeldet_lesen().get(schluessel)
        if alt and (alt.get("offen") or abs(jetzt - alt["ts"]) < sekunden):
            return True
    if not SKRIPT_MELDEN.is_file():
        melde_gebremst("melden_fehlt",
                       f"{SKRIPT_MELDEN} fehlt - es wurde keine Benachrichtigung abgelegt.",
                       86400)
        return True
    try:
        e = subprocess.run(["php", str(SKRIPT_MELDEN), str(int(schwere)), text, PNAME],
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=20,
                           check=False)
        if e.returncode != 0:
            melde_gebremst("melden_fehl",
                           "Benachrichtigung nicht abgelegt (%s): %s"
                           % (e.returncode, e.stderr.decode("utf-8", "replace").strip()),
                           86400)
            return False
    except (OSError, subprocess.SubprocessError) as err:
        melde_gebremst("melden_ruf", f"au_notify.php nicht aufrufbar: {err}", 86400)
        if b"ABLEGEN" not in (getattr(err, "stdout", None) or b""):
            return False
    _LETZTE_NOTIZ[schluessel] = jetzt
    if stoerung:
        g = gemeldet_lesen()
        g[schluessel] = {"ts": int(jetzt), "offen": 1}
        merker_json_schreiben(DATEI_GEMELDET, g)
    return True


# ---------------------------------------------------------------------------
# Konfiguration
# ---------------------------------------------------------------------------
def json_lesen(pfad: Path) -> dict:
    try:
        with pfad.open("r", encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def json_schreiben(pfad: Path, daten, rechte=None) -> bool:
    """Erst in eine Nebendatei, dann umbenennen. So liest die Oberflaeche nie
    eine halb geschriebene Datei.

    RECHTE VOR INHALT (C4, Durchgang 29.09.2026). Bis 0.9.21 hiess die
    Nebendatei <datei>.tmp ohne PID, entstand mit der umask und bekam die
    gewuenschten Rechte erst NACH dem Fuellen. Jetzt traegt sie die PID -
    zwei Prozesse schieben sich keine halbe Datei unter -, und sind Rechte
    verlangt, stehen sie fest, bevor ein Byte hineingeht (Regeln/03,
    "Rechte vor Inhalt").
    """
    tmp = None
    try:
        pfad.parent.mkdir(parents=True, exist_ok=True)
        text = json.dumps(daten, ensure_ascii=False, indent=1, default=str)
        tmp = pfad.with_name("%s.%d.tmp" % (pfad.name, os.getpid()))
        fd = os.open(str(tmp), os.O_WRONLY | os.O_CREAT | os.O_TRUNC,
                     0o600 if rechte is not None else 0o666)
        try:
            if rechte is not None:
                os.fchmod(fd, rechte)
            f = os.fdopen(fd, "w", encoding="utf-8")
            fd = -1
            with f:
                f.write(text)
        finally:
            if fd >= 0:
                os.close(fd)
        os.replace(tmp, pfad)
        return True
    except (OSError, TypeError, ValueError) as err:
        _LOG.error("Datei %s konnte nicht geschrieben werden: %s", pfad, err)
        if tmp is not None:
            try:
                tmp.unlink()
            except OSError:
                pass
        return False


def merker_json(datei: Path) -> dict:
    """Ein Merker ueber meld_merker.py: Nimmt der Datenordner nichts an, fuehrt der Ersatz in /tmp."""
    try:
        d = json.loads(meld_merker.merker_lesen(datei))
    except ValueError:
        return {}
    return d if isinstance(d, dict) else {}


def merker_weg(datei: Path) -> bool:
    """Gibt es den Merker nicht? Leer oder unlesbar gilt als da: Ein Schutz faellt geschlossen aus. Nur ein leerer Ersatz heisst geloescht."""
    if meld_merker.merker_lesen(datei):
        return False
    try:
        return os.stat(meld_merker.merker_ersatz(datei)).st_size == 0
    except OSError:
        return not os.path.lexists(datei)


def merker_json_schreiben(datei: Path, daten: dict) -> None:
    meld_merker.merker_schreiben(datei, json.dumps(daten), 0o600)


def lebenszeichen_schreiben(cfg: dict) -> None:
    """C12 (Durchgang 29.09.2026): "<unixzeit> <takt>" nach DATEI_LEBEN.

    Der Waechter in bin/dienst.sh sah bis 0.9.21 nur, OB der Prozess lebt.
    Ein Dienst, der in einem Abruf haengt, lebt und schreibt nichts - er
    wurde nie neu gestartet. Geschrieben wird beim Start, je Takt und in
    der Wartezeit alle 30 Sekunden; liegt der Wert mehr als das Dreifache
    des Takts zurueck, startet der Waechter neu.
    """
    try:
        PDATA.mkdir(parents=True, exist_ok=True)
        tmp = DATEI_LEBEN.with_name("%s.%d.tmp" % (DATEI_LEBEN.name, os.getpid()))
        tmp.write_text("%d %d\n" % (int(time.time()), ganz(cfg.get("intervall"), 300)),
                       encoding="utf-8")
        os.replace(str(tmp), str(DATEI_LEBEN))
    except OSError:
        pass


def ganz(wert, ersatz: int) -> int:
    try:
        return int(wert)
    except (TypeError, ValueError):
        return ersatz


def zahl(wert):
    """Fliesskommazahl oder None. Ein leeres Feld ergibt None, nicht 0."""
    if wert is None or wert == "":
        return None
    try:
        return float(str(wert).replace(",", "."))
    except (TypeError, ValueError):
        return None


def config() -> dict:
    c = dict(VORGABEN)
    c.update(json_lesen(DATEI_CONFIG))
    c["intervall"] = max(TAKT_MIN, min(3600, ganz(c.get("intervall"), 300)))
    c["takt_wartung"] = max(1, min(240, ganz(c.get("takt_wartung"), 12)))
    c["temp_min"] = max(10, min(30, ganz(c.get("temp_min"), 16)))
    c["temp_max"] = max(10, min(30, ganz(c.get("temp_max"), 29)))
    if c["temp_min"] > c["temp_max"]:
        c["temp_min"], c["temp_max"] = c["temp_max"], c["temp_min"]
    c["verlauf_tage"] = max(1, min(90, ganz(c.get("verlauf_tage"), 8)))
    c["abruf_abstand"] = max(0, min(3600, ganz(c.get("abruf_abstand"), 60)))
    c["befehle_stunde"] = max(0, min(500, ganz(c.get("befehle_stunde"), 30)))
    c["strom_abstand"] = max(0, min(3600, ganz(c.get("strom_abstand"), 300)))
    # zahl() statt ganz(): ganz("77,4") und ganz("77.4") ergaben beide 0,
    # und mit einer Kapazitaet 0 entstehen VERBRAUCH und LADEKWH nie. Ueber
    # die Oberflaeche war das nicht erreichbar (sie weist Komma ab), wohl
    # aber ueber eine zurueckgespielte Sicherung oder eine von Hand
    # bearbeitete Datei. Nebenbei traegt die Kapazitaet jetzt Nachkommastellen
    # - ein e-tron 55 hat 86,5 kWh, und 86 statt 86,5 verschiebt Verbrauch
    # und geladene Menge um rund ein halbes Prozent.
    c["kapazitaet"] = max(0.0, min(500.0, zahl(c.get("kapazitaet")) or 0.0))
    c["heim_radius"] = max(20, min(5000, ganz(c.get("heim_radius"), 150)))
    c["abfahrt_vorlauf"] = max(1, min(120, ganz(c.get("abfahrt_vorlauf"), 20)))
    c["abfahrt_temp"] = max(c["temp_min"], min(c["temp_max"],
                                               ganz(c.get("abfahrt_temp"), 21)))
    c["abfahrt_alter"] = max(60, min(3600, ganz(c.get("abfahrt_alter"), 300)))
    c["abfahrt_fahrzeug"] = max(1, min(99, ganz(c.get("abfahrt_fahrzeug"), 1)))
    c["ladeempf_alter"] = max(60, min(86400, ganz(c.get("ladeempf_alter"), 900)))
    # Gruppe 41 (0.9.30)
    c["vorklima_kalt_unter"] = max(-30, min(45, ganz(c.get("vorklima_kalt_unter"), 5)))
    c["vorklima_heiss_ueber"] = max(-30, min(45, ganz(c.get("vorklima_heiss_ueber"), 25)))
    # 0.9.32: Sammelthemen, Kabel-Warnung, Mindest-Akku. "0" waere in Python wahr, in PHP leer.
    for s in ("haus_fahrzeug_ein", "signal_kabel", "vorklima_nur_kabel", "ansage_kabel_vergessen"):
        c[s] = 1 if str(c.get(s)).strip() == "1" else 0
    c["kabel_soc"] = max(1, min(100, ganz(c.get("kabel_soc"), 30)))
    c["kabel_abfahrt_min"] = max(0, min(720, ganz(c.get("kabel_abfahrt_min"), 60)))
    c["vorklima_min_soc"] = max(0, min(100, ganz(c.get("vorklima_min_soc"), 20)))
    if c["ladeempf_quelle"] not in ("thema", "haus"):
        c["ladeempf_quelle"] = "thema"
    return c


def zugang() -> dict:
    z = json_lesen(DATEI_ZUGANG)
    return {
        "email": str(z.get("email") or "").strip(),
        "passwort": str(z.get("passwort") or ""),
        "spin": str(z.get("spin") or ""),
    }


# ---------------------------------------------------------------------------
# MQTT ueber das LoxBerry-Gateway
#
# Das MQTT-Gateway ist seit LoxBerry 3 Bestandteil des Systems, kein Plugin.
# Es wird nicht nachinstalliert, sondern unter System -> MQTT Gateway
# eingeschaltet.
#
# Achtung: Mqtt.Brokerhost ist ab Werk gesetzt ("localhost"). Eine Pruefung
# darauf beantwortet also NICHT die Frage, ob Nachrichten ankommen koennen.
# Massgeblich ist Gatewayautostart.
# ---------------------------------------------------------------------------
def au_autostart(w):
    return w is None or str(w).strip().lower() in ("", "1", "true", "yes", "on", "enabled", "enable", "check",
                                                   "checked", "select", "selected")


def mqtt_zustand() -> dict:
    gen = json_lesen(LBHOME / "config" / "system" / "general.json")
    m = gen.get("Mqtt") or gen.get("mqtt") or {}
    autostart = m.get("Gatewayautostart", m.get("gatewayautostart"))
    udp = m.get("Udpinport", m.get("udpinport"))
    try:
        udp = int(udp)
    except (TypeError, ValueError):
        udp = 0
    return {
        "gefunden": bool(m),
        "autostart": 1 if m and au_autostart(autostart) else 0,
        "udpport": udp,
        "broker": str(m.get("Brokerhost", m.get("brokerhost", ""))),
        "brokerport": str(m.get("Brokerport", m.get("brokerport", ""))),
    }


def mqtt_broker() -> dict:
    """Zugang zum Broker - fuer den Horcher, der ZUHOERT statt zu senden.

    Gesendet wird ueber den UDP-Eingang des Gateways; dafuer braucht es keine
    Anmeldung. Zum Abonnieren fremder Themen fuehrt aber kein Weg am Broker
    vorbei, und der des LoxBerry verlangt ab Werk eine Anmeldung.
    """
    gen = json_lesen(LBHOME / "config" / "system" / "general.json")
    m = gen.get("Mqtt") or gen.get("mqtt") or {}

    def hol(gross, klein, ersatz=""):
        if gross in m:
            return m[gross]
        return m.get(klein, ersatz)

    return {
        "host": str(hol("Brokerhost", "brokerhost", "localhost")) or "localhost",
        "port": ganz(hol("Brokerport", "brokerport", 1883), 1883),
        "benutzer": str(hol("Brokeruser", "brokeruser", "")),
        "passwort": str(hol("Brokerpass", "brokerpass", "")),
    }


def mqtt_senden(paare: dict, praefix: str) -> int:
    """Sendet ueber den UDP-Eingang des Gateways. Rueckgabe: Zahl der Datagramme.

    SEIT 0.9.22 (Durchgang 29.09.2026) je Thema nach bin/au_themen.json:
      M1  ein Zustand geht mit "retain", alles andere mit "publish"
          (Regeln/07: der UDP-Eingang kennt beide Befehle);
      M3  ERST saeubern, DANN auf leer pruefen - bis 0.9.21 umgekehrt, und
          " \n " ging als leere Nutzlast hinaus (gemessen, F4);
      M2  ein retained Zustand ohne Wert geht als "-" (Entscheidung 5), ein
          Messwert ohne Wert gar nicht. Bis 0.9.21 blieb ein geleerter Text
          wie tueren_namen im Eingang stehen (gemessen, F2);
      M6  5 ms Pause je Datagramm - der UDP-Eingang verliert Stoesse ohne
          Pause (Regeln/07). Bis 0.9.21: 54 Datagramme in 0,7 ms.
    Ein Thema, das nicht in der Tabelle steht, geht nicht hinaus.
    """
    z = mqtt_zustand()
    if not z["udpport"]:
        melde_gebremst("mqtt_kein_port",
                       "MQTT: kein UDP-Eingangsport in general.json gefunden - nichts gesendet.")
        return 0
    if not z["autostart"]:
        melde_gebremst(
            "mqtt_aus",
            "MQTT: das Gateway ist nicht auf Autostart gestellt (System -> MQTT Gateway). "
            "Es wird gesendet, aber vermutlich hoert niemand zu.",
        )
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    except OSError as err:
        melde_gebremst("mqtt_socket", f"MQTT: Socket nicht moeglich ({err}).")
        return 0
    gesendet = 0
    try:
        for k, v in paare.items():
            behalten = thema_retained(k)
            if behalten is None:
                melde_gebremst("mqtt_unbekannt",
                               "MQTT: das Thema %s steht nicht in %s - es wird nicht gesendet."
                               % (k, DATEI_THEMEN), 86400)
                continue
            # Zeilenumbrueche zerreissen die Syntax des UDP-Gateways: es liest
            # Zeile fuer Zeile, ein \n im Wert waere der Anfang eines neuen
            # Befehls. mqtt_wert_saeubern() nimmt sie heraus - und ERST danach
            # wird gefragt, ob etwas uebrig ist (M3).
            wert_text = "" if v is None else mqtt_wert_saeubern(v)
            if wert_text == "":
                if not behalten:
                    continue            # M2: Messwert ohne Wert
                wert_text = "-"         # M2: Zustand ohne Aussage, nie leer retained
            befehl = "retain" if behalten else "publish"
            s.sendto(f"{befehl} {praefix}/{k} {wert_text}".encode("utf-8"),
                     ("127.0.0.1", z["udpport"]))
            gesendet += 1
            time.sleep(0.005)           # M6
    except OSError as err:
        melde_gebremst("mqtt_senden", f"MQTT: Senden fehlgeschlagen ({err}).")
    finally:
        s.close()
    return gesendet


# M8: Klartext zu den Rueckgabecodes eines CONNACK. paho 1.x meldet die Codes
# von MQTT 3.1.1 (1-5), paho 2.x die Ursachencodes von MQTT 5 (128-136) - am
# Geraet steht paho 2.1.0 (README). Paare wie APC-UPS 1.2.14 (apc_common.py).
CONNACK_TEXT = {1: "Protokollfassung abgelehnt", 2: "Client-Kennung abgelehnt",
                3: "Server nicht verfuegbar", 4: "Benutzername oder Kennwort falsch",
                5: "nicht berechtigt",
                128: "unbestimmter Fehler", 129: "fehlerhaftes Paket",
                130: "Protokollfehler", 131: "Fehler der Gegenstelle",
                132: "Protokollfassung abgelehnt", 133: "Client-Kennung abgelehnt",
                134: "Benutzername oder Kennwort falsch", 135: "nicht berechtigt",
                136: "Server nicht verfuegbar"}
CONNACK_ZUGANG = (4, 5, 134, 135)


class Horcher:
    """Haelt eine Verbindung zum Broker und die zuletzt empfangenen Werte.

    Der Horcher gehoert in den DIENST, nicht in die Oberflaeche. Zwei
    Verbindungen zum selben Broker aus zwei Prozessen waeren zwei Stellen, die
    auseinanderlaufen - und die Oberflaeche wird bei jedem Klick neu aufgebaut,
    haette also nie eine Vorgeschichte.
    """

    def __init__(self):
        self.client = None
        self.werte: dict = {}          # thema -> (wert, zeitstempel)
        # Gruppe 41: haus/<quelle>/... mit Retain-Bit; Frische nur ueber den live gesehenen Zaehler.
        self.haus: dict = {}
        self.themen: set = set()
        self.fehler = ""
        self.verbunden = False

    def moeglich(self):
        try:
            import paho.mqtt.client as mqtt  # noqa: F401
        except ImportError:
            return (False, "Das Python-Modul paho-mqtt fehlt in der virtuellen Umgebung. "
                           "carconnectivity bringt es NICHT mit - postinstall.sh "
                           "installiert es zusaetzlich, und das braucht eine "
                           "Internetverbindung. Ohne es kann das Plugin keine fremden "
                           "Themen lesen; Vorklimatisierung und Ladeempfehlung bleiben aus.")
        return (True, "")

    def sicherstellen(self, themen: set) -> None:
        """Verbindet, falls noetig, und richtet die Abos auf themen aus."""
        themen = {t for t in themen if t}
        if not themen:
            self.schliessen()
            return
        ok, grund = self.moeglich()
        if not ok:
            if self.fehler != grund:
                self.fehler = grund
                melde_gebremst("horcher_modul", grund, 86400)
            return
        import paho.mqtt.client as mqtt

        if self.client is None:
            b = mqtt_broker()
            try:
                # Ein eigener Client-Name je Prozess: zwei Clients mit
                # demselben Namen werfen sich gegenseitig vom Broker.
                self.client = mqtt.Client(
                    mqtt.CallbackAPIVersion.VERSION2,
                    client_id="audiconnect-%s-%d" % (PNAME, os.getpid()))
            except (AttributeError, TypeError):
                # Aeltere paho-Fassungen kennen die Aufzaehlung nicht.
                self.client = mqtt.Client(client_id="audiconnect-%s-%d"
                                          % (PNAME, os.getpid()))
            if b["benutzer"] != "":
                self.client.username_pw_set(b["benutzer"], b["passwort"])
            self.client.on_message = self._nachricht
            self.client.on_connect = self._verbunden_cb
            self.client.on_disconnect = self._getrennt_cb
            try:
                self.client.connect(b["host"], b["port"], keepalive=60)
                self.client.loop_start()
            except Exception as err:  # noqa: BLE001
                grund = ("Der Broker %s:%d hat die Verbindung nicht angenommen: %s. "
                         "Ist ein Benutzer hinterlegt? Der Broker des LoxBerry "
                         "verlangt ab Werk eine Anmeldung."
                         % (b["host"], b["port"], err))
                self.fehler = grund
                melde_gebremst("horcher_verbindung", grund, 900)
                self.client = None
                return
            self.fehler = ""

        neu = themen - self.themen
        fort = self.themen - themen
        for t in sorted(fort):
            try:
                self.client.unsubscribe(t)
            except Exception:  # noqa: BLE001
                pass
            self.werte.pop(t, None)
        for t in sorted(neu):
            try:
                self.client.subscribe(t, qos=0)
                _LOG.info("Horcher abonniert %s", t)
            except Exception as err:  # noqa: BLE001
                melde_gebremst("horcher_abo", "Abo %s nicht moeglich: %s" % (t, err), 900)
        self.themen = set(themen)

    def _verbunden_cb(self, client=None, userdata=None, flags=None,
                      rc=None, properties=None):
        """Der Broker hat geantwortet - aber WIE?

        BERICHTIGT IN 0.9.12. Hier stand "self.verbunden = True" ohne jede
        Bedingung, und die Signatur verwarf den Rueckgabecode. paho's
        connect() wartet nicht auf CONNACK (gemessen an 1.6.1: reconnect()
        endet mit "return self._send_connect(...)"), also kehrt es auch
        dann normal zurueck, wenn der Broker die Anmeldung ablehnt - der
        except-Zweig um connect() greift nur bei einem TCP-Fehler.
        Ergebnis: der Reiter Test meldete "verbunden", zustand.json meldete
        horcher_verbunden=1, und es kam nie eine Nachricht an. Das ist die
        Ebene "erreichbar ist nicht angemeldet" - der LoxBerry-Broker
        verlangt ab Werk eine Anmeldung und weist sonst mit CONNACK-Code 5
        ab.
"""
        code = getattr(rc, "value", rc)
        try:
            code = int(code)
        except (TypeError, ValueError):
            code = 0 if code is None else 9
        if code != 0:
            # M8 (Durchgang 29.09.2026): Klartext je Code, fuer paho 1.x (1-5)
            # und 2.x (128-136). Bis 0.9.21 schickte JEDER Code - auch 3/136
            # "Server nicht verfuegbar" - den Anwender zu den Zugangsdaten.
            self.verbunden = False
            self.fehler = ("Der Broker hat die Verbindung abgewiesen (CONNACK %d: %s)."
                           % (code, CONNACK_TEXT.get(code, "unbekannter Grund")))
            if code in CONNACK_ZUGANG:
                self.fehler += (" Benutzer und Kennwort stehen in config/system/general.json "
                                "unter Mqtt (Brokeruser, Brokerpass).")
            elif code in (3, 136):
                self.fehler += (" Die Zugangsdaten sind nicht der Grund; paho verbindet sich "
                                "von selbst neu, sobald der Broker wieder bereit ist.")
            melde_gebremst("horcher_rc", self.fehler, 900)
            return
        self.verbunden = True
        self.fehler = ""
        # Nach jedem Verbindungsaufbau werden die Abos neu gesetzt: der Broker
        # kennt sie nach einer Trennung nicht mehr.
        for t in sorted(self.themen):
            try:
                self.client.subscribe(t, qos=0)
            except Exception:  # noqa: BLE001
                pass

    def _getrennt_cb(self, *args, **kwargs):
        self.verbunden = False

    def _nachricht(self, client, userdata, nachricht):
        # Gruppe 41 (B3): Haus-Themen (Regeln/07 Nr. 15) werden auch retained angenommen - sie gelten aber
        # erst mit einem LIVE gesehenen Zaehlerwechsel ihrer Quelle (haus_merken(), haus_frisch()).
        thema = str(getattr(nachricht, "topic", ""))
        if thema.startswith("haus/"):
            try:
                text = nachricht.payload.decode("utf-8", "replace").strip()
            except Exception:  # noqa: BLE001
                return
            haus_merken(self.haus, thema, text, bool(getattr(nachricht, "retain", False)), time.time())
            return
        # M9 (Durchgang 29.09.2026): eine ZURUECKBEHALTENE Nachricht kommt beim
        # Verbinden und nach jedem Reconnect, egal wie alt ihr Wert ist. Bis
        # 0.9.21 bekam sie das Alter 0 und galt als frisch (gemessen, F8).
        # Nur live Empfangenes zaehlt.
        if getattr(nachricht, "retain", False):
            melde_gebremst("horcher_retain_%s" % getattr(nachricht, "topic", ""),
                           "Horcher: zurueckbehaltene Nachricht auf %s verworfen - sie gilt "
                           "nicht als frisch; gewartet wird auf den naechsten live gesendeten Wert."
                           % getattr(nachricht, "topic", ""), 86400)
            return
        try:
            text = nachricht.payload.decode("utf-8", "replace").strip()
        except Exception:  # noqa: BLE001
            return
        self.werte[nachricht.topic] = (text, time.time())

    def wert(self, thema: str, hoechstalter: int):
        """Wert und Alter, oder (None, -1) wenn nichts Frisches vorliegt."""
        eintrag = self.werte.get(thema)
        if not eintrag:
            return (None, -1)
        alter = int(time.time() - eintrag[1])
        if alter > hoechstalter:
            return (None, alter)
        return (eintrag[0], alter)

    def schliessen(self) -> None:
        if self.client is not None:
            try:
                self.client.loop_stop()
                self.client.disconnect()
            except Exception:  # noqa: BLE001
                pass
        self.client = None
        self.themen = set()
        self.verbunden = False
        self.haus = {}


# ---------------------------------------------------------------------------
# Werte aus den Attributobjekten der Bibliothek holen
#
# Jedes Feld ist ein Attributobjekt mit .value, .unit und .enabled. Ein Feld,
# das das Fahrzeug nicht liefert, ist entweder nicht enabled oder hat den Wert
# None - beides ergibt hier None und am Endpunkt einen Strich. Bewusst keine 0:
# eine 0 waere eine stille Falschaussage.
# ---------------------------------------------------------------------------
def wert(attr, einheit=None, nachkomma=None):
    """Wert eines Attributs, auf Wunsch in eine feste Einheit umgerechnet.

    Die Einheit ist wichtig: die Bibliothek liefert je nach Konto Kilometer
    oder Meilen, Grad Celsius oder Fahrenheit. Wer das nicht umrechnet, sendet
    irgendwann Meilen an einen Baustein, der Kilometer erwartet - und niemand
    sieht es, weil die Zahl plausibel bleibt.
    """
    if attr is None:
        return None
    try:
        if attr.enabled is False:
            return None
    except AttributeError:
        pass
    v = getattr(attr, "value", None)
    if v is None:
        return None
    if einheit is not None:
        u = getattr(attr, "unit", None)
        if u is not None and u != einheit:
            try:
                v = type(attr).convert(v, u, einheit)
            except Exception:  # noqa: BLE001 - eine misslungene Umrechnung ist kein Wert
                return None
            if v is None:
                return None
    if isinstance(v, bool):
        return 1 if v else 0
    if nachkomma is not None:
        try:
            return round(float(v), nachkomma) if nachkomma else int(round(float(v)))
        except (TypeError, ValueError):
            return None
    return v


def etext(attr) -> str:
    """Ein Aufzaehlungswert als Zeichenkette ('locked', 'charging' ...)."""
    v = getattr(attr, "value", None) if attr is not None else None
    if v is None:
        return ""
    return str(getattr(v, "value", v))


def kennzahl(attr, tabelle: dict):
    """Aufzaehlungswert in eine Zahl fuer Loxone. Unbekannt bleibt None."""
    t = etext(attr).lower()
    return tabelle.get(t)


def tage_bis(attr):
    """Tage bis zu einem Termin. Vergangene Termine ergeben negative Werte -
    das ist gewollt: 'Inspektion seit 12 Tagen faellig' ist eine Aussage."""
    d = getattr(attr, "value", None) if attr is not None else None
    if not isinstance(d, datetime):
        return None
    jetzt = datetime.now(timezone.utc) if d.tzinfo else datetime.now()
    return int(round((d - jetzt).total_seconds() / 86400))


def zeitstempel(attr):
    d = getattr(attr, "value", None) if attr is not None else None
    if not isinstance(d, datetime):
        return None
    try:
        return int(d.timestamp())
    except (OSError, OverflowError, ValueError):
        return None


def geaendert_vor(attr):
    """Sekunden, seit sich dieses Attribut zuletzt GEAENDERT hat.

    Der Kern fuehrt je Attribut last_changed und last_updated
    (attributes.py Z. 95-98). Der Unterschied zaehlt: last_updated wandert bei
    jedem Abruf mit, auch wenn derselbe Wert kam. Fuer "wie lange steht das
    Fahrzeug schon" ist nur last_changed brauchbar.
    """
    d = getattr(attr, "last_changed", None) if attr is not None else None
    if not isinstance(d, datetime):
        return None
    jetzt = datetime.now(timezone.utc) if d.tzinfo else datetime.now()
    try:
        return max(0, int((jetzt - d).total_seconds()))
    except (OverflowError, ValueError):
        return None


def offene_teile(behaelter, feldname: str, attributname: str, offen: tuple):
    """Zaehlt die offenen (bzw. eingeschalteten) Einzelteile und benennt sie.

    Die Bibliothek fuehrt Tueren, Fenster, Leuchten und Scheibenheizungen
    JEWEILS als Verzeichnis einzelner Objekte (doors.doors, windows.windows,
    lights.lights, window_heatings.windows - am Kern gemessen). Der
    Sammelzustand sagt nur, DASS etwas offen ist. Welche Tuer, sagt erst das
    Verzeichnis - und genau das braucht eine Meldung, die nachts jemanden
    weckt.

    Rueckgabe: (Anzahl, "front_left, trunk"). Anzahl None, wenn es das
    Verzeichnis nicht gibt - nicht 0: eine 0 hiesse "nachgesehen, alles zu".
    """
    verzeichnis = getattr(behaelter, feldname, None) if behaelter is not None else None
    if not isinstance(verzeichnis, dict) or not verzeichnis:
        return (None, "")
    namen = []
    bekannt = 0
    for name, teil in verzeichnis.items():
        t = etext(getattr(teil, attributname, None)).lower()
        if t == "":
            continue
        bekannt += 1
        if t in offen:
            namen.append(str(name))
    if bekannt == 0:
        return (None, "")
    return (len(namen), ", ".join(sorted(namen)))


# ---------------------------------------------------------------------------
# Fehlermeldungen, die sagen, wer geantwortet hat - und eine Klasse als Zahl
# ---------------------------------------------------------------------------
def fehler_ausschnitt(text: str) -> str:
    """Text einer Ausnahme fuer Protokoll und Status: E-Mail-Adressen werden x@x, alles hinter ? oder # einer Adresse
    faellt weg, eine Zeile, hoechstens 200 Zeichen (wie BYD-Autos 0.9.48, Skoda-Connect-NG 0.9.53)."""
    t = re.sub(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+", "x@x", str(text))
    t = re.sub(r"([A-Za-z][A-Za-z0-9+.-]*://[^\s?#'\"]*)[?#][^\s'\"]*", r"\1?...", t)
    return " ".join(t.split())[:200]


def fehlertext(err: Exception) -> str:
    name = type(err).__name__
    inhalt = str(err) or name
    klein = inhalt.lower()

    if name in ("TooManyRequestsError",):
        return ("Audi hat wegen zu vieler Anfragen abgewiesen. Den Takt in den "
                "Einstellungen vergroessern; unter 300 Sekunden ist erfahrungsgemaess zu dicht.")
    if name in ("TemporaryAuthenticationError",):
        return ("Die Anmeldung war voruebergehend nicht moeglich. Meist eine Stoerung bei "
                "Audi - der naechste Takt versucht es erneut.")
    if name == "NeuAnmelden":
        return NEU_ANMELDEN_TEXT
    if name == "AnmeldungFehlt":
        return anmeldung_fehlt_text()
    if name == "AnmeldungNetz":
        return ("Der Anmeldedienst von Audi ist nicht erreichbar (%s). Die gespeicherte Anmeldung "
                "bleibt erhalten, der naechste Takt versucht es erneut." % fehler_ausschnitt(inhalt))
    if name == "AnmeldungStoerung":
        return ("Der Anmeldedienst von Audi hat kein Zugangstoken ausgestellt (%s). Die gespeicherte "
                "Anmeldung bleibt erhalten, der naechste Takt versucht es erneut."
                % fehler_ausschnitt(inhalt))
    if name == "ConnectorPasstNicht":
        return fehler_ausschnitt(inhalt)
    if name in ("AuthenticationError",):
        return ("Anmeldung bei Audi abgewiesen oder nicht abgeschlossen (AuthenticationError: %s). "
                "Hilft ein neuer Versuch nicht, im Reiter Einstellungen erneut bei myAudi anmelden."
                % fehler_ausschnitt(inhalt))
    if name in ("APICompatibilityError",):
        return ("Die Antwort von Audi sah anders aus als erwartet. Das passiert, wenn Audi "
                "die Schnittstelle umbaut - dann hilft nur eine neuere Fassung des "
                "Audi-Connectors. Er ist juenger als der fuer Volkswagen; solche Faelle sind "
                "hier wahrscheinlicher.")
    if name in ("ConfigurationError",):
        return f"Die Bibliothek hat die Einstellungen abgelehnt: {inhalt}"
    if name in ("SetterError", "CommandError"):
        return f"Der Befehl wurde nicht angenommen: {inhalt}"
    if name in ("RetrievalError", "MultipleRetrievalError", "APIError"):
        return f"Abruf fehlgeschlagen: {inhalt}"

    grund = getattr(err, "os_error", None)
    errno = getattr(grund, "errno", None) if grund is not None else getattr(err, "errno", None)
    if errno == 111:
        return ("Verbindung abgewiesen (ECONNREFUSED): der Gegenstelle ist der Port bekannt, "
                "aber es lauscht nichts.")
    if errno == 113:
        return "Kein Weg zum Ziel (EHOSTUNREACH): Netzwerk und Standardroute des LoxBerry pruefen."
    if errno in (-2, -3):
        return ("Namensaufloesung fehlgeschlagen: der DNS-Server des LoxBerry antwortet nicht. "
                "Ohne DNS erreicht das Plugin weder Audi noch den Zeitserver.")
    if "timed out" in klein or name in ("Timeout", "ReadTimeout", "ConnectTimeout"):
        return ("Zeitueberlauf: Audi hat nicht geantwortet. Meist eine gestoerte "
                "Internetverbindung oder eine Stoerung beim Anbieter.")
    if "<html" in klein or "<!doctype" in klein:
        return ("Es kam HTML statt JSON zurueck - geantwortet hat also ein vorgelagerter Dienst "
                "(Proxy, Portal, Fehlerseite), nicht die Audi-Schnittstelle. Die Anmeldung "
                "selbst ist damit nicht der Fehler.")
    return f"{name}: {inhalt}"


def ursachen(err):
    """Die Ausnahme und alles, woraus sie entstanden ist.

    NEU IN 0.9.12. Der Connector verpackt JEDE requests-Ausnahme in einen
    RetrievalError (connector.py:3091, 3093, 3095, 3097, 3102) und setzt
    dabei durchweg "from ..." - die Ursache steht also in __cause__.
    Gemessen: die rohe ConnectionError ergab Code 4 (unerreichbar), dieselbe
    Ausnahme so, wie der Connector sie weiterreicht, ergab 9 (unbekannt).
    Der errno-Zweig und die Namensliste unten waren damit fuer alles, was
    aus dem Connector kommt, toter Code.
    """
    gesehen = set()
    while err is not None and id(err) not in gesehen:
        gesehen.add(id(err))
        yield err
        err = getattr(err, "__cause__", None) or getattr(err, "__context__", None)


def fehler_code(err: Exception) -> int:
    """Die Fehlerklasse als Zahl - an der AUSNAHME bestimmt, nicht am Text.

    Bis 0.9.7 hat der Endpunkt das aus dem deutschen Fehlertext geraten und
    lag in zwoelf von vierzehn Faellen auf 9 ("unbekannt"). Hier steht die
    Ausnahme selbst zur Verfuegung; das ist die einzige Stelle, an der sich
    die Klasse ohne Raten bestimmen laesst.

    Seit 0.9.12 wird die ganze Ursachenkette abgeklappert: die erste Stufe,
    die eine Klasse ergibt, gewinnt. Eine fehlende Klasse ist 9, nicht 0.
    """
    for glied in ursachen(err):
        code = _fehler_code_einzeln(glied)
        if code != CODE_UNBEKANNT:
            return code
    return CODE_UNBEKANNT


def _fehler_code_einzeln(err: Exception) -> int:
    """Die Klasse EINER Ausnahme, ohne ihre Ursachen."""
    name = type(err).__name__
    klein = (str(err) or "").lower()

    if name == "TooManyRequestsError" or "429" in klein or "too many requests" in klein:
        return CODE_GEDROSSELT
    if name in ("AuthenticationError", "NeuAnmelden"):
        return CODE_ANMELDUNG
    if name == "AnmeldungFehlt":
        return CODE_ZUGANG_FEHLT
    if name == "AnmeldungNetz":
        return CODE_UNERREICHBAR
    if name == "AnmeldungStoerung":
        return CODE_STOERUNG
    if name == "ConnectorPasstNicht":
        return CODE_EINRICHTUNG
    if name in ("TemporaryAuthenticationError", "APICompatibilityError"):
        return CODE_STOERUNG
    if name == "ConfigurationError":
        return CODE_EINRICHTUNG
    if name in ("Timeout", "ReadTimeout", "ConnectTimeout") or "timed out" in klein:
        return CODE_UNERREICHBAR

    grund = getattr(err, "os_error", None)
    errno = getattr(grund, "errno", None) if grund is not None else getattr(err, "errno", None)
    if errno in (111, 113, -2, -3):
        return CODE_UNERREICHBAR
    if name in ("ConnectionError", "NewConnectionError", "MaxRetryError", "gaierror"):
        return CODE_UNERREICHBAR
    if "<html" in klein or "<!doctype" in klein:
        return CODE_STOERUNG
    # Ein HTTP-Status im Text ist ein Hinweis, aber nur wenn er als solcher
    # dasteht. Die Pruefung, die hier bis 0.9.7 im Endpunkt stand, lautete
    # strpos($text,'5')===0 - das hiess "der Text beginnt mit der Ziffer 5"
    # und traf nie.
    for muster in (" 500", " 502", " 503", " 504", "http 5"):
        if muster in klein:
            return CODE_STOERUNG
    if " 401" in klein or "unauthorized" in klein:
        return CODE_ANMELDUNG
    return CODE_UNBEKANNT


# ---------------------------------------------------------------------------
# Entfernungsrechnung fuer den Geofence
# ---------------------------------------------------------------------------
def entfernung_m(b1, l1, b2, l2):
    """Luftlinie in Metern zwischen zwei Punkten (Haversine).

    Fehlt eine der vier Zahlen, entsteht KEIN Wert - und ganz gewiss keine 0.
    Eine 0 hiesse "das Fahrzeug steht genau hier".
    """
    if b1 is None or l1 is None or b2 is None or l2 is None:
        return None
    try:
        r = 6371000.0
        p1 = math.radians(float(b1))
        p2 = math.radians(float(b2))
        dp = math.radians(float(b2) - float(b1))
        dl = math.radians(float(l2) - float(l1))
        a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
        return int(round(2 * r * math.asin(min(1.0, math.sqrt(a)))))
    except (TypeError, ValueError, OverflowError):
        return None


# ---------------------------------------------------------------------------
# Abbilden eines Fahrzeugs
#
# Jeder Abschnitt einzeln abgesichert: hat ein Fahrzeug keine Klimatisierung
# oder keinen Ladeanschluss, bleiben genau diese Felder leer.
# ---------------------------------------------------------------------------
def antriebe(fahrzeug) -> dict:
    """Die Antriebe eines Fahrzeugs nach Art sortiert.

    Ein e-tron hat einen Antrieb, ein TFSI e deren zwei. Die Bibliothek fuehrt
    sie in einem Verzeichnis, dessen Schluessel je Fahrzeug anders heissen -
    massgeblich ist deshalb die Klasse, nicht der Schluessel.
    """
    elektro = None
    verbrenner = None
    drives = getattr(getattr(fahrzeug, "drives", None), "drives", None) or {}
    for d in drives.values():
        name = type(d).__name__
        if "Electric" in name and elektro is None:
            elektro = d
        elif "Combustion" in name or "Diesel" in name:
            if verbrenner is None:
                verbrenner = d
    return {"elektro": elektro, "verbrenner": verbrenner, "anzahl": len(drives)}


def abbild_stamm(fahrzeug) -> dict:
    from carconnectivity.units import Length
    # kennzeichen, baujahr, hersteller und software stehen hier weiterhin,
    # obwohl der Audi-Connector 0.3.2 sie nachweislich NIE fuellt (siehe
    # Kopf). Eine spaetere Fassung koennte es tun; bis dahin sagt die
    # Oberflaeche ausdruecklich, dass sie leer bleiben.
    return {
        "vin": str(wert(getattr(fahrzeug, "vin", None)) or ""),
        "name": str(wert(getattr(fahrzeug, "name", None)) or ""),
        "modell": str(wert(getattr(fahrzeug, "model", None)) or ""),
        "hersteller": str(wert(getattr(fahrzeug, "manufacturer", None)) or ""),
        "baujahr": wert(getattr(fahrzeug, "model_year", None)),
        "kennzeichen": str(wert(getattr(fahrzeug, "license_plate", None)) or ""),
        "antriebsart": etext(getattr(fahrzeug, "type", None)),
        "software": str(wert(getattr(getattr(fahrzeug, "software", None), "version", None)) or ""),
        "kilometerstand": wert(getattr(fahrzeug, "odometer", None), Length.KM, 0),
    }


def abbild_status(fahrzeug) -> dict:
    from carconnectivity.units import Temperature
    tueren = getattr(fahrzeug, "doors", None)
    fenster = getattr(fahrzeug, "windows", None)
    lichter = getattr(fahrzeug, "lights", None)
    heizung = getattr(fahrzeug, "window_heatings", None)
    klima = getattr(fahrzeug, "climatization", None)
    einst = getattr(klima, "settings", None)

    tuer_anz, tuer_namen = offene_teile(tueren, "doors", "open_state", ("open", "ajar"))
    fen_anz, fen_namen = offene_teile(fenster, "windows", "open_state", ("open", "ajar"))
    licht_anz, licht_namen = offene_teile(lichter, "lights", "light_state", ("on",))
    heiz_anz, heiz_namen = offene_teile(heizung, "windows", "heating_state", ("on",))

    return {
        "zustand": kennzahl(getattr(fahrzeug, "state", None), FAHRZEUGZUSTAND),
        "zustand_text": etext(getattr(fahrzeug, "state", None)),
        "erreichbar": kennzahl(getattr(fahrzeug, "connection_state", None), ERREICHBAR),
        "aktiv": wert(getattr(fahrzeug, "is_active", None)),
        "verriegelt": kennzahl(getattr(tueren, "lock_state", None), VERRIEGELT),
        "tueren_offen": kennzahl(getattr(tueren, "open_state", None), OFFEN_ZU),
        "tueren_anzahl": tuer_anz,
        "tueren_namen": tuer_namen,
        "fenster_offen": kennzahl(getattr(fenster, "open_state", None), OFFEN_ZU),
        "fenster_anzahl": fen_anz,
        "fenster_namen": fen_namen,
        "licht_an": kennzahl(getattr(lichter, "light_state", None), AN_AUS),
        "licht_anzahl": licht_anz,
        "licht_namen": licht_namen,
        "handbremse": wert(getattr(fahrzeug, "parking_brake", None)),
        "aussentemperatur": wert(getattr(fahrzeug, "outside_temperature", None), Temperature.C, 1),
        "klima_an": kennzahl(getattr(klima, "state", None), KLIMA_AN),
        "klima_stufe": kennzahl(getattr(klima, "state", None), KLIMA_ART),
        "klima_text": etext(getattr(klima, "state", None)),
        "zieltemperatur": wert(getattr(einst, "target_temperature", None), Temperature.C, 1),
        "klima_fertig_um": zeitstempel(getattr(klima, "estimated_date_reached", None)),
        "scheibenheizung": kennzahl(getattr(heizung, "heating_state", None), AN_AUS),
        "scheibe_anzahl": heiz_anz,
        "scheibe_namen": heiz_namen,
        "sitzheizung_ein": wert(getattr(einst, "seat_heating", None)),
        "klima_bei_entriegeln": wert(getattr(einst, "climatization_at_unlock", None)),
        "scheibe_dauer": wert(getattr(einst, "window_heating", None)),
        "klima_ohne_strom": wert(getattr(einst, "climatization_without_external_power", None)),
        "heizquelle": kennzahl(getattr(einst, "heater_source", None), HEIZQUELLE),
        "zone_vl": wert(getattr(einst, "front_zone_left_enabled", None)),
        "zone_vr": wert(getattr(einst, "front_zone_right_enabled", None)),
        "zone_hl": wert(getattr(einst, "rear_zone_left_enabled", None)),
        "zone_hr": wert(getattr(einst, "rear_zone_right_enabled", None)),
        # Wie lange steht der Fahrzeugzustand schon unveraendert. Aus
        # last_changed, nicht last_updated - siehe geaendert_vor().
        "zustand_seit": geaendert_vor(getattr(fahrzeug, "state", None)),
    }


def abbild_reichweite(fahrzeug) -> dict:
    from carconnectivity.units import Length, Level, Energy, Temperature
    a = antriebe(fahrzeug)
    e, v = a["elektro"], a["verbrenner"]
    batterie = getattr(e, "battery", None)
    return {
        "reichweite_km": wert(getattr(getattr(fahrzeug, "drives", None), "total_range", None),
                              Length.KM, 0),
        "anzahl_antriebe": a["anzahl"],
        "soc": wert(getattr(e, "level", None), Level.PERCENTAGE, 0),
        "reichweite_elektro_km": wert(getattr(e, "range", None), Length.KM, 0),
        "batterie_kwh": wert(getattr(batterie, "total_capacity", None), Energy.KWH, 1),
        "batterie_temp": wert(getattr(batterie, "temperature", None), Temperature.C, 1),
        "batterie_temp_min": wert(getattr(batterie, "temperature_min", None), Temperature.C, 1),
        "batterie_temp_max": wert(getattr(batterie, "temperature_max", None), Temperature.C, 1),
        "tank_prozent": wert(getattr(v, "level", None), Level.PERCENTAGE, 0),
        "reichweite_verbrenner_km": wert(getattr(v, "range", None), Length.KM, 0),
        "oelstand_prozent": wert(getattr(v, "oil_level", None), Level.PERCENTAGE, 0),
        # AdBlue fuehrt der Connector nur als Reichweite; Fuellstand und
        # Tankgroesse gibt es im Kern, werden aber nicht gefuellt (gemessen).
        "adblue_km": wert(getattr(v, "adblue_range", None), Length.KM, 0),
    }


def abbild_laden(fahrzeug) -> dict:
    from carconnectivity.units import Power, Speed, Level, Current
    laden = getattr(fahrzeug, "charging", None)
    einst = getattr(laden, "settings", None)
    stecker = getattr(laden, "connector", None)
    saeule = getattr(laden, "charging_station", None)
    return {
        "laedt": kennzahl(getattr(laden, "state", None), LADEN_AN),
        "lade_stufe": kennzahl(getattr(laden, "state", None), LADE_STUFE),
        "ladezustand_text": etext(getattr(laden, "state", None)),
        "ladeleistung_kw": wert(getattr(laden, "power", None), Power.KW, 1),
        "ladetempo_kmh": wert(getattr(laden, "rate", None), Speed.KMH, 1),
        "ladeart": etext(getattr(laden, "type", None)),
        "ladeart_zahl": kennzahl(getattr(laden, "type", None), LADESTROMART),
        "laden_fertig_um": zeitstempel(getattr(laden, "estimated_date_reached", None)),
        "ladegrenze": wert(getattr(einst, "target_level", None), Level.PERCENTAGE, 0),
        "ladestrom_a": wert(getattr(einst, "maximum_current", None), Current.A, 0),
        "stecker_entriegeln": wert(getattr(einst, "auto_unlock", None)),
        "kabel_verbunden": kennzahl(getattr(stecker, "connection_state", None), KABEL),
        "stecker_verriegelt": kennzahl(getattr(stecker, "lock_state", None), STECKER),
        "externe_stromversorgung": etext(getattr(stecker, "external_power", None)),
        "externe_kraft": kennzahl(getattr(stecker, "external_power", None), EXTERNE_KRAFT),
        # Die Ladesaeule loest der Kern selbst ueber OpenStreetMap auf, sobald
        # geladen wird und die Position bekannt ist (charging.py Z. 97-137).
        # Dafuer ist im Connector nichts noetig.
        "saeule_name": str(wert(getattr(saeule, "name", None)) or ""),
        "saeule_betreiber": str(wert(getattr(saeule, "operator_name", None)) or ""),
    }


def abbild_wartung(fahrzeug) -> dict:
    from carconnectivity.units import Length
    w = getattr(fahrzeug, "maintenance", None)
    return {
        "inspektion_tage": tage_bis(getattr(w, "inspection_due_at", None)),
        "inspektion_km": wert(getattr(w, "inspection_due_after", None), Length.KM, 0),
        "oelservice_tage": tage_bis(getattr(w, "oil_service_due_at", None)),
        "oelservice_km": wert(getattr(w, "oil_service_due_after", None), Length.KM, 0),
    }


def abbild_position(fahrzeug, cfg: dict) -> dict:
    """Standort. Ist er in den Einstellungen abgeschaltet, entsteht er gar
    nicht erst - dann steht er auch in keiner Datei, die jemand mitliest."""
    if not cfg.get("gps_ein"):
        return {"breite": None, "laenge": None, "positionsart": "",
                "positionsart_zahl": None, "strasse": "", "ort": "", "adresse": "",
                "gps_aus": 1}
    p = getattr(fahrzeug, "position", None)
    ort = getattr(p, "location", None)
    strasse = " ".join(x for x in (str(wert(getattr(ort, "road", None)) or ""),
                                   str(wert(getattr(ort, "house_number", None)) or "")) if x)
    stadt = str(wert(getattr(ort, "city", None)) or "")
    return {
        "breite": wert(getattr(p, "latitude", None), None, 6),
        "laenge": wert(getattr(p, "longitude", None), None, 6),
        "positionsart": etext(getattr(p, "position_type", None)),
        "positionsart_zahl": kennzahl(getattr(p, "position_type", None), POSITIONSART),
        "strasse": strasse,
        "ort": stadt,
        "adresse": ", ".join(x for x in (strasse, stadt) if x),
        "gps_aus": 0,
    }


def fahrzeug_abbilden(fahrzeug, cfg: dict, zyklus: int, stamm: dict) -> dict:
    """Setzt das Abbild eines Fahrzeugs zusammen.

    Jeder Abschnitt einzeln abgesichert: wirft die Bibliothek in einem
    Abschnitt, bleiben die uebrigen gueltig, und der Ausfall wird benannt
    statt verschwiegen.
    """
    ausfaelle: dict = {}
    d: dict = {}
    abschnitte = [("stamm", abbild_stamm), ("status", abbild_status),
                  ("reichweite", abbild_reichweite), ("laden", abbild_laden),
                  ("position", lambda f: abbild_position(f, cfg))]
    namen = [n for n, _ in abschnitte]
    if zyklus % cfg["takt_wartung"] == 0 or not stamm:
        abschnitte.append(("wartung", abbild_wartung))
        namen.append("wartung")
    for name, funktion in abschnitte:
        try:
            d.update(funktion(fahrzeug))
        except Exception as err:  # noqa: BLE001
            ausfaelle[name] = fehlertext(err)
            melde_gebremst(f"ab_{name}", f"Abschnitt '{name}' konnte nicht gelesen werden: "
                                         f"{ausfaelle[name]}", 900)
    if "wartung" not in namen:
        # Zwischen zwei Wartungsabrufen den letzten bekannten Stand weiterreichen.
        for k, v in stamm.items():
            if k.startswith(("inspektion", "oelservice")):
                d.setdefault(k, v)
    d["ausfaelle"] = ausfaelle
    d["ok"] = 0 if len(ausfaelle) >= 3 else 1
    return d


# ---------------------------------------------------------------------------
# Gerechnete Groessen
#
# "gerechnet" heisst: das Plugin bildet den Wert selbst. Er ist damit nicht
# besser belegt als seine Zutaten - fehlt eine, entsteht KEIN Wert und
# keine 0.
# ---------------------------------------------------------------------------
# ---------------------------------------------------------------------------
# Sprachausgabe (Nr. 36 b, Stufe 2, seit 0.9.25)
#
# Der Dienst sagt einzelne Ereignisse an - ueber die gemeinsame Sprachausgabe
# der Plugins dieses Hauses (webfrontend/html/sprachausgabe.php). Die gibt es
# nur in PHP; gesprochen wird deshalb ueber die Bruecke bin/au_ansage.php. Der
# Auftrag geht ueber die STANDARDEINGABE, nie ueber die Kommandozeile (die
# sieht jeder in der Prozessliste), und er traegt keinen Text: den Satz baut
# die Bruecke aus der Sprachdatei. Ob und wohin gesprochen wird, entscheidet
# die Bruecke aus dem Block tts der Konfiguration (ab Werk aus). Der Dienst
# sieht dort nur nach, ob die Ausgabe aus ist - dann ruft er gar nicht erst.
# Die Benachrichtigungen ueber au_notify.php (melden()) sind ein eigener Weg
# und bleiben, wie sie sind.
#
# Angesagt wird nur ein WECHSEL, nie ein Wert im Takt (Bauform wie
# VolkswagenID 0.9.29, dieselbe Bibliothek):
#   laden_fertig   laedt 1 -> 0, Ladestand nicht nachweislich unter der Ladegrenze
#   laden_abbruch  laedt 1 -> 0 und Ladestand mehr als 1 Punkt unter der Ladegrenze,
#                  oder Ladezustand "error"
#   offen          nicht in Fahrt und unverriegelt, Tuer oder Fenster offen - im
#                  zweiten Abruf in Folge
#   licht          nicht in Fahrt und Licht an - im zweiten Abruf in Folge
#   klima          Klimatisierung 1 -> 0, nicht waehrend der Fahrt
#   ausfall        der dritte gescheiterte Abruf in Folge (dieselbe Grenze wie die
#                  Benachrichtigung "seit drei Versuchen kein Abruf"), erst nachdem
#                  wenigstens einer gelungen ist
# Die erste Beobachtung eines Fahrzeugs ueberhaupt setzt nur den Ausgangsstand;
# der Stand uebersteht einen Neustart (ansage_lage.json). Jeder Anlass hat einen eigenen Haken
# (ansage_<anlass>, genau "1" heisst an) und eine Wiederholsperre je Anlass und
# Fahrzeug (Ansage: sprachausgabe.php, SignalBot: meldung.php), die einen Neustart
# des Dienstes ueberlebt. Haelt ein Zustand laenger an, kommt er nach der Sperre.
# ---------------------------------------------------------------------------
SKRIPT_ANSAGE = SELF / "au_ansage.php"
ANSAGE_ANLAESSE = ("laden_fertig", "laden_abbruch", "offen", "licht", "klima", "ausfall", "kabel_vergessen")
ANSAGE_FRIST_S = 25        # Bruecke: PHP-Start plus Sprechfrist 20 s (au_ansage_k(); Modul 1.2.1: in jedem Weg)
ANSAGE_FOLGE = 2           # offen, licht: so viele Abrufe in Folge
ANSAGE_AUSFALL_FOLGE = 3
# audi.py importiert re nicht (gemessen 08.10.2026: NameError nach dem Bruecken-Aufruf, Eichung E3-E6) -
# die Felder der Antwortzeile werden deshalb ueber eine Zeichenliste gesaeubert.
_ANSAGE_ZEICHEN = frozenset("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_.:,|/-")
_ANSAGE_STAND: dict = {}   # je Fahrzeugnummer der zuletzt gesehene Stand
_ANSAGE_DIENST = {"ok_gesehen": False, "fehler_folge": 0}
ANSAGE_DAUERND = ("offen", "licht", "ausfall")     # Zustaende, die anhalten koennen
_ANSAGE_NOCH: dict = {}       # (Anlass, Fahrzeugnummer) -> [Daten, Beginn, Schritte]: noch nicht hinaus oder ohne Antwort der Bruecke
ANSAGE_EREIGNIS_S = 3600      # so lange ist ein Ereignis (Ende einer Ladung) noch eine Nachricht
DATEI_ANSAGE_LAGE = PDATA / "ansage_lage.json"
DATEI_ANSAGE_HALT = PDATA / "ansage_halt"      # legt "dienst.sh stop" an


def _ansage_in_fahrt(f: dict) -> bool:
    return f.get("zustand") in (2, 3)


def ansage_ereignisse(nr: str, f: dict) -> list:
    """Die Anlaesse eines Fahrzeugs aus dem Vergleich mit dem zuletzt gesehenen
    Stand. Nur ein frisches Abbild (ok=1) kommt hierher. Rueckgabe: Liste von
    (anlass, daten) - daten ohne Text, nur Name, Ladestand und Ladegrenze."""
    alt = _ANSAGE_STAND.get(nr)
    vorher = alt or {}
    offen_jetzt = (not _ansage_in_fahrt(f)) and (
        f.get("verriegelt") == 0 or f.get("tueren_offen") == 1 or f.get("fenster_offen") == 1)
    licht_jetzt = (not _ansage_in_fahrt(f)) and f.get("licht_an") == 1
    neu = {
        # Ein unbekannter Zustand (None) laesst den bekannten stehen.
        "laedt": f.get("laedt") if f.get("laedt") is not None else vorher.get("laedt"),
        "klima": f.get("klima_an") if f.get("klima_an") is not None else vorher.get("klima"),
        # Die erste Beobachtung zaehlt als schon gemeldet: ein Fahrzeug, das beim Start
        # offen steht, wird nicht angesagt.
        "offen": (vorher.get("offen", 0) + 1 if alt is not None else ANSAGE_FOLGE) if offen_jetzt else 0,
        "licht": (vorher.get("licht", 0) + 1 if alt is not None else ANSAGE_FOLGE) if licht_jetzt else 0,
    }
    _ANSAGE_STAND[nr] = neu
    if alt is None:
        return []
    name = str(f.get("name") or f.get("modell") or "")[:60]
    aus = []
    if vorher.get("laedt") == 1 and neu["laedt"] == 0:
        soc, grenze = f.get("soc"), f.get("ladegrenze")
        try:
            unter = soc is not None and grenze is not None and float(soc) < float(grenze) - 1
        except (TypeError, ValueError):
            unter = False
        stoerung = str(f.get("ladezustand_text") or "").lower() == "error"
        if unter or stoerung:
            aus.append(("laden_abbruch", {"name": name,
                                          "soc": soc if unter else None,
                                          "grenze": grenze if unter else None}))
        else:
            aus.append(("laden_fertig", {"name": name, "soc": soc}))
    if neu["offen"] == ANSAGE_FOLGE:
        aus.append(("offen", {"name": name}))
    if neu["licht"] == ANSAGE_FOLGE:
        aus.append(("licht", {"name": name}))
    if vorher.get("klima") == 1 and neu["klima"] == 0 and not _ansage_in_fahrt(f):
        aus.append(("klima", {"name": name}))
    return aus


def ansage_ausfall(ok: int, fehler_folge: int) -> bool:
    """Ist das der Abruf, mit dem die Daten als ausgefallen gelten?"""
    d = _ANSAGE_DIENST
    vorher = d["fehler_folge"]
    d["fehler_folge"] = 0 if ok else max(vorher, d.get("vorab", 0) + fehler_folge)
    if ok:
        d.update(ok_gesehen=True, vorab=0)
        return False
    return bool(d["ok_gesehen"]) and vorher < ANSAGE_AUSFALL_FOLGE <= d["fehler_folge"]


def _ansage_aus(cfg: dict) -> bool:
    """Ist die Ausgabe aus? Nur der Modus wird angesehen (config() reicht den Block
    tts unveraendert durch); geprueft wird er in der Bruecke. Fehlt er, gilt er als an
    (ab Werk, Stamm 1.3.2); ein Objekt ohne Modus und eine Liste gelten wie in der
    Bruecke als aus."""
    t = cfg.get("tts")
    # Stamm 1.3.2: nie gespeichert heisst ab Werk an; ein gespeichertes "aus" bleibt.
    # Eine Liste (so schrieb das Speichern ein leeres Objekt bis AudiConnect 0.9.41 und BYD-Autos 0.9.39)
    # liest die Bruecke wie einen Block ohne Modus, also als "aus" (gemessen 11.11.2026). Bis zu dieser
    # Fassung (AudiConnect 0.9.43) rief der Dienst die Bruecke dann vergeblich auf; sie antwortete mit ART=aus.
    if isinstance(t, list):
        return True
    return isinstance(t, dict) and t.get("mode", "aus") == "aus"


_HOERBAR = {"fuer": None, "bis": 0.0, "an": True}


def ansage_hoerbar(cfg: dict) -> bool:
    """Gibt es ein eingerichtetes Sprechziel? Entscheidet das Sprachmodul in der Bruecke; gefragt wird nach einer Aenderung der
    Einstellungen und sonst alle zehn Minuten. Ohne Antwort gilt die vorige weiter, nach einer Minute wird erneut gefragt."""
    fuer = json.dumps(cfg, sort_keys=True, default=str)
    if fuer != _HOERBAR["fuer"] or time.monotonic() >= _HOERBAR["bis"]:
        an, frist = _HOERBAR["an"], 60
        try:
            e = subprocess.run(["php", str(SKRIPT_ANSAGE), PNAME], input=b'{"frage": "hoerbar"}',
                               stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=ANSAGE_FRIST_S, check=False)
            if b"HOERBAR;AN=" in e.stdout:
                an, frist = b"HOERBAR;AN=0" not in e.stdout, 600
        except (OSError, subprocess.SubprocessError):
            pass
        _HOERBAR.update(fuer=fuer, bis=time.monotonic() + frist, an=an)
    return _HOERBAR["an"]


def ansage_an(anlass: str, cfg: dict) -> bool:
    return anlass in ANSAGE_ANLAESSE and str(cfg.get("ansage_" + anlass)).strip() == "1" and not _ansage_aus(cfg) and ansage_hoerbar(cfg)


def ansage_gewollt(anlass: str, cfg: dict) -> bool:
    """Ist fuer diesen Anlass die Ansage oder SignalBot eingeschaltet?"""
    return ansage_an(anlass, cfg) or signal_an(anlass, cfg)


def ansage_senden(anlass: str, nr: str, daten: dict, cfg: dict, seit: int = 0) -> bool:
    """Einen Anlass ueber die Bruecke ansagen. Ins Protokoll kommen Anlass,
    Fahrzeugnummer und das Ergebnis (Stand, Art, HTTP, Zeichenzahl, Kennung) -
    nie der Text, nie ein Token. False, wenn die Bruecke nicht geantwortet hat."""
    if not ansage_an(anlass, cfg):
        return True
    # Stamm 1.3.2: Sperre, Nachtruhe und Schalter stehen im Stamm; die Bruecke legt nur hin.
    auftrag = {"anlass": anlass, "nr": ganz(nr, 0), "name": str(daten.get("name") or "")}
    if seit:
        auftrag["seit"] = seit
    for k in ("soc", "grenze"):
        v = daten.get(k)
        auftrag[k] = v if isinstance(v, (int, float)) and not isinstance(v, bool) else None
    try:
        e = subprocess.run(["php", str(SKRIPT_ANSAGE), PNAME],
                           input=json.dumps(auftrag, ensure_ascii=False).encode("utf-8"),
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                           timeout=ANSAGE_FRIST_S, check=False)
    except (OSError, subprocess.SubprocessError) as err:
        melde_gebremst("ansage_ruf", "Ansage %s (Fahrzeug %s): die Bruecke au_ansage.php war "
                                     "nicht aufrufbar (%s)." % (anlass, nr, type(err).__name__), 3600)
        return False
    zeilen = e.stdout.decode("ascii", "replace").strip().splitlines()
    zeile = zeilen[-1] if zeilen else ""
    f = {}
    if zeile.startswith("ANSAGE;"):
        for teil in zeile.split(";")[1:]:
            if "=" in teil:
                k, v = teil.split("=", 1)
                f[k] = "".join(c if c in _ANSAGE_ZEICHEN else "?" for c in v)[:120]
    _LOG.log(logging.INFO if e.returncode in (0, 3) else logging.WARNING,
             "Ansage %s (Fahrzeug %s): rc=%d stand=%s art=%s http=%s zeichen=%s kennung=%s",
             anlass, nr, e.returncode, f.get("STAND", "?"), f.get("ART", "?"),
             f.get("HTTP", "?"), f.get("ZEICHEN", "?"), f.get("KENNUNG", "?"))
    return e.returncode in (0, 2, 3)


def ansage_nachholen(anlass: str, nr: str, stand: int, seit: int = 0):
    """au_meld_nachholen() ueber die Bruecke. WEG: die Wege, auf denen die Stoerung jetzt noch einmal zu legen ist;
    OFFEN=1: sie wartet auf das Ende einer Sperre oder auf den Broker. None ohne Antwort."""
    auftrag = {"nachholen": stand, "anlass": anlass, "nr": ganz(nr, 0)}
    if seit:
        auftrag["seit"] = seit
    try:
        e = subprocess.run(["php", str(SKRIPT_ANSAGE), PNAME], input=json.dumps(auftrag).encode("ascii"),
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=ANSAGE_FRIST_S, check=False)
    except (OSError, subprocess.SubprocessError):
        return None
    for z in e.stdout.decode("ascii", "replace").splitlines():
        if z.startswith("NACHHOLEN;"):
            return dict(t.split("=", 1) for t in z.strip().split(";")[1:] if "=" in t)
    return None


def ansage_lage_uebernehmen() -> None:
    """Ohne ansage_lage.json (Update von einer aelteren Fassung): War schon einmal ein Abruf gut, und ist der Ausfall schon gemeldet?"""
    ts = ganz(json_lesen(DATEI_LOXONE).get("ts"), 0)
    zuletzt = 0
    for name in ("ansage_regeln.json", "meldung_stand.json"):
        try:
            zuletzt = max(zuletzt, int(json.loads(meld_merker.merker_lesen(PDATA / name))["z"]["ausfall|0"]))
        except (ValueError, TypeError, KeyError, AttributeError):
            pass
    if config().get("melden_ein") and "abruf" not in gemeldet_lesen() and ganz(json_lesen(DATEI_ZUSTAND).get("fehler_folge"), 0) >= ANSAGE_AUSFALL_FOLGE:
        merker_json_schreiben(DATEI_GEMELDET, dict(gemeldet_lesen(), abruf={"ts": int(time.time()), "offen": 1}))
    _ANSAGE_DIENST.update(ok_gesehen=ts > 0, fehler_folge=ANSAGE_AUSFALL_FOLGE if 0 < ts < zuletzt else 0)


def ansage_lage_lesen() -> None:
    """Einmal je Prozess: der Stand vor dem Neustart. Nach bewusstem Anhalten faellt er still auf "in Ordnung" zurueck."""
    if _ANSAGE_DIENST.get("geladen"):
        return
    _ANSAGE_DIENST["geladen"] = True
    stand, noch = {}, {}
    try:
        lage = json.loads(meld_merker.merker_lesen(DATEI_ANSAGE_LAGE))
        frisch = abs(time.time() - lage["ts"]) < ANSAGE_EREIGNIS_S
        stand = {str(n): dict(s) if frisch else dict(s, laedt=None, klima=None) for n, s in lage["stand"].items()}
        noch = {(a, n): [dict(d), int(seit), str(w)] for a, n, d, seit, w in lage["noch"]}
        _ANSAGE_DIENST.update(ok_gesehen=bool(lage["ok"]), fehler_folge=int(lage["folge"]), vorab=int(lage["folge"]),
                              halt=lage.get("halt", 0))      # vorab: Fehlversuche vor dem Neustart
    except (ValueError, TypeError, KeyError, AttributeError):
        ansage_lage_uebernehmen()
    try:
        halt = DATEI_ANSAGE_HALT.stat().st_mtime_ns
    except OSError:
        halt = 0
    if halt and halt != _ANSAGE_DIENST.get("halt"):
        _ANSAGE_DIENST["halt"] = halt
        _ANSAGE_DIENST["fehler_folge"], _ANSAGE_DIENST["vorab"], noch = 0, 0, {}
        for s in stand.values():
            s.update(offen=0, licht=0, laedt=None, klima=None)
        for k in meld_merker.merker_wartet(PDATA):
            anlass, _, nr = k.partition("|")
            ansage_nachholen(anlass, nr, 0)
        try:
            DATEI_ANSAGE_HALT.unlink()
        except OSError:
            pass
    _ANSAGE_STAND.update(stand)
    _ANSAGE_NOCH.update(noch)


def ansage_lage() -> None:
    """Was ueber Meldungen entscheidet, uebersteht Neustart, Update und Stromausfall. ts: nur solange ein Ende zu melden waere."""
    laeuft = any(s.get("laedt") == 1 or s.get("klima") == 1 for s in _ANSAGE_STAND.values())
    text = json.dumps({"ok": int(_ANSAGE_DIENST["ok_gesehen"]), "folge": min(ANSAGE_AUSFALL_FOLGE, _ANSAGE_DIENST["fehler_folge"]),
                       "halt": _ANSAGE_DIENST.get("halt", 0), "stand": _ANSAGE_STAND, "ts": int(time.time()) if laeuft else 0,
                       "noch": [[a, n] + e for (a, n), e in sorted(_ANSAGE_NOCH.items(), key=lambda x: x[0])]},
                      sort_keys=True, default=str)
    if text != meld_merker.merker_lesen(DATEI_ANSAGE_LAGE):
        meld_merker.merker_schreiben(DATEI_ANSAGE_LAGE, text, 0o600)


def ansage_vormerken(anlass: str, nr: str, daten: dict) -> None:
    """Eine neue Meldung; hinaus bringt sie ansage_melden(). Schritte: n fuer das Nachholen anmelden, a Ansage, m SignalBot, g Benachrichtigung."""
    ansage_lage_lesen()
    _ANSAGE_NOCH[(anlass, str(nr))] = [daten, int(time.time()), ("n" if anlass in ANSAGE_DAUERND else "") + "am" + ("g" if daten.get("glocke") else "")]


def ansage_schritt(schritt: str, anlass: str, nr: str, daten: dict, seit: int, cfg: dict) -> bool:
    """False, wenn die Antwort ausblieb."""
    if schritt == "n":
        return ansage_nachholen(anlass, nr, 2, seit) is not None
    if schritt == "a":
        return ansage_senden("kabel_vergessen" if anlass == "kabel" else anlass, nr, daten, cfg, seit)
    if schritt == "g":
        return melden(*daten["glocke"], daten["text"])
    text = daten.get("text") or SIGNAL_TEXTE.get(anlass, "").replace("%s", daten.get("name") or "Fahrzeug %s" % nr)
    return not text or signal_senden(cfg, anlass, nr, text, seit) is not None


def ansage_melden(anlass: str, nr: str, da: bool, cfg: dict, daten: dict) -> None:
    """Hinausbringen, was vorgemerkt ist oder auf das Ende einer Sperre oder auf den Broker wartet; da=False: die Stoerung ist
    vorbei. Bleibt eine Antwort der Bruecke aus, kommt der Rest im naechsten Takt mit seinem Beginn noch einmal; was seither
    hinausging, laesst die Bruecke aus."""
    ansage_lage_lesen()
    nr = str(nr)
    s, schluessel = (anlass, nr), "%s|%s" % (anlass, nr)
    if not da:
        _ANSAGE_NOCH.pop(s, None)
    if s not in _ANSAGE_NOCH:
        wege, _, seit = str(meld_merker.merker_wartet(PDATA).get(schluessel, "")).partition("@")
        if not wege:
            return
        f = ansage_nachholen(anlass, nr, int(da))
        if f is None:      # hat sie das Wartende noch herausgenommen, fehlt es jetzt
            weg = set(wege).difference(str(meld_merker.merker_wartet(PDATA).get(schluessel, "")).partition("@")[0])
        else:
            weg = f.get("WEG", "")
        if not da or not weg:
            return
        _ANSAGE_NOCH[s] = [daten, ganz(seit, 0), "".join(sorted(weg))]
        if f is None:
            ansage_lage()
            return
    ansage_lage()
    daten, seit, schritte = _ANSAGE_NOCH.pop(s)
    while schritte and ansage_schritt(schritte[0], anlass, nr, daten, seit, cfg):
        schritte = schritte[1:]
    if schritte:
        _ANSAGE_NOCH[s] = [daten, seit, schritte]
    ansage_lage()


def ausfall_glocke(cfg: dict, stand: int, fehler_folge: int) -> None:
    """Den Ausfall melden Benachrichtigung, Ansage und SignalBot zusammen nur einmal, auch wenn einer der Wege erst
    waehrend der Stoerung eingeschaltet wird."""
    g = gemeldet_lesen()
    if cfg.get("melden_ein"):
        if g.get("abruf", {}).get("offen"):
            _ANSAGE_DIENST["fehler_folge"] = max(fehler_folge, ANSAGE_AUSFALL_FOLGE)
    elif stand == 0:
        gemeldet_erledigt("abruf", True)
    elif stand == 2:
        merker_json_schreiben(DATEI_GEMELDET, dict(g, abruf=dict(g.get("abruf") or {"ts": 1}, offen=1)))


def ansagen(cfg: dict, fahrzeuge: dict, ok: int, fehler_folge: int) -> None:
    """Nach jedem Abruf: Anlaesse erkennen und ansagen.
    Ein Zustand, fuer den kein Weg eingeschaltet ist, gilt nach dem Einschalten als neu."""
    ansage_lage_lesen()
    stand = 2 if ansage_ausfall(ok, fehler_folge) else int(not ok)
    if not ansage_gewollt("ausfall", cfg):
        stand = _ANSAGE_DIENST["fehler_folge"] = 0
    ausfall_glocke(cfg, stand, fehler_folge)
    if stand == 2:
        ansage_vormerken("ausfall", "0", {})
    lage = [("ausfall", "0", bool(stand), {})]
    for nr in sorted(fahrzeuge, key=lambda n: ganz(n, 0)):
        f = fahrzeuge[nr]
        # Ein Fahrzeug ohne frischen Stand liefert keinen Wechsel.
        if not isinstance(f, dict) or not f.get("ok"):
            continue
        neu = dict(ansage_ereignisse(nr, f))
        for anlass in ("offen", "licht"):
            if not ansage_gewollt(anlass, cfg):
                _ANSAGE_STAND[nr][anlass] = 0
                neu.pop(anlass, None)
            _ANSAGE_STAND[nr][anlass] = min(ANSAGE_FOLGE, _ANSAGE_STAND[nr][anlass])
            lage.append((anlass, nr, _ANSAGE_STAND[nr][anlass] == ANSAGE_FOLGE, {"name": str(f.get("name") or f.get("modell") or "")[:60]}))
        for anlass, daten in neu.items():
            if ansage_gewollt(anlass, cfg):
                ansage_vormerken(anlass, nr, daten)
    for (anlass, nr), noch in _ANSAGE_NOCH.items():
        if anlass not in ANSAGE_DAUERND and anlass != "kabel":
            lage.append((anlass, nr, abs(time.time() - noch[1]) < ANSAGE_EREIGNIS_S, {}))
    for schluessel, wartet in meld_merker.merker_wartet(PDATA).items():      # ein Ereignis, das keinen Broker fand
        anlass, _, nr = schluessel.partition("|")
        if anlass in SIGNAL_TEXTE and anlass not in ANSAGE_DAUERND and anlass != "kabel" and (anlass, nr) not in _ANSAGE_NOCH:
            f = fahrzeuge.get(nr) if isinstance(fahrzeuge.get(nr), dict) else {}
            lage.append((anlass, nr, abs(time.time() - ganz(str(wartet).partition("@")[2], 0)) < ANSAGE_EREIGNIS_S,
                         {"name": str(f.get("name") or f.get("modell") or "")[:60]}))
    ansage_lage()
    for anlass, nr, da, daten in lage:
        ansage_melden(anlass, nr, da, cfg, daten)
    ansage_lage()


def abgeleitetes_ergaenzen(nummer: str, d: dict, cfg: dict, merker: dict,
                           fehler_folge: int, empfehlung) -> None:
    """Fuellt die gerechneten Felder und fuehrt die Ladevorgaenge nach."""
    m = merker.setdefault("fz" + str(nummer), {})

    # ---- Stoerungszaehler ----
    # Er gilt fuer den ganzen Dienst, nicht je Fahrzeug - er steht trotzdem in
    # jeder Statuszeile, weil Loxone je Fahrzeug EINEN Eingang liest. Dass es
    # derselbe Wert ist, sagt der Hilfetext.
    # fehlfolge wird seit 0.9.12 in abbild_schreiben() gesetzt - dort und
    # nur dort, weil das jeden Takt laeuft und den AKTUELLEN Zaehler kennt.
    d["ladeempf"] = empfehlung

    # ---- Geofence ----
    hb = zahl(cfg.get("heim_breite"))
    hl = zahl(cfg.get("heim_laenge"))
    if hb is None or hl is None or not cfg.get("gps_ein"):
        d["zuhause"] = None          # keine Heimatposition, oder GPS ist aus
        d["entfernung_m"] = None
    else:
        e = entfernung_m(zahl(d.get("breite")), zahl(d.get("laenge")), hb, hl)
        d["entfernung_m"] = e
        d["zuhause"] = None if e is None else (1 if e <= cfg["heim_radius"] else 0)

    # ---- Standzeit in Minuten ----
    s = d.get("zustand_seit")
    d["standzeit_min"] = None if s is None else int(s // 60)

    # ---- Ladevorgaenge ----
    laedt = d.get("laedt")
    soc = zahl(d.get("soc"))
    km = zahl(d.get("kilometerstand"))
    kap = cfg["kapazitaet"]
    jetzt = int(time.time())
    vorher = m.get("laedt")
    if laedt in (0, 1):
        if vorher != 1 and laedt == 1:
            # Ladevorgang beginnt. Damit endet gleichzeitig ein Fahrabschnitt.
            if soc is not None:
                m["l_start"] = jetzt
                m["l_soc"] = soc
                m["l_km"] = km
                # Gruppe 41 (G6): Ladekosten nur fuer eine Ladung, die ZU HAUSE beginnt, und nur mit
                # "Strompreis vom Spotpreis-Plugin". 1 mitschreiben, 0 unterwegs, -1 ohne Heimzone/aus.
                z = d.get("zuhause")
                m["l_haus"] = (1 if z == 1 else (0 if z == 0 else -1)) if cfg.get("haus_strompreis_ein") else -2
                ladung_beginnen(nummer, m["l_haus"], jetzt)     # Mitschrift in DATEI_MITSCHRIFT (G6-Zusatz)
            # Verbrauch aus dem abgeschlossenen Fahrabschnitt.
            fs = m.get("f_soc")
            fk = m.get("f_km")
            if (kap > 0 and fs is not None and fk is not None
                    and soc is not None and km is not None):
                dkm = km - fk
                dsoc = fs - soc
                # Unter 20 km ist die Zahl Rauschen: der Ladezustand wird in
                # ganzen Prozent gemeldet, ein Prozent sind bei 60 kWh schon
                # 0,6 kWh.
                if dkm >= 20 and dsoc > 0:
                    m["verbrauch"] = round(dsoc / 100.0 * kap / dkm * 100.0, 1)
                    m["verbrauch_km"] = int(dkm)
            m.pop("f_soc", None)
            m.pop("f_km", None)
        if vorher == 1 and laedt == 0:
            # Ladevorgang endet.
            start = m.get("l_start")
            ssoc = m.get("l_soc")
            if start and ssoc is not None and soc is not None:
                dauer = int(round((jetzt - int(start)) / 60.0))
                kwh = round((soc - ssoc) / 100.0 * kap, 2) if kap > 0 and soc > ssoc \
                    else None
                # Gruppe 41 (G6): Kosten aus den Minutenproben der offenen Mitschrift (eigene Datei, uebersteht
                # einen Neustart); -1 ohne Aussage (nie geschaetzt).
                lh = m.get("l_haus")
                kosten, preis, kgrund = ladung_abschliessen(nummer, lh, kwh, jetzt)
                m["ladung_kosten"], m["ladung_preis"] = kosten, preis
                if lh in (0, 1, -1):
                    _LOG.info("Fahrzeug %s: Ladekosten %s EUR, Preis %s ct/kWh (%s).", nummer, kosten, preis, kgrund)
                ladung_anhaengen({
                    "fahrzeug": nummer, "start": int(start), "ende": jetzt,
                    "dauer": dauer, "soc_start": ssoc, "soc_ende": soc,
                    "km": km, "kwh": kwh,
                    "kosten": None if kosten == -1 else kosten,
                    "preis": None if preis == -1 else preis}, cfg["verlauf_tage"])
                if kwh is not None:
                    m["ladekwh"] = kwh
                _LOG.info("Fahrzeug %s: Ladevorgang beendet, %d Minuten, %s -> %s %%%s",
                          nummer, dauer, ssoc, soc,
                          "" if kwh is None else (", %.2f kWh" % kwh))
            m.pop("l_start", None)
            m.pop("l_soc", None)
            m.pop("l_km", None)
            m.pop("l_haus", None)
            m.pop("l_proben", None)      # Merker der ersten 0.9.30-Probe; die Mitschrift steht in DATEI_MITSCHRIFT
            ladung_mitschrift_entfernen(nummer, jetzt)
            # Ein neuer Fahrabschnitt beginnt.
            if soc is not None and km is not None:
                m["f_soc"] = soc
                m["f_km"] = km
        m["laedt"] = laedt

    d["verbrauch"] = m.get("verbrauch")
    d["verbrauch_km"] = m.get("verbrauch_km")
    d["ladekwh"] = m.get("ladekwh")
    # Gruppe 41: Ladekosten der letzten Ladung (-1 ohne Aussage) und Zustand der Vorklimatisierung.
    d["ladung_kosten"] = m.get("ladung_kosten", -1)
    d["ladung_preis"] = m.get("ladung_preis", -1)
    vk = (merker.get("vorklima") or {}).get(str(nummer)) \
        if cfg.get("abfahrt_ein") and str(nummer) == str(max(1, ganz(cfg.get("abfahrt_fahrzeug"), 1))) else None
    d["vorklima"] = vorklima_wert(vk, jetzt)


# ---------------------------------------------------------------------------
# Verlauf (Ladezustand beziehungsweise Tankfuellstand ueber den Tag)
# ---------------------------------------------------------------------------
def verlauf_anhaengen(nummer: int, stand, reichweite, km, tage: int) -> None:
    """Eine Zeile je Messpunkt: Zeit;Fuellstand;Reichweite;Kilometerstand.

    Die vierte Spalte ist neu in 0.9.8. Aeltere Dateien haben drei - der Leser
    in der Oberflaeche vertraegt beides, denn eine Datei aus der Vorwoche
    laesst sich nicht nachtraeglich ergaenzen.
    """
    if stand is None:
        return
    ORDNER_VERLAUF.mkdir(parents=True, exist_ok=True)
    datei = ORDNER_VERLAUF / f"fahrzeug{nummer}_{time.strftime('%Y%m%d')}.csv"
    marke = PDATA / f".verlauf_ts_{nummer}"
    letzte = 0
    try:
        letzte = int(marke.read_text())
    except (OSError, ValueError):
        pass
    if time.time() - letzte < 240:
        return
    try:
        with datei.open("a", encoding="utf-8") as f:
            f.write("%d;%s;%s;%s\n" % (
                int(time.time()), stand,
                reichweite if reichweite is not None else "",
                km if km is not None else ""))
        marke.write_text(str(int(time.time())))
    except OSError:
        return
    grenze = time.time() - tage * 86400
    for alt in ORDNER_VERLAUF.glob("fahrzeug*_*.csv"):
        try:
            if alt.stat().st_mtime < grenze:
                alt.unlink()
        except OSError:
            pass


def ladung_anhaengen(zeile: dict, tage: int) -> None:
    """Einen abgeschlossenen Ladevorgang protokollieren.

    Eine Zeile je Vorgang, aelter als verlauf_tage wird verworfen. Aufgeraeumt
    wird beim Schreiben, nicht per Cron: eine Datei, um die sich niemand
    kuemmert, waechst genau so lange, bis sie stoert.
    """
    ORDNER_VERLAUF.mkdir(parents=True, exist_ok=True)
    # Gruppe 41 (G6): kosten_eur;preis_ct hinten angehaengt - alte Zeilen bleiben, leer = unbekannt.
    text = "%s;%d;%d;%s;%s;%s;%s;%s;%s;%s\n" % (
        str(zeile.get("fahrzeug") or "").replace(";", ","),
        int(zeile.get("start") or 0), int(zeile.get("ende") or 0),
        "" if zeile.get("dauer") is None else int(zeile["dauer"]),
        "" if zeile.get("soc_start") is None else zeile["soc_start"],
        "" if zeile.get("soc_ende") is None else zeile["soc_ende"],
        "" if zeile.get("km") is None else zeile["km"],
        "" if zeile.get("kwh") is None else zeile["kwh"],
        "" if zeile.get("kosten") is None else zeile["kosten"],
        "" if zeile.get("preis") is None else zeile["preis"])
    try:
        neu = not DATEI_LADUNGEN.exists()
        with DATEI_LADUNGEN.open("a", encoding="utf-8") as f:
            if neu:
                f.write("# fahrzeug;start;ende;dauer_min;soc_start;soc_ende;km;kwh;kosten_eur;preis_ct\n")
            f.write(text)
    except OSError as err:
        _LOG.error("Ladeprotokoll nicht schreibbar: %s", err)
        return
    # Alte Zeilen entfernen. Massgeblich ist das ENDE des Vorgangs.
    grenze = int(time.time()) - tage * 86400
    try:
        zeilen = DATEI_LADUNGEN.read_text(encoding="utf-8").splitlines()
    except OSError:
        return
    behalten = [z for z in zeilen
                if z.startswith("#")
                or (len(z.split(";")) > 2 and ganz(z.split(";")[2], 0) >= grenze)]
    if len(behalten) < len(zeilen):
        # Unteilbar: Nebendatei, dann os.replace. write_text oeffnet mit "w"
        # und kuerzt die Datei zuerst auf null Byte - ein Stromausfall in
        # diesem Augenblick loescht das Ladeprotokoll, und das ist die
        # einzige Datei des Plugins, die sich nicht nachbeschaffen laesst.
        # Jede JSON-Datei geht laengst ueber json_schreiben(); hier fehlte es.
        neben = DATEI_LADUNGEN.with_name(DATEI_LADUNGEN.name + ".%d.neu" % os.getpid())
        try:
            neben.write_text("\n".join(behalten) + "\n", encoding="utf-8")
            os.replace(str(neben), str(DATEI_LADUNGEN))
        except OSError:
            try:
                neben.unlink()
            except OSError:
                pass


# ---------------------------------------------------------------------------
# Drosselung
#
# WARUM ES SIE GIBT
# Bis 0.9.7 lief 'abruf' an der Steuerungssperre vorbei, die Warteschlange
# wird im Sekundentakt abgearbeitet, und ein 'abruf' brach die Wartezeit
# sofort ab. Ein flatternder Baustein in Loxone - ein Impulsgeber am falschen
# Eingang genuegt - loeste damit JEDE SEKUNDE einen vollstaendigen Abruf aus.
# Die Folge ist keine Fehlermeldung, sondern eine 24-Stunden-Sperre des
# myAudi-Kontos. Der Fehlertext dafuer stand schon im Code, der Riegel nicht.
#
# Abgewiesen wird ausdruecklich und mit Grund - nicht stillschweigend
# verworfen. Wer nicht erfaehrt, dass sein Befehl nicht ausgefuehrt wurde,
# drueckt noch einmal.
# ---------------------------------------------------------------------------
PIN_GRENZE = 3           # C1: Fehlschlaege der S-PIN bis zur Sperre
PIN_SPERRE = 3600        # C1: so lange ruhen S-PIN-Pruefung und Entriegeln


def pin_fehlschlag_melden(bremse) -> None:
    """C1: den Fehlschlag vermerken und den Beginn der Sperre melden."""
    if bremse.pin_fehlschlag():
        text = ("S-PIN: %d Fehlschlaege in Folge - S-PIN-Pruefung und Entriegeln ruhen "
                "eine Stunde, damit Audi das Konto nicht sperrt. Die S-PIN im Reiter "
                "Einstellungen pruefen." % PIN_GRENZE)
        _LOG.warning(text)
        ansage_vormerken("pin_sperre", "0", {"text": "Audi Connect: " + text, "glocke": ["pin_sperre", 3]})
        ansage_melden("pin_sperre", "0", True, config(), {})


def pin_gesperrt_text(rest: int) -> str:
    return ("Abgewiesen: nach %d Fehlschlaegen mit der S-PIN ruhen S-PIN-Pruefung und "
            "Entriegeln noch %d s. So sperrt Audi das Konto nicht wegen falscher S-PIN. "
            "Die S-PIN im Reiter Einstellungen pruefen." % (PIN_GRENZE, rest))


class Bremse:
    """Haelt fest, wann zuletzt was hinausging."""

    def __init__(self):
        self.letzter_abruf = 0.0
        self.letzter_strom: dict = {}      # vin -> (zeit, ampere)
        self.befehle: list = []            # Zeitstempel der letzten Stunde
        # C2: Rueckstaffelung nach Fehlern - bis dahin gilt sie auch fuer
        # Sofortabrufe aus Loxone (0 = keine).
        self.sperre_bis = 0.0
        self.fehlversuche = 0
        # C10: Text der Anmeldesperre, solange sie gilt ("" = keine).
        self.anmeldesperre = ""
        self.pin_fehl: list = []
        self.pin_bis = 0.0
        self._pin_lesen()

    def abruf_erlaubt(self, cfg: dict):
        abstand = ganz(cfg.get("abruf_abstand"), 60)
        if abstand <= 0:
            return (True, 0)
        rest = int(abstand - (time.time() - self.letzter_abruf))
        return (rest <= 0, max(0, rest))

    def abruf_vermerken(self) -> None:
        self.letzter_abruf = time.time()

    def stunde_erlaubt(self, cfg: dict):
        grenze = ganz(cfg.get("befehle_stunde"), 30)
        if grenze <= 0:
            return (True, 0)
        jetzt = time.time()
        self.befehle = [t for t in self.befehle if jetzt - t < 3600]
        return (len(self.befehle) < grenze, len(self.befehle))

    def befehl_vermerken(self) -> None:
        """Seit C1 (Durchgang 29.09.2026) VOR dem Absetzen gerufen, nicht
        nach dem Erfolg: bis 0.9.21 zaehlte ein gescheiterter Befehl nicht,
        und 40 Auftraege mit falscher S-PIN ergaben 40 Anfragen an Audi."""
        self.befehle.append(time.time())

    # ---- C1: eigene, strengere Bremse fuer die S-PIN ----------------------
    # Nach PIN_GRENZE Fehlschlaegen (binnen 24 h, ohne Erfolg dazwischen)
    # ruhen spin_pruefen und entriegeln PIN_SPERRE Sekunden. Der Stand liegt
    # in einer 0600-Datei und ueberlebt einen Neustart des Dienstes.
    def _pin_lesen(self) -> None:
        d = merker_json(DATEI_PIN)
        f = d.get("fehl")
        b = d.get("bis")
        if not isinstance(f, list) and not merker_weg(DATEI_PIN):
            self.pin_bis = time.time() + PIN_SPERRE
            self._pin_schreiben()
            _LOG.warning("Der Vermerk der S-PIN-Sperre ist nicht lesbar; zum Schutz ruhen S-PIN-Pruefung und Entriegeln "
                         "%d Minuten.", PIN_SPERRE // 60)
            return
        self.pin_fehl = [float(t) for t in f if isinstance(t, (int, float))] \
            if isinstance(f, list) else []
        self.pin_bis = float(b) if isinstance(b, (int, float)) else 0.0
        self._pin_deckeln()

    def _pin_schreiben(self) -> None:
        merker_json_schreiben(DATEI_PIN, {"fehl": self.pin_fehl, "bis": self.pin_bis})

    def _pin_deckeln(self) -> None:
        """Nach zurueckgestellter Uhr dauert die Sperre hoechstens PIN_SPERRE ab jetzt."""
        if self.pin_bis > time.time() + PIN_SPERRE:
            self.pin_bis = time.time() + PIN_SPERRE
            self._pin_schreiben()

    def pin_erlaubt(self):
        self._pin_deckeln()
        rest = int(self.pin_bis - time.time())
        return (rest <= 0, max(0, rest))

    def pin_fehlschlag(self) -> bool:
        """Einen Fehlschlag vermerken. True, wenn damit die Sperre beginnt."""
        jetzt = time.time()
        self.pin_fehl = [t for t in self.pin_fehl if jetzt - t < 86400] + [jetzt]
        beginnt = len(self.pin_fehl) >= PIN_GRENZE
        if beginnt:
            self.pin_bis = jetzt + PIN_SPERRE
            self.pin_fehl = []
        self._pin_schreiben()
        return beginnt

    def pin_erfolg(self) -> None:
        if self.pin_fehl or self.pin_bis:
            self.pin_fehl = []
            self.pin_bis = 0.0
            self._pin_schreiben()

    def strom_erlaubt(self, cfg: dict, vin: str, ampere: int):
        """Der Ladestrom ist der Hebel fuer das Ueberschussladen - und genau
        deshalb der gefaehrlichste. Ein Loxone-Regler liefert alle paar
        Sekunden einen neuen Sollwert; jeder davon waere eine Anfrage an Audi.

        Zwei Riegel: derselbe Wert geht gar nicht erst hinaus, und zwischen
        zwei Aenderungen liegt ein Mindestabstand.
        """
        abstand = ganz(cfg.get("strom_abstand"), 300)
        letzte = self.letzter_strom.get(vin)
        if letzte is None:
            return (True, 0, "")
        zeit, alt = letzte
        if int(alt) == int(ampere):
            return (False, 0, "gleich")
        if abstand <= 0:
            return (True, 0, "")
        rest = int(abstand - (time.time() - zeit))
        if rest > 0:
            return (False, rest, "abstand")
        return (True, 0, "")

    def strom_vermerken(self, vin: str, ampere: int) -> None:
        self.letzter_strom[vin] = (time.time(), int(ampere))


# ---------------------------------------------------------------------------
# Schreibbefehle aus der Warteschlange
#
# Der Loxone-Endpunkt legt hier eine JSON-Datei ab, der Dienst arbeitet sie ab
# und legt die Antwort daneben. Der Endpunkt selbst spricht NIE mit Audi.
# ---------------------------------------------------------------------------
def antwort_schreiben(kennung: str, ok: int, meldung: str, zusatz=None) -> None:
    ORDNER_ANTWORTEN.mkdir(parents=True, exist_ok=True)
    d = {"ok": ok, "meldung": meldung, "ts": int(time.time())}
    if zusatz:
        d.update(zusatz)
    json_schreiben(ORDNER_ANTWORTEN / f"{kennung}.json", d)
    grenze = time.time() - 900
    for alt in ORDNER_ANTWORTEN.glob("*.json"):
        try:
            if alt.stat().st_mtime < grenze:
                alt.unlink()
        except OSError:
            pass


_NUMMERN: dict = {}     # M4: VIN -> Nummer, je Abruf aus fahrzeugnummern()


def fahrzeug_waehlen(fahrzeuge: list, nummer_oder_vin):
    """Nimmt entweder die Nummer oder die Fahrgestellnummer.

    Die Nummer ist SEIT 0.9.22 die feste Nummer der VIN (M4), nicht mehr die
    Stelle in der Sortierung."""
    s = str(nummer_oder_vin or "").strip()
    for f in fahrzeuge:
        v = str(wert(getattr(f, "vin", None)) or "")
        if v and v.upper() == s.upper():
            return f
    if s == "":
        # Kein Wert genannt: das erste Fahrzeug ist die dokumentierte
        # Vorgabe, und der Endpunkt setzt sie ohnehin schon.
        return fahrzeuge[0] if fahrzeuge else None
    try:
        n = int(s)
    except (TypeError, ValueError):
        # BERICHTIGT IN 0.9.12: hier stand "n = 1". Eine VIN, die zu keinem
        # Fahrzeug passt, ist keine Zahl - und wurde damit zu Fahrzeug 1.
        # Gemessen an echten Bibliotheksobjekten: eine um EINE Ziffer
        # vertippte VIN in einer Loxone-Ausgangsadresse entriegelte das
        # falsche Auto, und die Antwort lautete SET;OK=1. Ein Rueckfall
        # ist an dieser Stelle eine Vermutung, keine Wahl.
        return None
    if _NUMMERN:
        for i, f in enumerate(fahrzeuge, start=1):
            v = str(wert(getattr(f, "vin", None)) or str(i))
            if _NUMMERN.get(v) == n:
                return f
        return None
    return fahrzeuge[n - 1] if 1 <= n <= len(fahrzeuge) else None


def befehl_holen(objekt, name: str):
    """Holt einen Befehl aus einem Befehlsverzeichnis, oder None."""
    cmds = getattr(objekt, "commands", None)
    verzeichnis = getattr(cmds, "commands", None) or {}
    return verzeichnis.get(name)


# Die Einstellungen, die sich als Ja/Nein setzen lassen.
#
# Gemessen am Connector 0.3.2: fuer jede dieser Eigenschaften ist ein
# Set-Hook registriert (__on_air_conditioning_settings_change bzw.
# __on_charging_settings_change). Die vier Zonen sind eine AUDI-EIGENE
# Erweiterung - der Volkswagen-Connector desselben Geruests hat sie nicht.
#
# ENTFALLEN IN 0.9.12: "sitzheizung" ("klima", "seat_heating"). Der
# Connector 0.3.2 setzt seat_heating an vier Stellen mit _set_value, also
# nur LESEND; ein _add_on_set_hook oder _is_changeable gibt es dafuer
# nirgends - als einzigem der neun Eintraege. Eine Zuweisung wirft
# "TypeError: You cannot set this attribute", und der Anwender las diesen
# englischen Satz. Der Wert wird weiterhin GELESEN (sitzheizung_ein).
SCHALTER = {
    "stecker_auto":     ("laden", "auto_unlock"),
    "klima_unlock":     ("klima", "climatization_at_unlock"),
    "scheibe_dauer":    ("klima", "window_heating"),
    "klima_ohne_strom": ("klima", "climatization_without_external_power"),
    "zone_vl":          ("klima", "front_zone_left_enabled"),
    "zone_vr":          ("klima", "front_zone_right_enabled"),
    "zone_hl":          ("klima", "rear_zone_left_enabled"),
    "zone_hr":          ("klima", "rear_zone_right_enabled"),
}


def setzbar(attr) -> bool:
    """Kann DIESES Fahrzeug dieses Attribut wirklich setzen?

    NEU IN 0.9.12. Bis 0.9.11 stand ueberall "if attr is None: return
    fehlt(...)". Das beantwortet die Frage nicht: die Einstellungs-
    Attribute legt der Konstruktor IMMER an. Ob sie schreibbar sind, steht
    in _is_changeable, und das ist ab Werk False; der Connector schaltet es
    nur innerhalb der Abrufzweige frei - also erst, wenn die Schnittstelle
    das Feld wirklich geliefert hat. An einem frischen AudiVehicle
    gemessen: alle acht Klimafelder sind vorhanden und keines ist
    schreibbar; eine Zuweisung wirft TypeError.

    Folge bis 0.9.11: vor dem ersten erfolgreichen Abruf und bei jedem
    Fahrzeug, das ein Feld nicht liefert, las der Anwender den englischen
    Wortlaut der Bibliothek statt der Meldung, die fehlt() dafuer bereithaelt.

    Die BEFEHLS-Objekte sind davon nicht betroffen: die legt der Connector
    nur bedingt an, dort ist "cmd is None" der richtige Test.
    """
    return attr is not None and bool(getattr(attr, "_is_changeable", False))

# Befehle, die auf ein Fahrzeug im oeffentlichen Raum wirken. Sie brauchen
# ZUSAETZLICH zum Steuerungshaken den Haken 'gefahr_ein'.
# spin_pruefen ist seit 0.9.12 dabei: der Befehl schickt die S-PIN zur
# Pruefung an Audi. Er brauchte bis dahin nur den Steuerungshaken und
# durfte bis zu befehle_stunde mal je Stunde hinausgehen - ein flatternder
# Baustein in Loxone haette damit dreissig Fehlversuche je Stunde gegen ein
# Konto abgesetzt, das dafuer sperrt. Das ist nicht weniger eingreifend als
# eine Lichthupe.
GEFAEHRLICH = ("verriegeln", "entriegeln", "hupe", "lichthupe", "spin_pruefen")


def befehl_ausfuehren(cc, fahrzeuge: list, cfg: dict, b: dict, bremse: Bremse):
    """Rueckgabe: (ok, Meldung, Zusatzfelder). ok = 1 angenommen, 0 abgelehnt.

    Was "angenommen" heisst: die Bibliothek setzt den Befehl als HTTP-Anfrage
    an den Audi-Server ab und wirft, wenn der nicht mit 200 antwortet.
    ok = 1 bedeutet also: der Server hat den Auftrag entgegengenommen. Ob das
    Fahrzeug ihn ausfuehrt, zeigt erst der naechste Abruf - das steht auch so
    in jeder Antwort.
    """
    aktion = str(b.get("aktion") or "")
    # Trockenlauf: entweder fuer diesen einen Befehl angefordert, oder in den
    # Einstellungen dauerhaft eingeschaltet.
    probe = bool(b.get("probe")) or bool(cfg.get("probe_ein"))
    vorsatz = "PROBE - es wurde NICHTS an das Fahrzeug gesendet. " if probe else ""

    # C10: solange die Anmeldesperre gilt, geht NICHTS an Audi.
    if bremse.anmeldesperre:
        return (0, bremse.anmeldesperre, {})

    if aktion == "abruf":
        # C2: die Rueckstaffelung nach Fehlern gilt auch fuer Loxone. Bis
        # 0.9.21 brach ein Sofortabruf sie ab - bei 429 und einem Abruf je
        # Sekunde gingen 600 Abrufe in 600 s hinaus (gemessen).
        if time.time() < bremse.sperre_bis:
            rest = int(bremse.sperre_bis - time.time())
            return (0, f"Sofortabruf abgewiesen: nach {bremse.fehlversuche} Fehlversuchen in "
                       f"Folge gilt die Rueckstaffelung, der naechste Abruf ist in {rest} s. "
                       f"Ein Abruf gegen ein gestoertes oder gedrosseltes Konto fuehrt zur "
                       f"Sperre.", {"wartet": rest})
        erlaubt, rest = bremse.abruf_erlaubt(cfg)
        if not erlaubt:
            return (0, f"Sofortabruf abgewiesen: der letzte liegt weniger als "
                       f"{cfg['abruf_abstand']} s zurueck, der naechste ist in {rest} s "
                       f"moeglich. Jeder Abruf weckt das Fahrzeug; zu dichte Abrufe fuehren "
                       f"bei Audi zu einer Sperre des Kontos. Der Mindestabstand steht im "
                       f"Reiter Einstellungen.", {"wartet": rest})
        if probe:
            return (1, vorsatz + "Ein Sofortabruf wuerde eingeplant.", {})
        return (1, "Sofortabruf eingeplant.", {})

    if not cfg.get("steuerung_ein"):
        return (0, "Die Steuerung ist ausgeschaltet. Reiter Einstellungen, "
                   "Haken 'Schreibende Befehle zulassen'.", {})

    if aktion in GEFAEHRLICH and not cfg.get("gefahr_ein"):
        return (0, "Dieser Befehl greift in ein Fahrzeug ein, das im oeffentlichen Raum "
                   "steht, und ist deshalb zusaetzlich gesperrt. Reiter Einstellungen, "
                   "zweiter Haken 'Eingreifende Befehle zulassen'.", {})

    # Die Stundenbremse gilt fuer alles Schreibende. Ein Abruf zaehlt nicht
    # mit: er hat seine eigene, engere Bremse.
    erlaubt, bisher = bremse.stunde_erlaubt(cfg)
    if not erlaubt:
        return (0, f"Abgewiesen: in der letzten Stunde sind bereits {bisher} schaltende "
                   f"Befehle hinausgegangen, die Obergrenze steht auf "
                   f"{cfg['befehle_stunde']}. Das ist ein Schutz vor einer Kontosperre "
                   f"bei Audi - meist steckt ein flatternder Baustein in Loxone dahinter.",
                {"bisher": bisher})

    # Der S-PIN-Test haengt am CONNECTOR, nicht am Fahrzeug (gemessen:
    # audi/connector.py Z. 426-429 haengt SpinCommand an self.commands).
    if aktion == "spin_pruefen":
        if not zugang()["spin"]:
            return (0, "Es ist keine S-PIN hinterlegt - Reiter Einstellungen, Feld S-PIN.", {})
        erlaubt, rest = bremse.pin_erlaubt()
        if not erlaubt:
            return (0, pin_gesperrt_text(rest), {"wartet": rest})
        if probe:
            return (1, vorsatz + "Die S-PIN wuerde bei Audi geprueft.", {})
        cmd = None
        verz = getattr(getattr(cc, "connectors", None), "connectors", None) or {}
        if isinstance(verz, dict):
            for verbinder in verz.values():
                cmd = befehl_holen(verbinder, "spin")
                if cmd is not None:
                    break
        if cmd is None:
            return (0, "Der Connector bietet keine S-PIN-Pruefung an.", {})
        bremse.befehl_vermerken()
        try:
            cmd.value = "verify"
        except Exception:
            pin_fehlschlag_melden(bremse)
            raise
        bremse.pin_erfolg()
        return (1, "Die S-PIN wurde von Audi angenommen.", {})

    if not fahrzeuge:
        return (0, "Es ist noch kein Fahrzeug bekannt. Erst einen Abruf abwarten.", {})

    f = fahrzeug_waehlen(fahrzeuge, b.get("fahrzeug"))
    if f is None:
        return (0, f"Fahrzeug '{b.get('fahrzeug')}' gibt es nicht. "
                   f"Bekannt sind {len(fahrzeuge)} Fahrzeuge.", {})
    vin = str(wert(getattr(f, "vin", None)) or "")
    nachsatz = (" Der Audi-Server hat den Auftrag angenommen; ob das Fahrzeug ihn "
                "ausfuehrt, zeigt der naechste Abruf.")

    def fehlt(was: str):
        return (0, f"Dieses Fahrzeug bietet '{was}' nicht an. Entweder kann es das nicht, "
                   f"oder die Funktion ist im Audi-Konto nicht freigeschaltet.", {})

    def erledigt(text: str, zusatz=None):
        z = {"vin": vin}
        if zusatz:
            z.update(zusatz)
        if probe:
            return (1, vorsatz + text, z)
        # Gezaehlt ist schon VOR dem Absetzen (C1) - hier nicht noch einmal.
        return (1, text + nachsatz, z)

    if aktion in ("klima_start", "klima_stop"):
        cmd = befehl_holen(getattr(f, "climatization", None), "start-stop")
        if cmd is None:
            return fehlt("Klimatisierung")
        if aktion == "klima_stop":
            if not probe:
                bremse.befehl_vermerken()
                cmd.value = "stop"
            return erledigt("Klimatisierung aus angefordert.")
        temp = wert_zahl(b.get("temp"))
        if temp is None:
            return (0, "Die Zieltemperatur fehlt oder ist keine Zahl.", {})
        lo, hi = cfg["temp_min"], cfg["temp_max"]
        if temp < lo or temp > hi:
            # Abweisen, nicht zurechtbiegen: ein still gekappter Sollwert
            # fuehrt zu einem Fahrzeug, das etwas anderes tut als angezeigt.
            return (0, f"Zieltemperatur {temp} Grad liegt ausserhalb der eingestellten Grenzen "
                       f"({lo} bis {hi} Grad). Grenzen im Reiter Einstellungen anpassen.", {})
        if not probe:
            bremse.befehl_vermerken()
            cmd.value = f"start --target-temperature {temp} --target-temperature-unit °C"
        return erledigt(f"Klimatisierung mit {temp} Grad angefordert.", {"temp": temp})

    if aktion == "zieltemperatur":
        temp = wert_zahl(b.get("temp"))
        if temp is None:
            return (0, "Die Zieltemperatur fehlt oder ist keine Zahl.", {})
        lo, hi = cfg["temp_min"], cfg["temp_max"]
        if temp < lo or temp > hi:
            return (0, f"Zieltemperatur {temp} Grad liegt ausserhalb der eingestellten Grenzen "
                       f"({lo} bis {hi} Grad).", {})
        einst = getattr(getattr(f, "climatization", None), "settings", None)
        attr = getattr(einst, "target_temperature", None)
        if not setzbar(attr):
            return fehlt("Zieltemperatur")
        if not probe:
            bremse.befehl_vermerken()
            attr.value = float(temp)
        return erledigt(f"Zieltemperatur {temp} Grad gesetzt.", {"temp": temp})

    if aktion in ("laden_start", "laden_stop"):
        cmd = befehl_holen(getattr(f, "charging", None), "start-stop")
        if cmd is None:
            return fehlt("Laden steuern")
        if not probe:
            bremse.befehl_vermerken()
            cmd.value = "start" if aktion == "laden_start" else "stop"
        return erledigt("Laden starten angefordert." if aktion == "laden_start"
                        else "Laden anhalten angefordert.")

    if aktion == "ladegrenze":
        p = wert_zahl(b.get("prozent"))
        if p is None:
            return (0, "Der Prozentwert fuer die Ladegrenze fehlt oder ist keine Zahl.", {})
        if p < 10 or p > 100:
            return (0, f"{p} % ist keine zulaessige Ladegrenze. Zulaessig sind 10 bis 100 %.", {})
        einst = getattr(getattr(f, "charging", None), "settings", None)
        attr = getattr(einst, "target_level", None)
        if not setzbar(attr):
            return fehlt("Ladegrenze")

        # Auf Zehnerschritte runden, bevor der Wert hinausgeht.
        #
        # Das Fahrzeug kennt nur feste Stufen. Bisher stand im Ergebnistext
        # nur der Hinweis, dass Audi rundet - geschickt wurde trotzdem der
        # krumme Wert, und myAudi antwortete darauf mit HTTP 400. In Loxone
        # kommt so ein Wert leicht zustande: ein Schieberegler liefert eben
        # 83 statt 80. Besser die eine Zahl anpassen, die das Fahrzeug
        # ohnehin annehmen wuerde, als die Anfrage scheitern lassen.
        gerundet = int(round(p / 10.0) * 10)
        gerundet = max(10, min(100, gerundet))
        if not probe:
            bremse.befehl_vermerken()
            attr.value = float(gerundet)
        if gerundet != int(p):
            text = (f"Ladegrenze {gerundet} % gesetzt (von {int(p)} % auf die naechste "
                    f"Stufe gerundet - das Fahrzeug kennt nur Zehnerschritte).")
        else:
            text = f"Ladegrenze {gerundet} % gesetzt."
        return erledigt(text, {"prozent": gerundet, "angefordert": int(p)})

    if aktion == "ladestrom":
        a = wert_zahl(b.get("ampere"))
        if a is None:
            return (0, "Der Ampere-Wert fehlt oder ist keine Zahl.", {})
        if int(a) not in LADESTROM_STUFEN:
            return (0, f"{a} A ist keine zulaessige Stufe. Zulaessig sind: "
                       f"{', '.join(str(x) for x in LADESTROM_STUFEN)} A. "
                       f"Welche davon Ihr Fahrzeug kennt, haengt vom Modell ab: manche fuehren "
                       f"den Strom in Ampere (5/10/13/32), die uebrigen kennen nur reduziert (6) "
                       f"und maximal (16).", {})
        einst = getattr(getattr(f, "charging", None), "settings", None)
        attr = getattr(einst, "maximum_current", None)
        if not setzbar(attr):
            return fehlt("Ladestrom")
        erlaubt, rest, warum = bremse.strom_erlaubt(cfg, vin, int(a))
        if not erlaubt and warum == "gleich":
            return (1, f"Der Ladestrom steht bereits auf {int(a)} A - es wurde nichts "
                       f"gesendet. Das ist Absicht: beim Ueberschussladen liefert Loxone "
                       f"denselben Sollwert im Sekundentakt.",
                    {"ampere": int(a), "vin": vin, "gesendet": 0})
        if not erlaubt:
            return (0, f"Ladestrom abgewiesen: die letzte Aenderung liegt weniger als "
                       f"{cfg['strom_abstand']} s zurueck, die naechste ist in {rest} s "
                       f"moeglich. Ohne diese Entprellung setzt ein Ueberschussregler das "
                       f"Konto binnen einer Stunde in die Sperre.", {"wartet": rest})
        if probe:
            return erledigt(f"Ladestrom {int(a)} A gesetzt.", {"ampere": int(a)})
        bremse.befehl_vermerken()
        attr.value = float(int(a))
        # ZURUECKLESEN, nicht der Quittung glauben. Der Connector lehnt
        # einen Zwischenwert nicht ab, sondern setzt still auf die
        # naechstniedrigere Stufe, die das Fahrzeug fuehrt
        # (__on_charging_settings_change). "Ladestrom 16 A gesetzt." war
        # dann eine stille Falschaussage, wenn 13 A angekommen sind - beim
        # Ueberschussladen rund 0,7 kW, die der Loxone-Regler nicht sieht.
        ist = wert(attr)
        genommen = int(ist) if ist is not None else int(a)
        # Gemerkt wird, was WIRKLICH steht: sonst weist die Entprellung ein
        # Nachsetzen auf den tatsaechlichen Wert als "gleich" ab.
        bremse.strom_vermerken(vin, genommen)
        if genommen != int(a):
            return erledigt(
                f"Ladestrom {int(a)} A angefordert - das Fahrzeug nimmt "
                f"{genommen} A. Es fuehrt feste Stufen und rundet ab.",
                {"ampere": genommen, "angefordert": int(a)})
        return erledigt(f"Ladestrom {genommen} A gesetzt.", {"ampere": genommen})

    if aktion in ("scheibe_ein", "scheibe_aus"):
        cmd = befehl_holen(getattr(f, "window_heatings", None), "start-stop")
        if cmd is None:
            return fehlt("Scheibenheizung")
        if not probe:
            bremse.befehl_vermerken()
            cmd.value = "start" if aktion == "scheibe_ein" else "stop"
        return erledigt("Scheibenheizung ein angefordert." if aktion == "scheibe_ein"
                        else "Scheibenheizung aus angefordert.")

    if aktion == "wecken":
        cmd = befehl_holen(f, "wake-sleep")
        if cmd is None:
            return fehlt("Wecken")
        if not probe:
            bremse.befehl_vermerken()
            cmd.value = "wake"
        return erledigt("Weckruf gesendet.")

    # ---- Einstellungen als Ja/Nein ----
    if aktion == "einstellung":
        name = str(b.get("name") or "")
        if name not in SCHALTER:
            return (0, f"Unbekannte Einstellung '{name}'. Bekannt sind: "
                       f"{', '.join(sorted(SCHALTER))}.", {})
        w = str(b.get("wert") or "")
        if w not in ("0", "1"):
            return (0, "Der Wert muss 0 oder 1 sein.", {})
        zweig, feld = SCHALTER[name]
        if zweig == "klima":
            einst = getattr(getattr(f, "climatization", None), "settings", None)
        else:
            einst = getattr(getattr(f, "charging", None), "settings", None)
        attr = getattr(einst, feld, None)
        if not setzbar(attr):
            return fehlt(name)
        if not probe:
            bremse.befehl_vermerken()
            attr.value = (w == "1")
        return erledigt(f"Einstellung '{name}' auf {'ein' if w == '1' else 'aus'} gesetzt.",
                        {"name": name, "wert": int(w)})

    # ---- Eingreifende Befehle ----
    if aktion in ("verriegeln", "entriegeln"):
        cmd = befehl_holen(getattr(f, "doors", None), "lock-unlock")
        if cmd is None:
            return fehlt("Ver- und Entriegeln")
        if not zugang()["spin"]:
            # Der Connector wirft sonst CommandError("S-PIN is missing...").
            # Lieber hier abweisen, mit dem Hinweis, wo die S-PIN hingehoert.
            return (0, "Ver- und Entriegeln verlangt die S-PIN des myAudi-Kontos. "
                       "Sie ist nicht hinterlegt - Reiter Einstellungen, Feld S-PIN.", {})
        # C1: Entriegeln schickt die S-PIN mit - dieselbe Bremse wie die
        # S-PIN-Pruefung. (Verriegeln steht nicht in der Bauliste.)
        pin = (aktion == "entriegeln")
        if pin:
            erlaubt, rest = bremse.pin_erlaubt()
            if not erlaubt:
                return (0, pin_gesperrt_text(rest), {"wartet": rest})
        if not probe:
            bremse.befehl_vermerken()
            try:
                cmd.value = "lock" if aktion == "verriegeln" else "unlock"
            except Exception:
                if pin:
                    pin_fehlschlag_melden(bremse)
                raise
            if pin:
                bremse.pin_erfolg()
        return erledigt("Verriegeln angefordert." if aktion == "verriegeln"
                        else "Entriegeln angefordert.")

    if aktion in ("hupe", "lichthupe"):
        cmd = befehl_holen(f, "honk-flash")
        if cmd is None:
            return fehlt("Hupe und Lichthupe")
        was = "Hupe und Lichthupe" if aktion == "hupe" else "Lichthupe"
        dauer = wert_zahl(b.get("dauer"))
        dauer = 10 if dauer is None else max(1, min(60, int(dauer)))
        if probe:
            return erledigt(f"{was} fuer {dauer} s wuerde ausgeloest.", {"dauer": dauer})
        art = "honk-and-flash" if aktion == "hupe" else "flash"
        bremse.befehl_vermerken()
        try:
            cmd.value = f"{art} --duration {dauer}"
        except Exception as err:  # noqa: BLE001
            # HIER STECKT EIN FEHLER DES CONNECTORS, UND ER IST GEMESSEN.
            #
            # In audi/connector.py 0.3.2 haengt der else-Zweig am try/except
            # statt am if (Z. 3487-3490). Der else eines try laeuft genau
            # dann, wenn KEINE Ausnahme kam - also nach einem POST, der 200
            # oder 204 ergeben hat. Dort wird dann
            # CommandError("Unknown command ...") geworfen.
            #
            # Diese eine Ausnahme ist damit der BELEG fuer den Erfolg, nicht
            # fuer einen Fehlschlag: waere der POST schiefgegangen, haette der
            # Zweig darueber eine andere Meldung geworfen. Derselbe Fehler
            # steckt im Volkswagen-Connector (Z. 1920). Jede ANDERE Ausnahme
            # wird unveraendert weitergereicht.
            if type(err).__name__ == "CommandError" \
                    and str(err).startswith("Unknown command"):
                return (1, f"{was} fuer {dauer} s ausgeloest. (Der Audi-Connector 0.3.2 "
                           f"meldet danach faelschlich einen Fehler - das ist ein bekannter "
                           f"Programmfehler der Bibliothek und kein Fehlschlag.)",
                        {"vin": vin, "dauer": dauer})
            raise
        return (1, f"{was} fuer {dauer} s ausgeloest." + nachsatz,
                {"vin": vin, "dauer": dauer})

    return (0, f"Unbekannte Aktion '{aktion}'.", {})


def wert_zahl(v):
    """Zahl aus einem Befehlsparameter. Keine Zahl ergibt None, nicht 0."""
    if v is None or v == "":
        return None
    try:
        f = float(str(v).replace(",", "."))
    except (TypeError, ValueError):
        return None
    return int(f) if f == int(f) else round(f, 1)


def befehl_alter(b: dict, mtime) -> int | None:
    """Sekunden seit dem Einreihen (ts, sonst Aenderungszeit der Datei); None = unbekannt."""
    seit = ganz(b.get("ts"), 0) or int(mtime or 0)
    return int(time.time() - seit) if seit > 0 else None


def warteschlange(cc, fahrzeuge: list, cfg: dict, bremse: Bremse) -> bool:
    """Arbeitet alle vorliegenden Befehle ab. True, wenn ein Sofortabruf
    angefordert wurde."""
    ORDNER_BEFEHLE.mkdir(parents=True, exist_ok=True)
    sofort = False
    for datei in sorted(ORDNER_BEFEHLE.glob("*.json")):
        b = json_lesen(datei)
        kennung = datei.stem
        try:
            mtime = datei.stat().st_mtime
        except OSError:
            mtime = None
        try:
            datei.unlink()
        except OSError as err:
            melde_gebremst("befehl_entnehmen",
                           f"Befehl {kennung}: die Datei liess sich nicht aus der "
                           f"Warteschlange nehmen ({err}) - er wird hier nicht "
                           f"ausgefuehrt.", 60)
            continue
        if not b:
            antwort_schreiben(kennung, 0, "Befehlsdatei war leer oder unlesbar.")
            continue
        alter = befehl_alter(b, mtime)
        if alter is None or not -5 <= alter <= VERFALL_BEFEHL:
            antwort_schreiben(kennung, 0,
                              f"Der Befehl ist verfallen (Alter {alter} s, erlaubt sind "
                              f"{VERFALL_BEFEHL} s) und wird nicht mehr ausgefuehrt.")
            _LOG.warning("Befehl %s (%s) verfallen, Alter %s s - nicht ausgefuehrt.",
                         kennung, b.get("aktion"), alter)
            continue
        try:
            ok, meldung, zusatz = befehl_ausfuehren(cc, fahrzeuge, cfg, b, bremse)
        except Exception as err:  # noqa: BLE001 - jeder Fehler gehoert gemeldet, nicht verschluckt
            ok, meldung, zusatz = 0, fehlertext(err), {}
        antwort_schreiben(kennung, ok, meldung, zusatz)
        _LOG.info("Befehl %s (%s): ok=%s %s", kennung, b.get("aktion"), ok, meldung)
        if b.get("aktion") == "abruf" and ok and not b.get("probe") \
                and not cfg.get("probe_ein"):
            sofort = True
    return sofort


# ---------------------------------------------------------------------------
# Abbild schreiben
# ---------------------------------------------------------------------------
# ---------------------------------------------------------------------------
# DIE THEMEN-TABELLE - M1/M7, Durchgang 29.09.2026
#
# Bis 0.9.21 standen die Themen zweimal: hier als MQTT_FELDER/MQTT_TEXTE und
# in der Oberflaeche aus au_felder() - zwei Listen, die nur stimmten, weil
# jemand sie von Hand nachzog, und ohne Angabe, was retained ist. Jetzt gibt
# es EINE Tabelle, bin/au_themen.json; dieser Dienst sendet danach, die
# Oberflaeche zeigt sie samt Spalte "retained", und der Reiter Test haelt
# "audi.py --themen" gegen die Liste der Oberflaeche. Die Dienstthemen stehen
# zusaetzlich hier im Sendecode (DIENST_THEMEN) - fehlt eines davon in der
# Tabelle, geht es nicht hinaus, und die Pruefzeile sagt es.
# ---------------------------------------------------------------------------
DIENST_THEMEN = ("ok", "grund", "fahrzeuge", "status/ts", "status/zaehler")


def themen_laden() -> dict:
    """bin/au_themen.json lesen: {"dienst": {thema: 0|1}, "fahrzeug": {...}, "art": {...}}."""
    aus = {"dienst": {}, "fahrzeug": {}, "art": {}}
    try:
        with DATEI_THEMEN.open("r", encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        return aus
    if not isinstance(d, dict):
        return aus
    for ebene in ("dienst", "fahrzeug"):
        eintraege = d.get(ebene)
        for e in (eintraege if isinstance(eintraege, list) else []):
            if not isinstance(e, dict) or not isinstance(e.get("thema"), str):
                continue
            aus[ebene][e["thema"]] = 1 if e.get("retain") else 0
            if ebene == "fahrzeug":
                aus["art"][e["thema"]] = "text" if e.get("art") == "text" else "zahl"
    return aus


THEMEN = themen_laden()
MQTT_FELDER = tuple(t for t, a in THEMEN["art"].items() if a != "text")
MQTT_TEXTE = tuple(t for t, a in THEMEN["art"].items() if a == "text")


def thema_retained(k: str):
    """1/0 fuer ein Thema relativ zum Praefix ("ok", "fahrzeug2/soc"),
    None, wenn es nicht in der Tabelle steht."""
    kopf, _, rest = k.partition("/")
    if rest and kopf.startswith("fahrzeug") and kopf[8:].isdigit():
        return THEMEN["fahrzeug"].get(rest)
    return THEMEN["dienst"].get(k)

# ---------------------------------------------------------------------------
# Gruppe 41, Nachtrag 4 (29.10.2026) - Restminuten und die -1-Regel
#
# RESTMINUTEN: neben den Endzeiten (laden_fertig_um, klima_fertig_um - Unix-Zeit) gehen die Minuten bis dahin
# als eigene Themen hinaus. Bis hier rechnete das Musterprojekt sie per Formel aus der Endzeit, und die haengt an
# der Zeitzone des Miniservers. Ganze Minuten (aufgerundet, wie FERTIGMIN am Endpunkt), >= 0; ohne Aussage -1;
# liegt das Ende in der Vergangenheit 0. Beim Abruf gerechnet und je Minute aus dem Wartetakt nachgefuehrt
# (restminuten_nachfuehren()), sonst stuende die Zahl bis zum naechsten Abruf still. Namen wie Skoda.
#
# -1-REGEL (wie BYD 0.9.29; Regeln/07 "MinVal=-1 fuer Felder, die -1 als nicht bekannt senden"): ein MESSWERT
# (retain 0, Zahl), fuer den ein gelungener Abruf keine Aussage hat, geht als -1 hinaus. Bis hier ging er gar nicht,
# und in Loxone stand der letzte Wert und sah gemessen aus. Ausnahmen mit Grund: Temperaturen -999 (-1 Grad ist
# eine echte Temperatur), Breite/Laenge und die Wartungstage gehen weiter nicht hinaus (-1 Grad ist ein echter Ort,
# eine seit einem Tag faellige Inspektion ist -1). Nur fuer ein Fahrzeug mit ok 1, und nur wenn sein Abschnitt
# geantwortet hat (MQTT_MESSWERT_ABSCHNITT) - sonst bleibt der Altwert stehen wie bisher. Zustaende ohne Aussage
# bleiben "-" (mqtt_senden(), Entscheidung 5), Texte unveraendert. Nur MQTT: das Abbild und damit die
# HTTP-Antworten bleiben byte-gleich.
# ---------------------------------------------------------------------------
RESTMIN_THEMEN = {"restzeit_min": "laden_fertig_um", "klima_restzeit_min": "klima_fertig_um"}
# Welle Mehrfach-Ziele Los B, Zusatz "Ladeempfehlung ohne -1" (29.10.2026): die Ladeempfehlung ist ein Schaltsignal
# (1 = jetzt laden, 0 = nicht) - ohne Aussage geht 0 hinaus, nie -1 (in Loxone hiesse -1 "ungleich 0" = laden).
# Regel wie Tibber 0.9.33 "Schaltsignale ohne -1". Das Abbild (HTTP) bleibt unveraendert.
MQTT_FEHLWERT = {"aussentemperatur": -999, "batterie_temp": -999,
                 "breite": None, "laenge": None, "inspektion_tage": None, "oelservice_tage": None,
                 "ladeempf": 0}
MQTT_MESSWERT_ABSCHNITT = {
    "soc": "reichweite", "tank_prozent": "reichweite", "reichweite_km": "reichweite",
    "reichweite_verbrenner_km": "reichweite", "reichweite_elektro_km": "reichweite",
    "batterie_temp": "reichweite", "adblue_km": "reichweite",
    "aussentemperatur": "status", "erreichbar": "status", "standzeit_min": "status",
    "klima_fertig_um": "status", "klima_restzeit_min": "status",
    "ladeleistung_kw": "laden", "ladetempo_kmh": "laden", "laden_fertig_um": "laden",
    "restzeit_min": "laden",
    "positionsart_zahl": "position", "zuhause": "position", "entfernung_m": "position",
}
# Aussagen des Dienstes, die nie ohne Wert sind - die Regel laesst sie in Ruhe. vorklima traegt -1 schon als
# "gescheitert"; ein -1 ohne Aussage waere dort doppeldeutig.
MQTT_OHNE_FEHLWERT = ("ok", "fehlfolge", "vorklima")
_RESTMIN = {"quelle": {}, "gesendet": {}}


def restminuten(ende, jetzt: float) -> int:
    """Ganze Minuten bis 'ende' (Unix-Zeit), aufgerundet; 0 nach dem Ende, -1 ohne Aussage (rein)."""
    if isinstance(ende, bool):
        return -1
    try:
        e = int(ende)
    except (TypeError, ValueError, OverflowError):
        return -1
    if e <= 0:
        return -1
    if e <= jetzt:
        return 0
    return int(math.ceil((e - jetzt) / 60.0))


def mqtt_messwert(feld: str, wert, ausfaelle=None):
    """Der Wert eines Fahrzeugthemas fuer MQTT nach der -1-Regel (rein).

    Zustaende (retain 1) und Texte kommen unveraendert zurueck - ueber sie entscheidet mqtt_senden() ("-" bzw.
    nichts). None heisst: nicht senden."""
    if wert is not None and not (isinstance(wert, str) and wert.strip() == ""):
        return wert
    if THEMEN["fahrzeug"].get(feld) != 0 or THEMEN["art"].get(feld) != "zahl" or feld in MQTT_OHNE_FEHLWERT:
        return wert
    abschnitt = MQTT_MESSWERT_ABSCHNITT.get(feld, "")
    if abschnitt and isinstance(ausfaelle, dict) and abschnitt in ausfaelle:
        return None             # Abschnitt ausgefallen: der Altwert bleibt stehen
    return MQTT_FEHLWERT.get(feld, -1)


def restminuten_nachfuehren(cfg: dict, jetzt=None) -> int:
    """Je Minute aus dem Wartetakt: die Restminuten aus der zuletzt gemeldeten Endzeit neu rechnen und nur
    Geaendertes senden. Quelle ist der letzte gelungene Abruf (abbild_schreiben()); bei einer Stoerung leer."""
    if not cfg.get("mqtt_ein") or not _RESTMIN["quelle"]:
        return 0
    jetzt = time.time() if jetzt is None else jetzt
    p = {}
    for nummer, q in _RESTMIN["quelle"].items():
        for thema, ende in q.items():
            k = "fahrzeug%s/%s" % (nummer, thema)
            w = restminuten(ende, jetzt)
            if _RESTMIN["gesendet"].get(k) != w:
                p[k] = w
    if not p:
        return 0
    _RESTMIN["gesendet"].update(p)
    return mqtt_senden(p, mqtt_praefix(cfg))


def _haus_bereiche():
    """0.9.52 (Entscheidung des Hausherrn 23.11.2026 "Nur gemeinsame Bereiche", Regeln/07): das gemeinsame
    Modul haus_bereiche.py neben dem Dienst, beim ersten Aufruf geladen."""
    hier = os.path.dirname(os.path.abspath(__file__))
    if hier not in sys.path:
        sys.path.insert(0, hier)
    import haus_bereiche  # noqa: E402
    return haus_bereiche


def praefix_haus_melden(praefix):
    """0.9.52: einmal je Aenderung eine Protokollzeile, solange das Praefix auf einen gemeinsamen Bereich unter
    haus/ faellt; der Versand bleibt, wie er ist. Rueckgabe der gemeldete Bereich oder ""."""
    hb = _haus_bereiche()
    bereich = hb.hb_melden_faellig(praefix)
    if bereich:
        _LOG.warning("%s", hb.hb_logtext(praefix, bereich))
    return bereich


def abbild_schreiben(stand: dict, cfg: dict, ok: int, fehler: str = "",
                     code: int = CODE_OK, fehler_folge: int = 0, zyklus: int = 0) -> dict:
    """Schreibt den Zwischenspeicher.

    Bei einem fehlgeschlagenen Abruf bleiben die zuletzt gueltigen Werte
    stehen, und der Zeitstempel wird NICHT aufgefrischt. Beides mit Absicht:
    sonst meldete der Endpunkt ploetzlich FAHRZEUG_UNBEKANNT, obwohl nur eine
    Anfrage schiefging, und ALTER bliebe klein - woran aber die
    Ausfallerkennung in Loxone haengt.
    """
    fahrzeuge = stand.get("fahrzeuge") or {}
    # FEHLFOLGE gilt fuer den ganzen Dienst, steht aber in jeder
    # Fahrzeugzeile (so beschreibt es auch die Feldtabelle). Gesetzt wird
    # sie HIER, weil diese Funktion jeden Takt laeuft - auch bei einer
    # Stoerung, in der die Karten selbst nicht neu gebaut werden.
    for _f in fahrzeuge.values():
        if isinstance(_f, dict):
            _f["fehlfolge"] = int(fehler_folge)
    lox = {
        "ok": ok,
        "fehler": fehler,
        "fehler_code": int(code),
        "letzter_versuch": int(time.time()),
        "anzahl_fahrzeuge": len(fahrzeuge),
        "fahrzeuge": fahrzeuge,
    }
    if stand.get("ts"):
        lox["ts"] = int(stand["ts"])
    json_schreiben(DATEI_LOXONE, lox)
    json_schreiben(DATEI_CACHE, {"ts": int(time.time()), "ok": ok,
                                 "fehler": fehler, "fahrzeuge": fahrzeuge})

    praefix = mqtt_praefix(cfg)
    praefix_haus_melden(praefix)   # 0.9.52: im gemeinsamen Bereich? melden, nicht anhalten
    # M5 (Durchgang 29.09.2026): das Lebenszeichen bei JEDEM Durchgang,
    # fluechtig. Bis 0.9.21 gab es ueber MQTT keines - starb der Dienst,
    # stand in Loxone fuer immer audi/ok=1 (Regeln/07: ueber MQTT gibt es
    # kein Alter, nur einen Zeitstempel).
    leben = {"status/ts": int(time.time()), "status/zaehler": int(zyklus)}
    if not ok:
        _RESTMIN["quelle"] = {}     # Nachtrag 4: bei einer Stoerung nichts nachfuehren
        # Bei einer Stoerung nur das ok-Thema senden. Die alten Messwerte
        # erneut zu veroeffentlichen liesse sie frisch aussehen.
        if cfg.get("mqtt_ein"):
            p = {"ok": 0, "grund": int(code)}
            p.update(leben)
            mqtt_senden(p, praefix)
        return lox

    for nummer, f in fahrzeuge.items():
        try:
            verlauf_anhaengen(int(nummer),
                              f.get("soc") if f.get("soc") is not None else f.get("tank_prozent"),
                              f.get("reichweite_km"), f.get("kilometerstand"),
                              cfg["verlauf_tage"])
        except (TypeError, ValueError):
            pass

    if cfg.get("mqtt_ein"):
        paare = {"ok": ok, "grund": 0, "fahrzeuge": len(fahrzeuge)}
        jetzt_r = time.time()
        quelle: dict = {}
        for nummer, f in fahrzeuge.items():
            # Zahlen UND Texte, auch leere: ob ein leerer Wert als "-"
            # hinausgeht oder gar nicht, entscheidet mqtt_senden() nach der
            # Tabelle (M2). Bis 0.9.21 fiel ein leerer Text hier weg, und der
            # Eingang behielt den Altwert.
            # Nachtrag 4: Restminuten aus der Endzeit; -1-Regel nur fuer ein Fahrzeug mit ok 1.
            fz_ok = bool(f.get("ok"))
            ausfaelle = f.get("ausfaelle") if isinstance(f.get("ausfaelle"), dict) else {}
            for feld in MQTT_FELDER + MQTT_TEXTE:
                if feld in RESTMIN_THEMEN:
                    ende = f.get(RESTMIN_THEMEN[feld])
                    w = None if ende is None else restminuten(ende, jetzt_r)
                    if fz_ok and ende is not None:
                        quelle.setdefault(str(nummer), {})[feld] = ende
                else:
                    w = f.get(feld)
                paare[f"fahrzeug{nummer}/{feld}"] = mqtt_messwert(feld, w, ausfaelle) if fz_ok else w
        _RESTMIN["quelle"] = quelle
        _RESTMIN["gesendet"] = {k: v for k, v in paare.items()
                                if k.rsplit("/", 1)[-1] in RESTMIN_THEMEN}
        paare.update(leben)
        mqtt_senden(paare, praefix)

    return lox


def zustand_schreiben(**felder) -> None:
    z = json_lesen(DATEI_ZUSTAND)
    z.update(felder)
    z["ts"] = int(time.time())
    json_schreiben(DATEI_ZUSTAND, z)


def merker_lesen() -> dict:
    """Der Merker haelt fest, was ZWISCHEN zwei Abrufen gilt: der letzte
    Ladezustand, der Anfang eines Fahrabschnitts, der letzte Verbrauch.

    Er ueberlebt einen NEUSTART des Dienstes mit Absicht: sonst ginge der
    angefangene Ladevorgang verloren, und der Verbrauch entstuende erst
    nach der uebernaechsten Fahrt wieder.

    BERICHTIGT IN 0.9.12. Hier stand "sonst ginge nach jedem UPDATE ..." -
    das war falsch. Am 05.09.2026 an sbin/plugininstall.pl nachgemessen
    (master, 2054 Zeilen, 65 120 Byte): purge_installation wird an ZWEI
    Stellen gerufen, :233 im Deinstallations- und :886 im Upgrade-Zweig;
    Block 7 haengt allein an "if ($pfolder)" (:1626) und loescht
    data/plugins/<ordner>/ in :1631, ohne $option zu pruefen. Ein Update
    raeumt diesen Ordner also ab. Damit merker.json trotzdem ueberlebt,
    sichert preupgrade.sh ihn seit 0.9.12 NEBEN den Ordner und
    postinstall.sh spielt ihn zurueck.
    """
    return json_lesen(DATEI_MERKER)


def merker_schreiben(m: dict) -> None:
    json_schreiben(DATEI_MERKER, m)


# ---------------------------------------------------------------------------
# Die Bibliothek vorbereiten
# ---------------------------------------------------------------------------
def ntp_entschaerfen() -> None:
    """CarConnectivity fragt beim Anlegen einen Zeitserver.

    In der Bibliothek faengt ntp_time_delta() nur NTPException ab. Kann der
    LoxBerry pool.ntp.org nicht aufloesen - kein DNS nach aussen, gesperrter
    UDP-Port 123 -, kommt eine socket.gaierror durch und der Konstruktor
    stirbt, bevor irgendetwas passiert ist. Die Abfrage dient nur einer
    Warnung ueber eine abweichende Systemzeit; sie darf den Dienst nicht
    verhindern.

    Deshalb wird sie hier gekapselt. Geprueft an carconnectivity 0.11.10.
    """
    try:
        import carconnectivity.util as util
        import carconnectivity.carconnectivity as kern
    except ImportError:
        return
    original = getattr(util, "ntp_time_delta", None)
    if original is None or getattr(original, "_lb_gekapselt", False):
        return

    def sicher(server: str = "pool.ntp.org"):
        try:
            return original(server)
        except OSError as err:
            melde_gebremst("ntp", f"Zeitserver nicht erreichbar ({err}) - die Pruefung der "
                                  f"Systemzeit entfaellt. Das ist kein Fehler des Plugins.",
                           86400)
            return None

    sicher._lb_gekapselt = True
    util.ntp_time_delta = sicher
    if hasattr(kern, "ntp_time_delta"):
        kern.ntp_time_delta = sicher


def bibliothek_config(z: dict, cfg: dict) -> dict:
    """Die Konfiguration, die CarConnectivity erwartet.

    Der Connector verlangt Benutzername und Passwort; angemeldet wird mit dem Refresh-Token
    aus bin/au_anmeldung.py, deshalb stehen hier Platzhalter.
    """
    connector = {
        "username": "browser-anmeldung",
        "password": "browser-anmeldung",
        "interval": max(TAKT_MIN, int(cfg["intervall"])),
    }
    if z["spin"]:
        connector["spin"] = z["spin"]
    return {
        "carConnectivity": {
            "log_level": "WARNING",
            "connectors": [{"type": "audi", "config": connector}],
        }
    }


# ---------------------------------------------------------------------------
# Fremde Themen: Vorklimatisierung und Ladeempfehlung
# ---------------------------------------------------------------------------
def horcher_themen(cfg: dict) -> set:
    """Welche FREMDEN Themen braucht das Plugin gerade?

    Dieselbe Liste fuehrt die Oberflaeche in au_horcher_themen(). Sie steht
    absichtlich zweimal da: die Selbstpruefung vergleicht die Erwartung der
    Oberflaeche mit dem, was der Dienst wirklich abonniert hat. Ein Abo, das
    der Dienst nach einer Aenderung nicht nachgezogen hat, ist sonst
    unsichtbar - die Vorklimatisierung loest dann einfach nie aus, und das
    sieht aus wie "der Assistent sendet nichts".
    """
    t = set()
    if cfg.get("abfahrt_ein"):
        p = str(cfg.get("abfahrt_praefix") or "abfahrt").strip("/")
        if p:
            t.add(p + "/ABFAHRT_IN")
            t.add(p + "/OK")
    if cfg.get("ladeempf_ein") and cfg.get("ladeempf_quelle") != "haus":
        th = str(cfg.get("ladeempf_thema") or "").strip()
        if th:
            t.add(th)
    # Gruppe 41: Haus-Themen - dieselbe Liste wie au_haus_themen() in au_lib.php.
    t.update(haus_themen(cfg))
    return t


def ladeempfehlung(horcher: Horcher, cfg: dict):
    """1, 0 oder None - aus einem fremden MQTT-Thema.

    Gedacht fuer die Spotpreis-Plugins (aWATTar, Tibber, Octopus) oder einen
    PV-Ueberschusswert. Das Plugin entscheidet NICHT, ob geladen wird; es
    reicht die Empfehlung als Zahl an Loxone weiter. Dort gehoert die
    Entscheidung hin, weil dort auch alles andere steht.

    Kein Wert, wenn das Thema schweigt oder veraltet ist - keine 0. Eine 0
    hiesse "jetzt nicht laden", und das waere eine Aussage, die niemand
    getroffen hat.
    """
    if not cfg.get("ladeempf_ein"):
        return None
    if cfg.get("ladeempf_quelle") == "haus":
        # Gruppe 41 (E8b): Endpreis jetzt aus haus/strompreis - nur bei frischer Quelle (Zaehler live binnen
        # 120 s); schweigt sie oder kommt '-', entsteht kein Wert (wie bei einem veralteten Thema).
        if not haus_frisch(horcher.haus, "strompreis", time.time()):
            melde_gebremst("ladeempf_haus", "Ladeempfehlung: haus/strompreis schweigt (kein Zaehlerwechsel "
                           "binnen 120 s) - es entsteht kein Wert.", 3600)
            return None
        z = zahl(haus_wert(horcher.haus, "strompreis", "haus/strompreis/aktuell"))
        grenze = zahl(cfg.get("ladeempf_grenze"))
        if z is None or grenze is None:
            return None
        return 1 if (z <= grenze if cfg.get("ladeempf_unter") else z >= grenze) else 0
    thema = str(cfg.get("ladeempf_thema") or "").strip()
    if not thema:
        return None
    roh, alter = horcher.wert(thema, ganz(cfg.get("ladeempf_alter"), 900))
    if roh is None:
        melde_gebremst("ladeempf_alt",
                       "Ladeempfehlung: das Thema %s liefert nichts Frisches (Alter %s s, "
                       "zulaessig %s s). Es entsteht kein Wert."
                       % (thema, alter, cfg.get("ladeempf_alter")), 3600)
        return None
    z = zahl(roh)
    if z is None:
        melde_gebremst("ladeempf_zahl",
                       "Ladeempfehlung: unter %s steht '%s' - das ist keine Zahl."
                       % (thema, roh), 3600)
        return None
    grenze = zahl(cfg.get("ladeempf_grenze"))
    if grenze is None:
        return None
    return 1 if (z <= grenze if cfg.get("ladeempf_unter") else z >= grenze) else 0


# ---------------------------------------------------------------------------
# Gruppe 41 (0.9.30): Hausform im Dienst - Haus-Themen (Regeln/07 Nr. 15),
# Vorklimatisierung nach MG-Regeln, Ankunft, Ladekosten, Ladeempfehlung aus
# haus/strompreis, Meldungen an SignalBot. Bauvorschrift
# Pruefung-Durchgang-2026-09-29/wz_bild/GRUPPE41_BAUVORSCHRIFT.md, G4-G8.
# Die Entscheidungslogik steht in reinen Funktionen (Uhr als Argument); der
# Wartetakt des Dienstes ruft sie. Vorlage: MGiSmart 1.1.28 (mg_vorklima_*,
# mg_ankunft_*, mg_haus_*, mg_ladung_kosten) und Renault NG 2.1.20.
# ---------------------------------------------------------------------------
HAUS_FRIST = 120                 # Nr. 15: ein Wert gilt, solange der Zaehler der Quelle binnen 120 s live wechselt
VORKLIMA_VERSUCHE = 3            # 1 senden, 2 Abruf statt senden, 3 senden - hoechstens zwei "Klima ein"
VORKLIMA_ABSTAND = 120           # Sekunden zwischen zwei Versuchen
VORKLIMA_FAHRZEUG_FRISCH = 3600  # Aussentemperatur des Fahrzeugs gilt aus einem Abbild bis 60 min
AUSSEN_LOXONE_FRISCH = 1800      # G39 E-E4: Aussentemperatur aus Loxone gilt 30 min
ANKUNFT_ABSTAND = 1800           # hoechstens ein Abruf je 30 min wegen einer Ankunft
ANKUNFT_STAND_ALT = 300          # nur, wenn der Fahrzeugstand aelter als 5 min ist
DATEI_AUSSEN = PDATA / "aussentemp.json"   # schreibt die Bruecke (au_aussentemp_merken())
_BROKER_SENDEN = None            # Nahtstelle fuer Proben: Funktion (thema, nutzlast) -> bool


def haus_quelle(thema: str) -> str:
    """'haus/abfahrt/in_min' -> 'abfahrt'; haus/tag/<n>/da gehoert zum Anbieter der Anwesenheit (BLE-Scanner)."""
    teile = str(thema).split("/")
    if len(teile) < 3 or teile[0] != "haus":
        return ""
    return "anwesenheit" if teile[1] == "tag" else teile[1]


def haus_merken(stand: dict, thema: str, wert: str, retained: bool, jetzt: float) -> None:
    """Eine Nachricht unter haus/ einarbeiten (rein bis auf stand).

    B3 (Gruppe 41): ein Wert wird angenommen, auch retained - er gilt aber erst, wenn
    der Zaehler seiner Quelle LIVE wechselt. Ein retained Zaehler zaehlt nie; ein live
    gesehener Zaehler mit neuem Wert setzt 'seit' (Form mg_haus_merken())."""
    q = haus_quelle(thema)
    if not q:
        return
    e = stand.setdefault(q, {"werte": {}, "zaehler": None, "seit": 0})
    if str(thema).endswith("/zaehler"):
        if not retained and str(wert) != str(e.get("zaehler")):
            e["zaehler"] = str(wert)
            e["seit"] = int(jetzt)
    else:
        e.setdefault("werte", {})[thema] = str(wert)


def haus_frisch(stand: dict, q: str, jetzt: float) -> bool:
    """Frisch: 0 <= jetzt - seit <= HAUS_FRIST, seit gesetzt und nicht in der Zukunft (Uhr zurueck -> nicht frisch)."""
    seit = int((stand.get(q) or {}).get("seit") or 0)
    return 0 < seit <= int(jetzt) and int(jetzt) - seit <= HAUS_FRIST


def haus_wert(stand: dict, q: str, thema: str):
    return ((stand.get(q) or {}).get("werte") or {}).get(thema)


def ankunft_themen(quelle) -> list:
    """'tag:<name>,person:<name>' -> Themen; dieselbe Pruefung wie au_wert_g41() (reserviert jemand, zaehler)."""
    import re
    q = str(quelle or "").strip()
    if not re.fullmatch(r"(tag|person):[A-Za-z0-9_-]{1,40}(,(tag|person):[A-Za-z0-9_-]{1,40}){0,3}", q):
        return []
    if re.search(r"(^|,)person:(jemand|zaehler)(,|$)", q):
        return []
    aus = []
    for teil in q.split(","):
        art, name = teil.split(":", 1)
        aus.append("haus/tag/%s/da" % name if art == "tag" else "haus/anwesenheit/%s" % name)
    return aus


def haus_themen(cfg: dict) -> list:
    """Die Haus-Themen, die der Dienst abonniert - dieselbe Liste wie au_haus_themen() in au_lib.php."""
    t = []
    if cfg.get("abfahrt_ein") and cfg.get("haus_abfahrt_ein"):
        t += ["haus/abfahrt/in_min", "haus/abfahrt/zaehler"]
    anw = False
    if cfg.get("abfahrt_ein") and cfg.get("vorklima_anwesend_ein"):
        t.append("haus/anwesenheit/jemand")
        anw = True
    if cfg.get("ankunft_ein"):
        for x in ankunft_themen(cfg.get("ankunft_quelle")):
            t.append(x)
            anw = True
    if anw:
        t.append("haus/anwesenheit/zaehler")
    if cfg.get("haus_strompreis_ein") or (cfg.get("ladeempf_ein") and cfg.get("ladeempf_quelle") == "haus"):
        t += ["haus/strompreis/" + x for x in ("vorschau", "ab", "raster", "aktuell", "zaehler")]
    return t


def haus_zustand(stand: dict, jetzt: float) -> dict:
    """Fuer zustand.json (Reiter Test): je Quelle frisch, Alter, seit - nie Werte."""
    aus = {}
    for q, e in (stand or {}).items():
        seit = int((e or {}).get("seit") or 0)
        aus[q] = {"frisch": 1 if haus_frisch(stand, q, jetzt) else 0, "seit": seit,
                  "alter": int(jetzt) - seit if seit else -1}
    return aus


# ---- G5: Vorklimatisierung nach MG-Regeln (B1, B2, B4) ----
def vorklima_kennung(jetzt: float, in_min: int) -> int:
    """Kennung einer Abfahrt: Abfahrtszeit auf 5 min gerundet (wie PHP round, halbe nach oben)."""
    return int(math.floor((int(jetzt) + int(in_min) * 60) / 300.0 + 0.5) * 300)


def vorklima_neu(k: int) -> dict:
    return {"kennung": int(k), "versuche": 0, "letzter": 0, "erfolg": 0, "abgerufen": 0,
            "aufgegeben": 0, "mild": 0}


def vorklima_schritt(m: dict, in_min, jetzt: float, vorlauf: int, letztes_ok=None):
    """Ein Schritt (rein; Abschrift mg_vorklima_schritt()). Rueckgabe (aktion, neuer_merker),
    aktion nichts | senden | abruf | aufgeben | erledigt.
    - Ausloesen nur bei 1 <= in_min <= vorlauf (0 = ueberfaellig und -1 nie).
    - Eine Kennung, die hoechstens 5 min von der gemerkten abweicht, ist dieselbe Abfahrt.
    - Hoechstens VORKLIMA_VERSUCHE Versuche, Abstand >= VORKLIMA_ABSTAND: 1 senden, 2 Abruf
      (gesendet wird in diesem Schritt nicht), 3 senden; danach aufgeben. Hoechstens zwei "Klima ein".
    - B1: erledigt erst nach einem Erfolg (letztes_ok is True), nie vorher."""
    m = dict(m or {})
    jetzt = int(jetzt)
    if letztes_ok is True and "kennung" in m:
        m["erfolg"] = 1
    try:
        n = int(str(in_min).strip())
    except (TypeError, ValueError):
        return ("nichts", m)
    if n < 1 or n > max(1, int(vorlauf)):
        return ("nichts", m)
    k = vorklima_kennung(jetzt, n)
    if "kennung" not in m or abs(k - int(m["kennung"])) > 300:
        m = vorklima_neu(k)
    for x, v in vorklima_neu(k).items():
        m.setdefault(x, v)
    if m["erfolg"] or m["mild"]:
        return ("erledigt", m)
    if m["aufgegeben"]:
        return ("nichts", m)
    if int(m["versuche"]) >= VORKLIMA_VERSUCHE:
        m["aufgegeben"] = 1
        return ("aufgeben", m)
    if int(m["versuche"]) >= 1:
        if jetzt < int(m["letzter"]):
            m["letzter"] = jetzt          # Uhr zurueck: neu zaehlen, nicht senden
            return ("nichts", m)
        if jetzt - int(m["letzter"]) < VORKLIMA_ABSTAND:
            return ("nichts", m)
    m["versuche"] = int(m["versuche"]) + 1
    m["letzter"] = jetzt
    if m["versuche"] == 2 and not m["abgerufen"]:
        m["abgerufen"] = 1
        return ("abruf", m)
    return ("senden", m)


def vorklima_wert(m, jetzt: float) -> int:
    """Thema fahrzeug<n>/vorklima: 0 nichts/aus, 1 gesendet, 2 mild, 3 wartet auf Wiederholung,
    4 wartet auf Anwesenheit, -1 gescheitert (rein, wie mg_vorklima_wert())."""
    if not isinstance(m, dict) or "kennung" not in m:
        return 0
    if int(m["kennung"]) + 1800 < int(jetzt):
        return 0
    if m.get("aufgegeben"):
        return -1
    if m.get("erfolg"):
        return 1
    if m.get("mild"):
        return 2
    if m.get("warten_anwesend"):
        return 4
    if m.get("sperre"):
        return 5 if m.get("sperre") == "akku" else 6
    if m.get("versuche"):
        return 3
    return 0


def vorklima_wetter(cfg: dict, aussen_lox, alter_lox, aussen_fz, alter_fz) -> str:
    """klimatisieren | mild | ohne_aussage (rein). Zuerst Loxone (<= AUSSEN_LOXONE_FRISCH s), sonst das
    Fahrzeug (Abbild <= VORKLIMA_FAHRZEUG_FRISCH s), sonst ohne_aussage - dann wird klimatisiert
    (nie "nicht klimatisiert" ohne Aussage). Haken aus -> klimatisieren."""
    if not cfg.get("vorklima_wetter_ein"):
        return "klimatisieren"
    wert = None
    for w, a, grenze in ((aussen_lox, alter_lox, AUSSEN_LOXONE_FRISCH),
                         (aussen_fz, alter_fz, VORKLIMA_FAHRZEUG_FRISCH)):
        z, al = zahl(w), zahl(a)
        if z is not None and z > -99 and al is not None and 0 <= al <= grenze:
            wert = z
            break
    if wert is None:
        return "ohne_aussage"
    kalt = zahl(cfg.get("vorklima_kalt_unter"))
    heiss = zahl(cfg.get("vorklima_heiss_ueber"))
    kalt = 5.0 if kalt is None else kalt
    heiss = 25.0 if heiss is None else heiss
    return "mild" if kalt <= wert <= heiss else "klimatisieren"


def aussentemp_lesen(jetzt: float):
    """Die Aussentemperatur aus Loxone (Bruecke): (wert, alter_s) oder (None, -1)."""
    d = json_lesen(DATEI_AUSSEN)
    w, t = zahl(d.get("wert")), zahl(d.get("t"))
    if w is None or t is None or t > jetzt:
        return (None, -1)
    return (w, int(jetzt - t))


def vorklima_minuten(horcher, cfg: dict, jetzt: float):
    """(in_min oder None, Herkunft). Haus-Thema bei frischer Quelle; sonst das bisherige Thema des
    Abfahrtsassistenten als Rueckfall (E6, entfaellt mit der naechsten Fassung) mit seinen Fristen."""
    if cfg.get("haus_abfahrt_ein") and haus_frisch(horcher.haus, "abfahrt", jetzt):
        v = str(haus_wert(horcher.haus, "abfahrt", "haus/abfahrt/in_min") or "").strip()
        try:
            return (int(v), "haus")
        except ValueError:
            return (-1, "haus")            # '-' oder leer: keine Abfahrt bekannt
    p = str(cfg.get("abfahrt_praefix") or "abfahrt").strip("/")
    if not p:
        return (None, "aus")
    grenze = ganz(cfg.get("abfahrt_alter"), 300)
    ok_roh, _ = horcher.wert(p + "/OK", grenze)
    ai_roh, _ = horcher.wert(p + "/ABFAHRT_IN", grenze)
    if ai_roh is None:
        return (None, "still")
    if ok_roh is not None and zahl(ok_roh) == 0:
        return (-1, "thema")
    ai = zahl(ai_roh)
    return (None, "thema") if ai is None else (int(ai), "thema")


def vorklima_takt(horcher, cfg: dict, merker: dict, stand: dict, jetzt: float):
    """Ein Schritt im Wartetakt. Rueckgabe: Auftrag fuer befehl_ausfuehren() oder None."""
    if not cfg.get("abfahrt_ein"):
        return None
    nr = str(max(1, ganz(cfg.get("abfahrt_fahrzeug"), 1)))
    vk = merker.setdefault("vorklima", {})
    m = dict(vk.get(nr) or {})
    in_min, herkunft = vorklima_minuten(horcher, cfg, jetzt)
    if in_min is None:
        if herkunft == "still":
            melde_gebremst("abfahrt_still",
                           "Vorklimatisierung: es kommt keine frische Abfahrtszeit an (haus/abfahrt schweigt "
                           "und das bisherige Thema ist still).", 3600)
        return None
    vorlauf = ganz(cfg.get("abfahrt_vorlauf"), 20)
    if not cfg.get("steuerung_ein"):
        if 1 <= in_min <= vorlauf:
            melde_gebremst("vorklima_steuerung", "Vorklimatisierung: die Abfahrt liegt im Vorlauf, aber "
                           "'Schreibende Befehle zulassen' ist aus - es wird nichts gesendet.", 3600)
        return None
    if 1 <= in_min <= vorlauf:
        k = vorklima_kennung(jetzt, in_min)
        if "kennung" not in m or abs(k - int(m["kennung"])) > 300:
            m = vorklima_neu(k)
        # E7a: live 0 an haus/anwesenheit/jemand -> warten (kein Versuch verbraucht).
        if (cfg.get("vorklima_anwesend_ein") and haus_frisch(horcher.haus, "anwesenheit", jetzt)
                and str(haus_wert(horcher.haus, "anwesenheit", "haus/anwesenheit/jemand")).strip() == "0"
                and not m.get("erfolg") and not m.get("mild") and not m.get("aufgegeben")):
            if not m.get("warten_anwesend"):
                _LOG.info("Vorklimatisierung Fahrzeug %s: niemand zu Hause - sie wartet.", nr)
            m["warten_anwesend"] = 1
            vk[nr] = m
            return None
        m.pop("warten_anwesend", None)
        # 0.9.32 (Form MGiSmart 1.1.31): Mindest-Akku und "nur mit Kabel". Kein Versuch wird verbraucht, unbekannt sperrt nie.
        sperre = "" if (m.get("versuche") or m.get("erfolg") or m.get("mild")) \
            else vorklima_sperre(cfg, (stand.get("fahrzeuge") or {}).get(nr) or {})
        if sperre:
            if m.get("sperre") != sperre:
                _LOG.info("Vorklimatisierung Fahrzeug %s: ausgesetzt (%s).", nr,
                          "Akku unter der Grenze" if sperre == "akku" else "Kabel steckt nicht")
            m["sperre"] = sperre
            vk[nr] = m
            return None
        m.pop("sperre", None)
    aktion, m = vorklima_schritt(m, in_min, jetzt, vorlauf, None)
    if aktion in ("senden", "abruf") and int(m.get("versuche", 0)) == 1 and not m.get("wetter"):
        m["wetter"] = 1
        aw, al = aussentemp_lesen(jetzt)
        f = (stand.get("fahrzeuge") or {}).get(nr) or {}
        fz_alter = int(jetzt - int(stand.get("ts") or 0)) if stand.get("ts") else -1
        w = vorklima_wetter(cfg, aw, al, f.get("aussentemperatur"), fz_alter)
        if w == "mild":
            m.update({"mild": 1, "versuche": 0, "letzter": 0})
            vk[nr] = m
            _LOG.info("Vorklimatisierung Fahrzeug %s: mild (%s Grad, Quelle %s) - keine Klimatisierung.",
                      nr, aw if (aw is not None and 0 <= al <= AUSSEN_LOXONE_FRISCH) else f.get("aussentemperatur"),
                      "Loxone" if (aw is not None and 0 <= al <= AUSSEN_LOXONE_FRISCH) else "Fahrzeug")
            return None
    vk[nr] = m
    if aktion == "senden":
        _LOG.info("Vorklimatisierung Fahrzeug %s: Abfahrt in %s min (Quelle %s), Versuch %s, Zieltemperatur %s Grad.",
                  nr, in_min, herkunft, m["versuche"], cfg.get("abfahrt_temp"))
        return {"aktion": "klima_start", "fahrzeug": nr, "temp": cfg.get("abfahrt_temp"), "anlass": "vorklima"}
    if aktion == "abruf":
        _LOG.info("Vorklimatisierung Fahrzeug %s: Versuch 2 ist ein Abruf (laeuft die Klimatisierung schon?).", nr)
        return {"aktion": "abruf", "anlass": "vorklima"}
    if aktion == "aufgeben":
        text = "Audi Connect: die Vorklimatisierung fuer Fahrzeug %s ist gescheitert (zwei Versuche)." % nr
        _LOG.warning(text)
        ansage_vormerken("vorklima", nr, {"text": text, "glocke": ["vorklima_%s" % m.get("kennung"), 4]})
        ansage_melden("vorklima", nr, True, cfg, {})
    return None


def vorklima_ergebnis(merker: dict, auftrag: dict, ok) -> None:
    """B1: der Merker gilt als erledigt erst nach ok 1 von befehl_ausfuehren()."""
    if auftrag.get("aktion") != "klima_start":
        return
    nr = str(auftrag.get("fahrzeug"))
    m = (merker.get("vorklima") or {}).get(nr)
    if isinstance(m, dict) and ok == 1:
        m["erfolg"] = 1


def vorklima_melden(cfg: dict, merker: dict, jetzt: float) -> None:
    """Das Thema fahrzeug<n>/vorklima bei jedem Wechsel sofort senden (nicht erst mit dem naechsten Abruf)."""
    if not cfg.get("mqtt_ein") or not cfg.get("abfahrt_ein"):
        return
    nr = str(max(1, ganz(cfg.get("abfahrt_fahrzeug"), 1)))
    w = vorklima_wert((merker.get("vorklima") or {}).get(nr), jetzt)
    alt = merker.setdefault("vorklima_gesendet", {})
    if alt.get(nr) != w:
        alt[nr] = w
        mqtt_senden({"fahrzeug%s/vorklima" % nr: w}, mqtt_praefix(cfg))


def vorklima_nach_abruf(merker: dict, cfg: dict, fahrzeuge: dict) -> None:
    """Ein Abruf, der 'Klimatisierung laeuft' zeigt, erledigt die laufende Abfahrt."""
    nr = str(max(1, ganz(cfg.get("abfahrt_fahrzeug"), 1)))
    m = (merker.get("vorklima") or {}).get(nr)
    f = fahrzeuge.get(nr) or {}
    if isinstance(m, dict) and m.get("versuche") and not m.get("erfolg") and f.get("klima_an") == 1:
        m["erfolg"] = 1
        _LOG.info("Vorklimatisierung Fahrzeug %s: der Abruf zeigt, die Klimatisierung laeuft.", nr)


# ---- G4/E7b: Abruf bei Ankunft ----
def ankunft_flanke(alt, wert, frisch: bool) -> dict:
    """Live-Flanke 0 -> 1 zaehlen (rein, wie mg_ankunft_flanke())."""
    wert = "" if wert is None else str(wert).strip()
    if not isinstance(alt, dict) or "wert" not in alt:
        return {"wert": wert, "frisch": bool(frisch), "nr": 0}
    nr = int(alt.get("nr") or 0)
    if alt.get("frisch") and frisch and str(alt.get("wert")) == "0" and wert == "1":
        nr += 1
    return {"wert": wert, "frisch": bool(frisch), "nr": nr}


def ankunft_entscheiden(flanke_nr, ausgefuehrt, letzte_abfrage, jetzt, stand_alter):
    """(aktion, neue_ausgefuehrt) mit aktion nichts | abfragen | gedrosselt | frisch (rein, wie
    mg_ankunft_entscheiden(); Alter in Sekunden). Jede Flanke genau einmal."""
    if int(flanke_nr) <= int(ausgefuehrt):
        return ("nichts", int(ausgefuehrt))
    neu = int(flanke_nr)
    if int(letzte_abfrage) > 0 and int(jetzt) >= int(letzte_abfrage) \
            and int(jetzt) - int(letzte_abfrage) < ANKUNFT_ABSTAND:
        return ("gedrosselt", neu)
    if stand_alter is not None and 0 <= int(stand_alter) <= ANKUNFT_STAND_ALT:
        return ("frisch", neu)
    return ("abfragen", neu)


def ankunft_takt(horcher, cfg: dict, merker: dict, stand: dict, jetzt: float) -> bool:
    """True, wenn wegen einer Ankunft abgefragt werden soll (Abruf ist bei Audi kontoweit)."""
    if not cfg.get("ankunft_ein"):
        return False
    a = merker.setdefault("ankunft", {})
    fl = a.setdefault("flanken", {})
    frisch = haus_frisch(horcher.haus, "anwesenheit", jetzt)
    soll = False
    for t in ankunft_themen(cfg.get("ankunft_quelle")):
        fl[t] = ankunft_flanke(fl.get(t), haus_wert(horcher.haus, "anwesenheit", t), frisch)
        stand_alter = int(jetzt - int(stand.get("ts"))) if stand.get("ts") else None
        aktion, neu = ankunft_entscheiden(fl[t]["nr"], int((a.get("ausgefuehrt") or {}).get(t, 0)),
                                          int(a.get("letzte") or 0), jetzt, stand_alter)
        if aktion != "nichts":
            a.setdefault("ausgefuehrt", {})[t] = neu
            _LOG.info("Ankunft (%s): %s.", t, {"abfragen": "Abruf", "gedrosselt": "kein Abruf - der letzte "
                      "liegt keine 30 Minuten zurueck", "frisch": "kein Abruf - der Stand ist juenger als "
                      "5 Minuten"}[aktion])
        if aktion == "abfragen":
            soll = True
    if soll:
        a["letzte"] = int(jetzt)
    return soll


# --- LADEKOSTEN-KERN G41 (wortgleich in audi.py, skoda.py, vw.py) ---
LADUNG_TAKT_S = 60          # eine Probe je Minute; die erste steht fuer 60 s
LADUNG_LUECKE_S = 120       # ein groesserer Abstand ist eine Luecke ohne Energie
LADUNG_ABDECKUNG = 0.9      # fehlt der Preis fuer mehr als 10 % der Energie: Kosten -1, nie geschaetzt


def _ladung_zahl(w):
    if w is None or isinstance(w, bool):
        return None
    try:
        return float(str(w).strip().replace(",", "."))
    except (TypeError, ValueError):
        return None


def preis_zum_zeitpunkt(vorschau, ab, raster, aktuell, frisch, t):
    """Endpreis in ct/kWh zum Zeitpunkt t (rein, wie mg_preis_zum_zeitpunkt()): vorschau[(t - ab) // raster]
    bei Raster 900/3600 und ab im Raster; sonst aktuell, aber nur bei frischer Quelle; sonst None."""
    import re
    v = vorschau.strip() if isinstance(vorschau, str) else ""
    if v and len(v) <= 4096 and re.fullmatch(r"-?\d{1,4}(\.\d{1,3})?(;-?\d{1,4}(\.\d{1,3})?)*", v):
        a, r = _ladung_zahl(ab), _ladung_zahl(raster)
        if a is not None and r is not None and int(r) in (900, 3600) and int(a) > 0 \
                and int(a) % int(r) == 0 and int(t) >= int(a):
            liste = v.split(";")
            i = (int(t) - int(a)) // int(r)
            if i < len(liste):
                return float(liste[i])
    if frisch:
        return _ladung_zahl(aktuell)
    return None


def ladung_kosten(proben, kwh_gemeldet=None):
    """Kosten einer Ladung aus Minutenproben [t, kw, preis] (rein).

    Jede Probe steht fuer die Zeit seit der vorigen (die erste fuer LADUNG_TAKT_S); ein Abstand ueber
    LADUNG_LUECKE_S ist eine Luecke. Gewicht = gemeldete Ladeleistung x Dauer; meldet keine Probe eine
    Leistung, wird nach Dauer verteilt (Renault 2.1.20, Abweichung 4b). Energie = kwh_gemeldet (Akkustand-
    Differenz x Kapazitaet), sonst die Summe der Leistungsgewichte. Abdeckung = Anteil des Gewichts mit
    Preis; unter LADUNG_ABDECKUNG Kosten und Preis -1 (nie geschaetzt).
    Rueckgabe (kwh, kosten_eur, preis_ct, abdeckung, grund)."""
    p = {}
    for x in proben or []:
        try:
            t = int(x[0])
        except (TypeError, ValueError, IndexError):
            continue
        p.setdefault(t, x)
    mit_kw = any((_ladung_zahl(x[1]) or 0) > 0 for x in p.values() if len(x) > 1)
    gesamt = mit = cent = 0.0
    vorher = None
    for t in sorted(p):
        x = p[t]
        dt = LADUNG_TAKT_S if vorher is None else t - vorher
        vorher = t
        if dt <= 0 or dt > LADUNG_LUECKE_S:
            continue
        kw = _ladung_zahl(x[1]) if len(x) > 1 else None
        if mit_kw and (kw is None or kw <= 0):
            continue
        g = (kw if mit_kw else 1.0) * dt / 3600.0
        gesamt += g
        pr = _ladung_zahl(x[2]) if len(x) > 2 else None
        if pr is not None:
            mit += g
            cent += pr * g
    kwh = _ladung_zahl(kwh_gemeldet)
    if kwh is None or kwh <= 0:
        kwh = gesamt if mit_kw else None
    if gesamt <= 0 or kwh is None or kwh <= 0:
        return (-1, -1, -1, 0, "leistung_fehlt")
    abd = mit / gesamt
    if abd < LADUNG_ABDECKUNG:
        return (round(kwh, 3), -1, -1, round(abd, 3), "preis_fehlt")
    preis = cent / mit
    return (round(kwh, 3), round(kwh * preis / 100.0, 2), round(preis, 1), round(abd, 3), "ok")


# Offene Mitschrift ueber einen Neustart retten (Zusatz VW 0.9.33, Hausherr 29.10.; danach wortgleich in
# audi.py und skoda.py zurueckzutragen). Datei je Linie, Inhalt {"fassung": 1, "t": <unix>, "offen":
# {<schluessel>: {..., "start": <unix>, "proben": [[t, kw, preis], ...]}}} - der Schluessel ist die
# Fahrzeugnummer der Linie, der Eintrag gehoert der Linie (nur start und proben prueft der Kern).
LADUNG_MITSCHRIFT_ALTER = 43200   # eine Mitschrift, deren letzte Probe aelter als 12 h ist, wird verworfen


def ladung_mitschrift_speichern(pfad, offen, jetzt) -> bool:
    """Die offenen Mitschriften atomar schreiben (Nebendatei, 0600, os.replace). False bei Fehler."""
    import json as _json
    import os as _os
    tmp = "%s.tmp.%d" % (pfad, _os.getpid())
    try:
        text = _json.dumps({"fassung": 1, "t": int(jetzt), "offen": offen}, ensure_ascii=False, sort_keys=True)
        fd = _os.open(tmp, _os.O_WRONLY | _os.O_CREAT | _os.O_TRUNC, 0o600)
        with _os.fdopen(fd, "w", encoding="utf-8") as h:
            h.write(text)
            h.flush()
            _os.fsync(h.fileno())
        _os.replace(tmp, str(pfad))
        return True
    except (OSError, TypeError, ValueError):
        try:
            _os.unlink(tmp)     # nur die eigene Nebendatei
        except OSError:
            pass
        return False


def ladung_mitschrift_laden(pfad, jetzt):
    """(offen, lage) mit lage keine | ok | teils_verworfen | beschaedigt. Verworfen wird ein Eintrag ohne
    gueltigen Beginn, mit Proben in der Zukunft (> 300 s, Uhr zurueck) oder dessen letzte Zeit aelter als
    LADUNG_MITSCHRIFT_ALTER ist; eine unlesbare Datei gilt als leer (beschaedigt - der Aufrufer meldet es)."""
    import json as _json
    import os as _os
    if not _os.path.exists(str(pfad)):
        return ({}, "keine")
    try:
        with open(str(pfad), encoding="utf-8") as h:
            d = _json.loads(h.read())
        roh = d["offen"]
        if not isinstance(roh, dict) or d.get("fassung") != 1:
            raise ValueError
    except (OSError, ValueError, KeyError, TypeError):
        return ({}, "beschaedigt")
    offen, weg = {}, 0
    for k, e in roh.items():
        try:
            start = int(e["start"])
            proben = [p for p in e.get("proben") or [] if isinstance(p, list) and len(p) >= 3]
            zuletzt = max([start] + [int(p[0]) for p in proben])
        except (TypeError, ValueError, KeyError, AttributeError):
            weg += 1
            continue
        if start <= 0 or zuletzt > int(jetzt) + 300 or int(jetzt) - zuletzt > LADUNG_MITSCHRIFT_ALTER:
            weg += 1
            continue
        e = dict(e)
        e["proben"] = proben[-2000:]
        offen[str(k)] = e
    return (offen, "teils_verworfen" if weg else "ok")
# --- ENDE LADEKOSTEN-KERN ---


# ---- G6-Zusatz (Ruecktragen aus VolkswagenID 0.9.33, 29.10.2026): die offene Mitschrift steht in einer eigenen
# Datei und uebersteht einen Neustart des Dienstes. Bis dahin hing sie an merker["fz<n>"]["l_proben"] und wurde nur
# zusammen mit dem Merker geschrieben. Aufrufe: ladung_mitschrift_holen() beim Dienststart, ladung_beginnen() beim
# Ladebeginn, ladung_probe() je Minute, ladung_abschliessen()/ladung_mitschrift_entfernen() beim Ladeende
# (abgeleitetes_ergaenzen()). Schreiben und Lesen macht der Kern (ladung_mitschrift_speichern/_laden).
DATEI_MITSCHRIFT = PDATA / "ladung_mitschrift.json"   # offene Mitschrift - uebersteht einen Neustart
_MITSCHRIFT: dict = {}           # Fahrzeugnummer (Text) -> {"start", "haus", "proben": [[t, kW, Preis], ...]}


def ladung_mitschrift_sichern(jetzt: float) -> None:
    """Die offenen Mitschriften in DATEI_MITSCHRIFT (Kern: atomar, 0600)."""
    if not ladung_mitschrift_speichern(DATEI_MITSCHRIFT, _MITSCHRIFT, jetzt):
        melde_gebremst("mitschrift_schreiben", "Ladekosten: die offene Mitschrift liess sich nicht speichern - "
                       "ein Neustart waehrend der Ladung verliert sie.", 3600)


def ladung_mitschrift_holen(jetzt: float) -> None:
    """Beim Dienststart: offene Mitschriften zurueckholen (Kern); beschaedigt oder zu alt -> verworfen, gemeldet."""
    offen, lage = ladung_mitschrift_laden(DATEI_MITSCHRIFT, jetzt)
    _MITSCHRIFT.clear()
    _MITSCHRIFT.update(offen)
    if lage == "beschaedigt":
        melde_gebremst("mitschrift_kaputt", "Ladekosten: die gespeicherte Mitschrift ist beschaedigt und wird "
                       "verworfen - eine laufende Ladung bekommt keine Kosten (-1).", 3600)
    elif lage == "teils_verworfen":
        _LOG.info("Ladekosten: eine gespeicherte Mitschrift war aelter als 12 h oder ungueltig und wurde verworfen.")
    elif offen:
        _LOG.info("Ladekosten: %d offene Mitschrift(en) nach dem Neustart uebernommen.", len(offen))


def ladung_beginnen(nummer, haus, jetzt: float) -> None:
    """Beim Ladebeginn: Mitschrift anlegen und speichern. haus 1 zu Hause, 0 unterwegs, -1 ohne Heimzone, -2 aus."""
    _MITSCHRIFT[str(nummer)] = {"start": int(jetzt), "haus": haus, "proben": []}
    ladung_mitschrift_sichern(jetzt)


def ladung_abschliessen(nummer, lh, kwh, jetzt: float) -> tuple:
    """Beim Ladeende: Eintrag entnehmen, Datei speichern, rechnen. (kosten, preis, grund); -1 ohne Aussage,
    nie geschaetzt. Fehlt die Mitschrift einer Ladung zu Hause (Update mitten in der Ladung, beschaedigte
    Datei), bleibt es bei -1 mit Grund mitschrift_fehlt."""
    offen = _MITSCHRIFT.pop(str(nummer), None)
    if offen is not None:
        ladung_mitschrift_sichern(jetzt)
    if lh != 1:
        return (-1, -1, {0: "unterwegs", -1: "heimzone_fehlt"}.get(lh, "aus"))
    if offen is None:
        return (-1, -1, "mitschrift_fehlt")
    _k, kosten, preis, _abd, grund = ladung_kosten(offen.get("proben") or [], kwh)
    return (kosten, preis, grund)


def ladung_mitschrift_entfernen(nummer, jetzt: float) -> None:
    """Ladeende ohne Rechnung (Anfangswerte fehlten): einen noch offenen Eintrag verwerfen und speichern."""
    if _MITSCHRIFT.pop(str(nummer), None) is not None:
        ladung_mitschrift_sichern(jetzt)


def ladung_probe(horcher, cfg: dict, merker: dict, stand: dict, jetzt: float) -> None:
    """Je Minute einer Ladung zu Hause eine Probe [t, kW, Preis] in die offene Mitschrift (und in die Datei).
    Audi meldet die Leistung nur je Abruf - jede Probe traegt die zuletzt gemeldete. merker bleibt fuer die
    Aufrufstelle im Wartetakt in der Liste; die Mitschrift haengt seit dem Ruecktragen nicht mehr daran."""
    if not cfg.get("haus_strompreis_ein") or not _MITSCHRIFT:
        return
    h = horcher.haus
    frisch = haus_frisch(h, "strompreis", jetzt)
    fz = {str(k): v for k, v in (stand.get("fahrzeuge") or {}).items()}
    neu = False
    for nr, offen in _MITSCHRIFT.items():
        if not isinstance(offen, dict) or offen.get("haus") != 1:
            continue
        l = offen.setdefault("proben", [])
        if l and int(jetzt) - int(l[-1][0]) < LADUNG_TAKT_S - 5:
            continue
        preis = preis_zum_zeitpunkt(haus_wert(h, "strompreis", "haus/strompreis/vorschau"),
                                    haus_wert(h, "strompreis", "haus/strompreis/ab"),
                                    haus_wert(h, "strompreis", "haus/strompreis/raster"),
                                    haus_wert(h, "strompreis", "haus/strompreis/aktuell"), frisch, jetzt)
        l.append([int(jetzt), (fz.get(nr) or {}).get("ladeleistung_kw"), preis])
        del l[:-2000]
        neu = True
    if neu:
        ladung_mitschrift_sichern(jetzt)


# ---- G8: Meldungen an SignalBot (E9, wie Renault X4) ----
def signal_nutzlast(text: str, dringend: int = 0) -> str:
    """JSON {"text", "dringend"} fuer signalbot/befehl/plugin/<ordner> (rein), hoechstens 4000 Byte."""
    t = str(text or "").replace("\r", " ")
    while True:
        s = json.dumps({"text": t, "dringend": 1 if dringend else 0}, ensure_ascii=False)
        if len(s.encode("utf-8")) <= 4000 or len(t) <= 1:
            return s
        t = t[:max(1, len(t) - max(1, len(s.encode("utf-8")) - 4000) - 2)] + "…"


def signal_thema(praefix, ordner) -> str:
    """'<praefix>/befehl/plugin/<ordner>' oder '' (ungueltig)."""
    import re
    p, o = str(praefix or ""), str(ordner or "")
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,40}", p) or not re.fullmatch(r"[a-z0-9_]{1,40}", o):
        return ""
    return "%s/befehl/plugin/%s" % (p, o)


def broker_senden(thema: str, nutzlast: str) -> bool:
    """Kurze Sitzung direkt am Broker (Regeln/07 Nr. 15 Technik), qos 0, NIE retained."""
    if _BROKER_SENDEN is not None:
        return bool(_BROKER_SENDEN(thema, nutzlast))
    try:
        import paho.mqtt.publish as pub
    except ImportError:
        melde_gebremst("signal_paho", "SignalBot-Meldung nicht gesendet: paho-mqtt fehlt.", 86400)
        return False
    b = mqtt_broker()
    auth = {"username": b["benutzer"], "password": b["passwort"]} if b["benutzer"] else None
    try:
        pub.single(thema, nutzlast, qos=0, retain=False, hostname=b["host"], port=b["port"], auth=auth,
                   client_id="audiconnect-signal-%d" % os.getpid())
        return True
    except Exception as err:  # noqa: BLE001
        melde_gebremst("signal_senden", "SignalBot-Meldung nicht gesendet: %s" % type(err).__name__, 3600)
        return False


SIGNAL_TEXTE = {
    "laden_fertig": "%s: Die Ladung ist beendet.",
    "laden_abbruch": "%s: Die Ladung wurde unter der Ladegrenze oder mit einer Stoerung beendet.",
    "offen": "%s steht offen oder unverriegelt.",
    "ausfall": "Audi Connect: seit drei Abrufen keine Daten mehr.",
}


def signal_an(anlass: str, cfg: dict) -> bool:
    return bool(cfg.get("signal_ein")) and str(cfg.get("signal_" + anlass)).strip() == "1"


def signal_senden(cfg: dict, anlass: str, nr, text: str, seit: int = 0):
    """Ein Ereignis an SignalBot (ab Werk aus, je Ereignis abwaehlbar). Seit 0.9.52 (Entscheidung des Hausherrn 24.11.2026,
    F1 "Abloesen") ueber das gemeinsame Modul meldung.php in der Bruecke au_ansage.php: Thema haus/meldung/<ordner>,
    Sperre 60 min je Anlass und Fahrzeug, Bremse 10 je Stunde, Quittung - alles im Modul.
    Rueckgabe: angenommen oder nicht, None ohne Antwort der Bruecke."""
    if not signal_an(anlass, cfg):
        return False
    auftrag = {"meldung": str(text or ""), "anlass": anlass, "nr": ganz(nr, 0)}
    if seit:
        auftrag["seit"] = seit
    try:
        e = subprocess.run(["php", str(SKRIPT_ANSAGE), PNAME],
                           input=json.dumps(auftrag, ensure_ascii=False).encode("utf-8"),
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=ANSAGE_FRIST_S, check=False)
    except (OSError, subprocess.SubprocessError) as err:
        melde_gebremst("signal_ruf", "SignalBot-Meldung %s (Fahrzeug %s): die Bruecke au_ansage.php war nicht aufrufbar (%s)."
                       % (anlass, nr, type(err).__name__), 3600)
        return None
    zeilen = e.stdout.decode("ascii", "replace").strip().splitlines()
    roh = zeilen[-1] if zeilen else ""
    _LOG.info("SignalBot-Meldung %s (Fahrzeug %s): rc=%d %s", anlass, nr, e.returncode,
              "".join(c if (c.isascii() and c.isalnum()) or c in "_.:,|/-=; " else " " for c in roh)[:120])
    return "LAGE=angenommen" in roh if e.returncode in (0, 2) else None


# ---- G8-Zusatz (Ruecktragen aus VolkswagenID 0.9.33): Testmeldung an SignalBot (Reiter Einstellungen,
# audi.py --signal-test). signal_test_thema(), signal_test_auswerten() und signal_test() wie VW; brauchen nur
# config(), broker_anmeldung() bzw. die Nahtstelle _SIGNAL_TEST_SITZUNG.
SIGNAL_TEST_TEXT = "Testmeldung von Audi Connect (LoxBerry): der Meldeweg an SignalBot funktioniert."
SIGNAL_TEST_WARTEN = 5           # Sekunden, die --signal-test auf die Quittung der SignalBot-Bruecke wartet
_SIGNAL_TEST_SITZUNG = None      # Nahtstelle fuer Proben: Funktion (thema, text, warten) -> Quittungstext oder None


# ---------------------------------------------------------------------------
# Sammelthemen haus/fahrzeug/<name>/... (0.9.32; Regeln/07, Vorbild MGiSmart 1.1.31)
#
# soc, reichweite_km, kabel, laedt, zuhause: retained, ohne Aussage "-" (nie 0, nie leer; Entscheidung Nr. 5).
# zaehler: 0...999 je Minute, NIE retained. Eine kurze Sitzung direkt am Broker mit qos 1, nicht ueber den
# UDP-Eingang (Regeln/07 "Technik"); unabhaengig vom Haken mqtt_ein und vom eigenen Praefix. Zustaende bei einer
# Aenderung und alle 30 Minuten voll, der Zaehler aus dem Wartetakt, also auch zwischen zwei Abrufen.
# Kein Standort, keine VIN. Ein Stand, der aelter als HAUS_FZ_ALT_S ist, ist keine Aussage mehr: "-".
# Abraeumen mit Nachlesen: Haken aus, geaenderter Name, Fahrzeug nicht mehr im Konto, Deinstallation.
# ---------------------------------------------------------------------------
DATEI_HAUS_FZ = PDATA / "haus_fahrzeug.json"
DATEI_KABEL = PDATA / "kabel.json"
HAUS_FZ_FELDER = ("soc", "reichweite_km", "kabel", "laedt", "zuhause")
HAUS_FZ_TAKT_S = 55            # der Wartetakt ruft alle 10 s; so entsteht ein Minutentakt
HAUS_FZ_VOLL_S = 1800
HAUS_FZ_ALT_S = 21600          # 6 h ohne gelungenen Abruf: keine Aussage mehr
KABEL_FRISCH_S = 43200         # die Warnung braucht einen Fahrzeugstand bis 12 h (wie MGiSmart)
DATEI_HAUS_FZ_FREMD = PDATA / "haus_fahrzeug_fremd.json"
HAUS_FZ_LAUSCH_S = 62          # so lange hoert die Pruefung auf fremde Zaehler: jede Linie sendet ihn einmal je Minute
HAUS_FZ_LAUSCH_ABSTAND_S = 3600
_HAUS_FZ_SITZUNG = None        # Nahtstelle fuer Proben: Funktion (nachrichten, lesen, warten, gesehen) -> (ok, behalten)
_HAUS_FZ = {"zaehler": -1, "letzt": 0.0, "lausch": 0.0, "eigene": {}}


def haus_fz_name(name, nr) -> str:
    """<name> nach der gemeinsamen Namensregel (Regeln/07 Nr. 15, Entscheidung des Hausherrn 22.11.2026), wie
    ew_haus_name() (Ecowitt-Weiche), hausName() (Zigbee2MqttNG) und klima_name() (BLE-Scanner NG): klein, ae/oe/ue/ss,
    jede Folge anderer Zeichen ausser a-z, 0-9, _ und - wird ein _, _ am Rand faellt weg, hoechstens 40 Zeichen
    (danach rechts kein _);
    reserviert: zaehler, anbieter. Sonst au<n>. Rein. Bis 0.9.49: haus_fz_name_alt()."""
    s = str(name or "")
    for a, b in (("\u00c4", "ae"), ("\u00d6", "oe"), ("\u00dc", "ue"), ("\u00e4", "ae"), ("\u00f6", "oe"),
                 ("\u00fc", "ue"), ("\u00df", "ss")):
        s = s.replace(a, b)
    s = re.sub(r"[^a-z0-9_-]+", "_", s.lower()).strip("_")[:40].rstrip("_")
    if s == "" or s in ("zaehler", "anbieter"):
        return "au%s" % nr
    return s


def haus_fz_name_alt(name, nr) -> str:
    """Der <name> nach der Regel bis 0.9.49 (jedes Zeichen einzeln zu _, am Rand nichts entfernt) - nur fuer
    haus_fz_altstaemme(), um nach dem Update die Themen unter dem alten Namen einmal abzuraeumen. Rein."""
    s = str(name or "")
    for a, b in (("\u00c4", "ae"), ("\u00d6", "oe"), ("\u00dc", "ue"), ("\u00e4", "ae"), ("\u00f6", "oe"),
                 ("\u00fc", "ue"), ("\u00df", "ss")):
        s = s.replace(a, b)
    s = "".join(c if ("a" <= c <= "z" or "0" <= c <= "9" or c in "_-") else "_" for c in s.lower())[:40]
    if s.strip("_") == "" or s in ("zaehler", "anbieter"):
        return "au%s" % nr
    return s


def haus_fz_altstaemme(fahrzeuge: dict, alt: dict, aktuell: list, fremd) -> list:
    """22.11.2026 (gemeinsame Namensregel): die Staemme, unter denen dieses Plugin bis 0.9.49 ein Fahrzeug gemeldet
    haben kann, das noch keinen Merkereintrag hat (der Merker liegt im Datenordner und faellt beim Update weg) -
    nur, wenn der alte Name anders lautet, kein aktueller Stamm und nicht fremd ist. Rein."""
    namen: dict = {}
    for nr in sorted(fahrzeuge, key=lambda n: ganz(n, 0)):
        f = fahrzeuge.get(nr) if isinstance(fahrzeuge.get(nr), dict) else {}
        n = haus_fz_name_alt(f.get("name") or f.get("modell"), nr)
        namen[str(nr)] = "%s_%s" % (n[:36], nr) if n in namen.values() else n
    aus: list = []
    for nr, n in namen.items():
        s = "haus/fahrzeug/" + n
        if nr not in (alt or {}) and s not in aktuell and s not in fremd and s not in aus:
            aus.append(s)
    return aus


def haus_fz_namen(fahrzeuge: dict) -> dict:
    """Nummer -> <name>, je Fahrzeug eindeutig (ein doppelter Name bekommt _<n>). Rein."""
    aus: dict = {}
    for nr in sorted(fahrzeuge, key=lambda n: ganz(n, 0)):
        f = fahrzeuge.get(nr) if isinstance(fahrzeuge.get(nr), dict) else {}
        n = haus_fz_name(f.get("name") or f.get("modell"), nr)
        aus[str(nr)] = "%s_%s" % (n[:36].rstrip("_"), nr) if n in aus.values() else n
    return aus


def haus_fz_zahl(w) -> str:
    """Zahl >= 0 mit hoechstens einer Nachkommastelle, sonst "-". Rein."""
    if isinstance(w, bool):
        return "-"
    try:
        v = float(w)
    except (TypeError, ValueError):
        return "-"
    if v != v or v < 0 or v == float("inf"):
        return "-"
    return ("%.1f" % v).rstrip("0").rstrip(".")


def haus_fz_ja(w) -> str:
    """Nur 1 oder 0 ist eine Aussage. Rein."""
    return str(int(w)) if isinstance(w, (int, float)) and w in (0, 1) else "-"


def haus_fz_alter(f: dict, stand: dict, jetzt: float):
    """Sekunden seit dem letzten gelungenen Abruf dieses Fahrzeugs, None = unbekannt. Rein."""
    ts = ganz(f.get("ts"), 0) or ganz((stand or {}).get("ts"), 0)
    return None if ts <= 0 else jetzt - ts


def haus_fz_werte(f: dict, stand: dict, jetzt: float) -> dict:
    """Die retained Zustaende eines Fahrzeugs. Ein zu alter oder unbekannter Stand ist ohne Aussage. Rein."""
    alter = haus_fz_alter(f, stand, jetzt)
    if alter is None or alter > HAUS_FZ_ALT_S:
        return {n: "-" for n in HAUS_FZ_FELDER}
    soc = haus_fz_zahl(f.get("soc"))
    if soc != "-" and float(soc) > 100:
        soc = "-"
    return {"soc": soc, "reichweite_km": haus_fz_zahl(f.get("reichweite_km")),
            "kabel": haus_fz_ja(f.get("kabel_verbunden")), "laedt": haus_fz_ja(f.get("laedt")),
            "zuhause": haus_fz_ja(f.get("zuhause"))}


def haus_fz_sitzung(nachrichten: list, lesen=None, warten: float = 0.0, gesehen=None) -> tuple:
    """Eine kurze Sitzung am Broker (Anmeldung aus general.json, nie in einer Befehlszeile).
    nachrichten: [(thema, nutzlast, retain)], qos 1, gewartet wird auf die Bestaetigung (hoechstens 8 s).
    lesen: Themen, deren retained Werte danach gefragt werden. gesehen: Liste, die die fluechtigen Nachrichten dieser
    Themen aufnimmt (thema, wert). Rueckgabe (ok, {thema: wert})."""
    if _HAUS_FZ_SITZUNG is not None:
        return _HAUS_FZ_SITZUNG(nachrichten, lesen, warten, gesehen)
    try:
        import threading  # noqa: PLC0415
        import paho.mqtt.client as mqtt  # noqa: PLC0415
    except ImportError:
        melde_gebremst("haus_fz_paho", "haus/fahrzeug nicht gesendet: paho-mqtt fehlt.", 86400)
        return (False, {})
    b = broker_anmeldung()
    # Jede Sitzung ihre eigene Kennung: die Pruefung auf fremde Zaehler laeuft neben dem Minutentakt, und eine doppelte Kennung wirft der Broker hinaus.
    kennung = "audiconnect-hausfz-%d-%d" % (os.getpid(), int(time.time() * 1000) % 1000000)
    try:
        k = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=kennung)     # paho 2.x
    except (AttributeError, TypeError):
        k = mqtt.Client(client_id=kennung)                                       # paho 1.x
    if b["auth"]:
        k.username_pw_set(b["auth"]["username"], b["auth"]["password"])
    da, abo = threading.Event(), threading.Event()
    antwort: dict = {"rc": None}
    behalten: dict = {}

    def bei_verbindung(_k, _u, _f, rc, *_r):
        antwort["rc"] = getattr(rc, "value", rc)
        da.set()

    def bei_nachricht(_k, _u, n):
        if getattr(n, "retain", False):
            if n.payload:
                behalten[n.topic] = n.payload.decode("utf-8", "replace")
        elif gesehen is not None:
            gesehen.append((n.topic, n.payload.decode("utf-8", "replace")))

    def bei_abo(*_a):
        abo.set()

    k.on_connect, k.on_message, k.on_subscribe = bei_verbindung, bei_nachricht, bei_abo
    laeuft = False
    try:
        k.connect(b["host"], b["port"], 30)
        k.loop_start()
        laeuft = True
        if not da.wait(5) or antwort["rc"] != 0:
            raise ConnectionError("Broker antwortet nicht oder weist ab")
        marken = [k.publish(t, w if w != "" else None, qos=1, retain=bool(r)) for t, w, r in nachrichten]
        ende = time.time() + 8
        for m in marken:
            while not m.is_published():
                if time.time() > ende:
                    raise TimeoutError("keine Bestaetigung")
                time.sleep(0.02)
        if lesen:
            k.subscribe([(t, 0) for t in lesen])
            abo.wait(3)
            time.sleep(max(0.0, warten))
        return (True, behalten)
    except Exception as err:  # noqa: BLE001
        melde_gebremst("haus_fz_senden", "haus/fahrzeug: Sitzung am Broker gescheitert (%s)." % type(err).__name__, 3600)
        return (False, {})
    finally:
        try:
            k.disconnect()
            if laeuft:
                k.loop_stop()
        except Exception:  # noqa: BLE001
            pass


def haus_fz_staemme(merker: dict) -> list:
    """Die Staemme aus dem Merker, nur unterhalb von haus/fahrzeug/. Rein."""
    aus: list = []
    fz = merker.get("fahrzeuge") if isinstance(merker, dict) else None
    for e in (fz.values() if isinstance(fz, dict) else ()):
        s = e.get("stamm") if isinstance(e, dict) else None
        if isinstance(s, str) and s.startswith("haus/fahrzeug/") and s not in aus:
            aus.append(s)
    return aus


def haus_fz_abraeumen(staemme: list, warten: float = 3.0) -> tuple:
    """Die retained Themen dieser Staemme loeschen und nachlesen. Rueckgabe (rc, Zahl, Rest): 0 bestaetigt, 1 Rest, 2 Broker."""
    themen = [s + "/" + n for s in staemme for n in HAUS_FZ_FELDER]
    if not themen:
        return (0, 0, [])
    ok, _b = haus_fz_sitzung([(t, "", True) for t in themen])
    if not ok:
        return (2, len(themen), themen)
    ok, b = haus_fz_sitzung([], themen, warten)
    if not ok:
        return (2, len(themen), themen)
    rest = sorted(t for t in b if t in themen)
    return (1 if rest else 0, len(themen), rest)


def haus_fz_fremde(staemme: list, warten: float, eigene=None) -> tuple:
    """Hoert warten Sekunden auf <stamm>/zaehler. Ein Wert, den diese Linie nicht gesendet hat, ist ein fremder Zaehler: Unter
    diesem Stamm sendet noch eine andere Linie. Rueckgabe (ok, Liste der Staemme mit fremdem Zaehler)."""
    gesehen: list = []
    ok, _b = haus_fz_sitzung([], [s + "/zaehler" for s in staemme], warten, gesehen)
    if not ok:
        return (False, [])
    eigene = eigene or {}
    aus: list = []
    for t, w in gesehen:
        s = t.rsplit("/", 1)[0]
        if s in staemme and s not in aus and w not in eigene.get(s, ()):
            aus.append(s)
    return (True, aus)


def haus_fz_fremd_lesen() -> dict:
    """Die zuletzt gefundenen Staemme mit fremdem Zaehler: {stamm: Zeit}."""
    d = json_lesen(DATEI_HAUS_FZ_FREMD)
    return {k: v for k, v in d.items() if isinstance(k, str) and k.startswith("haus/fahrzeug/")}


def haus_fz_lausch_lauf(staemme: list) -> None:
    """Einmal je Stunde neben dem Minutentakt. Das Ergebnis liest der Reiter Test; ein sauberer Lauf nimmt den Vermerk zurueck."""
    ok, fremd = haus_fz_fremde(staemme, HAUS_FZ_LAUSCH_S, _HAUS_FZ["eigene"])
    if not ok:
        return
    alt = haus_fz_fremd_lesen()
    neu = {s: int(time.time()) for s in fremd}
    if neu or alt:
        json_schreiben(DATEI_HAUS_FZ_FREMD, neu, 0o600)
    for s in fremd:
        if s not in alt:
            _LOG.warning("%s: hier sendet auch eine andere Linie (fremder Zaehler). Bitte einem Fahrzeug einen anderen Namen geben.", s)


def haus_fz_leeren(warten: float = 3.0, lausch=None) -> int:
    """Deinstallation: die Staemme aus dem Merker und aus dem letzten Stand. Der eigene Dienst ist angehalten: Laeuft unter einem
    Stamm noch ein Zaehler, gehoert er einer anderen Linie, und ihre Themen bleiben stehen. Ausgabe im Format des Installers."""
    staemme = haus_fz_staemme(json_lesen(DATEI_HAUS_FZ))
    fz = json_lesen(DATEI_LOXONE).get("fahrzeuge")
    if isinstance(fz, dict):
        for n in haus_fz_namen(fz).values():
            if "haus/fahrzeug/" + n not in staemme:
                staemme.append("haus/fahrzeug/" + n)
    if not staemme:
        print("<INFO> MQTT: kein Fahrzeug bekannt - unter haus/fahrzeug ist nichts abzuraeumen.")
        return 0
    ok, behalten = haus_fz_sitzung([], [s + "/" + n for s in staemme for n in HAUS_FZ_FELDER], warten)
    if not ok:
        print("<WARNING> MQTT: der Broker war nicht zu erreichen - unter haus/fahrzeug kann noch etwas stehen.")
        return 1
    staemme = [s for s in staemme if any(t.startswith(s + "/") for t in behalten)]
    if not staemme:
        print("<INFO> MQTT: unter haus/fahrzeug steht nichts von diesem Plugin - nachgemessen.")
        return 0
    ok, fremd = haus_fz_fremde(staemme, HAUS_FZ_LAUSCH_S if lausch is None else lausch)
    for s in fremd:
        print("<WARNING> MQTT: unter %s/ sendet noch eine andere Linie (fremder Zaehler) - diese Themen bleiben stehen." % s)
    staemme = [s for s in staemme if s not in fremd]
    if not staemme:
        return 0
    rc, n, rest = haus_fz_abraeumen(staemme, warten)
    if rc == 0:
        print("<OK> MQTT: %d Themen unter haus/fahrzeug geleert (vom Broker bestaetigt)." % n)
        return 0
    if rc == 1:
        print("<WARNING> MQTT: %d Themen unter haus/fahrzeug stehen weiter im Broker." % len(rest))
        return 1
    print("<WARNING> MQTT: der Broker war nicht zu erreichen - unter haus/fahrzeug kann noch etwas stehen.")
    return 1


def haus_fz_takt(cfg: dict, stand: dict, jetzt: float) -> int:
    """Je Minute: Zustaende bei einer Aenderung und alle 30 min voll, der Zaehler immer. Rueckgabe 1 = gesendet."""
    merker = json_lesen(DATEI_HAUS_FZ)
    fremd = haus_fz_fremd_lesen()
    if not cfg.get("haus_fahrzeug_ein"):
        if DATEI_HAUS_FZ.exists():
            # Ein Stamm mit fremdem Zaehler gehoert auch einer anderen Linie: Er bleibt stehen.
            rc, n, _rest = haus_fz_abraeumen([s for s in haus_fz_staemme(merker) if s not in fremd], 1.5)
            if rc == 0:
                _LOG.info("haus/fahrzeug: Haken aus, %d Themen abgeraeumt.", n)
                try:
                    DATEI_HAUS_FZ.unlink()
                except OSError:
                    pass
            else:
                melde_gebremst("haus_fz_aus", "haus/fahrzeug: Haken aus, das Abraeumen gelang noch nicht.", 3600)
        return 0
    fahrzeuge = (stand or {}).get("fahrzeuge") or {}
    if not fahrzeuge:
        return 0                     # kein Fahrzeug: der Zaehler schweigt, das ist die Aussage
    namen = haus_fz_namen(fahrzeuge)
    alt = merker.get("fahrzeuge") if isinstance(merker.get("fahrzeuge"), dict) else {}
    aktuell = ["haus/fahrzeug/" + n for n in namen.values()]
    weg = [s for s in haus_fz_staemme(merker) if s not in aktuell and s not in fremd]
    # 22.11.2026 (gemeinsame Namensregel): ohne Merkereintrag einmal die Themen unter dem Namen bis 0.9.49 leeren.
    weg += [s for s in haus_fz_altstaemme(fahrzeuge, alt, aktuell, fremd) if s not in weg]
    nachrichten = [(s + "/" + n, "", True) for s in weg for n in HAUS_FZ_FELDER]
    _HAUS_FZ["zaehler"] = (_HAUS_FZ["zaehler"] + 1) % 1000
    neu: dict = {}
    for nr, name in namen.items():
        stamm = "haus/fahrzeug/" + name
        e = alt.get(nr) if isinstance(alt.get(nr), dict) else {}
        werte = haus_fz_werte(fahrzeuge.get(nr) or fahrzeuge.get(int(nr)) or {}, stand, jetzt)
        vorher = e.get("werte") if isinstance(e.get("werte"), dict) else None
        voll = e.get("stamm") != stamm or vorher is None or jetzt - ganz(e.get("zeit"), 0) > HAUS_FZ_VOLL_S
        for n, w in werte.items():
            if voll or str(vorher.get(n)) != w:
                nachrichten.append((stamm + "/" + n, w, True))
        nachrichten.append((stamm + "/zaehler", str(_HAUS_FZ["zaehler"]), False))
        _HAUS_FZ["eigene"][stamm] = (_HAUS_FZ["eigene"].get(stamm, []) + [str(_HAUS_FZ["zaehler"])])[-5:]
        neu[nr] = {"stamm": stamm, "zeit": int(jetzt) if voll else ganz(e.get("zeit"), 0), "werte": werte}
    ok, _b = haus_fz_sitzung(nachrichten)
    if not ok:
        return 0                     # nichts gemerkt: der naechste Lauf sendet es noch einmal
    if neu != alt:
        json_schreiben(DATEI_HAUS_FZ, {"fahrzeuge": neu}, 0o600)
    return 1


def kabel_regeln(cfg: dict) -> tuple:
    """Die Nachtruhe aus den Regeln des Stamms (Block ansage_regeln der Konfiguration): (an, von, bis). Fehlt er oder ist er verbogen: 22 bis 7 Uhr."""
    r = cfg.get("ansage_regeln")
    if isinstance(r, dict):
        v, b = str(r.get("von") or ""), str(r.get("bis") or "")
        if len(v) == 5 and len(b) == 5 and v[2] == ":" and b[2] == ":":
            return (bool(r.get("nachtruhe")), v, b)
    return (True, "22:00", "07:00")


def kabel_nacht(cfg: dict, hm: str) -> bool:
    """Wie ansage_nachtruhe() im Stamm."""
    an, v, b = kabel_regeln(cfg)
    if not an:
        return False
    return (v <= hm < b) if v < b else (hm >= v or hm < b)


def kabel_regeln_heute():
    """0.9.51 (Entscheidung des Hausherrn 22.11.2026, Sprachmodul 1.5.0): die Nachtruhe fuer heute aus der Bruecke au_ansage.php
    (Frage regeln_heute; an Nicht-Schultagen mit dem spaeteren Ende) - der gemeinsame Weg ueber das Sprachmodul, kein
    Nachbau hier. Rueckgabe (an, von, bis, nacht) oder None (dann gelten die Regeln, wie sie sind)."""
    try:
        e = subprocess.run(["php", str(SKRIPT_ANSAGE), PNAME], input=b'{"frage": "regeln_heute"}',
                           stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=ANSAGE_FRIST_S, check=False)
    except (OSError, subprocess.SubprocessError) as err:
        melde_gebremst("kabel_regeln", "Kabel vergessen: die Bruecke au_ansage.php war nicht aufrufbar (%s)." % type(err).__name__, 3600)
        return None
    for z in e.stdout.decode("ascii", "replace").splitlines():
        if z.startswith("REGELN;"):
            f = dict(t.split("=", 1) for t in z.strip().split(";")[1:] if "=" in t)
            v, b = f.get("VON", ""), f.get("BIS", "")
            if f.get("AN") in ("0", "1") and f.get("NACHT") in ("0", "1") and len(v) == 5 and v[2] == ":" and len(b) == 5 and b[2] == ":":
                return (f["AN"] == "1", v, b, f["NACHT"] == "1")
    return None


def kabel_entscheiden(f: dict, m: dict, cfg: dict, abfahrt_in, jetzt: float, alter, heute=None) -> tuple:
    """Die Warnung "Kabel vergessen" (Form mg_kabel_entscheiden()): zu Hause, Kabel nicht gesteckt, Akku unter der
    Schwelle, Stand bis 12 h; abends (ab kabel_uhr), am Morgen nach der Nachtruhe oder wenn die Abfahrt naht.
    Unbekannt heisst nie warnen. Hoechstens einmal je Standzeit und Tag. In der Nachtruhe wird nichts verbraucht.
    Rein bis auf die Uhr im Argument. Rueckgabe (faellig, neuer Merker)."""
    m = dict(m or {})
    zu, ka = f.get("zuhause"), f.get("kabel_verbunden")
    if zu == 0 or ka == 1 or _ansage_in_fahrt(f):
        m["seit"], m["gesagt"] = 0, 0
        return (False, m)
    if zu != 1 or ka != 0:
        return (False, m)
    if not m.get("seit"):
        m["seit"] = int(jetzt)
    soc = haus_fz_zahl(f.get("soc"))
    if soc == "-" or float(soc) >= float(ganz(cfg.get("kabel_soc"), 30)) or alter is None or alter > KABEL_FRISCH_S:
        return (False, m)
    z = time.localtime(jetzt)
    hm, tag = time.strftime("%H:%M", z), time.strftime("%Y%m%d", z)
    if m.get("gesagt") or kabel_nacht(cfg, hm) or str(m.get("tag")) == tag:
        return (False, m)
    an, _v, bis = kabel_regeln(cfg)
    # 0.9.51: an Nicht-Schultagen endet die Nachtruhe spaeter. Am Vormittag fragt der Takt die Bruecke nach den Regeln
    # fuer heute (heute(), hoechstens einmal je Takt); ohne Antwort gelten die Regeln, wie sie sind.
    r = heute() if (heute is not None and an and hm < "12:00") else None
    if r is not None:
        if r[3]:
            return (False, m)        # Nachtruhe nach den Regeln fuer heute: nichts verbraucht
        bis = r[2]
    uhr = str(cfg.get("kabel_uhr") or "")
    if len(uhr) != 5 or uhr[2] != ":":
        uhr = "20:00"
    abends = hm >= uhr
    morgen = an and hm < "12:00" and int(m["seit"]) < time.mktime(time.strptime(tag + " " + bis, "%Y%m%d %H:%M"))
    grenze = ganz(cfg.get("kabel_abfahrt_min"), 0)
    abfahrt = grenze > 0 and abfahrt_in is not None and 1 <= int(abfahrt_in) <= grenze
    if not abends and not morgen and not abfahrt:
        return (False, m)
    m["gesagt"], m["tag"] = 1, tag
    return (True, m)


def kabel_takt(horcher, cfg: dict, stand: dict, jetzt: float) -> list:
    """Je Minute je Fahrzeug die Warnung pruefen. Ohne Haken ruht sie, und die Standzeit beginnt
    danach neu. Rueckgabe: die gewarnten Nummern."""
    alt = merker_json(DATEI_KABEL)
    if not ansage_an("kabel_vergessen", cfg) and not signal_an("kabel", cfg) \
            and not (cfg.get("ansage_kabel_vergessen") and cfg.get("melden_ein")):
        neu = {nr: dict(m, seit=0, gesagt=0) for nr, m in alt.items() if isinstance(m, dict)}
        if neu != alt:
            merker_json_schreiben(DATEI_KABEL, neu)
        return []
    fahrzeuge = (stand or {}).get("fahrzeuge") or {}
    neu = dict(alt)
    in_min = None
    if ganz(cfg.get("kabel_abfahrt_min"), 0) > 0 and cfg.get("abfahrt_ein") and horcher is not None:
        in_min, _h = vorklima_minuten(horcher, cfg, jetzt)
    gewarnt = []
    merk: dict = {}
    # Was nicht hinausging, alle fuenf Minuten noch einmal, in der Nachtruhe nicht.
    nachsehen = not 0 <= jetzt - _ANSAGE_DIENST.get("kabel", 0) < 300 and not kabel_nacht(cfg, time.strftime("%H:%M", time.localtime(jetzt)))
    if nachsehen:
        _ANSAGE_DIENST["kabel"] = jetzt

    def heute():
        # 0.9.51: die Regeln fuer heute hoechstens einmal je Takt, erst wenn ein Fahrzeug sie braucht
        if "r" not in merk:
            merk["r"] = kabel_regeln_heute()
        return merk["r"]
    for nr in sorted(fahrzeuge, key=lambda n: ganz(n, 0)):
        f = fahrzeuge[nr]
        if not isinstance(f, dict):
            continue
        faellig, m = kabel_entscheiden(f, alt.get(str(nr)) or {}, cfg, in_min, jetzt, haus_fz_alter(f, stand, jetzt), heute)
        neu[str(nr)] = m
        if not faellig and not nachsehen:
            continue
        soc = haus_fz_zahl(f.get("soc"))
        da = bool(m.get("gesagt"))
        if da and soc == "-":
            continue
        name = str(f.get("name") or f.get("modell") or "")[:60]
        soc = int(round(float(soc))) if da else 0
        daten = {"name": name, "soc": soc, "text": "%s steht ohne Ladekabel zu Hause, der Akku steht bei %d Prozent." % (
            name or ("Fahrzeug %s" % nr), soc), "glocke": ["kabel_%s" % nr, 6]}
        if faellig:
            gewarnt.append(str(nr))
            _LOG.info("Kabel vergessen: Fahrzeug %s steht zu Hause ohne Kabel (Akku %s Prozent).", nr, soc)
            ansage_vormerken("kabel", str(nr), daten)
        ansage_melden("kabel", str(nr), da, cfg, daten)
    if neu != alt:
        merker_json_schreiben(DATEI_KABEL, neu)
    return gewarnt


def sammel_takt(horcher, cfg: dict, stand: dict) -> None:
    """Aus dem Wartetakt des Dienstes. Eine Stoerung hier haelt nie den Dienst an."""
    jetzt = time.time()
    if jetzt - _HAUS_FZ["letzt"] < HAUS_FZ_TAKT_S:
        return
    _HAUS_FZ["letzt"] = jetzt
    try:
        haus_fz_takt(cfg, stand, jetzt)
    except Exception as err:  # noqa: BLE001
        melde_gebremst("haus_fz", "haus/fahrzeug: %s" % type(err).__name__, 3600)
    try:
        kabel_takt(horcher, cfg, stand, jetzt)
    except Exception as err:  # noqa: BLE001
        melde_gebremst("kabel", "Kabel vergessen: %s" % type(err).__name__, 3600)
    # Einmal je Stunde (und nach dem Start) auf fremde Zaehler hoeren, im eigenen Faden: Der Takt wartet nicht.
    staemme = haus_fz_staemme(json_lesen(DATEI_HAUS_FZ))
    if cfg.get("haus_fahrzeug_ein") and staemme and jetzt - _HAUS_FZ["lausch"] >= HAUS_FZ_LAUSCH_ABSTAND_S:
        import threading  # noqa: PLC0415
        _HAUS_FZ["lausch"] = jetzt
        threading.Thread(target=haus_fz_lausch_lauf, args=(staemme,), daemon=True).start()


def vorklima_sperre(cfg: dict, f: dict) -> str:
    """Warum diese Abfahrt nicht klimatisiert wird: "" (doch), "akku", "kabel". Unbekannt sperrt nie. Rein."""
    grenze = ganz(cfg.get("vorklima_min_soc"), 0)
    soc = haus_fz_zahl(f.get("soc"))
    if grenze > 0 and soc != "-" and float(soc) < grenze:
        return "akku"
    if cfg.get("vorklima_nur_kabel") and f.get("kabel_verbunden") == 0:
        return "kabel"
    return ""


def broker_anmeldung() -> dict:
    """Broker und Anmeldung aus general.json (mqtt_broker()) - nie in einer Befehlszeile."""
    b = mqtt_broker()
    return {"host": b["host"], "port": b["port"],
            "auth": ({"username": b["benutzer"], "password": b["passwort"] or None} if b["benutzer"] else None)}


def signal_test_thema(praefix) -> str:
    """'<praefix>/befehl/senden' (Befehl 'senden' der SignalBot-Bruecke, Text als Nutzlast) oder '' (rein)."""
    import re
    p = str(praefix or "")
    return "%s/befehl/senden" % p if re.fullmatch(r"[A-Za-z0-9_-]{1,40}", p) else ""


def signal_test_auswerten(quittung) -> str:
    """Quittung der Bruecke -> angenommen | abgelehnt | keine_antwort (rein). Die Bruecke 1.0.2 quittiert
    'angenommen' oder 'abgelehnt: <grund>'; alles andere ist keine verwertbare Antwort."""
    if quittung is None or str(quittung).strip() == "":
        return "keine_antwort"
    q = str(quittung).strip().lower()
    if q.startswith("angenommen"):
        return "angenommen"
    if q.startswith("abgelehnt"):
        return "abgelehnt"
    return "keine_antwort"


def _signal_test_sitzung(thema: str, text: str, warten: float):
    """Eine kurze Sitzung: <thema>/quittung abonnieren, Text senden (retain 0), bis 'warten' s auf die Quittung."""
    import threading
    import paho.mqtt.client as mqtt
    b = broker_anmeldung()
    ergebnis = {"q": None}
    fertig = threading.Event()
    try:
        k = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="audiconnect-signaltest-%d" % os.getpid())
    except (AttributeError, TypeError):
        k = mqtt.Client(client_id="audiconnect-signaltest-%d" % os.getpid())
    if b["auth"]:
        k.username_pw_set(b["auth"]["username"], b["auth"]["password"])

    def bei_nachricht(_k, _u, m):
        if not getattr(m, "retain", False):
            ergebnis["q"] = m.payload.decode("utf-8", "replace")
            fertig.set()
    k.on_message = bei_nachricht
    k.connect(b["host"], b["port"], 30)
    k.loop_start()
    try:
        k.subscribe(thema + "/quittung", qos=0)
        time.sleep(0.3)
        k.publish(thema, text, qos=0, retain=False)
        fertig.wait(warten)
    finally:
        k.loop_stop()
        k.disconnect()
    return ergebnis["q"]


def signal_test() -> tuple:
    """(ergebnis, text): aus | nicht_moeglich | angenommen | abgelehnt | keine_antwort. Ab Werk wirkungslos:
    ist 'Meldungen an SignalBot' aus, wird nichts gesendet."""
    cfg = config()
    if not cfg.get("signal_ein"):
        return ("aus", "Meldungen an SignalBot sind aus - es wurde nichts gesendet.")
    thema = signal_test_thema(cfg.get("signal_praefix"))
    if not thema:
        return ("nicht_moeglich", "Das Praefix des SignalBot-Plugins ist ungueltig.")
    try:
        if _SIGNAL_TEST_SITZUNG is not None:
            q = _SIGNAL_TEST_SITZUNG(thema, SIGNAL_TEST_TEXT, SIGNAL_TEST_WARTEN)
        else:
            q = _signal_test_sitzung(thema, SIGNAL_TEST_TEXT, SIGNAL_TEST_WARTEN)
    except ImportError:
        return ("nicht_moeglich", "paho-mqtt fehlt in der virtuellen Umgebung.")
    except Exception as err:  # noqa: BLE001
        return ("nicht_moeglich", "Broker nicht erreichbar (%s)." % type(err).__name__)
    e = signal_test_auswerten(q)
    return (e, mqtt_wert_saeubern(str(q or ""))[:120].replace(";", " "))


# ---------------------------------------------------------------------------
# MQTT: Praefix, Abodatei, Abraeumen, Fahrzeugnummern - seit 0.9.22
# ---------------------------------------------------------------------------
def mqtt_praefix(cfg: dict) -> str:
    return str(cfg.get("mqtt_topic") or "audi").strip("/") or "audi"


def abo_datei_nachfuehren(praefix: str) -> None:
    """M10: config/plugins/<ordner>/mqtt_subscriptions.cfg auf "<praefix>/#".

    Das MQTT-Gateway V1 liest diese Datei und abonniert daraus (Regeln/07,
    am laufenden Gateway gemessen 13.09.2026). Bis 0.9.21 gab es sie nicht,
    und nach jedem Praefixwechsel musste das Abo von Hand nachgetragen
    werden. Geschrieben wird nur, wenn sie abweicht, mit Protokollzeile, und
    nur, wenn der Konfigurationsordner schon da ist (nichts anlegen)."""
    if not PCONFIG.is_dir():
        return
    soll = praefix + "/#\n"
    try:
        ist = DATEI_ABO.read_text(encoding="utf-8")
    except OSError:
        ist = None
    if ist == soll:
        return
    try:
        tmp = DATEI_ABO.with_name("%s.%d.tmp" % (DATEI_ABO.name, os.getpid()))
        tmp.write_text(soll, encoding="utf-8")
        os.replace(str(tmp), str(DATEI_ABO))
        _LOG.info("Gateway-Abo nachgefuehrt: %s enthaelt jetzt %s/#", DATEI_ABO, praefix)
    except OSError as err:
        melde_gebremst("abo_datei", "Gateway-Abo %s nicht schreibbar: %s" % (DATEI_ABO, err), 86400)


def eigenes_retained(rel: str, nummer=None) -> bool:
    """Ist <praefix>/<rel> ein zurueckbehaltenes Thema DIESES Plugins?
    Mit nummer nur die Themen dieses Fahrzeugs."""
    kopf, _, rest = rel.partition("/")
    if rest and kopf.startswith("fahrzeug") and kopf[8:].isdigit():
        if nummer is not None and kopf != "fahrzeug%s" % nummer:
            return False
        return bool(THEMEN["fahrzeug"].get(rest))
    if nummer is not None:
        return False
    return bool(THEMEN["dienst"].get(rel))


def broker_leeren(praefix: str, auswahl, warten: float = 1.5) -> dict:
    """Zurueckbehaltene Themen unter <praefix>/ am Broker loeschen und NACHLESEN.

    M12 (Durchgang 29.09.2026), Bauart broker_leeren() aus APC-UPS 1.2.14:
    eigene kurze paho-Verbindung mit den Brokerdaten aus general.json;
      1. geloescht wird nur, was WIRKLICH behalten im Broker liegt - gefunden
         ueber ein Abonnement - und was auswahl(rel) freigibt;
      2. danach ein zweites Abonnement: was dann noch behalten ankommt, ist
         stehengeblieben.
    Beide Abonnements gelten erst mit ihrem SUBACK; CONNACK ungleich 0 heisst
    "nicht zu fragen", nie "nichts belegt".
    Rueckgabe {"rc", "geleert", "rest", "grund"}: rc 0 = nichts (mehr)
    behalten, 1 = danach stand noch etwas, 2 = nicht zu fragen."""
    erg = {"rc": 2, "geleert": [], "rest": [], "grund": ""}
    praefix = str(praefix or "").strip("/")
    if not praefix or "#" in praefix or "+" in praefix:
        erg["grund"] = "das Themenpraefix '%s' taugt nicht fuer ein Abonnement" % praefix
        return erg
    try:
        import paho.mqtt.client as mqtt
        klasse = mqtt.Client
    except (ImportError, AttributeError):
        erg["grund"] = "das Paket paho-mqtt fehlt"
        return erg
    import threading
    b = mqtt_broker()
    wo = "%s:%s" % (b["host"], b["port"])
    gesehen = set()
    angemeldet = threading.Event()
    code = {"wert": None}
    subacks = {}

    def bei_verbindung(_k, _d, _f, *rest):
        try:
            code["wert"] = int(getattr(rest[0], "value", rest[0]) or 0) if rest else 0
        except (TypeError, ValueError):
            code["wert"] = 0
        angemeldet.set()

    def bei_nachricht(_k, _d, n):
        # Nur BEHALTENES mit Inhalt: ein live gesendeter Wert ist keine
        # Altlast, und ein leeres Thema ist schon geloescht.
        if n.retain and n.payload and n.topic.startswith(praefix + "/") \
                and auswahl(n.topic[len(praefix) + 1:]):
            gesehen.add(n.topic)

    def bei_abo(_k, _d, mid, codes, *_rest):
        werte = []
        try:
            for c in (codes or ()):
                werte.append(int(getattr(c, "value", c)))
        except (TypeError, ValueError):
            werte = [0x80]
        subacks[mid] = werte or [0x80]

    def abonnieren():
        erg_sub = k.subscribe(praefix + "/#")
        try:
            rc_sub, mid = int(erg_sub[0]), erg_sub[1]
        except (TypeError, ValueError, IndexError):
            return "das Abonnement liess sich nicht absenden (%r)" % (erg_sub,)
        if rc_sub != 0:
            return "das Abonnement liess sich nicht absenden (rc %d)" % rc_sub
        ende = time.time() + 10
        while mid not in subacks and time.time() < ende:
            time.sleep(0.05)
        if mid not in subacks:
            return "der Broker %s hat das Abonnement nicht bestaetigt (kein SUBACK)" % wo
        schlecht = [w for w in subacks[mid] if w >= 0x80]
        if schlecht:
            return "der Broker %s verweigert das Lesen von '%s/#' (SUBACK 0x%02X)" % (
                wo, praefix, schlecht[0])
        return ""

    name = "audiconnect-leeren-%s-%d" % (PNAME, os.getpid())
    k = None
    for art in ("VERSION2", "VERSION1"):
        api = getattr(getattr(mqtt, "CallbackAPIVersion", None), art, None)
        if api is None:
            continue
        try:
            k = klasse(api, client_id=name)
            break
        except (AttributeError, TypeError, ValueError):
            k = None
    if k is None:
        k = klasse(client_id=name)          # paho-mqtt 1.x
    k.on_connect = bei_verbindung
    k.on_message = bei_nachricht
    k.on_subscribe = bei_abo
    if b["benutzer"] != "":
        k.username_pw_set(b["benutzer"], b["passwort"] or None)
    try:
        k.connect(b["host"], b["port"], 30)
    except Exception as fehler:  # noqa: BLE001
        erg["grund"] = "der Broker %s ist nicht erreichbar (%s: %s)" % (
            wo, type(fehler).__name__, fehler)
        return erg
    k.loop_start()
    try:
        if not angemeldet.wait(10):
            erg["grund"] = "der Broker %s hat auf die Verbindung nicht geantwortet" % wo
            return erg
        if code["wert"]:
            erg["grund"] = "der Broker %s hat die Anmeldung abgewiesen (CONNACK %d: %s)" % (
                wo, code["wert"], CONNACK_TEXT.get(code["wert"], "unbekannter Grund"))
            return erg
        grund = abonnieren()
        if grund:
            erg["grund"] = grund
            return erg
        time.sleep(warten)
        k.unsubscribe(praefix + "/#")
        zu_leeren = sorted(gesehen)
        for thema in zu_leeren:
            info = k.publish(thema, b"", qos=1, retain=True)
            try:
                info.wait_for_publish(5)
            except TypeError:           # paho 1.x vor 1.6 kennt kein timeout
                info.wait_for_publish()
        erg["geleert"] = zu_leeren
        gesehen.clear()
        grund = abonnieren()
        if grund:
            erg["grund"] = "Nachlesen nicht moeglich - " + grund
            return erg
        time.sleep(warten)
        erg["rest"] = sorted(gesehen)
        erg["rc"] = 1 if erg["rest"] else 0
    except Exception as fehler:  # noqa: BLE001
        erg["rc"] = 2
        erg["grund"] = "das Loeschen am Broker %s scheiterte (%s: %s)" % (
            wo, type(fehler).__name__, fehler)
    finally:
        try:
            k.disconnect()
        except Exception:  # noqa: BLE001
            pass
        k.loop_stop()
    return erg


def mqtt_abraeumen(praefix: str, nummer=None) -> dict:
    """M12: die zurueckbehaltenen Themen DIESES Plugins unter <praefix>/
    abraeumen (mit nummer: nur die dieses Fahrzeugs). Fremde Themen unter
    demselben Praefix bleiben stehen."""
    return broker_leeren(praefix, lambda rel: eigenes_retained(rel, nummer))


def mqtt_nachfuehren(cfg: dict, merker: dict) -> None:
    """M10/M12 (Durchgang 29.09.2026) - je Takt, vor dem Senden.

    Die Abodatei folgt dem Praefix (M10). Wurde das Praefix gewechselt oder
    MQTT ausgeschaltet, werden die zurueckbehaltenen Themen des Plugins unter
    dem BISHERIGEN Praefix abgeraeumt, mit Nachfrage beim Broker (M12, Bauform
    KODI-NG 1.2.12). Ist der Broker nicht zu fragen oder bleibt etwas
    stehen, bleibt der Auftrag im Merker und wird hoechstens einmal je Stunde
    wiederholt. Der Stand liegt in merker.json und ueberlebt Neustart und
    Update."""
    praefix = mqtt_praefix(cfg)
    ein = 1 if cfg.get("mqtt_ein") else 0
    abo_datei_nachfuehren(praefix)
    m = merker.setdefault("mqtt", {})
    offen = m.setdefault("offen", {})
    alt_p = m.get("praefix")
    if m.get("ein") and alt_p and (alt_p != praefix or not ein):
        offen[alt_p] = {"anlass": "Praefixwechsel" if alt_p != praefix else "MQTT aus",
                        "versuch": 0}
    m["praefix"] = praefix
    m["ein"] = ein
    if ein:
        offen.pop(praefix, None)
    for p in sorted(list(offen)):
        e = offen[p] if isinstance(offen[p], dict) else {}
        if time.time() - float(e.get("versuch") or 0) < 3600:
            continue
        e["versuch"] = int(time.time())
        offen[p] = e
        erg = mqtt_abraeumen(p)
        anlass = e.get("anlass") or "Abraeumen"
        if erg["rc"] == 0:
            _LOG.info("MQTT (%s): unter %s/ %d zurueckbehaltene Themen des Plugins geleert, "
                      "der Broker bestaetigt es.", anlass, p, len(erg["geleert"]))
            del offen[p]
        elif erg["rc"] == 1:
            _LOG.warning("MQTT (%s): unter %s/ stehen nach dem Loeschen noch %s - neuer Versuch "
                         "in einer Stunde.", anlass, p, ", ".join(erg["rest"]))
        else:
            # Gebremst (einmal je Tag und Praefix): fehlt paho oder der Broker,
            # waere es sonst eine Zeile je Stunde auf Dauer.
            melde_gebremst("mqtt_raeumen_" + p,
                           "MQTT (%s): der Broker war nicht zu fragen (%s) - unter %s/ kann noch "
                           "etwas zurueckbehalten sein; neuer Versuch in einer Stunde."
                           % (anlass, erg["grund"], p), 86400)


def fahrzeugnummern(merker: dict, liste: list) -> dict:
    """M4 (Durchgang 29.09.2026): feste Zuordnung VIN -> Nummer.

    Bis 0.9.21 war die Nummer die Stelle in der nach VIN sortierten Liste.
    Kam ein Fahrzeug mit kleinerer VIN hinzu oder fiel eines weg, wanderten
    alle Nummern: Loxone bekam unter fahrzeug1 die Werte eines anderen Autos,
    gemischt mit Altwerten (gemessen, F5). Jetzt steht die Zuordnung in
    merker.json (Datenordner; preupgrade.sh rettet die Datei). Beim ersten
    Lauf entsteht sie aus der bisherigen Sortierung - bestehende Anlagen
    behalten ihre Nummern. Eine freie Nummer wird nicht nachgerueckt."""
    k = merker.setdefault("fahrzeugnummern", {})
    vins = k.setdefault("vins", {})
    aktuell = [str(wert(getattr(f, "vin", None)) or str(i)) for i, f in enumerate(liste, 1)]
    if not vins:
        for i, v in enumerate(aktuell, 1):
            vins[v] = i
    belegt = set()
    for n in vins.values():
        try:
            belegt.add(int(n))
        except (TypeError, ValueError):
            pass
    for v in aktuell:
        if v not in vins:
            n = 1
            while n in belegt:
                n += 1
            vins[v] = n
            belegt.add(n)
            _LOG.info("Fahrzeug %s bekommt die Nummer %d.", v[-6:], n)
    aus = {v: int(vins[v]) for v in aktuell}
    _NUMMERN.clear()
    _NUMMERN.update(aus)
    return aus


def entfernte_fahrzeuge(merker: dict, aktuell: dict, cfg: dict) -> None:
    """M4/M12: ein Fahrzeug, das das Konto nicht mehr fuehrt, meldet EINMAL
    erreichbar 0 und raeumt seine zurueckbehaltenen Themen ab (mit Nachfrage
    beim Broker; bis zur Bestaetigung hoechstens einmal je Stunde). Kommt es
    zurueck, gilt wieder alles wie vorher. Seine Nummer bleibt reserviert."""
    k = merker.setdefault("fahrzeugnummern", {})
    vins = k.get("vins") or {}
    gemeldet = k.setdefault("weg_gemeldet", [])
    geraeumt = k.setdefault("weg_geraeumt", {})
    praefix = mqtt_praefix(cfg)
    for v, n in sorted(vins.items(), key=lambda x: str(x[1])):
        n = str(n)
        if v in aktuell:
            if n in gemeldet:
                gemeldet.remove(n)
            geraeumt.pop(n, None)
            continue
        if not cfg.get("mqtt_ein"):
            continue
        if n not in gemeldet:
            mqtt_senden({"fahrzeug%s/erreichbar" % n: 0}, praefix)
            gemeldet.append(n)
            _LOG.warning("Fahrzeug %s (Nummer %s) fuehrt das Konto nicht mehr: erreichbar 0 "
                         "gemeldet, seine zurueckbehaltenen Themen werden abgeraeumt.", v[-6:], n)
        e = geraeumt.get(n)
        if e == "ja" or (isinstance(e, (int, float)) and time.time() - e < 3600):
            continue
        erg = mqtt_abraeumen(praefix, n)
        if erg["rc"] == 0:
            geraeumt[n] = "ja"
            _LOG.info("Fahrzeug %s: %d zurueckbehaltene Themen unter %s/fahrzeug%s/ geleert, "
                      "der Broker bestaetigt es.", n, len(erg["geleert"]), praefix, n)
        else:
            geraeumt[n] = int(time.time())
            melde_gebremst("mqtt_weg_" + n,
                           "Fahrzeug %s: Abraeumen unter %s/fahrzeug%s/ nicht bestaetigt (%s) - "
                           "neuer Versuch in einer Stunde." % (n, praefix, n,
                                                                erg["grund"] or ", ".join(erg["rest"])),
                           86400)


def themen_ausgeben() -> int:
    """--themen (M7): was der Sendecode hinausschicken kann, mit Retain-Merker,
    als JSON auf stdout. Der Reiter Test haelt es gegen die Themenliste der
    Oberflaeche - in beide Richtungen. Legt nichts an."""
    aus = {}
    for t in DIENST_THEMEN:
        aus[t] = thema_retained(t)
    for t in MQTT_FELDER + MQTT_TEXTE:
        aus["fahrzeugN/" + t] = thema_retained("fahrzeug1/" + t)
    print(json.dumps(aus, sort_keys=True))
    return 0 if aus and all(v is not None for v in aus.values()) else 1


def mqtt_leeren_aufruf() -> int:
    """--mqtt-leeren (M12, Deinstallation): die zurueckbehaltenen Themen des
    Plugins unter dem eingestellten Praefix - und unter einem, dessen
    Abraeumen noch aussteht - am Broker loeschen und nachlesen. Ausgabe in
    der Form des Installers; Rueckgabe 0 = bestaetigt leer, 1 = nicht."""
    praefix = mqtt_praefix(config())
    offen = (merker_lesen().get("mqtt") or {}).get("offen") or {}
    rc = 0
    for p in [praefix] + sorted(x for x in offen if x != praefix):
        erg = mqtt_abraeumen(p)
        if erg["rc"] == 0:
            print("<OK> MQTT: unter %s/ %s - der Broker bestaetigt es." % (
                p, "%d zurueckbehaltene Themen des Plugins geleert" % len(erg["geleert"])
                if erg["geleert"] else "war nichts zurueckbehalten"))
        elif erg["rc"] == 1:
            rc = 1
            print("<WARNING> MQTT: unter %s/ stehen nach dem Loeschen noch: %s"
                  % (p, ", ".join(erg["rest"])))
        else:
            rc = 1
            print("<WARNING> MQTT: der Broker war nicht zu fragen (%s) - unter %s/ kann "
                  "noch etwas zurueckbehalten sein." % (erg["grund"], p))
    return max(rc, haus_fz_leeren())     # 0.9.32: auch haus/fahrzeug/<name>/


# ---------------------------------------------------------------------------
# Dienst
# ---------------------------------------------------------------------------
def signal_behandeln(*_):
    global _LAUF
    _LAUF = False
    _LOG.info("Beendigungssignal erhalten - Dienst haelt an.")


ANMELDE_GRENZE = 5       # C10: abgewiesene Anmeldungen in Folge bis zur Sperre
ANMELDESPERRE_TEXT = ("Anmeldung abgelehnt: im Reiter Einstellungen erneut bei myAudi anmelden. "
                      "Audi hat %d Abrufe in Folge abgewiesen, bis dahin fragt der Dienst "
                      "nicht mehr nach." % ANMELDE_GRENZE)
NEU_ANMELDEN_TEXT = ("Anmeldung bei myAudi abgelaufen oder widerrufen: im Reiter Einstellungen "
                     "erneut bei myAudi anmelden. Bis dahin fragt der Dienst nicht mehr nach.")


EINRICHT_FOLGE = 3       # voruebergehend gescheiterte Anlaeufe bis zur Meldung
EINRICHT_FRIST_S = 600   # und so lange muessen sie schon andauern
EINRICHT_LUECKE_S = 900  # nach einer laengeren Pause beginnt die Zaehlung neu
RC_VORUEBERGEHEND = 75   # liest dienst.sh: der Waechter soll es erneut versuchen


def einrichtung_anlauf(jetzt: float) -> bool:
    """Einen voruebergehend gescheiterten Anlauf zaehlen. True: es ist Zeit fuer eine Meldung."""
    g = gemeldet_lesen()
    a = g.get("einrichtung_anlauf") or {}
    seit = zahl(a.get("seit"))
    if not a or seit is None or not 0 <= jetzt - a["ts"] <= EINRICHT_LUECKE_S:
        a, seit = {}, int(jetzt)
    n = ganz(a.get("n"), 0) + 1
    g["einrichtung_anlauf"] = {"ts": int(jetzt), "seit": seit, "n": n}
    merker_json_schreiben(DATEI_GEMELDET, g)
    return n >= EINRICHT_FOLGE and jetzt - seit >= EINRICHT_FRIST_S


def anmeldung_fehlt_ist_stoerung() -> bool:
    """Wie im Healthcheck: ein Altkonto oder eine beschaedigte Datei ist eine Stoerung,
    eine nie eingerichtete oder geloeschte Anmeldung nicht."""
    z = zugang()
    if z["email"] and z["passwort"]:
        return True
    for datei in (PDATA / "anmeldung.json", DATEI_ZUGANG):
        try:
            if not isinstance(json.loads(datei.read_text(encoding="utf-8")), dict):
                return True
        except FileNotFoundError:
            pass
        except (OSError, ValueError):
            return True
    return False


def anmeldung_fehlt_text() -> str:
    z = zugang()
    if z["email"] and z["passwort"]:
        return ("Anmeldung bei myAudi fehlt: im Reiter Einstellungen einmal im Browser anmelden. "
                "E-Mail und Passwort allein nimmt Audi nicht mehr an.")
    return "Anmeldung bei myAudi fehlt: im Reiter Einstellungen einmal im Browser anmelden."


def anmeldung_fehlt_melden() -> None:
    """Zustand, Abbild und MQTT melden Klasse 7; die letzten Werte und ihr Alter bleiben stehen."""
    text = anmeldung_fehlt_text()
    _LOG.error(text)
    zustand_schreiben(ok=0, fehler=text, fehler_code=CODE_ZUGANG_FEHLT)
    lox = json_lesen(DATEI_LOXONE)
    if lox:
        abbild_schreiben({"ts": ganz(lox.get("ts"), 0), "fahrzeuge": lox.get("fahrzeuge") or {}},
                         config(), 0, text, CODE_ZUGANG_FEHLT)
    if anmeldung_fehlt_ist_stoerung():
        melden("anmeldung_fehlt", 3, "Audi Connect: " + text, stoerung=True)


def anmeldesperre_lesen(angemeldet: str = "") -> str:
    """Die Kennung der gesperrten Anmeldung, '' ohne Sperre. Ist der Vermerk leer oder unlesbar, gilt sie fuer die jetzige."""
    k = merker_json(DATEI_ANMELDESPERRE).get("kennung")
    if isinstance(k, str) and k:
        return k
    if merker_weg(DATEI_ANMELDESPERRE):
        return ""
    if angemeldet:
        anmeldesperre_setzen(angemeldet)
    return angemeldet or "unlesbar"


def anmeldesperre_text() -> str:
    return NEU_ANMELDEN_TEXT if merker_json(DATEI_ANMELDESPERRE).get("grund") == "abgelaufen" \
        else ANMELDESPERRE_TEXT


def anmeldesperre_setzen(kennung: str, abgelaufen: bool = False) -> None:
    merker_json_schreiben(DATEI_ANMELDESPERRE, {"kennung": kennung, "seit": int(time.time()),
                                                "grund": "abgelaufen" if abgelaufen else "abgewiesen"})


def anmeldesperre_aufheben() -> None:
    gemeldet_erledigt("anmeldesperre", True)
    meld_merker.merker_schreiben(DATEI_ANMELDESPERRE, "")


def sollmerker_zuruecknehmen(grund: str, gescheitert: bool = True) -> None:
    """Den Sollmerker von bin/dienst.sh entfernen - NEU IN 0.9.15.

    Fuer die Abbrueche VOR der Abrufschleife, die ein Neustart nicht behebt:
    keine Anmeldung, Bibliothek fehlt, Einrichtung abgewiesen. Blieb der
    Merker liegen, startete der minuetliche Waechter den Dienst jede Minute
    neu - am Geraet gemessen 444 Mal in gut sieben Stunden. Regeln/03: der
    Sollmerker wird im Fehlerzweig entfernt.

    dienst.sh prueft die Anmeldung selbst, bevor es startet. Diese Stelle deckt,
    was dort nicht ankommt: den Aufruf von Hand, und einen Dienst, dessen
    Anmeldung zwischen Pruefung und Lesen verschwindet.
    """
    if gescheitert and DATEI_SOLL.exists():
        try:
            DATEI_GESCHEITERT.write_text("%d\n" % time.time(), encoding="ascii")
        except OSError as err:
            _LOG.warning("%s liess sich nicht schreiben: %s", DATEI_GESCHEITERT, err)
    try:
        DATEI_SOLL.unlink()
    except FileNotFoundError:
        return
    except OSError as err:
        _LOG.warning("Der Sollmerker %s liess sich nicht entfernen: %s", DATEI_SOLL, err)
        return
    _LOG.warning("Sollmerker zurueckgenommen (%s): der Waechter startet den Dienst nicht "
                 "erneut. Wieder anlaufen laesst ihn der Knopf 'Dienst starten'.", grund)


def dienst(einmal: bool = False) -> int:
    # C12: das erste Lebenszeichen, noch vor dem Laden der Bibliothek.
    lebenszeichen_schreiben(config())
    ntp_entschaerfen()
    try:
        from carconnectivity.carconnectivity import CarConnectivity
    except ImportError as err:
        meldung = "Die Bibliothek carconnectivity laesst sich nicht laden: %s" % err
        _LOG.error(meldung)
        zustand_schreiben(ok=0, fehler=meldung, fehler_code=CODE_EINRICHTUNG)
        sollmerker_zuruecknehmen("Bibliothek fehlt")
        return 1

    cfg = config()
    z = zugang()
    anmeldung = au_anmeldung.kennung(PDATA)
    if not anmeldung:
        anmeldung_fehlt_melden()
        sollmerker_zuruecknehmen("keine Anmeldung bei myAudi", False)
        return 1
    gemeldet_erledigt("anmeldung_fehlt", True)
    if anmeldesperre_lesen(anmeldung) not in ("", anmeldung):
        anmeldesperre_aufheben()

    _LOG.info("Dienst startet (Takt %s s, Steuerung %s, eingreifende Befehle %s).",
              cfg["intervall"], "ein" if cfg.get("steuerung_ein") else "aus",
              "ein" if cfg.get("gefahr_ein") else "aus")
    if cfg.get("probe_ein"):
        _LOG.warning("PROBELAUF ist eingeschaltet: schaltende Befehle werden vollstaendig "
                     "geprueft, aber NICHT an das Fahrzeug gesendet.")

    try:
        # tokenstore_file: die Bibliothek legt hier ihre Anmeldemarken ab und
        # spart sich damit bei jedem Start eine neue Anmeldung. Die Datei
        # bekommt deshalb die Rechte 0600.
        # umask 0077 fuer die Dauer des Anlegens: die Bibliothek legt
        # tokenstore_file und cache_file SELBST an, mit der umask des
        # Prozesses (auf einem LoxBerry ueblich 022 -> 0644). rechte_sichern()
        # zieht die Rechte danach nach, aber erst danach - und die Bibliothek
        # schreibt die Marken bei jeder Auffrischung neu. In diesem Fenster
        # stuende ein gueltiges Zugangstoken des myAudi-Kontos weltlesbar da.
        _alte_umask = os.umask(0o077)
        try:
            # Uhrmodul (Frage 95, Entscheidung 104): requests.Session.send nur lesend umhuellen; Hosts gemessen
            # 19.11.2026 in carconnectivity-connector-audi 0.3.2.
            uhrabgleich.uhr_requests_ueberall(str(PDATA), ("vwgroup.io", "cariad.digital", "vwg-connect.com",
                                                           "vwapps.io", "audi.com"))
            au_anmeldung.einhaengen(PDATA)
            cc = CarConnectivity(config=bibliothek_config(z, cfg),
                                 tokenstore_file=str(DATEI_TOKEN),
                                 cache_file=str(DATEI_ZWISCHEN))
        finally:
            os.umask(_alte_umask)
    except Exception as err:  # noqa: BLE001
        meldung = fehlertext(err)
        code = fehler_code(err)
        _LOG.error("Die Bibliothek liess sich nicht einrichten: %s", meldung)
        zustand_schreiben(ok=0, fehler=meldung, fehler_code=code)
        voruebergehend = code in (CODE_UNERREICHBAR, CODE_STOERUNG, CODE_GEDROSSELT)
        if not voruebergehend or (not einmal and einrichtung_anlauf(time.time())):
            melden("einrichtung_wartet" if voruebergehend else "einrichtung", 3,
                   "Audi Connect: die Bibliothek liess sich nicht einrichten. " + meldung, stoerung=True)
        # Eine voruebergehende Stoerung (Netz, Audi gestoert, gedrosselt)
        # behebt der Waechter mit dem naechsten Anlauf - etwa nach einem
        # Neustart des LoxBerry, bevor das Netz steht. Alles andere nicht.
        # Gemessen (11.09.2026, Netz gesperrt): der Konstruktor wirft bei
        # fehlendem Netz gar nicht, erst fetch_all() - dieser Zweig trifft
        # also im Regelfall die Einrichtung selbst.
        if voruebergehend:
            return 1 if einmal else RC_VORUEBERGEHEND
        sollmerker_zuruecknehmen("Einrichtung abgewiesen")
        return 1
    gemeldet_erledigt("einrichtung_wartet")
    for k in ("einrichtung", "einrichtung_anlauf"):
        gemeldet_erledigt(k, True)
    rechte_sichern()

    stand: dict = {"ts": 0, "fahrzeuge": {}}
    zyklus = 0
    fehler_folge = 0
    stammdaten: dict = {}
    merker = merker_lesen()
    ladung_mitschrift_holen(time.time())    # G6-Zusatz: offene Mitschriften ueber einen Neustart retten
    bremse = Bremse()
    horcher = Horcher()
    anmelde_fehl = 0        # C10: abgewiesene Anmeldungen in Folge

    try:
        while _LAUF:
            cfg = config()  # Aenderungen aus der Oberflaeche ohne Neustart uebernehmen
            lebenszeichen_schreiben(cfg)
            try:
                mqtt_nachfuehren(cfg, merker)       # M10/M12
            except Exception as err:  # noqa: BLE001
                melde_gebremst("mqtt_nachfuehren", "MQTT nachfuehren: %s" % fehlertext(err), 3600)
            horcher.sicherstellen(horcher_themen(cfg))
            ok = 0
            fehler = ""
            code = CODE_OK
            fahrzeuge: dict = {}
            liste: list = []
            jetzt_angemeldet = au_anmeldung.kennung(PDATA)
            if not jetzt_angemeldet:
                anmeldung_fehlt_melden()
                sollmerker_zuruecknehmen("keine Anmeldung bei myAudi", False)
                return 1
            # C10: Anmeldesperre. Eine neue Anmeldung hebt sie auf.
            sperre = anmeldesperre_lesen(jetzt_angemeldet)
            if sperre and sperre != jetzt_angemeldet:
                anmeldesperre_aufheben()
                sperre = ""
                fehler_folge = 0
                anmelde_fehl = 0
                _LOG.info("Neue Anmeldung bei myAudi - die Anmeldesperre ist aufgehoben.")
            bremse.anmeldesperre = anmeldesperre_text() if sperre else ""
            try:
                if sperre:
                    raise AnmeldesperreGilt(bremse.anmeldesperre)
                # C2: VOR dem Abruf vermerkt, nicht nach dem Erfolg. Bis
                # 0.9.21 zaehlte ein gescheiterter Abruf nicht, und nach
                # einem 429 galt jeder Sofortabruf als erlaubt. Auch der
                # TAKTMAESSIGE Abruf zaehlt: sonst koennte gleich danach ein
                # Sofortabruf hinterhergehen.
                bremse.abruf_vermerken()
                cc.fetch_all()
                garage = cc.get_garage()
                liste = list(garage.list_vehicles()) if garage is not None else []
                liste.sort(key=lambda f: str(wert(getattr(f, "vin", None)) or ""))
                # M4: die Nummer haengt an der VIN, nicht an der Sortierung.
                nummern = fahrzeugnummern(merker, liste)
                empfehlung = ladeempfehlung(horcher, cfg)
                for i, f in enumerate(liste, start=1):
                    vin = str(wert(getattr(f, "vin", None)) or str(i))
                    nr = str(nummern.get(vin, i))
                    stammdaten.setdefault(vin, {})
                    abbild = fahrzeug_abbilden(f, cfg, zyklus, stammdaten[vin])
                    for k, v in abbild.items():
                        if k.startswith(("inspektion", "oelservice")) and v is not None:
                            stammdaten[vin][k] = v
                    abgeleitetes_ergaenzen(nr, abbild, cfg, merker,
                                           fehler_folge, empfehlung)
                    fahrzeuge[nr] = abbild
                ok = 1 if fahrzeuge and any(x.get("ok") for x in fahrzeuge.values()) else 0
                if liste:
                    try:
                        entfernte_fahrzeuge(merker, nummern, cfg)
                    except Exception as err:  # noqa: BLE001
                        melde_gebremst("entfernt", "Entfernte Fahrzeuge: %s" % fehlertext(err), 3600)
                if not liste:
                    fehler = "Das Konto fuehrt kein Fahrzeug."
                    code = CODE_KEIN_FAHRZEUG
                fehler_folge = 0 if ok else fehler_folge + 1
                anmelde_fehl = 0
                if ok:
                    gemeldet_erledigt("abruf")
                    gemeldet_erledigt("anmeldesperre", True)
            except AnmeldesperreGilt:
                # Kein Abruf, keine Anfrage an Audi - nur der Zustand geht hinaus.
                fehler = bremse.anmeldesperre
                code = CODE_ANMELDUNG
                melde_gebremst("anmeldesperre", fehler, 3600)
                melden("anmeldesperre", 3, "Audi Connect: " + fehler, stoerung=True)
            except Exception as err:  # noqa: BLE001
                fehler = fehlertext(err)
                code = fehler_code(err)
                fehler_folge += 1
                melde_gebremst("abruf", f"Abruf fehlgeschlagen: {fehler}", 900)
                if code == CODE_ANMELDUNG:
                    anmelde_fehl += 1
                    abgelaufen = any(type(g).__name__ == "NeuAnmelden" for g in ursachen(err))
                    if abgelaufen or anmelde_fehl >= ANMELDE_GRENZE:
                        anmeldesperre_setzen(jetzt_angemeldet, abgelaufen)
                        fehler = anmeldesperre_text()
                        bremse.anmeldesperre = fehler
                        _LOG.error(fehler)
                        melden("anmeldesperre", 3, "Audi Connect: " + fehler, stoerung=True)
                # Erst nach drei Fehlversuchen melden: eine einzelne Stoerung
                # bei Audi ist kein Anlass, jemanden zu behelligen.
                if fehler_folge >= 3:
                    melden("abruf",
                           3 if code in (CODE_ANMELDUNG, CODE_GEDROSSELT) else 4,
                           "Audi Connect: seit %s Versuchen kein Abruf moeglich. " % ("drei" if fehler_folge == 3 else fehler_folge)
                           + fehler, stoerung=True)

            if ok and fahrzeuge:
                stand = {"ts": int(time.time()), "fahrzeuge": fahrzeuge}
                vorklima_nach_abruf(merker, cfg, fahrzeuge)
            abbild_schreiben(stand, cfg, ok, fehler, code, fehler_folge, zyklus)
            merker_schreiben(merker)
            zustand_schreiben(haus_bereiche=list(_haus_bereiche().HB_BEREICHE),   # 0.9.52
                              ok=ok, fehler=fehler, fehler_code=code, zyklus=zyklus,
                              **({"konto_leer_ts": int(time.time())} if code == CODE_KEIN_FAHRZEUG
                                 else {"konto_leer_ts": 0} if code == CODE_ANMELDUNG else {}),
                              fehler_folge=fehler_folge, pid=os.getpid(),
                              intervall=cfg["intervall"],
                              anzahl_fahrzeuge=len(stand["fahrzeuge"]),
                              befehle_stunde=len(bremse.befehle),
                              probe=1 if cfg.get("probe_ein") else 0,
                              horcher=sorted(horcher.themen),
                              horcher_verbunden=1 if horcher.verbunden else 0,
                              horcher_fehler=horcher.fehler,
                              haus=haus_zustand(horcher.haus, time.time()))
            rechte_sichern()
            # Nr. 36 b: Ansagen - nach Abbild, MQTT und Zustand, damit eine haengende
            # Ausgabe keinen Meldeweg aufhaelt.
            try:
                ansagen(cfg, fahrzeuge, ok, fehler_folge)
            except Exception as err:  # noqa: BLE001
                melde_gebremst("ansage", f"Ansage: {fehlertext(err)}", 3600)
            zyklus += 1
            if einmal:
                return 0 if ok else 1

            rest = cfg["intervall"]
            bremse.sperre_bis = 0.0
            if fehler_folge >= 3 and not bremse.anmeldesperre:
                rest = min(3600, cfg["intervall"] * min(8, fehler_folge))
                # C2: bis dahin weist auch ein Sofortabruf aus Loxone ab.
                bremse.sperre_bis = time.time() + rest
                bremse.fehlversuche = fehler_folge
                melde_gebremst("bremse",
                               f"{fehler_folge} Fehlversuche - naechster Abruf erst in {rest} s.",
                               1800)
            while rest > 0 and _LAUF:
                if rest % 30 == 0:
                    lebenszeichen_schreiben(cfg)       # C12
                    # Gruppe 41: der Reiter Test sieht die Frische der Haus-Quellen.
                    zustand_schreiben(haus=haus_zustand(horcher.haus, time.time()))
                try:
                    if warteschlange(cc, liste, cfg, bremse):
                        break  # Sofortabruf angefordert
                    if rest % 10 == 0:
                        jetzt_w = time.time()
                        sammel_takt(horcher, cfg, stand)     # 0.9.32: Sammelthemen und Kabel-Warnung, je Minute
                        # Gruppe 41 (G5): die Vorklimatisierung wird wie ein Befehl von aussen
                        # behandelt: derselbe Weg, dieselben Wachen, dieselbe Protokollzeile
                        # (befehl_ausfuehren()). B1: erledigt erst nach ok 1.
                        auftrag = vorklima_takt(horcher, cfg, merker, stand, jetzt_w)
                        sofort = False
                        if auftrag is not None:
                            e_ok, e_meldung, _ = befehl_ausfuehren(cc, liste, cfg,
                                                                   auftrag, bremse)
                            _LOG.info("Vorklimatisierung: ok=%s %s", e_ok, e_meldung)
                            vorklima_ergebnis(merker, auftrag, e_ok)
                            sofort = auftrag.get("aktion") == "abruf" and e_ok == 1 \
                                and not cfg.get("probe_ein")
                        # G4/E7b: Abruf bei Ankunft - derselbe Weg wie ein Sofortabruf von aussen.
                        if not sofort and ankunft_takt(horcher, cfg, merker, stand, jetzt_w):
                            e_ok, e_meldung, _ = befehl_ausfuehren(cc, liste, cfg,
                                                                   {"aktion": "abruf", "anlass": "ankunft"}, bremse)
                            _LOG.info("Ankunft: ok=%s %s", e_ok, e_meldung)
                            sofort = e_ok == 1 and not cfg.get("probe_ein")
                        # G6: je Minute einer Ladung zu Hause eine Preisprobe.
                        ladung_probe(horcher, cfg, merker, stand, jetzt_w)
                        # Nachtrag 4: Restminuten je Minute nachfuehren (nur Geaendertes).
                        restminuten_nachfuehren(cfg, jetzt_w)
                        vorklima_melden(cfg, merker, jetzt_w)
                        merker_schreiben(merker)
                        if sofort:
                            break
                except Exception as err:  # noqa: BLE001
                    _LOG.error("Warteschlange: %s", fehlertext(err))
                time.sleep(1)
                rest -= 1
    finally:
        try:
            horcher.schliessen()
        except Exception:  # noqa: BLE001
            pass
        try:
            merker_schreiben(merker)
        except Exception:  # noqa: BLE001
            pass
        try:
            cc.shutdown()
        except Exception:  # noqa: BLE001
            pass
        # Die Bibliothek haelt den Prozess sonst fest, bis ihr Offline-Timer je Fahrzeug ablaeuft.
        for faden in threading.enumerate():
            if isinstance(faden, threading.Timer):
                faden.cancel()
        rechte_sichern()
    _LOG.info("Dienst beendet.")
    return 0


def rechte_sichern() -> None:
    """Die Bibliothek legt Marken- und Zwischenspeicherdatei selbst an.

    In der Markendatei stehen Anmeldemarken - sie gehoert niemandem sonst
    lesbar. Die Bibliothek setzt die Rechte nicht, also wird es hier nach
    jedem Schreibvorgang nachgeholt.
    """
    for p in (DATEI_TOKEN, DATEI_ZWISCHEN):
        try:
            if p.exists():
                os.chmod(p, 0o600)
        except OSError:
            pass


# ---------------------------------------------------------------------------
# Selbsttest - beantwortet ohne Netz und ohne Loxone, ob die Einrichtung traegt
# ---------------------------------------------------------------------------
def selbsttest() -> int:
    zeilen = []
    fehler = 0

    v = sys.version_info
    if v >= (3, 9):
        zeilen.append(f"[OK]   Python {v.major}.{v.minor}.{v.micro} "
                      f"(carconnectivity verlangt 3.9 oder neuer)")
    else:
        fehler += 1
        zeilen.append(f"[FEHL] Python {v.major}.{v.minor}.{v.micro} ist zu alt - "
                      f"carconnectivity verlangt 3.9 oder neuer")

    venv = SELF / "venv" / "bin" / "python3"
    zeilen.append(f"[{'OK]  ' if venv.exists() else 'FEHL]'} Virtuelle Umgebung: {venv}")
    if not venv.exists():
        fehler += 1

    import importlib.metadata as md
    for paket, modul in (("carconnectivity", "carconnectivity.carconnectivity"),
                         ("carconnectivity-connector-audi",
                          "carconnectivity_connectors.audi.connector")):
        try:
            __import__(modul)
            try:
                fassung = md.version(paket)
            except Exception:  # noqa: BLE001
                fassung = "unbekannt"
            zeilen.append(f"[OK]   Bibliothek {paket} geladen, Fassung {fassung}")
        except Exception as err:  # noqa: BLE001
            fehler += 1
            zeilen.append(f"[FEHL] Bibliothek {paket} laesst sich nicht laden: {err}")

    c = config()
    themen = horcher_themen(c)
    if themen:
        ok, grund = Horcher().moeglich()
        if ok:
            zeilen.append("[OK]   paho-mqtt vorhanden - der Horcher kann fremde Themen lesen: "
                          + ", ".join(sorted(themen)))
        else:
            fehler += 1
            zeilen.append("[FEHL] " + grund)
    else:
        zeilen.append("[INFO] Kein fremdes Thema abonniert (Vorklimatisierung und "
                      "Ladeempfehlung sind aus) - paho-mqtt wird nicht gebraucht")

    for name, pfad in (("Konfiguration", PCONFIG), ("Daten", PDATA), ("Log", PLOG)):
        schreibbar = os.access(pfad, os.W_OK) if pfad.exists() else False
        zeilen.append(f"[{'OK]  ' if schreibbar else 'FEHL]'} Ordner {name} beschreibbar: {pfad}")
        if not schreibbar:
            fehler += 1

    try:
        au_anmeldung.sitzungsklasse()
        zeilen.append("[OK]   Die Anmeldung passt zum installierten Audi-Connector")
    except au_anmeldung.ConnectorPasstNicht as err:
        fehler += 1
        zeilen.append(f"[FEHL] {err}")
    z = zugang()
    anm = au_anmeldung.lesen(PDATA)
    if not anm:
        fehler += 1
        zeilen.append("[FEHL] " + anmeldung_fehlt_text())
    elif anm.get("abgelehnt"):
        fehler += 1
        zeilen.append("[FEHL] " + NEU_ANMELDEN_TEXT)
    else:
        zeilen.append("[OK]   Anmeldung bei myAudi gespeichert (seit %s, zuletzt erneuert %s)"
                      % tuple(time.strftime("%d.%m.%Y %H:%M", time.localtime(ganz(anm.get(k), 0)))
                              for k in ("seit", "erneuert")))
    if z["email"] or z["passwort"]:
        zeilen.append("[INFO] E-Mail und Passwort sind noch gespeichert, werden aber nicht mehr "
                      "gebraucht")
    if z["spin"]:
        if z["spin"].isdigit() and len(z["spin"]) == 4:
            zeilen.append("[OK]   S-PIN hinterlegt (vier Ziffern)")
        else:
            fehler += 1
            zeilen.append(f"[FEHL] Die S-PIN hat {len(z['spin'])} Zeichen - erwartet werden "
                          f"genau vier Ziffern")
    elif c.get("steuerung_ein") and c.get("gefahr_ein"):
        fehler += 1
        zeilen.append("[FEHL] Eingreifende Befehle sind zugelassen, aber es ist keine S-PIN "
                      "hinterlegt - Ver- und Entriegeln wird der Connector abweisen")
    else:
        zeilen.append("[INFO] Keine S-PIN hinterlegt (nur fuer Ver- und Entriegeln noetig, "
                      "das eigens freigegeben werden muss)")

    for name, p, soll in (("Zugangsdatei", DATEI_ZUGANG, True),
                          ("Anmeldedatei", PDATA / "anmeldung.json", False),
                          ("Markendatei der Bibliothek", DATEI_TOKEN, False)):
        try:
            rechte = p.stat().st_mode & 0o777
            passt = (rechte & 0o077) == 0
            zeilen.append(f"[{'OK]  ' if passt else 'FEHL]'} Rechte {name}: {oct(rechte)} "
                          f"(erwartet 0o600)")
            if not passt:
                fehler += 1
        except OSError:
            if soll:
                fehler += 1
                zeilen.append(f"[FEHL] {name} fehlt: {p}")
            else:
                zeilen.append(f"[INFO] {name} noch nicht angelegt")

    zeilen.append(f"[INFO] Takt {c['intervall']} s (Untergrenze der Bibliothek: {TAKT_MIN} s), "
                  f"Wartung alle {c['takt_wartung']} Takte")
    zeilen.append(f"[INFO] Schreibende Befehle: "
                  f"{'zugelassen' if c.get('steuerung_ein') else 'gesperrt'}, "
                  f"Zieltemperatur erlaubt von {c['temp_min']} bis {c['temp_max']} Grad")
    zeilen.append(f"[INFO] Eingreifende Befehle (Ver-/Entriegeln, Hupe): "
                  f"{'ZUGELASSEN' if c.get('gefahr_ein') else 'gesperrt'}")
    if c.get("probe_ein"):
        zeilen.append("[INFO] PROBELAUF eingeschaltet - schaltende Befehle werden geprueft, "
                      "aber nicht gesendet")
    zeilen.append(f"[INFO] Drosselung: Sofortabruf fruehestens alle {c['abruf_abstand']} s, "
                  f"hoechstens {c['befehle_stunde']} schaltende Befehle je Stunde, "
                  f"Ladestrom fruehestens alle {c['strom_abstand']} s")
    if c["kapazitaet"] > 0:
        zeilen.append("[OK]   Batteriekapazitaet %s kWh hinterlegt - Verbrauch und geladene "
                      "Menge werden gerechnet"
                      % ("%g" % float(c["kapazitaet"])))
    else:
        zeilen.append("[INFO] Keine Batteriekapazitaet hinterlegt. Verbrauch und geladene "
                      "Menge entstehen deshalb nicht - geraten wird nichts")
    if zahl(c.get("heim_breite")) is not None and zahl(c.get("heim_laenge")) is not None:
        zeilen.append("[OK]   Heimatposition hinterlegt, Radius %d m - ZUHAUSE wird gerechnet"
                      % c["heim_radius"])
    else:
        zeilen.append("[INFO] Keine Heimatposition hinterlegt - ZUHAUSE bleibt leer")
    if not c.get("gps_ein"):
        zeilen.append("[INFO] Standort ist abgeschaltet - Breite, Laenge und Anschrift "
                      "entstehen gar nicht erst")

    m = mqtt_zustand()
    if not m["gefunden"]:
        zeilen.append("[FEHL] Im general.json des LoxBerry ist kein MQTT-Abschnitt zu finden")
        fehler += 1
    elif m["autostart"]:
        zeilen.append(f"[OK]   MQTT-Gateway auf Autostart, Broker {m['broker']}:{m['brokerport']}, "
                      f"UDP-Eingang {m['udpport']}")
    else:
        zeilen.append("[FEHL] Das MQTT-Gateway ist nicht auf Autostart gestellt "
                      "(System -> MQTT Gateway). Ohne das kommt am Miniserver nichts an.")
        fehler += 1

    zu = json_lesen(DATEI_ZUSTAND)
    if themen:
        zeilen.append("[%s Horcher am Broker: %s, abonniert: %s"
                      % ("OK]  " if zu.get("horcher_verbunden") else "INFO]",
                         "verbunden" if zu.get("horcher_verbunden") else "nicht verbunden",
                         ", ".join(zu.get("horcher") or []) or "nichts"))
        if zu.get("horcher_fehler"):
            zeilen.append("[FEHL] Horcher: %s" % zu["horcher_fehler"])
            fehler += 1

    lox = json_lesen(DATEI_LOXONE)
    if lox:
        alter = int(time.time()) - ganz(lox.get("ts"), 0)
        zeilen.append(f"[INFO] Letzter erfolgreicher Abruf vor {alter} s, ok={lox.get('ok')}, "
                      f"Fehlerklasse {lox.get('fehler_code')}, "
                      f"{lox.get('anzahl_fahrzeuge')} Fahrzeug(e)")
        for nummer, f in (lox.get("fahrzeuge") or {}).items():
            aus = f.get("ausfaelle") or {}
            zeilen.append(f"[INFO] Fahrzeug {nummer}: {f.get('modell') or 'ohne Modellangabe'}, "
                          f"{len(aus)} ausgefallene Abschnitte"
                          + (": " + ", ".join(sorted(aus)) if aus else ""))
    else:
        zeilen.append("[INFO] Es hat noch kein Abruf stattgefunden")

    zeilen.append("")
    zeilen.append("Am Audi-Connector 0.3.2 GEMESSEN und deshalb dauerhaft leer:")
    zeilen.append("  Kennzeichen, Baujahr, Softwarestand, Handbremse,")
    zeilen.append("  Batteriekapazitaet und Oelstand. Der Connector fuellt diese sechs")
    zeilen.append("  Attribute an keiner Stelle - das ist kein Fehler dieses Plugins und")
    zeilen.append("  auch keiner Ihres Fahrzeugs.")
    zeilen.append("")
    zeilen.append("Nicht geprueft, weil dafuer ein Audi-Konto und ein Fahrzeug noetig sind:")
    zeilen.append("  - ob die Anmeldung an der Audi-Schnittstelle gelingt")
    zeilen.append("  - ob dieses Fahrzeug die abgefragten Werte ueberhaupt liefert")
    zeilen.append("  - ob die schreibenden Befehle am Fahrzeug die erwartete Wirkung haben")
    print("\n".join(zeilen))
    return 1 if fehler else 0


class AnmeldesperreGilt(Exception):
    """C10: die Anmeldesperre gilt - dieser Takt fragt Audi nicht."""


# C11: bis 0.9.21 lief jeder andere Aufruf als Dienst - ein vertipptes
# "--selftest" legte den laufenden Dienst still (Sollmerker entfernt) oder
# stellte einen zweiten daneben (gemessen, lauf_dienst.sh).
# AUFRUFE hiess bis 0.9.23 SCHALTER und ueberschrieb damit das gleichnamige
# Woerterbuch der Fahrzeugeinstellungen weiter oben - aktion=einstellung
# antwortete immer "Unbekannte Einstellung" (B-Nachzug 01.10.2026).
AUFRUFE = ("--einmal", "--selbsttest", "--themen", "--mqtt-leeren", "--signal-test",
           "--anmeldung-fehlt")
_SPERRE = None


def dienst_sperre():
    """C5: nicht blockierende Sperre auf dieser Datei - ein Dienst oder ein
    --einmal zur Zeit. Zwei gleichzeitige Starts ergaben bis 0.9.21 zwei
    Dienste (gemessen, 5 von 5 Runden). Die Sperre haengt an dieser Datei:
    sie liegt immer da, und es muss nichts angelegt werden.
    Rueckgabe: der Griff (haelt die Sperre), None = ein anderer haelt sie."""
    import fcntl
    try:
        griff = open(os.path.abspath(__file__), "rb")
    except OSError as err:
        sys.stderr.write("WARNUNG: Sperrdatei nicht lesbar (%s) - ohne Sperre weiter.\n" % err)
        return True
    try:
        fcntl.flock(griff.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        griff.close()
        return None
    return griff


VERVOLLSTAENDIGEN_PHP = "php"     # die Pruefstaende setzen hier eine Attrappe ein


def konfiguration_vervollstaendigen() -> str:
    """Seit 0.9.41 (Regeln/05): fehlende Vorgaben einmal in die Datei schreiben - beim Dienststart.

    Geschrieben wird ueber bin/au_vervollstaendigen.php und damit ueber au_lib.php, nicht von hier:
    ein Schreiber fuer ein Format (Bauart BLE-Scanner 1.3.40). Die Zeile mit den Namen schreibt
    au_config_vervollstaendigen() selbst ins Protokoll; hier steht nur eine Zeile, wenn der Aufruf
    scheiterte - nie ein Wert. Waehrend einer Aktualisierung (Marke) schreibt die PHP-Seite nichts;
    postinstall.sh entfernt sie vor dem Dienststart. Rueckgabe: die Ausgabezeile des Skripts oder "" (fuer die Pruefung)."""
    skript = Path(__file__).resolve().parent / "au_vervollstaendigen.php"
    try:
        r = subprocess.run([VERVOLLSTAENDIGEN_PHP, str(skript), PNAME], stdout=subprocess.PIPE,
                           stderr=subprocess.PIPE, timeout=20, check=False)
    except (OSError, subprocess.SubprocessError) as err:
        _LOG.warning("Konfiguration nicht vervollstaendigt: Aufruf von %s scheiterte (%s)", skript.name,
                     type(err).__name__)
        return ""
    zeilen = (r.stdout or b"").decode("utf-8", "replace").strip().splitlines()
    zeile = zeilen[-1] if zeilen else ""
    if r.returncode != 0 or not zeile.startswith("VERVOLLSTAENDIGEN;"):
        _LOG.warning("Konfiguration nicht vervollstaendigt: Rueckgabe %s, Ausgabe %r", r.returncode, zeile[:200])
    return zeile


def main() -> int:
    global _SPERRE
    fremd = [a for a in sys.argv[1:] if a not in AUFRUFE]
    if fremd:
        sys.stderr.write("FEHLER: unbekannter Schalter %s. Erlaubt: %s, oder ohne Schalter fuer "
                         "den Dienst. Es wurde nichts gestartet und nichts veraendert.\n"
                         % (" ".join(fremd), ", ".join(AUFRUFE)))
        return 2
    if "--themen" in sys.argv:
        return themen_ausgeben()
    if "--mqtt-leeren" in sys.argv:
        return mqtt_leeren_aufruf()
    # Gruppe 41 (Ruecktragen aus VW 0.9.33): Testmeldung an SignalBot (Knopf im Reiter Einstellungen). Ohne
    # Protokoll, ohne Sperre - er laeuft neben dem Dienst; eine Zeile fuer die Oberflaeche (au_signal_test_lesen()).
    if "--signal-test" in sys.argv:
        e, text = signal_test()
        print("SIGNAL_TEST;ERGEBNIS=%s;TEXT=%s" % (e, text))
        return 0 if e == "angenommen" else 1
    log_einrichten()
    if "--selbsttest" in sys.argv:
        return selbsttest()
    if "--anmeldung-fehlt" in sys.argv:
        if not au_anmeldung.kennung(PDATA):
            anmeldung_fehlt_melden()
        return 0
    _SPERRE = dienst_sperre()
    if _SPERRE is None:
        text = ("Ein anderer Lauf dieses Plugins (Dienst oder --einmal) haelt die Sperre - "
                "dieser Aufruf endet, ohne etwas zu tun.")
        sys.stderr.write("FEHLER: " + text + "\n")
        _LOG.warning(text)
        return 3
    # 0.9.41 (Regeln/05): fehlende Vorgaben einmal in die Datei - vor dem ersten Lesen in dienst().
    konfiguration_vervollstaendigen()
    signal.signal(signal.SIGTERM, signal_behandeln)
    signal.signal(signal.SIGINT, signal_behandeln)
    try:
        return dienst(einmal="--einmal" in sys.argv)
    except KeyboardInterrupt:
        return 0
    except Exception as err:  # noqa: BLE001
        _LOG.error("Dienst abgebrochen: %s", fehlertext(err))
        zustand_schreiben(ok=0, fehler=fehlertext(err), fehler_code=fehler_code(err))
        return 1


if __name__ == "__main__":
    sys.exit(main())
