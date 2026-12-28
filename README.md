# LoxBerry-Plugin: Audi Connect

Version 0.9.59 · LoxBerry ab 3.0 · PHP 7.4 und 8.4

Bindet **Audi-Fahrzeuge** über das myAudi-Konto an Loxone an: Ladezustand,
Tankfüllstand, Reichweite (elektrisch und Verbrenner getrennt), Kilometerstand,
Verriegelung, Türen und Fenster — auch **welche** offen stehen —, Licht,
Fahrzeugzustand, Klimatisierung samt Zonen und Klartext, Scheibenheizung,
Ladewerte, Batterietemperatur, Standort mit Geofence sowie Inspektions- und
Ölservice-Fristen. Auf Wunsch lassen sich Klimatisierung, Ladevorgang,
Ladegrenze, Ladestrom, Scheibenheizung und neun Fahrzeugeinstellungen schalten
— und, eigens freizugeben, Ver- und Entriegeln, Hupe und Lichthupe.

Es arbeitet mit allen vernetzten Audi: **e-tron, Hybride und Verbrenner**. Beim
Verbrenner bleiben die elektrischen Werte leer, beim Plug-in-Hybrid führt das
Plugin beide Antriebe getrennt.

> **Ungeprüft, mit einem zweiten Vorbehalt.** Das Plugin wurde ohne
> myAudi-Konto und ohne Fahrzeug gebaut. Ob die Anmeldung gelingt, ob ein
> bestimmtes Fahrzeug alle abgefragten Werte liefert und ob die schreibenden
> Befehle die erwartete Wirkung haben, ist **nicht** geprüft. Alles übrige ist
> es — und zwar gegen den **Quelltext der festgenagelten Bibliotheksfassung**.
> Der zweite Vorbehalt steht weiter unten. Schreibende Befehle sind ab Werk
> gesperrt, eingreifende noch einmal gesondert.

## Neu in 0.9.59

- **Dieselbe Störung nur einmal gemeldet:** Eine anhaltende Störung bei Audi steht nach einem Neustart des LoxBerry, einem Neustart des Dienstes oder einem Update nicht noch einmal im Benachrichtigungsbereich, auch wenn die Uhr des LoxBerry nach dem Start noch nachgeht. Eine neue Meldung gibt es erst, wenn dazwischen ein Abruf gelungen ist.
- **Zweite Störung nicht mehr verschluckt:** Zwischen zwei Meldungen über gescheiterte Abrufe liegen mindestens sechs Stunden. Begann in dieser Zeit eine neue Störung, wurde sie bisher nie gemeldet. Jetzt kommt die Meldung nach Ablauf der sechs Stunden, wenn die Störung dann noch andauert.
- **Zugangsdaten gelöscht ist keine Störung:** Wer Zugangsdaten und Anmeldung bewusst löscht oder sich noch nie angemeldet hat, bekommt keine Fehlermeldung „Anmeldung bei myAudi fehlt“ mehr. Oberfläche, Protokoll und Healthcheck sagen es weiterhin. Gemeldet wird es bei bestehenden Anlagen, in denen noch E-Mail und Passwort stehen, und bei einer beschädigten Datei.
- **Vorübergehende Störung beim Start:** Ist Audi oder das Internet beim Start des Dienstes nicht erreichbar, kam bisher bei jedem neuen Versuch eine Meldung. Jetzt kommt eine einzige, und erst, wenn drei Versuche gescheitert sind und seit zehn Minuten keiner gelang. Der Dienst versucht es auch dann jede Minute weiter, wenn er sofort nach dem Start scheitert.
- **Ansagen und SignalBot:** Steht dieselbe Meldung mehrfach in der Warteliste, geht sie nur einmal hinaus. Was während einer laufenden Ansage dazukommt, geht gleich danach hinaus und bleibt nicht liegen. Tritt dieselbe Störung nach einer Entwarnung bald wieder ein und hält an, kommt die zweite Meldung, sobald die eingestellte Sperre („Dieselbe Meldung frühestens wieder nach“) vorbei ist; bisher blieb sie aus. Wird eine Meldung eingeschaltet, während die Störung schon besteht, kommt sie nach der üblichen Wartezeit einmal; bisher blieb sie aus. Wer die Ansage ausschaltet, während eine Meldung noch auf das Ende der Sperre wartet, bekommt sie über SignalBot, sofern das eingeschaltet ist.
- **„Kabel vergessen“ nach dem Wiedereinschalten:** War die Warnung einige Zeit abgeschaltet und das Auto inzwischen unterwegs, blieb nach dem Einschalten die erste Warnung aus. Jetzt beginnt die Standzeit mit dem Einschalten neu.
- **„Kabel vergessen“ bei voller oder schreibgeschützter Speicherkarte:** Auch dann kommt die Warnung nur einmal und nicht jede Stunde.
- **Anmeldesperre auch bei voller oder schreibgeschützter Speicherkarte:** Nach fünf abgewiesenen Anmeldungen fragt der Dienst nicht mehr bei Audi nach, bis Sie sich neu anmelden. Ließ sich der Datenordner nicht beschreiben, versuchte er es bisher weiter; das kann zu einer Kontosperre führen.
- **Ein Neustart verschluckt keine Meldung mehr und wiederholt keine:** Startete der Dienst während einer Störung neu, etwa nach einem Update oder einem Stromausfall, blieb eine Meldung aus, die noch bevorstand oder auf das Ende der Sperre wartete. Jetzt kommt sie, und was schon gemeldet war, kommt nicht noch einmal. Das gilt für ausbleibende Daten, offene oder unverriegelte Fahrzeuge, eingeschaltetes Licht und das Ende einer Ladung. Wer den Dienst selbst anhält, setzt die Meldungen zurück.
- **Meldungen an SignalBot, wenn der MQTT-Broker gerade nicht erreichbar ist:** Bisher ging eine solche Meldung verloren. Jetzt kommt sie nach, sobald der Broker wieder da ist und die Störung noch besteht. Das gilt auch für „Kabel vergessen“. Ist der LoxBerry so ausgelastet, dass eine Ansage oder Meldung nicht rechtzeitig fertig wird, holt das Plugin sie ebenfalls nach.
- **Sperren bei beschädigter Merkdatei:** Ist die Datei der Anmeldesperre oder der S-PIN-Sperre leer oder nicht lesbar, gilt die Sperre. Bisher war sie damit aufgehoben. Die Anmeldesperre endet wie immer mit einer neuen Anmeldung, die S-PIN-Sperre nach einer Stunde.
- **Healthcheck bei voller oder gesperrter Speicherkarte:** Lassen sich Daten- oder Konfigurationsordner des Plugins nicht beschreiben, nennt der Healthcheck das jetzt als Warnung.
- **LoxBerry-Benachrichtigung geht nicht mehr verloren:** Nimmt der Webserver des LoxBerry sie gerade nicht an, etwa kurz nach einem Stromausfall, versucht es das Plugin später erneut.

## Neu in 0.9.58

- **Healthcheck in allen Plugins gleich:** Der Healthcheck läuft jetzt über ein gemeinsames Modul. Die Meldungen gibt es in Deutsch und Englisch, ein Fehler nennt den Namen des Plugins, und bricht die Selbstprüfung ab, steht das da statt eines Fragezeichens. Fehlende Haken im MQTT-Gateway V2 sind nur noch ein Hinweis, keine Warnung mehr.
- **Healthcheck erkennt mehr:** Beschädigte Einstellungen und eine gesperrte Anmeldung sind ein Fehler. Eine fehlende S-PIN ist eine Warnung, wenn Befehle eingeschaltet sind, die sie brauchen.
- Fehlt in der `general.json` die Angabe, ob das MQTT-Gateway von selbst startet (LoxBerry 3.0), gilt es jetzt wie bei LoxBerry selbst als eingeschaltet. Bisher meldete das Plugin dort zu Unrecht, das Gateway sei aus.
- Lässt sich der Dienst nicht starten, meldet der Healthcheck das als Fehler und nicht als „angehalten“.
- Fehlende oder beschädigte Zugangsdaten holt die Seite des Plugins beim Öffnen aus der Zweitschrift zurück.
- Geänderte Zugangsdaten stehen sofort auch in der Zweitschrift, nicht erst nach dem nächsten Update.
- Gelöschte Zugangsdaten kommen mit dem nächsten Update nicht mehr zurück.
- Bricht die Installation der Python-Umgebung beim Update ab und gelingt sie im zweiten Anlauf, startet der Dienst danach wieder von selbst.
- Während einer Aktualisierung fassen „Starten“ und „Neu starten“ den Dienst nicht an und sagen es. Die Installation startet ihn am Ende selbst, wenn er vorher lief; „Anhalten“ wirkt weiterhin und gilt auch danach.
- Wird eine abgebrochene Aktualisierung wiederholt, etwa nach einem Stromausfall, kommen Einstellungen und Daten auf den Stand davor zurück.
- Springt die Uhr des LoxBerry während einer Aktualisierung zurück, ruht der Hintergrundlauf trotzdem bis zu ihrem Ende. Bisher konnte er mitten in der Aktualisierung anlaufen.

## Neu in 0.9.57

- **LoxBerry-Healthcheck:** Gelingt die Anmeldung, das Konto führt aber kein Fahrzeug, und war noch nie eines bekannt, meldet das Plugin eine Warnung mit genau diesem Grund. Bisher stand dort „kein gelungener Abruf“, und frühestens nach einer Stunde wurde daraus ein Fehler samt LoxBerry-Benachrichtigung. In diesem Fall verlangt der Healthcheck auch keine Haken im MQTT-Gateway V2. War schon ein Fahrzeug bekannt, bleibt es beim Fehler, und die Meldung nennt den Grund.

## Neu in 0.9.56

- **Berichtigt – Aufträge aus der Warteschlange:** Lässt sich eine Auftragsdatei nicht aus der Warteschlange nehmen (etwa wegen falscher Dateirechte), wird der Auftrag nicht mehr ausgeführt, sondern im Protokoll gemeldet. Bisher wäre er bei jedem Durchgang erneut ausgeführt worden. Ein Befehl, der älter als fünf Minuten ist, etwa nach einem Neustart, wird ebenfalls abgelehnt.
- **Berichtigt – Entfernen eines anderen Plugins:** LoxBerry ruft beim Entfernen eines Plugins auch die Entfernungsskripte der Plugins auf, deren Name gleich beginnt. Dieses Plugin prüft jetzt, ob es selbst gemeint ist, und tut sonst nichts.
- Das Dienstskript erkennt das LoxBerry-Verzeichnis nur noch an, wenn darin `config/system/general.json` liegt.
- Ein angehängter Zeilenumbruch wird in geprüften Eingaben nicht mehr hingenommen.
- **Neu – Reiter Schaubild:** Er zeigt jedes Fahrzeug von oben mit Türen, Fenstern und Ladekabel, den Ladestand mit Ladegrenze und Reichweite und den Verlauf der letzten sieben Tage; die Ladegrenze lässt sich im Verlauf ziehen. Schalten aus dem Schaubild ist ab Werk aus, die Haken für schreibende und eingreifende Befehle gelten weiter; der Probelauf zeigt, was gesendet würde. Darunter stehen die letzten 20 Befehle mit Quelle und Ergebnis.
- Beschriftungen sind mit ihrem Eingabefeld verbunden: Ein Klick auf den Text setzt den Cursor in das Feld, und ein Vorleseprogramm nennt es.
- Kommt ein Eingabewert als Liste statt als Text, antwortet das Plugin mit „400“ und einer Erklärung statt mit einer PHP-Meldung.
- Reiter *Test*: Ist ein Eintrag der Sprachausgabe ungültig, nennt die Prüfzeile ihn samt Grund. Bisher stand dort nur, dass die Ansage aus ist.

## Neu in 0.9.55

- **Behoben – Anmeldung bei myAudi (nach dem Update einmal nötig):** Audi nimmt die bisherige Anmeldung mit E-Mail und Passwort durch ein Programm nicht mehr an und antwortet mit `400 {"error":"invalid assertion headers"}`: Der alte Anmeldedienst verlangt einen Echtheitsnachweis der myAudi-App, den dieses Plugin nicht hat und nicht nachbildet. Die Anmeldung geschieht jetzt im eigenen Browser: im Reiter *Einstellungen* unter „Bei myAudi anmelden“ die *Anmeldung beginnen*, die Anmeldeseite von Audi öffnen, sich dort anmelden, danach die ganze Adresse aus der Adresszeile einfügen (der Browser kann diese Seite nicht laden, das ist richtig so) und die *Anmeldung abschließen*. Auch eine Zwei-Faktor-Bestätigung geht damit.
- **Geändert – E-Mail und Passwort sind nicht mehr nötig.** Schon gespeicherte bleiben liegen, bis sie im Reiter *Einstellungen* geleert oder gelöscht werden. Die S-PIN wird weiter für Ver- und Entriegeln gebraucht.
- **Bestehende Anlagen:** Ohne die neue Anmeldung versucht der Dienst keine mehr, hält an und sagt es (Oberfläche, Protokoll, Benachrichtigung, `GRUND=7`, Healthcheck). Die zuletzt geholten Werte bleiben mit `OK=0` stehen.
- **Anmeldung abgelaufen oder widerrufen:** eigene Meldung und `GRUND=2`; der Dienst fragt dann nicht weiter nach. Eine Netzstörung oder ein Fehler bei Audi löscht die Anmeldung nie.
- **Sichern und Zurückspielen** nehmen die Anmeldung mit; ältere Sicherungen gelten weiter. Der Knopf *Anmeldung neu erzwingen* heißt jetzt *Zugangstoken verwerfen*, weil die Anmeldung dabei erhalten bleibt.
- **Behoben – Reihenfolge der Befehle:** Warteten mehrere Befehle gleichzeitig, arbeitete der Dienst sie in zufälliger Reihenfolge ab; aus „aus“ und dann „ein“ konnte „aus“ als letzter Befehl werden. Jetzt gilt die Reihenfolge, in der sie kamen.
- **Behoben – Dienst endet sofort:** Nach dem Anhalten blieb der Dienst stehen, bis ein Zeitgeber der Bibliothek ablief; *Dienst anhalten* dauerte deshalb bis zu zehn Sekunden und beendete ihn hart. Er wird jetzt mit abgebrochen.
- Reiter *Test*: neue Zeilen „Ist eine Anmeldung bei myAudi gespeichert?“, „Passt die Anmeldung zum installierten Audi-Connector?“ und „Ist die Anmeldedatei vor fremden Blicken geschützt?“.
- Gemessen auf dem Arbeitsrechner (WSL) mit der echten Bibliothek gegen einen nachgebauten Anmelde- und Fahrzeugdienst. **Nicht gemessen:** die Anmeldung an einem echten myAudi-Konto mit diesem Plugin und der Lauf am Gerät.

## Neu in 0.9.54

- Gemeinsames Sprachmodul 1.5.1 (Beitrag von Liver64, AWM-Abfuhr PR #4): Ist das Plugin Sonos4Lox auf demselben LoxBerry installiert und sind dort Zonen eingerichtet, wird die Sonos-Zone (Sprachausgabe und weitere Ausgabeziele) aus einer Liste gewählt statt von Hand eingetippt. Ohne Sonos4Lox bleibt das Eingabefeld. Ein gespeicherter Zonenname, den Sonos4Lox nicht mehr kennt, bleibt erhalten und wählbar.
- Interne Verweise in Kommentaren vereinheitlicht; am Verhalten ändert sich nichts.
- In der Oberfläche fehlte an einzelnen Stellen das Leerzeichen zwischen zwei Angaben, weil PHP den Zeilenumbruch hinter `?>` verschluckt (etwa „Zustandaus“ statt „Zustand aus“); berichtigt.

## Neu in 0.9.52

- **Themen-Präfix auf einem gemeinsamen Bereich (Entscheidung des Hausherrn 23.11.2026 „Nur gemeinsame Bereiche“):** Ein MQTT-Präfix, das einer der gemeinsamen Bereiche unter `haus/` ist oder darin beginnt (`haus/<bereich>` bzw. `haus/<bereich>/…` für abfahrt, abfuhr, alarm, ansage, anwesenheit, energie, fahrzeug, kalender, klima, pv, raumklima, sonne, speicher, strompreis, szene, tag, tuer, usv, wetter), weisen Speichern im Reiter *MQTT* und das Zurückspielen einer Sicherung jetzt mit Namen ab: Dort liefern die Plugins einander Zustände ohne eigenes Präfix. `haus` allein und andere Präfixe unter `haus/` (etwa `haus/fenster`) bleiben erlaubt; Groß und Klein zählen wie bei MQTT. Ist ein solches Präfix schon gespeichert, ändert sich am Betrieb nichts – das Plugin sendet weiter darunter, nennt es einmal im Protokoll, und der Reiter *Test* zeigt die Zeile „Liegt das Themen-Präfix außerhalb der gemeinsamen Bereiche unter haus/?“ rot. Liste und Texte kommen aus dem gemeinsamen Modul `haus_bereiche.php` bzw. `haus_bereiche.py` im Dienst.
- **Meldungen an SignalBot über das gemeinsame Modul (Entscheidung des Hausherrn 24.11.2026):** Die Haken unter *Meldungen an SignalBot* bleiben, wie sie gespeichert sind. Die Nachricht geht jetzt unter `haus/meldung/audiconnect` an SignalBot (Dienst → Brücke `bin/au_ansage.php` → `meldung.php`) und nicht mehr über `<präfix>/befehl/plugin/audiconnect`. Nötig ist SignalBot ab 0.9.44 mit „Meldungen unter haus/meldung annehmen“; nach einem Update schaltet SignalBot das selbst ein, wenn dort schon ein Plugin freigegeben ist. Das Feld *MQTT-Thema von SignalBot* entfällt. Je Ereignis und Fahrzeug höchstens eine Meldung je Stunde, insgesamt höchstens 10 je Stunde, darüber eine Sammelzeile. Die Testmeldung läuft über das Modul.
- Gemeinsames Sicherungsmodul auf 1.3.0 nachgezogen (Einheitlichkeit, wie in der Welle Lade-Beanstandungen); am Verhalten von „Einstellungen sichern“ und „Einstellungen zurückspielen“ ändert sich nichts.

## Neu in 0.9.51

- Gemeinsames Sprachmodul 1.5.0 (Entscheidung des Hausherrn 22.11.2026): Die Nachtruhe der Ansagen kann an Nicht-Schultagen (Samstag, Sonntag, Feiertage, Ferien) später enden. Neues Feld „Nachtruhe an Nicht-Schultagen bis“ bei „Wann gesprochen wird“, ab Werk leer: Dann gilt die Zeit, die im Plugin Ferien und Feiertage eingestellt ist (MQTT-Thema `haus/ansage/nachtruhe_frei_bis`); ohne sie endet die Nachtruhe wie an Schultagen. Ob heute ein Schultag ist, sagt `haus/kalender/heute/frei` (nur bei `haus/kalender/datum` = heute); ohne diese Aussage zählen nur Samstag und Sonntag. Dringende Ansagen übergehen die Nachtruhe wie bisher. Ohne Vorgabe und ohne eigene Zeit ändert sich nichts.
- Reiter Test: neue Zeile zum Ende der Nachtruhe an Nicht-Schultagen (Quelle der Zeit, Art des heutigen Tages).
- Die Warnung „Kabel vergessen“ am Morgen kommt an Nicht-Schultagen erst nach dem späteren Ende der Nachtruhe und wird bis dahin nicht verbraucht. Die Regeln für heute fragt das Plugin nur am Vormittag und nur, wenn es sonst warnen würde (über die Brücke bin/au_ansage.php und das Sprachmodul).
- Meldung bei abgewiesener Anmeldung (wie Skoda Connect NG 0.9.53 und BYD-Autos 0.9.48): Statt bestimmt „Benutzername oder Passwort stimmen nicht“ nennt das Plugin jetzt den Text des Fehlers (AuthenticationError der Bibliothek carconnectivity-connector-audi; E-Mail-Adressen unkenntlich, der Teil einer Adresse hinter `?` oder `#` entfernt, eine Zeile, höchstens 200 Zeichen) und das Passwort des myAudi-Kontos als einen möglichen Grund unter mehreren. Ob die Anmeldung an den Zugangsdaten oder an einer Änderung bei Audi scheitert, lässt sich aus dem Fehler allein nicht unterscheiden. Wann die Bibliothek diesen Fehler wirft, ist nicht gemessen.

## Neu in 0.9.50

- **Geändert – Fahrzeugname unter `haus/fahrzeug/` nach der gemeinsamen Namensregel (Entscheidung des Hausherrn 22.11.2026):** Der Name entsteht jetzt wie in allen Plugins: klein, Umlaute ausgeschrieben, jede Folge anderer Zeichen außer a–z, 0–9, `_` und `-` wird ein einziges `_`, ein `_` am Anfang und am Ende fällt weg, höchstens 40 Zeichen. Bisher wurde jedes Zeichen einzeln ersetzt. **Ein Fahrzeugname mit mehreren Leer- oder Sonderzeichen hintereinander oder mit solchen Zeichen am Anfang oder Ende ändert sich deshalb** (Beispiel: „Mein Auto (2)“ war `mein_auto__2_`, ist jetzt `mein_auto_2`); ein `-` bleibt wie bisher stehen. Nach dem Update leert das Plugin einmal die zurückbehaltenen Themen unter dem alten Namen (nicht, wenn dort der Zähler einer anderen Linie läuft). Wer den Namen in einem anderen Plugin (Abfahrts-Assistent, Marstek Venus, Dashboard) oder in Loxone eingetragen hat, trägt den neuen ein. Gemessen auf dem Arbeitsrechner; am Gerät nicht gemessen.

## Neu in 0.9.49

- Die Kopfzeile zeigt jetzt die installierte Fassung, einheitlich in allen Plugins.

## Neu in 0.9.48

- **Neu – Prüfzeile „Ist die Systemuhr synchron?“ (gemeinsames Uhrmodul):** Der Reiter „Test“ vergleicht die Systemuhr des LoxBerry mit der Kopfzeile Date der Antworten von der Audi-Cloud und meldet nur: Haken bis 30 s Abweichung, gelber Punkt darüber, ohne Messung „nicht feststellbar“. `timedatectl` steht nur als Hinweis dabei. Die letzte Abweichung liegt in `data/plugins/audiconnect/uhr.json`; dafür liest das Plugin bei den Anfragen der Bibliothek carconnectivity an vwgroup.io, cariad.digital, vwg-connect.com, vwapps.io und audi.com (nur lesend mitgelesen) die Kopfzeile Date mit, am Abruf selbst ändert sich nichts. Ob eine falsche Uhr die Anmeldung bricht, ist nicht gemessen. Gemessen auf dem Arbeitsrechner: Selbsttest des Moduls unter PHP 7.4, 8.4 und 8.5 und mit Python, Kreuzprobe PHP/Python, Syntax aller geänderten Dateien; der Weg über die Bibliothek gegen einen Gegenserver in WSL (carconnectivity 0.11.10, Connector Audi 0.3.2); die Messung gegen die echte Cloud und am Gerät ist nicht gemessen.

## Neu in 0.9.47

- **Behoben – Takt lief während des Updates:** Während einer Aktualisierung ruht jetzt der Minutentakt, bevor irgendetwas angelegt wird. Bis 0.9.46 lief er in der Lücke zwischen dem Löschen der alten Fassung und `postinstall.sh` und legte im Datenordner `befehle/` neu an. Ist die Marke eine Stunde oder älter, liegt sie in der Zukunft oder enthält sie keine Unixzeit, gilt sie nicht, damit eine abgebrochene Aktualisierung den Takt nicht dauerhaft stilllegt. Alle Plugins dieser Reihe fragen die Marke mit demselben Block ab. Es wirkt schon beim Update auf diese Fassung, denn der Installer legt die Takte der neuen Fassung vor der Lücke an, und das `preupgrade.sh` der neuen Fassung legt die Marke an. Gemessen in einer Nachstellung des Update-Ablaufs auf dem Arbeitsrechner (WSL); am Gerät nicht gemessen.
- **Geändert – Befehlsbrücke 1.0.3:** Während einer Aktualisierung legen Wächter und Start der Befehlsbrücke nichts mehr an. Bis 1.0.2 entstanden in der Lücke `befehle/`, die Optionsdateien und die Sperrdatei, bevor die Marke den Start abwies. Gemessen in einer Nachstellung auf dem Arbeitsrechner (WSL); am Gerät nicht gemessen.
- **Geändert – Prüfung der Sprachausgabe über das gemeinsame Sprachmodul 1.4.4:** Das Lesen der Einstellungen und der Weg zur Laufzeit (Ansagen, Testansage, Prüfzeile) prüfen die Sprachausgabe jetzt gleich: unbekannte Einträge werden verworfen und genannt, eine ungültige Einstellung gilt in beiden Wegen als aus; bis 0.9.46 reichte der Weg zur Laufzeit sie ungeprüft weiter. Eine vorhandene, aber nicht als Feld gespeicherte Einstellung gilt jetzt auch zur Laufzeit als ungültig und damit als aus; bis 0.9.46 war die Sprachausgabe dort ab Werk an. Der Reiter „Test“ nennt die Lage mit den gemeinsamen Sätzen des Moduls, das Protokoll einmal je Änderung. Ein Sprachtext, den nur die frühere eigene Prüfung brauchte, ist entfallen. Gemessen mit Handproben auf dem Arbeitsrechner unter PHP 7.4 und 8.4 (gültiger Block, unbekannter Eintrag, ungültiger Wert, beides, ohne Block); am Gerät nicht gemessen.

## Neu in 0.9.46

- **Verhalten geändert – unbekannter Eintrag im Block der Sprachausgabe:** Steht in den gespeicherten Einstellungen im Block `tts` ein Eintrag, den diese Fassung nicht kennt (etwa aus einer Bearbeitung von Hand), wird nur dieser Eintrag verworfen und mit seinem Namen gemeldet (im Reiter „Test“ in der Zeile der Sprachausgabe), nie mit seinem Wert. Die übrigen Einstellungen der Sprachausgabe gelten weiter, und die hinterlegten Sprechtoken bleiben erhalten, auch beim Zurückspielen einer Sicherung. Bisher las die Einstellungsseite den Block in diesem Fall ohne Meldung als ausgeschaltet, und nach dem Zurückspielen waren die Sprechtoken leer. Beim nächsten Speichern fällt der unbekannte Eintrag aus der Datei weg. Ein ungültiger Wert eines bekannten Eintrags weist den Block weiterhin als Ganzes ab. Steht ein solcher Wert in einer Sicherungsdatei, wird die ganze Datei abgewiesen, die Einstellungen bleiben unverändert, und die Meldung nennt den Eintrag und den Grund – wie bisher. Gemessen auf dem Arbeitsrechner unter PHP 7.4 und 8.4 an einer nachgestellten Konfiguration und Sicherung; am Gerät nicht gemessen.
- **Einstellungen sichern und zurückspielen mit dem gemeinsamen Sicherungsmodul 1.2.11 statt 1.2.9:** Neu in 1.2.10 ist, dass ein leerer Wert auch in einem Teil der Sicherung, der nur aus einem einzelnen Wert besteht (etwa einem Zugangsschlüssel in einer eigenen Datei), einen gesetzten Wert nicht mehr überschreibt; er bleibt stehen und wird in der Meldung genannt. Dieses Plugin führt keinen solchen Teil; an seinem Verhalten ändert sich dadurch nichts. Gemessen mit dem Prüfstand auf dem Arbeitsrechner unter PHP 7.4 und 8.4 (3 Vorfassungen zurückgespielt). Am Gerät nicht gemessen.
- **Sicherungsmodul 1.2.11:** Wandelt ein Plugin beim Zurückspielen eine Sicherung aus einer Textdatei um, sagt die Meldung das jetzt mit einem gemeinsamen Satz, und Mängel darin werden in allen Plugins mit denselben Bezeichnungen genannt. Dieses Plugin wandelt keine Textdateien um; an seinem Verhalten ändert sich dadurch nichts. Gemessen mit dem Prüfstand auf dem Arbeitsrechner unter PHP 7.4 und 8.4. Am Gerät nicht gemessen.

## Neu in 0.9.45

- **Verhalten geändert – Einstellungen sichern und zurückspielen mit dem gemeinsamen Sicherungsmodul 1.2.9 statt 1.2.2:**
  - Eine Sicherungsdatei, die ein Editor mit einer unsichtbaren Markierung am Anfang (UTF-8-BOM) gespeichert hat, wird jetzt gelesen wie ohne sie. Bis 0.9.44 wurde sie als nicht lesbare Sicherung abgewiesen.
  - Einträge der geltenden Einstellungen, die diese Fassung nicht kennt (etwa aus einer Bearbeitung von Hand), fallen beim Zurückspielen weiter weg, werden jetzt aber mit ihrem Namen genannt, nie mit ihrem Wert. Bis 0.9.44 fielen sie still weg.
  - Jede unbekannte Einstellung wird in der Meldung genau einmal genannt.
  - Die übrigen Neuerungen der Modulfassungen bis 1.2.9 betreffen Fähigkeiten, die dieses Plugin nicht nutzt; an ihm ändert sich dadurch nichts.
- **Knopf „Dokumentation“:** `plugin.cfg` nennt jetzt `WEBSITE=` mit diesem Repository; LoxBerry übernimmt die Adresse bei der Installation und zeigt sie in der Plugin-Verwaltung als Knopf.
- Sicherungen der früheren Fassungen werden weiter angenommen wie bisher; gemessen mit dem Prüfstand auf dem Arbeitsrechner unter PHP 7.4 und 8.4, der über einen Webserver die echten Knöpfe drückt und 3 Vorfassungen zurückspielt. Am Gerät nicht gemessen.

## Neu in 0.9.44

- **Verhalten geändert – Einstellungen sichern und zurückspielen nach der gemeinsamen Vorlage:** Die Knöpfe im Reiter *Einstellungen* arbeiten jetzt mit demselben Sicherungsmodul wie die übrigen Plugins dieser Reihe. Für den Anwender ändert sich:
  - Die Sicherungsdatei trägt im Kopf wie bisher das Kennzeichen des Plugins (`_plugin` = `audiconnect`) und neu die Fassung (`_fassung`). Eine Datei eines anderen Plugins und eine Datei ohne Kennzeichen werden als Ganzes abgewiesen; es ändert sich dann nichts. Sicherungen dieses Plugins von 0.9.12 bis 0.9.43 tragen das Kennzeichen schon und werden weiter angenommen. Sicherungen von 0.9.10 und 0.9.11 hatten gar keinen Kopf; sie lassen sich von einer fremden Datei nicht sicher unterscheiden und werden seit dieser Fassung abgewiesen (bis 0.9.43 wurden sie angenommen).
  - Eine Einstellung, die diese Fassung nicht kennt, wird nicht übernommen und mit ihrem Namen gemeldet, nie mit ihrem Wert – oben in der Datei, in der Sprachausgabe (`tts`), in den Regeln der Sprachausgabe (`ansage_regeln`) und bei den Zugangsdaten (`zugang`). Die übrigen Einstellungen werden zurückgespielt. Bis 0.9.43 wies ein unbekannter Name oben, in der Sprachausgabe und in den Regeln die ganze Datei ab, während einer bei den Zugangsdaten still wegfiel.
  - Ein leerer Wert in der Sicherung überschreibt keinen bestehenden; der bisherige Wert bleibt, und die Meldung nennt den Namen. Bisher galt das nur für die beiden Token und die E-Mail.
- Unverändert: Eine Datei mit einem unzulässigen Wert ändert gar nichts, und alle Beanstandungen werden genannt; eine Datei, die ein Sprechtoken trägt, wird abgewiesen. Beide Token und die Zugangsdaten des myAudi-Kontos gehören in die Datei, die Sprechtoken und das Merkmal gegen fremde Formulare nicht. Einstellungen, die eine Sicherung einer älteren Fassung noch nicht kennt (Sprachausgabe seit 0.9.25, Haus-Themen und Kabel-Warnung seit 0.9.30/0.9.32), behalten ihren Wert, und die Meldung nennt sie; jede andere fehlende Einstellung ist eine Beanstandung. Nach dem Zurückspielen zieht die Zweitschrift mit, der Dienst wird nachgezogen, und die Meldung sagt, was mit ihm geschah.
- **Klartexte über MQTT:** Die Seite „Einbindung in Loxone“ sagte, das MQTT-Gateway lege die Virtuellen Texteingänge selbst an. Das ist nicht gemessen; jetzt steht dort, sie in Loxone Config mit genau dem Titel anzulegen – das Gateway ordnet nur über den Namen zu.
- **Verhalten geändert – Zurückspielen nur mit Haken:** Zwischen dem Feld für die Sicherungsdatei und dem Knopf „Einstellungen zurückspielen“ steht ein Haken „Ja, die geltenden Einstellungen durch die Sicherung ersetzen“, ab Werk aus. Ohne ihn wird die Datei nicht gelesen und nichts geändert, und die Meldung sagt es. Haken, Text und die Prüfung der hochgeladenen Datei (über das Formular gekommen, höchstens 256 KB) kommen aus dem gemeinsamen Sicherungsmodul 1.1.0 und sind in allen Plugins dieser Reihe gleich.
- **Gemeinsames Sicherungsmodul 1.2.0:** Das Modul kann jetzt, was einzelne Plugins dieser Reihe bisher selbst darum herum gebaut haben (Entscheidung „Einheitlichkeit“). Die Prüfung „die Datei trägt ein Sprechtoken“ liest den Block der Datei jetzt über das Modul statt über eine eigene Umgehung; am Verhalten ändert sich nichts.
- **Gemeinsames Sicherungsmodul 1.2.1:** Ein Vermerk, der nie aus einer Sicherungsdatei kommt (etwa, dass ein Sprechtoken aus einem Nachbar-Plugin übernommen wurde), behält beim Zurückspielen seinen geltenden Wert. An diesem Plugin ändert sich dadurch nichts; es setzte den Vermerk schon bisher selbst wieder ein.
- **Gemeinsames Sicherungsmodul 1.2.2:** Fehlt eine Einstellung in der Sicherung und setzt das Plugin ihren Wert nach einer eigenen Übergangsregel (etwa aus einer verwandten Einstellung derselben Sicherung), bleibt dieser Wert beim Zurückspielen, und die Meldung nennt ihn als nach einer Übergangsregel abgeleitet – nicht als Werkseinstellung und nicht als bisherigen Wert. An diesem Plugin ändert sich dadurch nichts.
- Gemessen mit einem Prüfstand auf dem Arbeitsrechner unter PHP 7.4 und 8.4, der über einen Webserver die echten Knöpfe drückt, mit den Sicherungen aller 34 Vorfassungen von 0.9.10 bis 0.9.43; am Gerät nicht gemessen.

## Neu in 0.9.43

- **Vorprüfung der Sprachausgabe wie die Brücke:** Steht die Sprachausgabe in der Konfiguration als Liste (etwa `"tts": []`, so schrieb das Speichern ein leeres Objekt bis 0.9.41), nimmt die Vorprüfung im Dienst sie jetzt wie die Brücke als „aus“. Bisher hielt der Dienst sie für „an“ und rief die Brücke auf, die dann mit „aus“ ablehnte. Gesprochen wurde in beiden Fassungen nichts; es entfallen nur der vergebliche Aufruf und seine Protokollzeile. Gemessen im Prüfstand auf dem Arbeitsrechner unter PHP 7.4 und 8.4, am Gerät noch nicht.

## Neu in 0.9.42

- **Leere Objekte bleiben auch beim Speichern erhalten:** Bisher wurde ein leeres Objekt (`{}`) in `audi.json` bei jedem Speichern außerhalb des Vervollständigens zu einer leeren Liste (`[]`), etwa beim Erzeugen eines Tokens, beim Übernehmen des Sprechtokens oder beim Speichern einzelner Reiter. Hörbar war das nicht: Die Brücke `bin/au_ansage.php` liest `{}` und `[]` beide als „aus“. Nur die Vorprüfung im Dienst nahm `[]` als „an“ und rief die Brücke dann vergeblich auf (berichtigt 11.11.2026; bis dahin stand hier, die Ansage sei „an“ gewesen). Jetzt behält `au_config_speichern()` die leeren Objekte der bisherigen Datei bei, gleich auf welchem Weg gespeichert wird. Was in der Datei schon `[]` ist, bleibt `[]`. Gemessen im Prüfstand auf dem Arbeitsrechner unter PHP 7.4 und 8.4, am Gerät noch nicht.

## Neu in 0.9.41

- **Konfiguration wird nach einem Update vervollständigt:** Fehlen in `audi.json` Einstellungen, die eine neuere Fassung mitbringt, trägt der Dienst sie beim Start jetzt einmal in die Datei ein, bevor er die Konfiguration liest (neu: `bin/au_vervollstaendigen.php`, geschrieben wird über `au_lib.php`). Das Protokoll `audi.log` nennt die ergänzten Namen, keine Werte. Bisher ergänzten Oberfläche und Dienst fehlende Einstellungen nur beim Lesen; in die Datei kamen sie erst beim nächsten Speichern in der Oberfläche. Eingetragen wird jeweils die Vorgabe – genau der Wert, mit dem Oberfläche und Dienst bisher gearbeitet haben; am Verhalten ändert sich dadurch nichts. `endpunkt_ein` trägt wie bisher `postinstall.sh` beim Update ein; das Vervollständigen trägt es nicht ein, ein festgeschriebenes „aus“ könnte eine spätere Aktualisierung nicht mehr berichtigen.
- Geschrieben werden die Werte aus der Datei, wie sie dort stehen, plus die fehlenden Vorgaben; Schlüssel, die das Plugin nicht kennt, bleiben stehen, die Zweitschrift zieht mit. Nicht angefasst werden eine fehlende, leere oder unlesbare Datei, eine, der eines der drei Geheimnisse fehlt (Lesetoken, Schalttoken, Formulargeheimnis – die erzeugt weiterhin die Oberfläche beim Öffnen), und jede Datei, solange eine Aktualisierung läuft. Gemessen im Prüfstand auf dem Arbeitsrechner unter PHP 7.4 und 8.4, dazu ein echter Lauf des Dienststarts (der Abruf bei Audi durch eine Attrappe ersetzt); am Gerät ist es noch nicht gemessen.
- Leere Objekte (`{}`) in der Datei bleiben beim Vervollständigen erhalten, auch verschachtelte und solche unter unbekannten Schlüsseln; sie werden dabei nicht mehr zu leeren Listen (`[]`). Das übrige Speichern blieb in 0.9.41 noch, wie es war; seit 0.9.42 gilt es dort auch.

## Neu in 0.9.40

- Gemeinsames Sprachmodul 1.4.3: Als LoxBerry-Wurzel aus `LBHOMEDIR` gilt für die Sprachausgabe nur noch ein Ordner mit `config/plugins`, `data/plugins` und `config/system/general.json`; bis 1.4.2 genügte `config/system`, und ein Prüfstand oder Rest mit diesem Ordner wurde wie ein LoxBerry gelesen. Auf einem LoxBerry ändert sich nichts.

## Neu in 0.9.39

- Reiter Automatik: Wird das Formular beanstandet, stehen danach alle eingetippten Werte und gesetzten Haken wieder im Formular – auch die der Haus-Themen, der Vorklimatisierung, der Ankunft und der SignalBot-Nachrichten. Bisher kamen dort die gespeicherten Werte zurück, und ein beanstandetes Feld wie „Kalt unter (°C)“ oder „Quelle der Ankunft“ war nicht rot umrandet. Gespeichert wurde in beiden Fällen nichts.

## Neu in 0.9.38

- Sprachdateien: Die Texte stehen jetzt in der Reihenfolge, in der der Spracherzeuger sie schreibt. Schlüssel und Texte sind unverändert; an der Oberfläche ändert sich nichts.

## Neu in 0.9.37

- Gemeinsames Sprachmodul 1.4.2: Wird eine Ansage bewusst nicht gesprochen (gerade eben schon gesagt, gesperrt oder Ruhezeit), steht das im Protokoll jetzt so – und nicht mehr als Fehler.

## Neu in 0.9.36

- Heimatposition: Unter dem Feld „Heimatposition — Breitengrad“ steht ein Link zu einer Karte (mapatlas.eu). Dort die Adresse eingeben und die Zahlen unter „Dezimalgrad“ kopieren. Beide Zahlen dürfen auch zusammen ins Feld „Heimatposition — Breitengrad“ kopiert werden („50.123, 8.456“, getrennt durch Komma, Semikolon, Schrägstrich oder Leerzeichen, Dezimalpunkt); das Plugin teilt sie beim Speichern auf, wenn das Feld Längengrad leer ist oder schon die zweite Zahl trägt. Eine einzelne Zahl mit Komma („51,3“) wird nicht aufgeteilt.

## Neu in 0.9.35

- **Update:** Scheitert die Sicherung oder die Marke, bricht das Update ab und die bisherige Fassung bleibt.
- **Sprechtoken:** Ein von Hand eingetragenes Alexa- oder Google-Token wird nicht mehr vom Token des Nachbar-Plugins überschrieben.
- **Formular:** Tafel- und HomePod-Felder gehören jetzt zu den Feldern, die eine Beanstandung im Formular mitführt und markiert. Ein beanstandeter Tafel- oder HomePod-Name bleibt zur Korrektur im Feld stehen.

## Neu in 0.9.34

- Vor einem Download wird jeder offene Ausgabepuffer geleert: PHP-Warnungen oder Reste landen nicht mehr in der heruntergeladenen Datei.

## Neu in 0.9.33

* **Ansagen auch auf den offenen Dashboard-Tafeln, ab Werk an.** Mit Dashboard ab 0.9.40 und einer offenen Tafel kommt jede Ansage dieses Plugins auch dort an: Gong, Sprache und der Text groß. Ohne Dashboard oder ohne offene Tafel wird das Ziel ohne Fehler übergangen. Ausschalten: Reiter *Einstellungen*, Haken „Auch auf offenen Dashboard-Tafeln ansagen“; ein gespeichertes Aus bleibt. Es gelten dieselben Regeln wie für die Lautsprecher.
* **Gemeinsame Sprachausgabe 1.4.0.** Einstellungen und ein gespeichertes Aus bleiben, wie sie sind; am Gerät ist nichts einzurichten.

## Neu in 0.9.32

**Ab dieser Fassung sind die Sprachansagen ab Werk an, auch nach einem Update, wenn Sie die Ausgabeart nie gespeichert haben.** Eine gespeicherte Einstellung bleibt, wie sie ist, auch „aus“. **Ausschalten:** Reiter *Einstellungen*, Abschnitt Sprachausgabe, Ausgabeart **„aus“** wählen und speichern; das bleibt auch nach jedem weiteren Update aus.

* **Was angesagt wird:** Ladung beendet, Ladung abgebrochen, offen, Licht, Klimatisierung beendet, keine Daten mehr und Kabel vergessen, jeder Anlass mit eigenem Haken. Bisher galt „höchstens eine je Stunde“, jetzt einstellbar, ab Werk 30 Minuten.
* **Wohin:** ab Werk zugleich Loxone Music Server (braucht seine Adresse), Google-Lautsprecher über Chromecast4lox (braucht dort ein Standardgerät oder hier den Namen) und Amazon Echo über Alexa-NG. Ein Ziel, das nicht bereitsteht, wird ohne Fehler übergangen; der Reiter *Test* sagt, was ihm fehlt. Das Sprechtoken der beiden Plugins müssen Sie nicht abschreiben: Es wird übernommen, in der Konfiguration gespeichert und nachgezogen; ein von Hand eingetragenes bleibt.
* **Wann nicht:** Nachtruhe 22 bis 7 Uhr (einstellbar, wird nicht nachgeholt; Dringendes spricht trotzdem), dieselbe Ansage höchstens einmal in 30 Minuten (einstellbar) und solange Loxone das retained MQTT-Thema `haus/ansage/ruhe` auf 1 setzt (das gilt auch für Dringendes). Die Testansage im Reiter *Test* spricht immer.
* **Der Minutenlauf wartet nicht auf Lautsprecher:** Gesprochen wird in einem eigenen Vorgang.

Neu sind drei Dinge, keines davon braucht Loxone:

* **Sammelthemen, ab Werk an:** `haus/fahrzeug/<name>/soc`, `reichweite_km`, `kabel`, `laedt`, `zuhause` (retained, ohne Aussage `-`) und `zaehler` (je Minute, nie retained), damit andere Plugins und Loxone ein Fahrzeug lesen können, gleich welcher Marke. Kein Standort, keine Fahrgestellnummer. Ein Stand, der älter als 6 Stunden ist, gilt als „keine Aussage“. Ausschalten: Reiter *MQTT*; das räumt die Themen ab. Die Deinstallation räumt sie ebenfalls ab. Sendet unter demselben Namen noch eine andere Linie (fremder Zähler), warnt der Reiter *Test*, und die Themen dort bleiben stehen.
* **Kabel vergessen:** Steht das Auto zu Hause ohne Kabel und liegt der Akku unter 30 %, meldet es sich ab 20 Uhr, am Morgen nach der Nachtruhe oder vor einer Abfahrt über Ansage und (wenn eingeschaltet) SignalBot. In der Nachtruhe wartet es. Höchstens einmal je Standzeit und Tag. Unbekannte Werte warnen nie.
* **Vorklimatisierung mit Mindest-Akku:** Unter 20 % (einstellbar) unterbleibt sie, ohne einen Versuch zu verbrauchen; das Thema `vorklima` zeigt 5. Wahlweise nur mit gestecktem Kabel (ab Werk aus, Stand 6). Ist der Stand unbekannt, klimatisiert das Plugin wie bisher.

Geprüft ohne Fahrzeug und ohne Konto (der Hausherr hat kein Audi), mit einem Prüfbroker und der echten paho-Bibliothek; am Gerät nicht gemessen. Bei einem Verbrenner bleiben `kabel` und `laedt` ein Strich, wenn das Fahrzeug nichts dazu liefert. Die Warnung geht zusätzlich in den Benachrichtigungsbereich, wenn „Meldungen“ eingeschaltet ist.

## Neu in 0.9.31

Bilder der Einbindung erneuert: Die Seitenbilder zeigen jetzt die Musterprojekt-Seiten in der Hausform (MQTT-Gateway V2 und Befehlsbrücke statt der früheren HTTP-Vorlagen). Sonst keine Änderung gegen 0.9.30.

## Neu in 0.9.30

Gruppe 41 – AudiConnect auf Hausform (Vorlage MGiSmart 1.1.28 und Renault NG 2.1.20). Alles Neue ist **ab Werk
aus**; wer die HTTP-Vorlagen nutzt, ändert nichts – der Endpunkt bleibt beim Update eingeschaltet, eine
Neuinstallation hat ihn aus.

* **MQTT-Gateway V2:** Reiter MQTT mit der Tabelle „Gateway V2: diese Datenpunkte anhaken“ (Thema, Name in
  Loxone, Noncached) aus der Themen-Tabelle `bin/au_themen.json`; Reiter Test prüft, ob alles angehakt ist
  (leere Liste „nicht feststellbar“, Noncached zu viel oder zu wenig rot mit Namen). Texte (VIN, Adresse,
  Klartexte) stehen nicht darin. Kopfkachel MQTT zeigt zusätzlich die Gateway-Fassung.
* **Befehle über MQTT (Befehlsbrücke 1.0.2):** `audi/befehl/<name>` bzw. `audi/befehl/<n>/<name>` für Fahrzeug
  2–9, Quittung unter `…/quittung` („übergeben“: der Befehl liegt in der Warteschlange des Dienstes). Haken
  „Befehle über MQTT annehmen“ (schaltend zusätzlich nur mit „Schreibende Befehle zulassen“) und „Eingreifende
  Befehle auch über MQTT annehmen“ (Ver-/Entriegeln, Hupe, Lichthupe; nur mit „Eingreifende Befehle zulassen“).
  Die S-PIN-Prüfung geht nie über MQTT. Vorlage „Befehle über MQTT“ im Reiter MQTT. HTTP und MQTT laufen durch
  **eine** Annahmefunktion; die Antworten des Endpunkts sind unverändert.
* **HTTP-Endpunkt abschaltbar** (`endpunkt_ein`): neu ab Werk aus, beim Update an.
* **Haus-Themen** (Regeln/07 Nr. 15) über die Dauerverbindung des Dienstes: Minuten bis zur Abfahrt aus
  `haus/abfahrt`, „nur wenn jemand zu Hause ist“, Abruf bei Ankunft (`haus/tag/<name>/da` oder
  `haus/anwesenheit/<person>`, höchstens einmal je 30 Minuten), Strompreis aus `haus/strompreis`. Ein Wert gilt
  nur, solange der Zähler seiner Quelle live wechselt; retained Werte werden angenommen, zählen aber erst dann.
* **Vorklimatisierung nach den Regeln von MGiSmart:** auslösen bei 1 bis Vorlauf Minuten, höchstens zweimal
  „Klima ein“ je Abfahrt (Senden – Abruf – Senden), erledigt erst nach einem angenommenen Befehl (bis 0.9.29
  wurde ein Fehlschlag nie wiederholt), wahlweise nur bei Kälte oder Hitze (Außentemperatur aus Loxone über
  `audi/befehl/aussentemp`, sonst vom Fahrzeug). Neues Thema `fahrzeug<n>/vorklima`. Das bisherige Thema des
  Abfahrts-Assistenten gilt in dieser Fassung noch als Rückfall.
* **Ladekosten je Ladung zu Hause** aus `haus/strompreis` (Spalten im Reiter Ladungen, Themen
  `fahrzeug<n>/ladung_kosten` und `ladung_preis`); fehlt der Preis für mehr als 10 % der Energie: −1, nie
  geschätzt. Die Mitschrift einer laufenden Ladung übersteht einen Neustart des Dienstes. Die Ladeempfehlung
  kann den Strompreis jetzt direkt nehmen.
* **Meldungen an SignalBot** (Ladung beendet/abgebrochen, Fahrzeug offen, keine Daten, Vorklimatisierung
  gescheitert), je Ereignis abwählbar, mit Knopf „Testmeldung an SignalBot“ im Reiter Einstellungen.
* **Sprachmodul 1.2.1** mit Sonos4Lox und SonoX; die Sprechfrist von 20 s gilt jetzt in jedem Weg.
* **Mehrere Lautsprecher gleichzeitig (Sprachmodul 1.2.1):** Unter der Ausgabeart (jetzt „Ziel 1“) nimmt die Tabelle
  *Weitere Ausgabeziele (gleichzeitig)* bis zu fünf weitere Ziele auf – etwa Google-Lautsprecher (Chromecast 4 Lox NG)
  in einem Raum und Amazon Echo (Alexa-NG) in einem anderen neben dem Loxone Music Server. Die Ansage geht an alle
  eingeschalteten Ziele zugleich (eine Ansage dauert so lange wie das langsamste Ziel, höchstens 20 s);
  scheitert eines, sprechen die anderen. Protokoll und Reiter Test nennen jedes Ziel, im Reiter Test gibt es je Ziel
  eine Testansage. Die bestehende Einstellung ist unverändert Ziel 1; ohne weitere Ziele verhält sich alles wie in
  0.9.29. Antwort an Loxone, MQTT-Themen und Brückenbefehl `ansage` bleiben, wie sie sind.
* **Vor einem Zurückgehen** auf 0.9.29 oder älter die weiteren Ziele entfernen: ältere Fassungen kennen die Liste nicht
  und fielen beim Laden auf die Werkseinstellung der Sprachausgabe zurück.
* **LoxBerry-Healthcheck** (`bin/healthcheck`): läuft der Dienst, sind Lebenszeichen und letzter gelungener
  Abruf frisch, stehen MQTT-Gateway, Broker-Verbindung, Datenpunkte V2 und Befehlsbrücke; ohne Zugangsdaten
  „nicht eingerichtet“ (Hinweis, kein Fehler). Keine Zugangsdaten, VIN oder Kennzeichen in der Ausgabe.
* **Update mitten in einer Ladung:** die offene Mitschrift der Ladekosten wird mitgerettet, ebenso
  Anmeldesperre, S-PIN-Sperre und die Wiederholsperre der Ansagen.
* **Restminuten über MQTT:** `fahrzeug<n>/restzeit_min` (bis Ladeende) und `klima_restzeit_min` (bis Klima-Ende),
  ganze Minuten, je Minute nachgeführt; 0 nach dem Ende, −1 ohne Aussage – keine Formel mit Zeitzone mehr in Loxone.
* **−1-Regel:** ein Messwert ohne Aussage geht über MQTT als −1 hinaus statt gar nicht (Temperaturen −999;
  Breite/Länge und Wartungstage weiter gar nicht). Die HTTP-Antworten bleiben unverändert. Schaltsignale sind
  ausgenommen: die Ladeempfehlung `ladeempf` geht ohne Aussage als 0 hinaus (nie −1 – das hieße in Loxone
  „laden“).
* Herstellerseitig nur mit Attrappen geprüft – das Plugin bleibt BETA.

## Neu in 0.9.29

* **Reiter „Einstellungen“, Tabelle „Erkannte Fahrzeuge“:** Modell, VIN und Antriebsart zeigen „vom Connector
  nicht geliefert“, wenn sie im Abbild fehlen – wie schon Kennzeichen und Softwarestand. Die Felder füllt nur der
  Stammdatenabruf; scheiterte er, warnte bis 0.9.28 jede Seite (PHP 7.4 Hinweis, 8.4 Warnung). Abgesichert sind
  auch die Fahrzeugzeile über den Reitern (ohne Modell steht dort wie bisher „ohne Modellangabe“) und die Tabelle für
  mehrere Fahrzeuge im Reiter „Einbindung in Loxone“.

## Neu in 0.9.28

Einbindung in Loxone in Vollausstattung: vier Seiten aus dem gemeinsamen Musterprojekt mit vier Bildern und
Schritt-für-Schritt-Anleitung; die Ausgangsvorlage hat feste deutsche Titel, `<v.1>`/`<v.0>` und einen eigenen
Befehl „Klimatisierung aus“.

* **Reiter „Einbindung in Loxone“, Schritt 8:** Statt der bisherigen Liste mit 43 Zeilen stehen dort die vier
  Seiten des [LoxBerry-Plugins Musterprojekts](https://github.com/timanders22/LoxBerry-Plugins-Musterprojekt), je
  mit Kasten „So übernehmen Sie diese Seite“, Tabelle, Hinweisen und Bild: „AudiConnect“ (33 Zeilen: Zustand mit
  allen Fehlergründen, Störung über `OK` und eine Analogwertvalidierung am Alter, Ladestand oder Reichweite knapp,
  Ladung beendet), „AudiConnect Laden“ (36: Ladewerte, Ladestörung, Ladegrenze, Ladestrom, Laden nach Empfehlung
  oder von Hand), „AudiConnect Klima und Befehle“ (33: Klimatisierung mit Zieltemperatur, Vorklimatisieren
  Mo–Fr nur bei Anwesenheit, Klima aus, Scheibenheizung, vier Einstellungen, Wecken, Sofortabruf) und „AudiConnect
  Fahrzeug“ (35: Türen und Fenster, offen nur, wenn das Fahrzeug steht, Standort und Kilometer, Service fällig).
* **Wer die alte Liste gebaut hat:** „Audi Klima ein“ (Impuls) traf die eigene Vorlage nicht – die Klimatisierung
  ist ein Analogbefehl mit der Temperatur, ein Impuls 1 wurde als 1 °C abgewiesen. Die Schwellwertschalter für
  Akku und Tank standen bei einem nie gelieferten Wert (0) dauerhaft ein, die echte Meldung kam dann nie; eine
  Schwelle auf `ALTER` löst bei stehendem LoxBerry nie aus. Die neuen Seiten nehmen Formeln vor den
  Schwellwertschaltern, Einschaltverzögerungen vor den Meldungen und die Analogwertvalidierung.
* **Ausgangsvorlage (neu einlesen):** Titel fest deutsch, auch bei englischer Oberfläche („AUDI 1 Klimatisierung“,
  nicht „AUDI 1 Climatisation“), der Kommentar ist die übersetzte Bezeichnung. Werte mit `temp=<v.1>`,
  `prozent=<v.0>`, `ampere=<v.0>` statt `<v>`. „AUDI 1 Klimatisierung“ hat keinen Aus-Befehl mehr; dafür gibt es
  den eigenen Befehl „AUDI 1 Klimatisierung aus“. Wer die Ausgangsvorlage schon eingelesen hat, holt sie neu
  (oder legt „Klimatisierung aus“ mit `aktion=klima_stop&fahrzeug=1` von Hand an und stellt die Werte auf
  `<v.1>`/`<v.0>` um). Die Eingangsvorlagen bleiben unverändert.
* **Texte berichtigt:** Schritt 1 nennt HTTP als Weg des Musterprojekts (MQTT ist ab Werk aus), Schritt 4 die
  Klartexte über das MQTT-Gateway (ein Virtueller Texteingang fragt nichts ab), Schritt 5 das Wertformat,
  Schritt 7 die Ausfallerkennung über `OK` und die Analogwertvalidierung statt einer Schwelle auf `ALTER`.
* Kein Verhalten des Dienstes oder des Endpunkts geändert. Gerendert unter PHP 7.4, 8.4 und 8.5, nicht am Gerät
  angesehen; kein Audi im Haus.

## Neu in 0.9.27

Baustein-Liste in der Schreibweise des Leitungswerkzeugs, gemeinsame Sprachausgabe 1.1.2.

* **Baustein-Liste (Reiter Einbindung in Loxone):** Die Spalte „Eingänge verbinden mit“ nennt die
  Quellen in fester Form: `#5` statt „I ← #5“, `I1 = #13, I2 = #6` statt „I1 ← #13, I2 ← #6“.
  Was aus der eigenen Anlage kommt (Anwesenheitsmelder, Szene), bleibt in Worten. Gleiche Bausteine,
  gleiche Verbindungen.
* **Sprachausgabe 1.1.2:** gemeinsames Modul und Abschnitt [ANSAGE] mit 157 Sätzen. Den Satz zu einem
  unbekannten Eintrag im Block der Sprachausgabe bringt jetzt das Modul mit; die eigene Umlenkung ist
  gestrichen (gleicher Wortlaut). Dazu aus dem Modul: Zeichenzahl bei kaputtem UTF-8 in Zeichen, die
  Meldung „Port abgewiesen“ nennt das Feld nicht mehr doppelt.
* Gerendert unter PHP 7.4, 8.4 und 8.5, nicht am Gerät angesehen.

## Neu in 0.9.26

Kopf wie alle Hausplugins: Statusübersicht über den Reitern, Zusammenfassung oben im ersten Reiter.

* **Zusammenfassung** des Plugins in einem grünen Kasten oben im Reiter Einstellungen.
* Die Statuskacheln über den Reitern (Dienst, letzter Abruf, Fahrzeuge, MQTT, Befehle je Stunde)
  bleiben, wie sie sind.
* Nur Oberfläche; gerendert unter PHP 7.4, 8.4 und 8.5, nicht am Gerät angesehen.

## Neu in 0.9.25

Ansagen über die gemeinsame Sprachausgabe der Plugins dieses Hauses (Nr. 36). Gemessen unter PHP 7.4 und 8.5
gegen Attrappen (Music Server, Alexa-NG); nicht am Gerät, nicht an einem echten Lautsprecher.

* **Neu: das Plugin sagt einzelne Ereignisse an (ab Werk aus).** Reiter Einstellungen, Abschnitt
  „Sprachausgabe“: Loxone Music Server, MusicServer4Home, eine eigene Adressvorlage, Alexa-NG oder
  Google-Lautsprecher (Chromecast 4 Lox NG). Anlässe, jeder einzeln abwählbar: Ladung beendet, Ladung unter
  der Ladegrenze oder mit Störung beendet, Fahrzeug steht offen oder unverriegelt, Licht an, Klimatisierung
  beendet, keine Daten mehr. Angesagt wird nur ein Wechsel, derselbe Anlass je Fahrzeug höchstens einmal je
  Stunde; nach einem Neustart des Dienstes spricht die erste Abfrage nie. MQTT, Loxone und die
  Benachrichtigungen bleiben unverändert.
* Adresse des Music Servers und Adressvorlage müssen im Heimnetz liegen.
* Testansage per Knopf im Reiter Test; die Zeile „Sprachausgabe“ zeigt Ausgabeart, letzte Ansage und die
  eingeschalteten Anlässe.
* Die Sprechtoken für Alexa-NG und Chromecast 4 Lox NG stehen nie in der Seite, im Protokoll oder in einer
  Sicherung; eine Sicherungsdatei, die eines trägt, wird abgewiesen. Eine Sicherung von 0.9.24 lässt sich
  weiter zurückspielen.

## Neu in 0.9.24

Baustein-Liste nach Hausregel A4 (Nachzug B, Bestand 02.10.).
Gemessen mit der gerenderten Oberfläche unter PHP 7.4 und 8.5; nicht am Gerät.

* **Baustein-Liste:** Die Meldung „Fahrzeug offen“ läuft jetzt über drei ODER (#14 bis #16). Bisher hingen vier Quellen an den zwei Eingängen eines einzigen ODER. Jetzt trägt jeder Eingang eines UND/ODER genau eine Quelle. Alle späteren Zeilen rücken um zwei (#15 → #17 … #41 → #43), die Erläuterungen nennen die neuen Nummern.

**In Loxone:** Eine nach der alten Liste gebaute Logik arbeitet unverändert weiter. Wer neu baut, folgt den neuen Nummern.

## Neu in 0.9.23

Verbesserungen aus dem Durchgang (Verbesserungsliste
`Pruefung-Durchgang-2026-09-29/VERBESSERUNGEN_OFFEN.md`, Entscheidungen 16 und 19).
Gemessen an einer Audi-Attrappe unter PHP 7.4, 8.3 und 8.5; nicht am Fahrzeug.

* **Behoben: `aktion=einstellung` wirkte seit 0.9.22 nie.** Im Dienst überschrieb
  die Liste der Aufrufschalter die Tabelle der Fahrzeugeinstellungen; jede
  Einstellung endete mit „Unbekannte Einstellung“. Jetzt geht sie hinaus.
* **Befehlsbremse:** Derselbe Sollwert (Klima an/aus samt Temperatur, Laden
  an/aus, Verriegeln, Scheibenheizung, Zieltemperatur, Ladegrenze, Einstellungen
  je Name) innerhalb von 60 s wird nicht erneut gesendet; die Antwort ist
  `UNVERAENDERT=1`. Abruf, Wecken, Hupe und Lichthupe bleiben ungebremst.
* **Nach einer Beanstandung wird nichts gespeichert;** die eingetippten Werte
  stehen markiert wieder im Formular, Passwort und S-PIN nie. Eine leer
  abgeschickte E-Mail bei gespeichertem Konto wird beanstandet.
* „Einstellungen sichern“ warnt gelb, wenn das Zurückspielen die Datei abweisen
  würde (`_warnung`, nur Namen).
* Die Kachelnamen der Loxone-Vorlagen haben höchstens 40 Zeichen; wer sie
  nutzt, importiert die Vorlagen neu.

## Neu in 0.9.22

Die Durchsicht vom 29./30.09.2026 hatte vier Prüfer (Code, Oberfläche, Installer, MQTT). Jeder Punkt ist gemessen. Zu
jedem gibt es eine Gegenprobe, die an 0.9.21 rot und an 0.9.22 grün ist. Gemessen wurde ohne Netz und ohne Konto, mit
Attrappen für die Audi-Bibliothek und den Broker.

**Schutz des Kontos.**
- Gescheiterte Befehle zählten nicht für die Stundenbremse, falsche S-PINs ließen sich also unbegrenzt ausprobieren.
  Jetzt zählt jeder Befehl, der Audi erreicht. Nach drei Fehlversuchen bei S-PIN oder Entriegeln sperrt das Plugin
  eine Stunde lang.
- Drosselte Audi (429), umging jeder Abruf aus Loxone die Bremse; es waren bis zu 600 Abrufe in 10 Minuten. Jetzt
  gilt der Takt.
- Bei falschem Kennwort meldete sich der Dienst bisher ohne Ende immer wieder an. Jetzt hört er nach fünf
  Fehlanmeldungen auf und sagt, dass die Zugangsdaten zu prüfen sind.
- `audi.json` mit den Token steht jetzt auf 0600; bisher war die Datei für jeden am Gerät lesbar. Beim Schreiben werden
  die Rechte gesetzt, bevor der Inhalt kommt.
- Zwei gleichzeitige Starts ergeben nur noch einen Dienst.

**Endpunkt und Loxone.**
- `OK=0`, sobald die Werte älter sind als das Dreifache des Abruftakts. Ein einzelner misslungener Abruf setzt `OK`
  nicht mehr auf 0.
- Die Vorlage der Steuerbefehle trug die Adresse im falschen Feld; nach dem Import sendete vermutlich kein Ausgang. Das
  ist behoben, und die Vorlagen tragen Einheit und Hinweistext.

**MQTT.**
- Fahrzeugzustände gehen jetzt zurückbehalten hinaus: Verriegelung, Türen, Fenster, Ladekabel, Ladegrenze, Modell,
  Kilometerstand. Nach einem Neustart von Broker oder Gateway hat Loxone sie sofort.
- Messwerte bleiben flüchtig: Ladestand, Reichweite, Position, Temperaturen.
- Ein Zustand ohne Wert geht als `-` hinaus, statt mit dem alten Wert stehen zu bleiben.
- Die Fahrzeugnummern hängen fest an der Fahrgestellnummer. Wird ein Fahrzeug entfernt, rutschen die anderen nicht
  mehr nach.
- Neu ist ein Lebenszeichen (`status/ts`, `status/zaehler`).
- Zwischen den Nachrichten liegen 5 ms.
- `mqtt_subscriptions.cfg` kommt mit.
- Eine abgewiesene Broker-Anmeldung wird im Klartext gemeldet.
- Präfixwechsel, „MQTT aus“ und Deinstallation räumen die zurückbehaltenen Themen ab.

**Oberfläche.**
- Die Ladeempfehlung ließ sich nie einschalten: Das Prüfmuster für das Thema war kaputt. Das ist behoben.
- Nach jedem Absenden wird umgeleitet. F5 wiederholt keinen Befehl und würfelt kein neues Token.
- Eine Sicherung ohne Token behält das geltende Token und sagt es.
- Eingaben werden beanstandet, statt still zurechtgebogen zu werden.
- „Zugangsdaten löschen“ braucht einen Haken und löscht auch die Anmeldemarken.
- Der Reiter Test hat die Pflichtzeilen: Konfiguration heil, eigener Endpunkt, Formularmerkmal, Themenliste, Vorlage.

**Installation.**
- Neu ist `preinstall.sh`. Es legt bei einer Neuinstallation Zugangsdaten und Token einer früheren Installation als
  `.alt` beiseite, noch bevor die Oberfläche sie einspielen kann.
- Nach einem gescheiterten und wiederholten Update läuft der Dienst wieder, wenn er vorher lief.

## Neu in 0.9.21

Die Aufforderung am Ende der Installation, die Zugangsdaten des myAudi-Kontos
einzutragen, erscheint nur noch, wenn `zugang.json` nach dem Zurückspielen keine
trägt (dieselbe Prüfung `traegt()` wie für die Zweitschrift) – also bei der
Erstinstallation oder wenn die Rückholung gescheitert ist; nach einem gelungenen
Update steht stattdessen `<OK> Aktualisierung abgeschlossen, Einstellungen uebernommen.`
(gemessen in WSL, `Pruefung-AudiConnect-0.9.21/postinstall_hinweis.md`). Eine
Zweitschrift ohne Einstellungen (etwa `{}`) wird nicht mehr kopiert und als
„wiederhergestellt“ gemeldet, sondern mit „Sicherung ohne Einstellungen - nichts
zurueckgespielt“.

## Neu in 0.9.20

- **Das Plugin liest jetzt, wo sein LoxBerry liegt, statt es zu raten.** Bis
  0.9.19 rechneten `bin/dienst.sh`, `bin/audi.py`, die Hakenskripte und die
  Oberfläche die Wurzel aus dem eigenen Ablageort aus — drei Ebenen nach oben,
  und ein gesetztes `$LBHOMEDIR` wurde dabei übergangen. Jetzt gilt zuerst die
  Umgebung, danach eine Aufwärtssuche, die drei Nachweise verlangt:
  `config/plugins`, `data/plugins` **und** `config/system/general.json`. Der
  dritte ist der entscheidende — die beiden Ordner entstehen auf jedem
  Rechner, auf dem einmal ein Prüfstand ohne `LBHOMEDIR` gelaufen ist, eine
  `general.json` hat nur eine Anlage. Findet sich keine Wurzel, wird nichts
  angelegt, nichts gestartet und nichts angehalten; `dienst.sh status`
  antwortet dann mit 4 („Zustand unbekannt"), alles andere mit 1. Gemessen
  (WSL, `Pruefung-AudiConnect-0.9.20`): vorher startete `dienst.sh` in einem
  fremden Baum einen Dienst, legte dort Daten- und Protokollordner an und nahm
  ihm sein `soll_laufen`; `uninstall` löschte dort die Zweitschrift der
  Konfiguration, `preupgrade.sh` legte dort Marke und Sicherung ab. Der feste
  Rückfall `/home/loxberry/loxberry` in der Oberfläche ist ersatzlos fort.
- **Der Ordnername kommt aus `$LBPPLUGINDIR`**, nicht mehr aus dem
  Verzeichnisnamen. Bei einer Zweitinstallation hängt LoxBerry einen Zähler an
  (`audiconnect_01`); erschlossen statt gelesen zeigten die Pfade dann auf die
  erste Installation.
- **`dienst.sh status` legt nichts mehr an.** Das `mkdir` stand bisher auf
  oberster Ebene und lief bei *jedem* Aufruf — auch bei einer bloßen Auskunft
  und auch mitten in der Aktualisierung, wenn der Datenordner gerade
  abgeräumt war.
- **Ein Dienst ohne PID-Datei geht beim Update mit.** Löscht der Installer mit
  dem Datenordner die PID-Datei — das tut er bei jedem Upgrade —, überlebte der
  alte Dienst bisher unsichtbar, und `postinstall.sh` stellte einen **zweiten**
  daneben. Gemessen am 18.09.2026: zwei Prozesse nach der Installation, beide
  bei myAudi angemeldet, beide mit eigener Drosselung. `preupgrade.sh` sucht
  jetzt argumentweise über `/proc` nach eigenen Diensten und beendet auch die
  ohne PID-Datei; `dienst.sh stop` ebenso, `start` stellt keinen zweiten mehr
  daneben, `status` und die Oberfläche zeigen einen solchen Dienst an.
- **Die Diensterkennung prüft vier Dinge statt einem**: `argv[0]` ist ein
  Python, `argv[1]` ist zeichengenau das eigene `audi.py` (bei relativem Start
  über `/proc/<pid>/cwd` aufgelöst), ein **drittes** Argument gibt es nicht
  (`audi.py --selbsttest` ist ein Einmallauf, kein Dienst), und der Prozess
  gehört dem Dienstbenutzer. Gesucht wird nie mit `pgrep -f`: das durchsucht
  die ganze Befehlszeile, und ein `sh <pfad>/audi.py` desselben Benutzers wäre
  damit ein Treffer.
- **Die Kachel „MQTT" zeigt jetzt, ob dieses Plugin veröffentlicht.** Bis 0.9.19
  stand dort als großer Wert der Autostart des MQTT-Gateways von LoxBerry, und
  „MQTT ein" las sich, als sende das Plugin — auch wenn es im Reiter MQTT
  ausgeschaltet war. Der Autostart des Gateways steht jetzt klein darunter;
  fehlt der MQTT-Abschnitt in der LoxBerry-Konfiguration, heißt er dort
  „nicht feststellbar" statt „aus".

## Neu in 0.9.19

- **Während einer Aktualisierung startet der Dienst nicht mehr.** Der
  LoxBerry-Installer legt die Cron-Datei des Plugins rund eine Minute *vor*
  `postinstall.sh` neu an; dazwischen sind `config/`, `data/` und `bin/`
  dieses Plugins gelöscht. Was in dieser Lücke anläuft, arbeitet gegen eine
  halb eingerichtete Installation. Für dieses Plugin ist die Lücke in
  WSL/Ubuntu nachgestellt und **jeder** Startweg einzeln gemessen worden:

  | Weg | ohne Marke gemessen |
  |---|---|
  | Minutentakt (`cron.01min` → `dienst.sh waechter`) | startet nichts — der Sollmerker lag im gelöschten Datenordner |
  | Knopf *Dienst starten*, unmittelbar nach dem Abräumen | startet nichts — die virtuelle Python-Umgebung ist mit `bin/` gelöscht |
  | Knopf *Dienst starten*, während `postinstall.sh` beim `pip`-Lauf steht | **startet den Dienst** (Rückgabewert 0, „gestartet“, ein Prozess) |
  | Oberfläche öffnen und Einstellungen speichern | verliert nichts; die drei Geheimnisse kommen aus der Zweitschrift zurück, die Zugangsdaten holt `postinstall.sh` |
  | Unangemeldeter Loxone-Endpunkt | legt nichts an |

  Der dritte Fall ist der Grund für die Änderung: der `pip`-Lauf dauert auf
  einem Raspberry Pi Minuten, und in dieser Zeit ist die Oberfläche
  erreichbar. `preupgrade.sh` legt deshalb als **Erstes**
  `data/plugins/<ordner>.upgrade_laeuft` mit der Unixzeit an — neben dem
  Datenordner, weil der Ordner selbst gelöscht wird. `bin/dienst.sh` startet
  nicht, solange diese Marke gilt, und der minütliche Wächter ebenso wenig.
  `postinstall.sh` entfernt sie unmittelbar **vor** dem Dienststart; das
  Deinstallationsskript räumt sie weg.

- **Eine abgebrochene Installation legt das Plugin nicht still.** Die Marke
  gilt nur eine Stunde. Ist sie älter, trägt sie keinen Zeitpunkt oder liegt
  ihr Zeitpunkt in der Zukunft, dann gilt sie nicht — gemessen: der Dienst
  startet. Steigt `postinstall.sh` vorzeitig aus (kein Python, kein `pip`,
  keine Bibliothek), fällt die Marke über einen `trap` trotzdem.
  **Umgekehrt** fällt die Prüfung geschlossen aus, wenn die Uhr nicht
  lesbar ist: dann gilt die Marke, und der Dienst startet nicht.

- **Der Reiter Test nennt die Marke.** Eine neue Zeile beantwortet, ob gerade
  eine Aktualisierung läuft. Liegt eine Marke, die nicht mehr gilt, steht dort
  ein Kreuz samt Dateiname — sie hätte am Ende der Installation entfernt
  werden sollen.

- **Die Oberfläche sperrt nicht.** Das ist eine Messung, keine Annahme: in
  der Lücke geöffnet und mit unverändertem Formular abgeschickt, verliert
  diese Oberfläche nichts. Eine Sperre ohne Schaden nähme dem Anwender nur
  die Seite. Wer während der Installation auf *Dienst starten* oder *Dienst
  neu starten* drückt, bekommt den Hinweis, dass gerade eine Aktualisierung
  läuft und sie den Dienst an ihrem Ende selbst startet — **nicht** die
  Meldung „Dienst gestartet“. `bin/dienst.sh` endet in diesem Fall mit 0,
  und ein Rückgabewert ist keine Wirkung. *Dienst anhalten* bleibt erlaubt.

## Neu in 0.9.18

- **Die Selbstheilung der Konfiguration entscheidet nach Inhalt, nicht mehr
  nach Form.** Bis 0.9.18 fragte `au_config()`, ob `audi.json` *fehlt, leer
  ist oder `{}` enthält*. Eine **abgeschnittene** Datei — eine, deren
  Schreibvorgang durch Stromausfall oder ein volles Dateisystem in der Mitte
  abbrach — ist nichts davon: sie ist nicht leer, nicht `{}`, aber für den
  JSON-Leser unbrauchbar. Sie kam deshalb nie in die Selbstheilung; das Plugin
  las die blanken Vorgaben, würfelte **alle drei Geheimnisse** neu und
  kopierte sie über die Zweitschrift. Danach antwortete der Endpunkt jedem
  virtuellen Eingang im Miniserver mit HTTP 403, und es gab keinen Weg zurück.
  Gemessen am 18.09.2026 in WSL/Ubuntu (PHP 8.3.6) und unter PHP 7.4.33:
  aktionstoken, schalttoken und formgeheimnis waren in **beiden** Dateien
  fort. Jetzt entscheidet, ob der Stand die Geheimnisse trägt — **jedes
  einzeln**, damit eine Zweitschrift aus der Zeit vor 0.9.12, die noch kein
  `formgeheimnis` kennt, das Aktionstoken trotzdem retten kann.
- **Der verdrängte Stand wird nicht weggeworfen.** Was vor einer Heilung in
  `audi.json` stand, liegt danach als `audi.json.kaputt` mit den Rechten 0600
  daneben. Ein geheilter Schaden ist kein Nicht-Schaden: die Zweitschrift kann
  älter sein als das, was verlorenging.
- **Die Zweitschrift wird nie mit einem Stand ohne Geheimnis überschrieben.**
  `au_config_speichern()` zieht sie seither über `au_zweitschrift_ziehen()`
  nach. Trägt die Zweitschrift ein Geheimnis, das der zu schreibende Stand
  nicht mehr trägt, bleibt sie unverändert; gespeichert wird trotzdem, und das
  Protokoll sagt, was unterblieben ist. Zerstört wird damit nur eines nicht:
  der einzige Rückweg.
- **Dieselbe Frage stellen jetzt auch die beiden Hakenskripte.**
  `preupgrade.sh` schrieb bis dahin jede vorhandene `audi.json` ungefragt über
  die Sicherung — auch eine abgeschnittene; danach war die Sicherung ebenfalls
  unlesbar, und der Selbstheilung der Oberfläche blieb nichts mehr, woraus sie
  hätte heilen können. `postinstall.sh` spielte umgekehrt nur zurück, wenn die
  Konfigurationsdatei leer war oder `{}` enthielt — eine abgeschnittene blieb
  liegen, obwohl die Sicherung danebenlag. Beide entscheiden jetzt nach
  Inhalt. Gelesen wird dafür mit `perl` und `JSON::PP` (beides Bestandteil
  jedes LoxBerry, `plugininstall.pl` selbst ist Perl): eine Textsuche genügt
  hier nicht, weil eine abgeschnittene Datei den Text des Tokens noch enthält.
  Fehlt `perl` wider Erwarten, sagt das Skript es und verhält sich wie bisher.
- **Am Verhalten im Normalfall ändert sich nichts.** Eine Neuinstallation
  fängt weiter bei null an und erzeugt jedes Geheimnis genau einmal; eine
  heile Konfiguration wird nicht angefasst; und ein Wert, den jemand in der
  Oberfläche bewusst geleert hat, wird nicht aus der Zweitschrift
  „geheilt" — geheilt wird nach Geheimnis, nicht nach Vollständigkeit.
  Prüfstand und Rückbau-Eichung dazu:
  `Pruefung-AudiConnect-0.9.18/Pruefstaende/messe_au_klasseA.sh`.

## Neu in 0.9.16

- **Vor dem ersten Abruf antwortet der Endpunkt mit HTTP 503.** 0.9.15 hatte
  den Grund berichtigt (`GRUND=7` statt `FAHRZEUG_UNBEKANNT`), lieferte ihn
  aber mit HTTP 200. Nach der Hausregel antwortet ein Endpunkt ohne jede Daten
  mit 503: dann schaltet Loxone den Onlinestatus des Behälters ab, und der
  Ausfall ist sichtbar. Mit 200 und `OK=0` sah er aus wie ein gewöhnlicher
  Zustand. Betroffen sind `status`, `laden`, `wartung`, `position`, `text` und
  `fahrzeuge`, solange kein Fahrzeug im Abbild steht. Die Zeile mit dem Grund
  kommt weiter mit. Unverändert bleiben: eine unbekannte Nummer bei
  vorhandenen Fahrzeugen antwortet mit 404, und ein bekanntes Fahrzeug mit
  200. Der Prüfstand misst den Status jetzt über HTTP. Die Kommandozeile, über
  die 0.9.15 geprüft wurde, zeigt ihn nicht.
- **Ein falscher Kommentar in `bin/dienst.sh` ist berichtigt.** Er behauptete,
  die Cron-Datei werde bei einem Update nicht zuverlässig erneuert. Der
  Installer ersetzt sie bei jeder Installation. Am Verhalten ändert sich nichts.

## Neu in 0.9.15

Alles hier ist am LoxBerry gemessen (11.09.2026, 0.9.14 frisch installiert,
**ohne** Zugangsdaten) und dann im Prüfstand beidseitig nachgestellt. Ein
myAudi-Konto braucht keiner der Fälle.

- **Ohne Zugangsdaten startet der Dienst nicht mehr — und der Wächter hört
  auf.** `postinstall.sh` legt die Zugangsdatei als `{}` an; `dienst.sh`
  fragte nur, ob es sie *gibt*. Ein Druck auf „Dienst starten" setzte den
  Sollmerker, der Dienst brach sofort mit „Zugangsdaten fehlen" ab, und der
  minütliche Wächter startete ihn neu — am Gerät **444 Mal** zwischen 01:40
  und 09:03, rund 2.880 Protokollzeilen am Tag. Jetzt prüft `dienst.sh`, ob
  E-Mail **und** Passwort eingetragen sind, bevor es irgendetwas anlegt; der
  Wächter nimmt den Sollmerker zurück und sagt es einmal; und `audi.py` räumt
  ihn selbst weg, wenn es vor der Abrufschleife aus einem Grund abbricht, den
  ein Neustart nicht behebt. Eine vorübergehende Störung (Netz, Audi) startet
  der Wächter weiter neu — das ist sein Zweck.
- **„gestartet" heißt jetzt gestartet.** `dienst.sh` sah eine Sekunde nach
  dem Start hin. Auf dem Pi braucht `audi.py` länger, um die Bibliothek zu
  laden und abzubrechen: im Sandkasten meldete `dienst.sh` „gestartet (PID …)"
  für einen Dienst, der zwei Sekunden später tot war. Jetzt drei Sekunden, und
  im Fehlerfall stehen die letzten Protokollzeilen in der Meldung statt nur
  zweier Dateinamen.
- **Ein Knopf, der nichts speichert, meldet keine Beanstandung des
  Speicherns.** „Dienst starten" und die Knöpfe des Reiters Test schrieben
  ihr Scheitern unter „Es wurde nichts gespeichert. Bitte diese Punkte
  berichtigen" — obwohl gar nichts gespeichert werden sollte. Sie haben
  jetzt einen eigenen Kasten: „Der Vorgang ist nicht gelungen".
- **Zwei Hinweise verhinderten das ganze Speichern.** „Eingreifende Befehle
  ohne S-PIN" und „nur Miniserver, aber LoxBerry kennt keinen" standen in der
  Beanstandungsliste — und gespeichert wird nur, wenn die leer ist. Kommentar
  und Text sagten, der Haken werde gespeichert; gemessen wurde **nichts**
  gespeichert, auch nicht die übrigen, gültig geänderten Felder. Jetzt wird
  gespeichert, und der Hinweis steht darüber.
- **Der Endpunkt nennt vor dem ersten Abruf den Grund.** `status` und `text`
  antworteten ohne jedes Fahrzeug im Abbild mit HTTP 404 und
  `GRUND=FAHRZEUG_UNBEKANNT`; `fahrzeuge` mit `GRUND=1` („läuft der
  Dienst?"). Die eigentliche Ursache stand in `zustand.json` und kam beim
  Miniserver nie an. Jetzt liefern die lesenden Aktionen ihre gewohnte Zeile
  mit `OK=0` und dem Grund aus `zustand.json` — ohne Zugangsdaten also
  `GRUND=7`. Bei vorhandenen Fahrzeugen bleibt eine unbekannte Nummer
  `FAHRZEUG_UNBEKANNT`, und schaltende Aufrufe ohne Abbild bleiben abgewiesen.

Nicht geändert und am Gerät nachgemessen: der Endpunkt ohne oder mit falschem
Token (403, nichts angelegt), das Lesetoken schaltet nicht, und der Horcher
meldet sich mit paho-mqtt **2.1.0** am Broker des LoxBerry an, empfängt ein
abonniertes Thema und meldet ein falsches Kennwort mit dem CONNACK-Code
statt „verbunden".

## Neu in 0.9.14

- **Nur Schreibweise.** Die Sprachdateien führten für sichtbare Zeichen
  noch HTML-Entitäten (`&mdash;`, `&auml;`, `&bdquo;`); jetzt stehen dort die
  Zeichen selbst — in dieser Fassung **2** Stück. Das ist der Hausbeschluss
  vom 14.08.2026: mit direkten Zeichen darf `htmlspecialchars` folgenlos
  zweimal laufen, und die Doppelmaskierung fällt als Fehlerklasse weg.
  `&nbsp;` und `&shy;` bleiben Entität (unsichtbares Zeichen im Quelltext ist
  eine Wartungsfalle), ebenso die bedeutungstragenden `&amp;`, `&lt;`, `&gt;`,
  `&quot;` und `&apos;`. **Am Verhalten ändert sich nichts.**

- **Eine unvollständige Sicherung wird nicht mehr zurückgespielt.** In 0.9.12
  und 0.9.13 wurde sie angenommen: was in der Datei stand, wurde übernommen, alles
  Übrige **behielt den Wert dieser Anlage**, und die Seite nannte die Zahl der
  fehlenden Einstellungen. Das ergab einen halb zurückgespielten Stand, in dem
  sich Werte aus der Datei mit denen dieser Anlage mischen. Jetzt nennt der
  Rückspieler, welche Einstellungen fehlen, und eine halb gültige Datei ändert
  gar nichts.

  *Berichtigt in 0.9.15:* hier stand bis dahin, die übrigen Einstellungen
  seien „auf Werk zurückgefallen" und das Aktionstoken sei „dabei mitgefallen".
  Das stimmte für andere Linien des Bestands, nicht für diese — hier ging die
  Mischung seit 0.9.12 vom Bestand aus, und der Prüfstand hat an 0.9.12
  gemessen, dass beide Token stehen bleiben (`au_sicherungstest.py`, Fall 4).
  Die Umbaunotiz zu 0.9.13 hatte genau davor gewarnt.

## Neu in 0.9.13

- **Der Reiter Test sagt jetzt, ob die MQTT-Veröffentlichung dieses Plugins
  eingeschaltet ist.** Bis 0.9.12 stand dort nur der Zustand des MQTT-Gateways
  von LoxBerry — das ist eine Aussage über den LoxBerry, nicht über dieses
  Plugin. Wer die Veröffentlichung ausgeschaltet hatte, sah trotzdem einen
  grünen Haken und konnte am Reiter nicht erkennen, dass nichts an den Broker
  geht. Die neue Zeile steht vor der Gateway-Zeile und ist **grau**, wenn
  ausgeschaltet — das ist eine Entscheidung, kein Fehler. Anlass: derselbe
  Befund an BatterieBMS 0.9.17, dort am Gerät gemessen (`Regeln/04`).

- **Das Auswahlfeld zeichnet seinen Pfeil selbst.** Bis 0.9.12 kam er von der
  Oberfläche des LoxBerry. Am 05.09.2026 am Gerät gemessen (LoxBerry 4.0.0.15,
  `system/css/components.css`): deren Regel `.lb-content select`
  gibt es erst seit der neuen Oberfläche, und jede eigene Feldregel mit der
  Kurzform `background:` löscht sie wieder. Darauf soll sich eine
  Plugin-Oberfläche nicht verlassen (`Regeln/04`). Sonst ist an dieser
  Fassung nichts geändert.

### Der Dienst konnte sein Protokoll verlieren, ohne dass es auffiel

`log/plugins` liegt auf einer Ramdisk (`/dev/zram0`). Wird sie geleert — beim
Neustart, durch LoxBerrys `log_maint`, oder von Hand —, ist die Datei fort. Ein
`RotatingFileHandler`, der sie beim Start **einmal** geöffnet hat, schreibt
danach bis zum nächsten Neustart in einen gelöschten Inode: keine
Fehlermeldung, keine Datei, kein Hinweis. Auch die Rotation greift dann nicht
mehr.

Diese Fassung benutzt deshalb `WachsameRotation` in `bin/audi.py` — einen
umlaufenden Handler, der vor jeder Zeile Gerätenummer und Inode vergleicht und
nötigenfalls neu öffnet. Die Standardbibliothek hat für den einen Fall den
`WatchedFileHandler` und für den anderen den `RotatingFileHandler`, aber
nichts, was beides kann; deshalb die eigene Klasse.

Auf dem LoxBerry geeicht, vier Prüfungen und in beide Richtungen: schreiben,
nach dem Löschen weiterschreiben, Umlauf bei Überlänge, nach dem Umlauf erneut
löschen. Mit dem alten Handler ist die Zeile nach dem Löschen verloren und
bleibt es, mit dem neuen steht sie in der wieder angelegten Datei. Auf einem
Windows-Arbeitsplatz lässt sich das nicht messen — dort kann eine offene Datei
gar nicht gelöscht werden.

Aufgefallen ist die Bauart am Heimkino-Plugin, dessen Dienst sieben Stunden
ohne Protokolldatei lief, und am laufenden Gerät belegt: der
Midea2Lox-Dienst hielt `midea2lox.log (deleted)` offen, während unter
demselben Namen längst eine neue Datei fortgeschrieben wurde — von außen sah
das Plugin gesund aus. Elf Linien tragen dieselbe Bauart; alle elf sind am
06.09.2026 nachgezogen worden.

**Die zweite Hälfte gehört dem Startskript.** `bin/dienst.sh` hängte die
Ausgabe des Dienstes mit `nohup … >> "$LOGDATEI"` an **dieselbe** Datei, die
der Handler führt. Damit hält die Shell einen zweiten, anhängenden Deskriptor
darauf — und der bleibt auf der gelöschten Datei stehen, gleich wie gut das
Programm nachfasst. Am Gerät gemessen (06.09.2026): sieben laufende Dienste
hielten so eine gelöschte Protokolldatei offen. Die Ausgabe geht jetzt in
`audi_start.log`, das bei jedem Start geleert wird; das Protokoll gehört
allein dem Handler. Übernommen von AnkerSolix, das es seit 0.9.6 so macht.

Im Sandkasten am Gerät geprüft, in beide Richtungen: mit dem alten Skript
steht die Dienstausgabe im Protokoll und es gibt keine Startdatei, mit dem
neuen ist es umgekehrt — Start, Startdatei, unberührtes Protokoll und Stopp
je sechs von sechs.


## Was 0.9.8 ändert

Diese Fassung ist die größte seit dem Anfang. Sie bringt neue Funktionen, sie
beseitigt zwölf Befunde aus einer Zeile-für-Zeile-Durchsicht, und sie stützt
sich erstmals auf eine **Messung am Quelltext des Audi-Connectors** statt auf
Annahmen darüber, was er liefert.

### Sechs Werte bleiben dauerhaft leer — und das steht jetzt überall dabei

Gemessen am Quelltext des Tags `v0.3.2`, also an genau der Fassung, die
`postinstall.sh` festnagelt (der Stand von `main` ist byteweise derselbe):
**der Audi-Connector füllt sechs Attribute an keiner Stelle.**

> Bis 0.9.11 waren es hier *sieben*, mit dem **Hersteller** in der Tabelle.
> Das war falsch: der Connector setzt ihn in `vehicle.py` am Ende von
> `__init__`, ausserhalb jeder Bedingung, für jedes Fahrzeug. An einem
> echten Objekt nachgemessen ergibt `manufacturer` den Wert *Audi*. Die
> übrigen sechs sind bestätigt.

| Feld | Attribut im Kernmodell |
|---|---|
| Kennzeichen | `license_plate` |
| Baujahr | `model_year` |
| Softwarestand | `software.version` |
| Handbremse | `parking_brake` |
| Batteriekapazität | `battery.total_capacity` |
| Ölstand | `CombustionDrive.oil_level` |

Keiner dieser Namen kommt im Connector überhaupt vor — geprüft über
`connector.py`, `vehicle.py`, `climatization.py`, `charging.py` und
`capability.py`. Das Kernmodell kennt die Felder, der Audi-Teil bedient sie
nicht.

Für `HANDBR` heißt das: dieser virtuelle Eingang hat seit der ersten Fassung
**nie** einen Wert bekommen. Er ist nicht entfernt worden — eine spätere
Connector-Fassung kann ihn füllen —, aber die Feldtabellen führen jetzt eine
Spalte *Herkunft*, und dort steht bei diesen Feldern **„bleibt leer"**. Das
gilt auch in der erzeugten Loxone-Vorlage und in der Fahrzeugtabelle der
Oberfläche. Die Batteriekapazität lässt sich von Hand hinterlegen; sie wird
für Verbrauch und geladene Menge gebraucht.

### 26 Werte kommen neu heraus

Der Dienst hatte 55 Felder je Fahrzeug im Abbild, 29 gingen über MQTT hinaus,
und 14 verließen das Plugin an **keiner** Stelle. Das ist behoben. Neu an den
Endpunkten und über MQTT:

* **Status** — `TUERANZ`, `FENSTERANZ` (wie viele offen), `KLIMAART`
  (heizen/kühlen/lüften statt nur „läuft"), `KLIMAFERTIG`, `SITZHEIZ`,
  `KLIMAUNLOCK`, `AKTIV`, `STANDZEIT`, `FZOK`, `AUSFALL`, `FEHLFOLGE`
* **Laden** — `LADESTUFE` (unterscheidet aus/lädt/bereit/Erhaltung/entlädt/
  Fehler, die `LAEDT` alle auf 0 abbildet), `LADEART` (AC/DC), `EXTSTROM`,
  `STECKERAUTO`, `BATTTEMP`
* **Wartung** — `ADBLUE`
* **Standort** — `POSART` (geparkt/fährt), `ZUHAUSE`, `ENTF`
* **Neuer Abruf `text`** — Klartexte für einen virtuellen **Texteingang**:
  welchen Zustand das Fahrzeug meldet, ob die Klimatisierung heizt oder kühlt,
  **welche** Tür offen steht, die Anschrift, der Name der Ladesäule
* **Neuer Abruf `ladungen`** — das Ladeprotokoll als Textliste

### Der Fehlergrund wurde geraten — und lag fast immer falsch

Der Endpunkt bestimmte die Fehlerklasse `GRUND`, indem er den Fehlertext nach
`429`, `too many`, `timeout` und `unauthorized` durchsuchte. Im Text steht aber
die **deutsche** Meldung, die `bin/audi.py` erzeugt. Von den vierzehn Meldungen,
die der Dienst schreibt, trafen genau zwei — und die nur zufällig, weil sie das
Wort „Zugangsdaten" enthalten. Ausgerechnet die Unterscheidung, wegen der es
die Zahl gibt — *Konto für 24 Stunden gesperrt* gegen *Audi ist gestört, warten
genügt* —, war unerreichbar. Dazu war `strpos($klein,'5') === 0` nicht
„HTTP 5xx", sondern „der Text beginnt mit der Ziffer 5".

Die Klasse entsteht jetzt an der **Ausnahme selbst**, im Dienst, und wandert
als Zahl in den Zwischenspeicher. Der Endpunkt liest sie, statt zu raten.

### Drei Bremsen gegen die Kontosperre

`abruf` lief an der Steuerungssperre vorbei, die Warteschlange wird im
Sekundentakt abgearbeitet, und ein `abruf` brach die Wartezeit sofort ab. Ein
flatternder Baustein in Loxone konnte damit **jede Sekunde** einen vollständigen
Abruf auslösen. Die Folge ist keine Fehlermeldung, sondern eine
24-Stunden-Sperre des myAudi-Kontos — der Fehlertext dafür stand längst im
Code, der Riegel nicht.

Neu und einstellbar: Mindestabstand für Sofortabrufe (Vorgabe 60 s),
Obergrenze für schaltende Befehle je Stunde (Vorgabe 30) und eine Entprellung
für Änderungen des Ladestroms (Vorgabe 300 s). Die letzte ist für das
Überschussladen entscheidend. Abgewiesen wird **mit Grund**, nicht
stillschweigend.

### Zwei Token statt einem

Das Token steht in jeder Adresse eines virtuellen Eingangs und damit in jeder
Loxone-Projektdatei, die weitergegeben wird. Mit genau diesem Token ließ sich
bisher auch die Klimatisierung starten. Schaltende Aufrufe verlangen jetzt ein
eigenes **Schalttoken**; lesende nehmen beide an. Dazu wahlweise eine
Beschränkung des Endpunkts auf die Adressen, die LoxBerry als Miniserver kennt.

### Neue Befehle

* **Ver- und Entriegeln** (verlangt die S-PIN), **Hupe** und **Lichthupe** —
  hinter einem zweiten Haken, ab Werk aus.
* **`einstellung`** setzt neun Optionen im Fahrzeug: Stecker nach dem Laden
  entriegeln, Klimatisierung beim Entriegeln beenden, Scheibenheizung bei jeder
  Klimatisierung, Klimatisieren ohne Netzanschluss, Sitzheizung und die **vier
  Klimazonen** — letztere eine Audi-eigene Erweiterung, die der
  Volkswagen-Connector nicht hat.
* **`spin_pruefen`** lässt Audi die hinterlegte S-PIN bestätigen, ohne etwas am
  Fahrzeug auszulösen.
* **Probelauf**: jeder schaltende Befehl vertraegt `&probe=1`, und in den
  Einstellungen lässt er sich dauerhaft einschalten. Dann wird der ganze Weg
  gegangen — Freigaben, Grenzen, Drosselung, ob das Fahrzeug die Funktion
  überhaupt anbietet — und **nichts** gesendet. Gerade weil an dieser Linie
  nichts am Fahrzeug erprobt ist, ist das der richtige erste Schritt.

> **Zur Hupe gehört ein Befund über die Bibliothek.** In
> `audi/connector.py` 0.3.2 hängt der `else`-Zweig am `try/except` statt am
> `if` (Z. 3487–3490). Der `else` eines `try` läuft genau dann, wenn **keine**
> Ausnahme kam — also nach einem POST, der 200 oder 204 ergeben hat. Dort wird
> dann `CommandError("Unknown command …")` geworfen. Diese eine Ausnahme ist
> damit der **Beleg für den Erfolg**, nicht für einen Fehlschlag; das Plugin
> wertet sie entsprechend und sagt es in der Antwort. Jede andere Ausnahme
> wird unverändert weitergereicht. Derselbe Fehler steckt im
> Volkswagen-Connector (Z. 1920).
>
> Ebenfalls gemessen: `wake-sleep` mit `sleep` wirft im Connector
> ausdrücklich „Sleep command not supported by vehicle". Das Plugin bietet
> deshalb nur `wake` an.

### Gerechnete Größen und ein Ladeprotokoll

Aus vorhandenen Werten — ohne eine einzige zusätzliche Anfrage an Audi:

* **`ZUHAUSE` und `ENTF`** aus einer hinterlegten Heimatposition mit Radius.
  Ein Breitengrad ist in Loxone kaum zu gebrauchen, ein `ZUHAUSE=1` sofort.
* **`VERBRAUCH`** in kWh/100 km aus dem letzten abgeschlossenen Fahrabschnitt
  und **`LADEKWH`** aus dem letzten Ladevorgang — beides braucht die von Hand
  hinterlegte Batteriekapazität. Fahrabschnitte unter 20 km werden verworfen:
  der Ladezustand kommt in ganzen Prozent, und ein Prozent sind bei 60 kWh
  schon 0,6 kWh.
* **`STANDZEIT`** aus `last_changed` des Fahrzeugzustands — nicht aus
  `last_updated`, das bei jedem Abruf mitwandert.
* **`FEHLFOLGE`**: wie viele Abrufe hintereinander schiefgingen.
* Ein **Ladeprotokoll** (Beginn, Ende, Dauer, Ladezustand davor und danach,
  Kilometerstand, Menge) im neuen Reiter **Ladevorgänge**.

### Automatik: Vorklimatisierung und Ladeempfehlung

Der Dienst hört auf Wunsch fremde MQTT-Themen mit:

* **Vorklimatisierung am Abfahrtsassistenten.** Läuft das Plugin
  *Abfahrtsassistent* auf demselben LoxBerry, startet Audi Connect die
  Klimatisierung selbst — so viele Minuten vor der Abfahrt, wie eingestellt.
  Ausgelöst wird höchstens einmal je Abfahrt, und der Auftrag geht denselben
  Weg durch die Warteschlange wie jeder andere Befehl, mit denselben Wachen.
* **Ladeempfehlung** aus einem beliebigen Thema — Börsenstrompreis aus einem
  der Spotpreis-Plugins, PV-Überschuss in Watt — mit Schwellwert und Richtung.
  Ergebnis ist `LADEEMPF` als 1 oder 0. **Das Plugin entscheidet nicht, ob
  geladen wird**; das gehört nach Loxone. Das Thema besteht aus Buchstaben,
  Ziffern, Punkt, Bindestrich und Unterstrich, Ebenen getrennt durch einen
  Schrägstrich; Platzhalter wie `+` oder `#` gehen nicht, gebraucht wird genau
  ein Wert. Bis 0.9.21 wies das Formular wegen eines Fehlers im Suchmuster
  jedes Thema ab.

Beides ist ab Werk aus und braucht `paho-mqtt`, das `postinstall.sh` zusätzlich
holt. Schlägt das fehl, ist es kein Grund abzubrechen — das Plugin ist ohne
dieses Modul voll brauchbar, nur diese beiden Funktionen bleiben wirkungslos,
und die Selbstprüfung sagt es.

### Fertige Importdateien statt Abtippen

* Der Knopf *Vorlage* gibt es jetzt **je Abruf und je Fahrzeug** — vorher nur
  für den Status und nur für Fahrzeug 1, obwohl die Adressen aller Fahrzeuge
  in einer Tabelle daneben standen.
* Neu ist eine Vorlage für den **virtuellen Ausgang** mit allen Befehlen. Bis
  0.9.7 mussten sie einzeln abgetippt werden, jede Zeile mit einem
  24-stelligen Token darin. Eingreifende Befehle kommen nur hinein, wenn sie
  freigegeben sind — sonst erzeugte die Vorlage einen Ausgang, der jedes Mal
  HTTP 403 bekäme, und der Anwender suchte den Fehler bei sich.
* Der **Abfragezyklus** in der Vorlage folgt jetzt dem eingestellten Takt.
  Vorher stand dort fest 300: bei einem Takt von 900 s fragte Loxone dreimal
  dieselben Werte ab, bei 180 s hinkte es hinterher.

### Neun weitere Befunde aus der Durchsicht

* **Ohne JavaScript war die Seite leer.** Die Reiterinhalte stehen auf
  `display:none`; die Klasse `sm-active` wurde erst vom Skript am Dateiende
  gesetzt. Sie steht jetzt serverseitig, wie es der Hausstandard verlangt.
* **Die Reiterliste stand dreimal** — Positivliste, Leiste, Bereiche. Jetzt
  entsteht sie aus **einem** Feld.
* **Der Reiter *Test* reihte Befehle ein, ohne zu prüfen, ob der Dienst
  läuft.** Der Endpunkt hatte diesen Riegel längst; die Oberfläche blockierte
  bis zu 30 Sekunden und meldete dann „Ergebnis unbekannt" — die Datei blieb
  liegen und wurde beim nächsten Start ausgeführt.
* **`dienst.sh` hatte die alte, zu weiche Prozessprüfung behalten.**
  `au_lib.php` erklärt seit 0.9.7 ausführlich, warum ein `grep` über
  `/proc/<pid>/cmdline` nicht genügt — und `dienst.sh`, das den minütlichen
  Wächter trägt, tat weiterhin genau das. Ein toter Dienst wurde dann **nie**
  neu gestartet, während die Oberfläche korrekt „gestoppt" zeigte.
* **„Es wurde nichts gespeichert." stimmte nicht.** Die Zugangsdaten wurden
  geschrieben, bevor feststand, ob die Zahlenfelder in Ordnung sind. Jetzt
  wird erst geprüft und dann geschrieben. Eine leer abgeschickte E-Mail löscht
  das Konto nicht mehr; dafür gibt es einen eigenen Knopf.
* **`mb_strtolower` stand ungeschützt** in derselben Funktion, in der
  `mb_substr` ausdrücklich mit `function_exists()` abgesichert war. Ohne die
  Erweiterung `mbstring` starb damit **jeder** Endpunktaufruf, bevor die
  abgesicherte Zeile erreicht war.
* **`ALTER` fehlte in zwei Feldlisten**, `GRUND` und `FEHLERTEXT` in allen —
  sie gingen an den Miniserver hinaus und kamen in keiner Tabelle, keiner
  Sprachdatei und keiner Vorlage vor. Es gibt jetzt **eine** Feldliste, aus
  der Antwortzeile, Tabellen und Vorlagen gemeinsam entstehen.
* **`zieltemperatur` fehlte im Reiter Test**, `scheibe_aus`, `wecken` und
  `zieltemperatur` in der Befehlstabelle. Auch die Befehle kommen jetzt aus
  einer einzigen Liste.
* **Tote Einträge** `standheizung_start` / `standheizung_stop` sind entfernt —
  es gab sie weder im Endpunkt noch im Dienst noch im Test.

Dazu: ein **Formulartoken** gegen fremde Absender, die Logdatei wird
**blockweise vom Ende** gelesen statt ganz eingelesen, der Verlauf ist über
mehrere Tage einsehbar und als CSV herunterzuladen (bis 0.9.7 wurden die
Messpunkte bis zu 90 Tage aufbewahrt und nur der heutige gezeigt), und
Störungen landen auf Wunsch im **Benachrichtigungsbereich** des LoxBerry.

## Zwei Bibliotheken, zwei Herkünfte

| Paket | Herkunft | Fassung | erste Fassung |
|---|---|---|---|
| `carconnectivity` | Till Steinbach | 0.11.10 | seit Jahren gepflegt |
| `carconnectivity-connector-audi` | **Achim Fischer** ([acfischer42](https://github.com/acfischer42/CarConnectivity-connector-audi)), auf Steinbachs Gerüst aufbauend | **0.3.2** (25.06.2026) | 28.09.2025, acht Veröffentlichungen |
| `paho-mqtt` | Eclipse | neueste | nur für den Mithörer, ab Werk ungenutzt |

Zum Vergleich: der Volkswagen-Connector desselben Gerüsts steht bei 0.10.6.

**Technisch ist der Audi-Teil weitgehend baugleich**, mit zwei gemessenen
Unterschieden: ihm fehlt `force_enable_access` (deshalb gibt es hier den Haken
*Türzustand erzwingen* nicht), und er hat mit den **vier Klimazonen** eine
Erweiterung, die der Volkswagen-Connector nicht kennt.

Er ist nur **jünger und weniger erprobt**. Deshalb sind in `postinstall.sh`
**beide** Fassungen festgenagelt: ein stillschweigendes Update könnte hier mehr
verändern als anderswo. Schlägt die feste Fassung fehl, wird die neueste
genommen — und das ausdrücklich gemeldet.

**Die Anmeldung stellt das Plugin selbst (seit 0.9.55).** Der Connector 0.3.2
meldet sich bei einem Dienst an, der einen Echtheitsnachweis der myAudi-App
verlangt. `bin/au_anmeldung.py` ersetzt deshalb zur Laufzeit drei Methoden
seiner Sitzung (`login`, `refresh`, `_refresh_with_refresh_token`) durch den
Weg über `group.identity.vwgroup.io` mit der im Browser erteilten Anmeldung
(OAuth 2.0 mit PKCE). Client-Kennung und Programmkennung (`User-Agent`) sind
dabei die der myAudi-App, wie beim Connector selbst; ein Echtheitsnachweis der
App wird weder verlangt noch mitgeschickt. An den Dateien der Bibliothek ändert
es nichts. Geprüft
ist das für den Connector 0.3.2; ist eine andere Fassung installiert, startet
der Dienst nicht, nennt beide Fassungen und meldet `GRUND=8`.

## Eine Grenze

* **Europa.** Der Connector spricht mit dem europäischen Dienst
  (`emea.bff.cariad.digital`).

Eine **Zwei-Faktor-Bestätigung** ist seit 0.9.55 keine Grenze mehr: Sie
geschieht bei der Anmeldung im Browser auf der Seite von Audi.

## Voraussetzungen

* **Python 3.9 oder neuer.** Das erfüllt jeder LoxBerry, den es heute gibt:
  Debian 12 (Bookworm) liefert 3.11, Debian 13 (Trixie) liefert 3.13.
* **Internetverbindung bei der Installation.** Beide Pakete werden von PyPI
  geholt (festgenagelt auf 0.11.10 und 0.3.2), dazu `paho-mqtt`.
* **`python3-venv`.** Systemweites `pip3 install` scheitert auf Debian 12/13 an
  PEP 668 (`externally-managed-environment`); deshalb eine eigene venv unter
  `bin/plugins/audiconnect/venv`.
* MQTT-Gateway eingeschaltet, wenn die Werte per MQTT kommen sollen. Es ist
  seit LoxBerry 3 Bestandteil des Systems und wird unter *System → MQTT
  Gateway* aktiviert, nicht nachinstalliert.
* **Erreichbarer Namensdienst.** Die Bibliothek fragt beim Start einen
  Zeitserver (`pool.ntp.org`), um vor einer falsch gestellten Systemuhr zu
  warnen. Sie fängt dabei nur NTP-eigene Fehler ab — ein DNS-Fehler brächte
  den Konstruktor sonst zum Absturz. Das Plugin kapselt diesen Aufruf und
  vermerkt den Ausfall im Protokoll, statt daran zu sterben.

## Abholtakt: mindestens 180 Sekunden

Untergrenze der Bibliothek, keine Vorsicht dieses Plugins: der Connector wirft
darunter beim Anlegen einen `ValueError`. Das Plugin weist kleinere Werte
deshalb schon in der Oberfläche ab. Fünf Minuten sind ein guter Anfang.

## Aufbau

    bin/audi.py               Abrufdienst (Python, eigene venv)
    bin/au_anmeldung.py       Anmeldung bei myAudi: Link, Codetausch, Erneuern
    bin/au_notify.php         Meldung in den LoxBerry-Benachrichtigungsbereich
    bin/dienst.sh             Start, Stopp, Wächter
    cron/cron.01min           minütlicher Wächter
    webfrontend/htmlauth/     Bedienoberfläche (sechs Reiter)
    webfrontend/html/         Endpunkt für den Miniserver + gemeinsame Bibliothek
    templates/lang/           Sprachdateien und Hilfetexte (de/en)
    templates/help/help.html  Gerüst der Hilfe hinter dem Fragezeichen
    postinstall.sh            venv, Bibliotheken, Rechte, Rückspielen
    preupgrade.sh             Dienst anhalten und sichern, VOR dem Upgrade
    postupgrade.sh            gibt an postinstall.sh ab
    uninstall/uninstall       Dienst beenden, Sicherungen sicher entfernen

Drei Aufgaben, drei Dateien: Die Oberfläche bedient, der Dienst ruft ab, der
Endpunkt bedient den Miniserver. Weder Oberfläche noch Endpunkt sprechen
selbst mit Audi — einzige Ausnahme ist *Anmeldung abschließen*, das den
Anmeldecode über `bin/au_anmeldung.py` eintauscht. Sonst lesen sie den Zwischenspeicher und legen Befehle in einer
Warteschlange ab, die der Dienst im Sekundentakt abarbeitet.

## Einstellungen sichern und zurückspielen

Im Reiter *Einstellungen* stehen zwei Knöpfe.

**Einstellungen sichern** lädt eine JSON-Datei mit allen Einstellungen dieses
Plugins herunter — beide Token, die Zugangsdaten des myAudi-Kontos
(E-Mail, Passwort, S-PIN) **und** die Anmeldung bei myAudi. Damit ist sie alles, was ein zweiter LoxBerry
braucht; damit ist sie aber auch ein Geheimnis. Behandeln Sie die Datei wie
ein Passwort: nicht in ein Forum hängen und nicht an einen Fehlerbericht
heften. Nicht enthalten ist das Merkmal gegen fremde Formulare — das entsteht
auf jeder Anlage neu und darf nicht wandern.

**Einstellungen zurückspielen** liest eine solche Datei wieder ein. Dabei gilt:

* Jeder **Wert** wird geprüft, nicht nur der Schlüsselname — gegen dieselbe
  Liste, die auch das Formular benutzt. Eine Datei mit einem unzulässigen Wert
  wird abgelehnt, und dann ändert sich **gar nichts**.
* Die Datei muss das **Kennzeichen** dieses Plugins tragen (`_plugin` =
  `audiconnect`, seit 0.9.12 in jeder Sicherung). Eine Datei eines anderen
  Plugins oder ganz ohne Kopf wird als Ganzes abgewiesen (seit 0.9.44, nach der
  gemeinsamen Vorlage aller Plugins dieser Reihe).
* Ein **unbekannter Schlüssel** wird nicht übernommen und mit seinem Namen
  gemeldet, nie mit seinem Wert – oben, in `tts`, in `ansage_regeln` und in
  `zugang`; die übrigen Einstellungen werden zurückgespielt (seit 0.9.44).
* Ein **leerer Wert** überschreibt keinen bestehenden; der bisherige bleibt,
  und die Meldung nennt den Namen (seit 0.9.44).
* Was in der Datei **fehlt**, ist eine Beanstandung – ausgenommen die
  Einstellungen, die eine ältere Fassung noch nicht kannte (Sprachausgabe seit
  0.9.25, Haus-Themen und Kabel-Warnung seit 0.9.30/0.9.32); sie behalten
  ihren bisherigen Wert, und die Meldung nennt sie.
* Die **Anmeldung bei myAudi** (`zugang.anmeldung`, `zugang.anmeldung_kennung`,
  seit 0.9.55) wird übernommen, wenn hier keine gilt oder die Sicherung eine
  andere trägt. Stammt sie von derselben Anmeldung, bleibt die hiesige: Audi
  kann das Refresh-Token bei jeder Erneuerung ersetzen, das gesicherte ist dann
  schon verbraucht. Aus demselben Grund stören sich zwei Anlagen mit derselben
  Anmeldung; auf der zweiten bitte neu anmelden.
* Danach wird der **Dienst nachgezogen**, und die Meldung sagt, was mit ihm
  geschah — neu gestartet, oder er lief nicht und bleibt gestoppt.
* Trägt diese Anlage einen Wert, den das Zurückspielen abweisen würde — etwa
  von Hand in `audi.json` eingetragen, oder einen unbekannten Schlüssel —,
  steht über den beiden Knöpfen eine **gelbe Warnung** mit den Namen dieser
  Einstellungen. Die Sicherung wird trotzdem vollständig geliefert; ihr Kopf
  `_warnung` nennt dieselben Namen, nie Werte.

> **Was sich gegenüber 0.9.11 geändert hat.** Dort prüfte das Zurückspielen
> nur die Schlüsselnamen: eine Datei, in der das Abrufintervall gar keine
> Zahl war, wurde angenommen und geschrieben. Fehlende Schlüssel fielen auf
> die Werkseinstellung zurück — eine Sicherung aus einer älteren Fassung
> löschte damit **beide Token**, und die Meldung war grün. Und der Warntext
> versprach Zugangsdaten, die gar nicht in der Datei standen.

## Was ein Update überlebt

Der LoxBerry-Installer räumt beim Upgrade **beide** Plugin-Ordner ab —
`config/plugins/<ordner>/` und `data/plugins/<ordner>/`. Nachgemessen an
`sbin/plugininstall.pl` selbst: `purge_installation` wird an zwei Stellen
gerufen, einmal beim Deinstallieren und einmal im Upgrade-Zweig, und der
Block, der die Ordner löscht, prüft dabei nicht, welcher der beiden Fälle
vorliegt.

Was ein Update überstehen soll, muss deshalb **neben** den Ordnern liegen —
ein `rm -rf <ordner>/` trifft den Nachbarn mit dem Punkt nicht:

    config/plugins/<ordner>.backup.audi.json     die Einstellungen
    config/plugins/<ordner>.backup.zugang.json   die Zugangsdaten (0600)
    config/plugins/<ordner>.lief_vorher          Startmerker
    data/plugins/<ordner>.rettung/               Verlauf, Ladeprotokoll,
                                                 Merker, Anmeldung bei
                                                 myAudi, Zugangstoken
    data/plugins/<ordner>.upgrade_laeuft         Marke: es läuft gerade
                                                 eine Aktualisierung

`preupgrade.sh` legt das an, `postinstall.sh` spielt es zurück, und das
Deinstallationsskript räumt es wieder weg — im Rettungsordner stehen die
Anmeldung und das Zugangstoken des Kontos.

Seit 0.9.18 entscheiden beide dabei nach **Inhalt**: eine Konfiguration, die
kein Geheimnis mehr trägt, überschreibt keine Sicherung, die eines trägt, und
eine Konfiguration ohne Geheimnis wird aus der Sicherung zurückgeholt — auch
dann, wenn sie weder leer noch `{}` ist.

> **Was sich gegenüber 0.9.11 geändert hat.** Bis dahin behaupteten
> `preupgrade.sh`, `postinstall.sh` und der Quelltext des Dienstes, der
> Datenordner überlebe ein Update. Er tut es nicht. Mit jedem Update gingen
> das Ladeprotokoll, bis zu 90 Tage Verlauf, der angefangene Ladevorgang und
> die Anmeldemarken verloren — und mit dem Sollmerker auch die Möglichkeit
> des Wächters, den Dienst von selbst zurückzuholen.

## Anmeldung und Zugangsdaten

**Anmeldung bei myAudi (seit 0.9.55).** Im Reiter *Einstellungen*:

1. *Anmeldung beginnen* drücken. Der Vorgang gilt 15 Minuten.
2. *Anmeldeseite von Audi öffnen* und sich dort anmelden. Das Passwort sieht
   nur Audi.
3. Der Browser meldet danach, dass er die Seite nicht laden kann; das ist
   richtig so. In der Adresszeile steht jetzt eine Adresse, die mit
   `http://localhost:8080/myaudi-callback?` beginnt.
4. Diese ganze Adresse einfügen und *Anmeldung abschließen* drücken. Läuft der
   Dienst, wird er neu gestartet; sonst jetzt *Dienst starten*.

Gespeichert wird das Refresh-Token in
`data/plugins/audiconnect/anmeldung.json` mit den Rechten 0600. Der Dienst
holt damit Zugangstoken; ersetzt Audi das Refresh-Token, schreibt er das neue
unteilbar zurück. Es steht nie im Protokoll, in einer Meldung oder auf der
Seite. Nur wenn Audi es ausdrücklich ablehnt (`invalid_grant`), gilt die
Anmeldung als abgelaufen; eine Netzstörung ändert nichts an ihr.

**E-Mail und Passwort** braucht das Plugin nicht mehr. Schon gespeicherte
liegen zusammen mit der S-PIN in
`config/plugins/audiconnect/zugang.json` mit den Rechten 0600, nicht in der
Konfiguration, die die Oberfläche anzeigt, und nie in der Loxone-Projektdatei.

Das kurzlebige Zugangstoken legt die Bibliothek in
`data/plugins/audiconnect/token.json` ab. Die Datei entsteht seit 0.9.12
gleich mit den Rechten 0600 — der Dienst setzt dafür beim Anlegen der
Bibliothek kurz die `umask` —, und er zieht die Rechte zusätzlich einmal je
Abrufzyklus nach. Bis 0.9.11 stand hier, sie würden *nach jedem
Schreibvorgang* nachgesetzt; das konnte nicht stimmen, denn geschrieben wird
die Datei von der Bibliothek, und `rechte_sichern()` läuft an drei Stellen —
einmal nach dem Einrichten, einmal je Zyklus, einmal beim Beenden. Der Knopf
*Zugangstoken verwerfen* löscht es; die Anmeldung bleibt.

**Anmeldesperre (seit 0.9.22).** Ist die Anmeldung abgelaufen oder widerrufen,
sofort, sonst nach fünf Ablehnungen hintereinander fragt der Dienst nicht mehr
bei Audi nach und meldet es (`GRUND=2`), bis Sie sich im Reiter *Einstellungen*
erneut angemeldet haben. So sperrt Audi das Konto nicht wegen wiederholter
Fehlanmeldungen.

Die **S-PIN** wird ausschließlich für Ver- und Entriegeln gebraucht. Ohne sie
weist der Connector diese beiden Befehle ab; das Plugin sagt das vorher, statt
den Anwender in die Fehlermeldung des Anbieters laufen zu lassen.

**Beanstandungen.** Wird beim Speichern ein Feld beanstandet, wird **nichts**
gespeichert, auch nicht die übrigen Felder. Die eingetippten Werte stehen nach
dem Neuladen wieder im Formular, das beanstandete Feld ist rot umrandet;
Passwort und S-PIN reisen dabei nie mit. Ein **leer abgeschicktes E-Mail-Feld**
entfernt seit 0.9.55 E-Mail und Passwort, und die Meldung sagt es; die
Anmeldung und die S-PIN bleiben. Alles zusammen löscht der Knopf
*Zugangsdaten und Anmeldung löschen*. Für Passwort und S-PIN heißt ein leeres Feld
weiterhin „unverändert“.

## Einbindung in Loxone

Der Reiter *Einbindung in Loxone* führt in neun Schritten durch die Einbindung über HTTP, mit den Vorlagen zum
Einlesen und in Schritt 8 den **Baustein-Listen** der vier Seiten zum Nachbauen. Fertig verbunden stehen die
Bausteine auf den Seiten „AudiConnect“, „AudiConnect Laden“, „AudiConnect Klima und Befehle“ und „AudiConnect
Fahrzeug“ im [LoxBerry-Plugins Musterprojekt](https://github.com/timanders22/LoxBerry-Plugins-Musterprojekt) –
die ganze Projektdatei mit allen Plugin-Seiten und Vorlagen.

## Endpunkte für Loxone

Lesende Aufrufe nehmen **beide** Token an, schaltende nur das Schalttoken.
Statt der laufenden Nummer darf überall auch die Fahrgestellnummer stehen
(`fahrzeug=WAU…`). Jeder schaltende Aufruf verträgt `&probe=1`.

| Aufruf | Zweck |
|---|---|
| `?token=T&aktion=status&fahrzeug=N` | Hauptwerte, 29 Felder |
| `?token=T&aktion=laden&fahrzeug=N` | Ladewerte, 20 Felder |
| `?token=T&aktion=wartung&fahrzeug=N` | Inspektion, Ölservice, AdBlue |
| `?token=T&aktion=position&fahrzeug=N` | Standort, Geofence, Anschrift in einer zweiten Zeile |
| `?token=T&aktion=text&fahrzeug=N` | Klartexte zum Ansehen im Browser (in Loxone über MQTT, siehe Reiter Schritt 4) |
| `?token=T&aktion=ladungen` | protokollierte Ladevorgänge |
| `?token=T&aktion=fahrzeuge` | Liste der erkannten Fahrzeuge |
| `?token=T&aktion=roh` | vollständiges Abbild als JSON |
| `?token=S&aktion=klima_start&temp=21` / `klima_stop` | Klimatisierung |
| `?token=S&aktion=zieltemperatur&temp=21` | Zieltemperatur setzen |
| `?token=S&aktion=laden_start` / `laden_stop` | Ladevorgang |
| `?token=S&aktion=ladegrenze&prozent=80` | Ladegrenze (10–100, wird auf Zehnerschritte gerundet) |
| `?token=S&aktion=ladestrom&ampere=16` | Ladestrom (5, 6, 10, 13, 16 oder 32) |
| `?token=S&aktion=scheibe_ein` / `scheibe_aus` | Scheibenheizung |
| `?token=S&aktion=wecken` | Fahrzeug aus dem Ruhezustand holen |
| `?token=S&aktion=einstellung&name=…&wert=0\|1` | neun Fahrzeugeinstellungen |
| `?token=S&aktion=spin_pruefen` | S-PIN von Audi bestätigen lassen |
| `?token=S&aktion=abruf` | sofort abrufen statt auf den Takt zu warten |
| `?token=S&aktion=verriegeln` / `entriegeln` | **zweiter Haken**, verlangt die S-PIN |
| `?token=S&aktion=hupe` / `lichthupe` `[&dauer=10]` | **zweiter Haken** |

`ZUSTAND` ist eine Stufe: `0` offline, `1` geparkt, `2` Zündung an, `3` fährt.
`GRUND` nennt die Fehlerklasse: `0` in Ordnung, `1` nie gelaufen, `2` Anmeldung
abgelehnt, `3` Konto gedrosselt, `4` Audi nicht erreichbar, `5` Störung bei
Audi, `6` kein Fahrzeug im Konto, `7` Anmeldung bei myAudi fehlt, `8` Einrichtung
fehlerhaft, `9` unbekannt, `10` Abbild älter als das Dreifache des Takts (der
Dienst steht oder hängt).

**`OK` (seit 0.9.22):** `OK=1` heißt, das Abbild ist gültig — höchstens
dreimal so alt wie der Takt. Ist es älter, kommt `OK=0`; `ALTER` steht
unverändert daneben, und `GRUND` nennt die Ursache. Ein einzelner
misslungener Abruf setzt `OK` nicht auf 0: das Abbild ist dann noch brauchbar,
und `GRUND` nennt die Störung. Bis 0.9.21 hing `OK` allein am letzten Abruf —
ein toter Dienst meldete auf Dauer `OK=1`.

**Ein Strich als Wert** heißt: dieser Wert liegt nicht vor. Es wird bewusst
keine 0 gesendet — eine 0 wäre eine stille Falschaussage. Loxone behält dann
den letzten gültigen Wert; deshalb gehören `ALTER`, `OK` und `GRUND` immer mit
ausgewertet.

Schaltende Aufrufe antworten mit `SET;OK=…`: `1` angenommen, `0` abgelehnt (mit
Grund), `2` eingereiht, aber innerhalb der Wartezeit ohne Antwort — also
Ergebnis unbekannt.

**Derselbe Sollwert geht nur einmal je Minute hinaus.** Derselbe Sollwert für
dasselbe Fahrzeug — `klima_start` mit derselben Temperatur, `klima_stop`,
`laden_start`/`laden_stop`, `verriegeln`/`entriegeln`,
`scheibe_ein`/`scheibe_aus`, `zieltemperatur`, `ladegrenze` und `einstellung`
je Name — geht innerhalb von 60 Sekunden nur einmal an Audi. Der zweite Aufruf
bekommt `SET;OK=1;AKTION=…;UNVERAENDERT=1`, wird nicht eingereiht und zählt
nicht zur Obergrenze je Stunde. Ein anderer Wert geht sofort hinaus (kein
429). Nicht gebremst sind Ereignisse: `abruf`, `wecken`, `hupe`, `lichthupe`
und `spin_pruefen`; den Ladestrom entprellt wie bisher der Dienst. Lehnt der
Dienst einen Befehl ab (`OK=0`), gilt er nicht als gesendet. Ein Befehl aus dem
Reiter *Test* geht an dieser Bremse vorbei und hebt sie für seine Gruppe auf.
Lässt sich die Merkdatei der Bremse nicht führen, antwortet der Endpunkt mit
HTTP 503 und `GRUND=BREMSE_MERKER`.

**Was `OK=1` nicht heißt.** Der Audi-Server hat den Auftrag mit HTTP 200
entgegengenommen. Ob das Fahrzeug ihn ausgeführt hat, zeigt erst der nächste
Abruf.

## MQTT: retained, Lebenszeichen und Abo

Seit 0.9.22 steht jedes Thema in einer Tabelle, `bin/au_themen.json`; der
Dienst sendet danach, und der Reiter *MQTT* zeigt sie mit einer Spalte
*retained*.

* **Retained** gehen die Zustände des Fahrzeugs hinaus — Verriegelung,
  Türen, Fenster, Ladekabel, Ladegrenze, Modell, Kilometerstand und die
  übrigen, die die Tabelle so führt —, damit Loxone sie nach einem Neustart
  von Miniserver, Gateway oder Broker sofort hat. **Nie retained** sind
  `ok`, `grund`, `fehlfolge`, `fahrzeugN/ok`, `erreichbar`, Messwerte mit
  Zeitbezug (Ladezustand, Reichweite, Leistung, Temperaturen, Tage bis …),
  die Position und die Fertigzeitpunkte.
* Ein Zustand ohne Aussage geht als `-` hinaus, nie leer; ein Messwert ohne
  Wert wird gar nicht gesendet.
* **Lebenszeichen:** `status/ts` (Unix-Zeit) und `status/zaehler` bei jedem
  Durchgang, nie retained.
* Beim Wechsel des Präfixes, beim Ausschalten von MQTT, für ein Fahrzeug, das
  das Konto nicht mehr führt, und bei der Deinstallation räumt das Plugin
  seine zurückbehaltenen Themen am Broker ab und liest nach.
* **Abo:** Das Plugin bringt `mqtt_subscriptions.cfg` mit `<präfix>/#` im
  eigenen Konfigurationsordner mit; das MQTT-Gateway V1 liest diese Datei.
  Sie folgt dem Präfix beim Speichern und bei jedem Takt des Dienstes.

## Einheiten

Alle Werte werden in feste Einheiten umgerechnet, bevor sie den Endpunkt
verlassen: Kilometer, Grad Celsius, Kilowatt, km/h, Prozent, Ampere. Die
Bibliothek liefert je nach Kontoeinstellung auch Meilen und Fahrenheit — wer
das nicht umrechnet, sendet irgendwann Meilen an einen Baustein, der Kilometer
erwartet, und niemand sieht es, weil die Zahl plausibel bleibt.

## Was das Plugin nicht kann

* **Sieben Werte des Kernmodells** — siehe oben. Das ist keine Entscheidung
  dieses Plugins, sondern eine gemessene Lücke des Audi-Connectors.
* **Warnleuchten und Fehlerspeicher.** Der Connector fragt
  `vehicleHealthWarnings` zwar ab, überführt es aber in **kein** Attribut; es
  ist nur roh über `rawAPI` erreichbar, und ein modelliertes Feld gibt es
  nicht. (Bis 0.9.7 versprach der Kopf des Endpunkts hier Warnleuchten,
  während die README einen Absatz später schrieb, es gebe kein Feld dafür —
  ein Widerspruch in der eigenen Dokumentation, der jetzt aufgelöst ist.)
* **Ladeprofile und Abfahrtszeiten im Fahrzeug** (`chargingProfiles`,
  `departureTimers`). Ebenfalls abgefragt, aber nicht modelliert; es gibt weder
  Setter noch Befehl. Die Vorklimatisierung dieses Plugins läuft deshalb über
  den Abfahrtsassistenten und die Klimatisierung, nicht über die Zeitschaltuhr
  des Fahrzeugs.
* **Reifendruck.** Im Kernmodell nicht vorhanden.
* **Fahrten und Ladesitzungen aus der Bibliothek.** Weder Kern noch Connector
  führen sie; das Ladeprotokoll dieses Plugins entsteht aus beobachteten
  Zustandswechseln.
* **Schlafen schicken.** `wake-sleep` mit `sleep` wirft im Connector
  ausdrücklich einen Fehler.
* **Türzustand erzwingen.** Den Schalter `force_enable_access`, den der
  Volkswagen-Connector anbietet, gibt es im Audi-Connector nicht.

## Datenschutz

Es sind keine persönlichen Daten im Plugin enthalten. Zugangsdaten und alle
Einstellungen liegen ausschließlich in der lokalen Konfiguration. Verbindungen
gibt es nur zum Audi-Dienst, zu einem Zeitserver, bei der Installation zu PyPI
und — sobald geladen wird und die Position bekannt ist — zu OpenStreetMap, das
der Bibliothekskern für Anschrift und Ladesäulenname selbst befragt. Der
Standortabruf lässt sich vollständig abschalten; dann entsteht er gar nicht
erst.

## Lizenz

MIT — siehe [LICENSE](LICENSE). Die Anbindung nutzt
[carconnectivity](https://github.com/tillsteinbach/CarConnectivity) von Till
Steinbach und den
[Audi-Connector](https://github.com/acfischer42/CarConnectivity-connector-audi)
von Achim Fischer (beide MIT). Das Anmeldeverfahren in `bin/au_anmeldung.py`
(Adressen, Kennung und Umfang der Anmeldung) folgt der
Home-Assistant-Integration
[audi_connect_ha](https://github.com/audiconnect/audi_connect_ha) (MIT,
© 2019 Arjen van Rhijn) und einer davon abgeleiteten Abspaltung des
Audi-Connectors (MIT, © 2025 Achim Fischer). Das ist keine amtliche Audi-Schnittstelle: Audi
kann sie ohne Ankündigung ändern, womit dieses Plugin unbrauchbar würde. Das
Projekt ist weder mit der AUDI AG verbunden noch von dort unterstützt.
