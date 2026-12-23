#!REPLACELBPBINDIR/venv/bin/python3
"""Audi Connect - Anmeldung bei myAudi ueber den Browser (OAuth 2, Authorization Code mit PKCE).

Der Nutzer meldet sich im eigenen Browser an; das Plugin tauscht den Code gegen ein
Refresh-Token und holt damit die Zugangstoken fuer den Audi-Connector.

Aufrufe (Oberflaeche und bin/dienst.sh):
    au_anmeldung.py link   --daten DIR [--sprache de|en]
    au_anmeldung.py tausch --daten DIR      die Adresse aus dem Browser kommt ueber die Standardeingabe
    au_anmeldung.py da     --daten DIR      Rueckgabewert 0: eine Anmeldung ist gespeichert
    au_anmeldung.py passt                   Rueckgabewert 0: der installierte Connector passt
Antwort ist je eine Zeile "ANMELDUNG;ERGEBNIS=...".

Verfahren und Adressen nach audiconnect/audi_connect_ha, PR 905 (MIT).
"""

from __future__ import annotations

import base64
import hashlib
import inspect
import json
import logging
import os
import re
import secrets
import sys
import threading
import time
from pathlib import Path
from urllib.parse import parse_qs, quote, urlencode, urlparse

ADRESSE_ANMELDEN = "https://group.identity.vwgroup.io/authorize"
ADRESSE_TOKEN = "https://group.identity.vwgroup.io/oauth/token"
ADRESSE_RUECKRUF = "http://localhost:8080/myaudi-callback"
EMPFAENGER = "https://api.cariad.com"
UMFANG = "openid profile offline_access"
CLIENT = "09b6cbec-cd19-4589-82fd-363dfa8c24da@apps_vw-dilab_com"
KENNUNG_AGENT = ("Android/5.8.1 (Build 800344777.root project 'myaudi_android'.ext.buildTime) "
                 "Android/13")

GEPRUEFTE_CONNECTOREN = ("0.3.2",)
VORGANG_GILT = 900
RESERVE = 60
NEU_FRUEHESTENS = 60
FEHLER_GILT = 20
FRIST = 30

_LOG = logging.getLogger("audi")
_SCHLOSS = threading.RLock()
_UNGESCHRIEBEN: dict = {}


class AnmeldeAbbruch(Exception):
    """Ein Schritt der Anmeldung ging nicht; .ergebnis ist das Kennwort fuer die Oberflaeche."""

    def __init__(self, ergebnis: str, zusatz: str = "") -> None:
        super().__init__("%s %s" % (ergebnis, zusatz) if zusatz else ergebnis)
        self.ergebnis = ergebnis
        self.zusatz = zusatz


class ConnectorPasstNicht(Exception):
    """Der installierte Audi-Connector ist nicht der, fuer den dieser Eingriff geprueft ist."""


# ---------------------------------------------------------------------------
# Dateien
# ---------------------------------------------------------------------------
def _datei(daten) -> Path:
    return Path(daten) / "anmeldung.json"


def _vorgang(daten) -> Path:
    return Path(daten) / "anmeldung_vorgang.json"


class _Sperre:
    """Sperrt anmeldung.json gegen gleichzeitiges Schreiben von Dienst und Oberflaeche."""

    def __init__(self, daten) -> None:
        self._pfad = Path(daten) / "anmeldung.lock"
        self._fd = -1

    def __enter__(self):
        import fcntl
        self._fd = os.open(str(self._pfad), os.O_RDWR | os.O_CREAT, 0o600)
        fcntl.flock(self._fd, fcntl.LOCK_EX)
        return self

    def __exit__(self, *_):
        os.close(self._fd)


def _json_lesen(pfad: Path) -> dict:
    try:
        with pfad.open("r", encoding="utf-8") as f:
            d = json.load(f)
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _json_schreiben(pfad: Path, daten: dict) -> None:
    neben = pfad.with_name("%s.%d.tmp" % (pfad.name, os.getpid()))
    fd = os.open(str(neben), os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            fd = -1
            f.write(json.dumps(daten, ensure_ascii=False, indent=1))
            f.flush()
            os.fsync(f.fileno())
        os.replace(str(neben), str(pfad))
    except OSError:
        if fd >= 0:
            os.close(fd)
        try:
            neben.unlink()
        except OSError:
            pass
        raise


def _loeschen(pfad: Path) -> None:
    try:
        pfad.unlink()
    except OSError:
        pass


def lesen(daten) -> dict:
    """Die gespeicherte Anmeldung oder {}."""
    a = _json_lesen(_datei(daten))
    if not isinstance(a.get("refresh_token"), str) or not a["refresh_token"]:
        return {}
    if not isinstance(a.get("kennung"), str) or not a["kennung"]:
        return {}
    return a


def kennung(daten) -> str:
    return lesen(daten).get("kennung", "")


def _fortschreiben(daten, vorher: dict, **neu) -> None:
    """Aendert die gespeicherte Anmeldung nur, wenn sie noch dieselbe ist wie beim Lesen."""
    with _Sperre(daten):
        jetzt = lesen(daten)
        if jetzt.get("kennung") != vorher.get("kennung") \
                or jetzt.get("refresh_token") != vorher.get("refresh_token"):
            return
        jetzt.update(neu)
        _json_schreiben(_datei(daten), jetzt)


# ---------------------------------------------------------------------------
# Token-Endpunkt
# ---------------------------------------------------------------------------
def _anfrage(felder: dict) -> dict:
    """POST an den Token-Endpunkt. Fehlertexte tragen nur HTTP-Status und OAuth-Fehlerwort."""
    import requests
    try:
        antwort = requests.post(
            ADRESSE_TOKEN,
            data=urlencode(felder, quote_via=quote),
            headers={
                "Accept": "application/json",
                "Accept-Charset": "utf-8",
                "Content-Type": "application/x-www-form-urlencoded",
                "User-Agent": KENNUNG_AGENT,
            },
            allow_redirects=False,
            timeout=FRIST,
        )
    except requests.RequestException as err:
        raise AnmeldeAbbruch("netz", type(err).__name__) from None
    try:
        inhalt = antwort.json()
    except ValueError:
        inhalt = None
    if not isinstance(inhalt, dict):
        inhalt = {}
    if antwort.status_code == 200 and isinstance(inhalt.get("access_token"), str) \
            and inhalt["access_token"]:
        return inhalt
    wort = str(inhalt.get("error") or "")
    if not re.match(r"^[a-z_]{1,40}\Z", wort):
        wort = ""
    zusatz = ("HTTP %d %s" % (antwort.status_code, wort)).strip()
    raise AnmeldeAbbruch("abgelehnt" if wort == "invalid_grant" else "stoerung", zusatz)


def _zugangstoken(inhalt: dict) -> dict:
    try:
        dauer = int(inhalt.get("expires_in") or 3600)
    except (TypeError, ValueError):
        dauer = 3600
    return {
        "access_token": inhalt["access_token"],
        "token_type": "bearer",
        "expires_in": dauer,
        "expires_at": time.time() + max(RESERVE, dauer - RESERVE),
    }


# ---------------------------------------------------------------------------
# Anmeldung im Browser
# ---------------------------------------------------------------------------
def link_erzeugen(daten, sprache: str = "de") -> str:
    pruefwort = secrets.token_urlsafe(48)
    summe = hashlib.sha256(pruefwort.encode("ascii")).digest()
    state = secrets.token_urlsafe(24)
    adresse = ADRESSE_ANMELDEN + "?" + urlencode({
        "client_id": CLIENT,
        "audience": EMPFAENGER,
        "redirect_uri": ADRESSE_RUECKRUF,
        "response_type": "code",
        "scope": UMFANG,
        "code_challenge": base64.urlsafe_b64encode(summe).decode("ascii").rstrip("="),
        "code_challenge_method": "S256",
        "state": state,
        "ui_locales": sprache,
    }, quote_via=quote)
    try:
        Path(daten).mkdir(parents=True, exist_ok=True)
        _json_schreiben(_vorgang(daten), {"pruefwort": pruefwort, "state": state,
                                          "adresse": adresse, "ts": int(time.time())})
    except OSError as err:
        raise AnmeldeAbbruch("schreiben", type(err).__name__) from None
    return adresse


def _code_lesen(eingabe: str, state: str) -> str:
    roh = "".join(eingabe.split())
    if roh.startswith("localhost"):
        roh = "http://" + roh
    soll = urlparse(ADRESSE_RUECKRUF)
    try:
        ist = urlparse(roh)
        passt = (ist.scheme, ist.hostname, ist.port, ist.path.rstrip("/")) \
            == (soll.scheme, soll.hostname, soll.port, soll.path)
    except ValueError:
        passt = False
    if not passt:
        raise AnmeldeAbbruch("adresse")
    felder = parse_qs(ist.query)
    if not secrets.compare_digest((felder.get("state") or [""])[0].encode("utf-8"),
                                  state.encode("utf-8")):
        raise AnmeldeAbbruch("state")
    if felder.get("error"):
        raise AnmeldeAbbruch("abgebrochen")
    code = (felder.get("code") or [""])[0]
    if not code:
        raise AnmeldeAbbruch("adresse")
    return code


def tauschen(daten, eingabe: str) -> None:
    v = _json_lesen(_vorgang(daten))
    if not v.get("pruefwort") or not v.get("state"):
        raise AnmeldeAbbruch("kein_vorgang")
    try:
        alter = time.time() - int(v.get("ts") or 0)
    except (TypeError, ValueError):
        alter = -1
    if not 0 <= alter + 5 <= VORGANG_GILT + 5:
        _loeschen(_vorgang(daten))
        raise AnmeldeAbbruch("abgelaufen")
    code = _code_lesen(eingabe, str(v["state"]))
    try:
        inhalt = _anfrage({
            "client_id": CLIENT,
            "grant_type": "authorization_code",
            "code": code,
            "code_verifier": str(v["pruefwort"]),
            "redirect_uri": ADRESSE_RUECKRUF,
        })
    except AnmeldeAbbruch as err:
        if err.ergebnis == "abgelehnt":
            _loeschen(_vorgang(daten))
        raise
    _loeschen(_vorgang(daten))
    marke = inhalt.get("refresh_token")
    if not isinstance(marke, str) or not marke:
        raise AnmeldeAbbruch("ohne_refresh")
    try:
        with _Sperre(daten):
            _json_schreiben(_datei(daten), {"refresh_token": marke,
                                            "kennung": secrets.token_hex(8),
                                            "seit": int(time.time()),
                                            "erneuert": int(time.time())})
    except OSError as err:
        raise AnmeldeAbbruch("schreiben", type(err).__name__) from None
    _loeschen(Path(daten) / "token.json")


# ---------------------------------------------------------------------------
# Erneuern
# ---------------------------------------------------------------------------
def erneuern(daten) -> tuple:
    """Holt ein Zugangstoken. Rueckgabe (Zugangstoken, Kennung der Anmeldung)."""
    a = lesen(daten)
    if not a:
        raise AnmeldeAbbruch("fehlt")
    offen = _UNGESCHRIEBEN.get(a["kennung"])
    if offen and offen[0] == a["refresh_token"]:
        _speichern(daten, a, offen[1])
        a = dict(lesen(daten) or a, refresh_token=offen[1])
    if a.get("abgelehnt"):
        raise AnmeldeAbbruch("abgelehnt")
    try:
        inhalt = _anfrage({
            "client_id": CLIENT,
            "grant_type": "refresh_token",
            "refresh_token": a["refresh_token"],
            "audience": EMPFAENGER,
            "scope": UMFANG,
        })
    except AnmeldeAbbruch as err:
        if err.ergebnis == "abgelehnt":
            try:
                _fortschreiben(daten, a, abgelehnt=int(time.time()))
            except OSError as schreibfehler:
                _LOG.error("Anmeldung nicht als abgelaufen vermerkt: %s",
                           type(schreibfehler).__name__)
        raise
    neu = inhalt.get("refresh_token")
    _speichern(daten, a, neu if isinstance(neu, str) and neu else a["refresh_token"])
    return _zugangstoken(inhalt), a["kennung"]


def _speichern(daten, a: dict, marke: str) -> None:
    gespeichert = lesen(daten)
    if gespeichert.get("kennung") != a["kennung"]:
        return
    try:
        _fortschreiben(daten, gespeichert, refresh_token=marke, erneuert=int(time.time()))
        _UNGESCHRIEBEN.pop(a["kennung"], None)
    except OSError as err:
        _UNGESCHRIEBEN[a["kennung"]] = (gespeichert["refresh_token"], marke)
        _LOG.error("Das erneuerte Refresh-Token liess sich nicht speichern (%s) - der naechste "
                   "Abruf versucht es erneut. Freien Platz und Rechte von %s pruefen.",
                   type(err).__name__, _datei(daten))


# ---------------------------------------------------------------------------
# Anschluss an den Audi-Connector
# ---------------------------------------------------------------------------
def sitzungsklasse():
    """WeConnectSession des Connectors, wenn Fassung und Bauform die geprueften sind."""
    import importlib.metadata as md
    try:
        fassung = md.version("carconnectivity-connector-audi")
    except md.PackageNotFoundError:
        raise ConnectorPasstNicht("Der Audi-Connector ist nicht installiert.") from None
    if fassung not in GEPRUEFTE_CONNECTOREN:
        raise ConnectorPasstNicht(
            "Installiert ist der Audi-Connector %s, die Anmeldung ist fuer %s geprueft. "
            "Plugin neu installieren." % (fassung, ", ".join(GEPRUEFTE_CONNECTOREN)))
    try:
        from carconnectivity_connectors.audi.auth.we_connect_session_audi import WeConnectSession
    except ImportError as err:
        raise ConnectorPasstNicht("Der Audi-Connector %s laesst sich nicht laden: %s"
                                  % (fassung, err)) from err
    for name in ("login", "refresh", "_refresh_with_refresh_token"):
        f = getattr(WeConnectSession, name, None)
        if not callable(f) or list(inspect.signature(f).parameters) != ["self"]:
            raise ConnectorPasstNicht("Der Audi-Connector %s hat eine andere Bauform (%s)."
                                      % (fassung, name))
    return WeConnectSession


def einhaengen(daten) -> None:
    """Legt login() und refresh() des Connectors auf die Browser-Anmeldung um."""
    klasse = sitzungsklasse()
    from carconnectivity.errors import AuthenticationError, TemporaryAuthenticationError

    class NeuAnmelden(AuthenticationError):
        """Audi nimmt das Refresh-Token nicht mehr an."""

    class AnmeldungFehlt(AuthenticationError):
        """Es ist keine Browser-Anmeldung gespeichert."""

    class AnmeldungNetz(TemporaryAuthenticationError):
        """Der Anmeldedienst war nicht erreichbar."""

    class AnmeldungStoerung(TemporaryAuthenticationError):
        """Der Anmeldedienst antwortete mit einem anderen Fehler."""

    arten = {"abgelehnt": NeuAnmelden, "fehlt": AnmeldungFehlt, "netz": AnmeldungNetz}

    def holen(sitzung) -> None:
        letzter = getattr(sitzung, "_au_fehler", None)
        if letzter and 0 <= time.monotonic() - letzter[0] < FEHLER_GILT \
                and letzter[2] == kennung(daten):
            raise letzter[1]
        try:
            token, wer = erneuern(daten)
        except AnmeldeAbbruch as err:
            fehler = arten.get(err.ergebnis, AnmeldungStoerung)(
                ("Anmeldedienst von Audi: %s %s" % (err.ergebnis, err.zusatz)).strip())
            sitzung._au_fehler = (time.monotonic(), fehler, kennung(daten))
            raise fehler from None
        sitzung._au_fehler = None
        sitzung._au_geholt = time.monotonic()
        sitzung.token = token
        sitzung.metadata["au_anmeldung"] = wer
        sitzung.last_login = time.time()

    def refresh(self) -> None:
        with _SCHLOSS:
            wer = kennung(daten)
            if wer and self.metadata.get("au_anmeldung") == wer and self.access_token \
                    and not self.expired:
                return
            self.token = None
            holen(self)

    def login(self) -> None:
        with _SCHLOSS:
            geholt = getattr(self, "_au_geholt", None)
            if geholt is not None and self.access_token \
                    and self.metadata.get("au_anmeldung") == kennung(daten) \
                    and time.monotonic() - geholt < NEU_FRUEHESTENS:
                return
            holen(self)

    klasse.login = login
    klasse.refresh = refresh
    klasse._refresh_with_refresh_token = refresh


# ---------------------------------------------------------------------------
# Kommandozeile
# ---------------------------------------------------------------------------
def _antwort(ergebnis: str, **felder) -> int:
    print(";".join(["ANMELDUNG", "ERGEBNIS=" + ergebnis]
                   + ["%s=%s" % (k, v) for k, v in felder.items() if v]))
    return 0 if ergebnis == "ok" else 1


def main(argumente) -> int:
    import argparse
    p = argparse.ArgumentParser(prog="au_anmeldung.py")
    p.add_argument("was", choices=("link", "tausch", "da", "passt"))
    p.add_argument("--daten", default="")
    p.add_argument("--sprache", choices=("de", "en"), default="de")
    a = p.parse_args(argumente)
    if a.was != "passt" and not a.daten:
        p.error("--daten fehlt")
    try:
        if a.was == "da":
            return 0 if lesen(a.daten) else 1
        if a.was == "passt":
            sitzungsklasse()
            return _antwort("ok")
        if a.was == "link":
            return _antwort("ok", ADRESSE=link_erzeugen(a.daten, a.sprache))
        tauschen(a.daten, sys.stdin.read(8192))
        return _antwort("ok")
    except AnmeldeAbbruch as err:
        return _antwort(err.ergebnis, ZUSATZ=err.zusatz)
    except ConnectorPasstNicht as err:
        return _antwort("passt_nicht", ZUSATZ=" ".join(str(err).split()))


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
