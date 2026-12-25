<?php
/**
 * Audi Connect - die Aktionen des Reiters Test
 *
 * Die Selbstpruefung beantwortet OHNE Loxone und ohne Audi-Konto, ob die
 * Einrichtung traegt. Was sich nur mit Fahrzeug pruefen liesse, wird als
 * solches benannt statt geraten.
 */

/** Eine Zeile der Selbstpruefung. $stand: 1 = ja, 0 = nein, -1 = Hinweis. */
function au_pruefzeile($stand, $frage, $antwort)
{
    return array('stand' => $stand, 'frage' => $frage, 'antwort' => $antwort);
}

function au_pruefungen($oberflaeche = array())
{
    $p = au_paths();
    $cfg = au_config();
    $z = au_zugang();
    $zeilen = array();

    $venv = $p['bindir'] . '/venv/bin/python3';
    $zeilen[] = au_pruefzeile(is_file($venv) ? 1 : 0, au_t('TEST.F_VENV'),
        is_file($venv) ? $venv : au_t('TEST.A_VENV_FEHLT'));

    // carconnectivity verlangt Python 3.9 oder neuer. Das ist auf jedem
    // LoxBerry erfuellt, den es heute gibt (Debian 12 liefert 3.11) - die
    // Zeile bleibt trotzdem stehen, damit man es schwarz auf weiss hat.
    $pyv = au_python_fassung();
    $pyok = 0;
    if ($pyv !== '') {
        // Nicht blind auf $teile[1] zugreifen. Fehlt die virtuelle Umgebung,
        // liefert die Abfrage keine Fassungsnummer, sondern einen Fehlertext
        // wie "python3: not found" - explode ergibt dann ein Feld mit einem
        // einzigen Element, und der Zugriff auf [1] setzt unter PHP 8 eine
        // Warnung ab. Ausgerechnet in der Selbstpruefung, die den Fehler
        // erklaeren soll.
        $teile = explode('.', $pyv);
        $haupt = isset($teile[0]) ? (int) $teile[0] : 0;
        $neben = isset($teile[1]) ? (int) $teile[1] : 0;
        $pyok = ($haupt > 3 || ($haupt === 3 && $neben >= 9)) ? 1 : 0;
    }
    // U13: "nicht feststellbar" ist kein Kreuz (Klasse 8).
    $zeilen[] = au_pruefzeile($pyv === '' ? -1 : $pyok, au_t('TEST.F_PYTHON'),
        $pyv !== '' ? au_e($pyv) . ($pyok ? '' : ' &mdash; ' . au_t('TEST.A_PYTHON_ZU_ALT'))
                    : au_t('TEST.A_PYTHON_UNBEKANNT'));

    $f = au_bibliothek_fassungen();
    $zeilen[] = au_pruefzeile($f['kern'] !== '' ? 1 : 0, au_t('TEST.F_LIB'),
        $f['kern'] !== '' ? 'carconnectivity ' . au_e($f['kern']) : au_t('TEST.A_LIB_FEHLT'));
    $zeilen[] = au_pruefzeile($f['connector'] !== '' ? 1 : 0, au_t('TEST.F_CONNECTOR'),
        $f['connector'] !== '' ? 'carconnectivity-connector-audi ' . au_e($f['connector'])
                               : au_t('TEST.A_CONNECTOR_FEHLT'));

    /* paho-mqtt braucht NUR der Horcher. Ist kein fremdes Thema abonniert,
     * ist sein Fehlen kein Mangel - dann steht hier ein Hinweis und kein
     * Kreuz. Ein Kreuz fuer etwas, das gar nicht gebraucht wird, macht die
     * Selbstpruefung stumpf. */
    $themen = au_horcher_themen($cfg);
    if ($themen) {
        $zeilen[] = au_pruefzeile($f['paho'] !== '' ? 1 : 0, au_t('TEST.F_PAHO'),
            $f['paho'] !== '' ? 'paho-mqtt ' . au_e($f['paho']) : au_t('TEST.A_PAHO_FEHLT'));
    } else {
        $zeilen[] = au_pruefzeile(-1, au_t('TEST.F_PAHO'),
            $f['paho'] !== '' ? 'paho-mqtt ' . au_e($f['paho']) : au_t('TEST.A_PAHO_UNNOETIG'));
    }

    /* Die Marke "Aktualisierung laeuft". Zu jeder Regel gehoert das
     * Werkzeug, das sie findet (Hausregeln Punkt 6) - hier ist es diese
     * Zeile. Drei Ausgaenge, nicht zwei:
     *   keine Marke               grauer Punkt, Hinweis
     *   Marke gilt                grauer Punkt: es laeuft gerade eine
     *                             Installation, das ist kein Mangel
     *   Marke liegt, gilt nicht   KREUZ: postinstall.sh haette sie
     *                             entfernen muessen. Eine abgebrochene
     *                             Installation hat sie liegen lassen.
     * Der Dienst ist davon nicht mehr betroffen (aelter als 3600 s oder
     * unlesbar heisst: sie gilt nicht), aber die Datei gehoert weg. */
    $au_marke = au_marke();
    if ($au_marke === null) {
        $zeilen[] = au_pruefzeile(-1, au_t('TEST.F_UPGRADE_MARKE'),
            au_t('TEST.A_UPGRADE_KEINE'));
    } elseif ($au_marke['gilt']) {
        $zeilen[] = au_pruefzeile(-1, au_t('TEST.F_UPGRADE_MARKE'),
            sprintf(au_t('TEST.A_UPGRADE_LAEUFT'), (int) $au_marke['alter']));
    } elseif ($au_marke['alter'] === null) {
        $zeilen[] = au_pruefzeile(0, au_t('TEST.F_UPGRADE_MARKE'),
            au_t('TEST.A_UPGRADE_UNLESBAR'));
    } else {
        $zeilen[] = au_pruefzeile(0, au_t('TEST.F_UPGRADE_MARKE'),
            sprintf(au_t('TEST.A_UPGRADE_ALT'), (int) $au_marke['alter']));
    }

    $pid = au_dienst_pid();
    /* U13 (Durchgang 29.09.2026): ein bewusst angehaltener Dienst ist kein
     * Mangel - grauer Punkt statt Kreuz. Ein Kreuz nur, wenn er laufen SOLL
     * und nicht laeuft. */
    $soll = au_dienst_soll();
    $zeilen[] = au_pruefzeile($pid > 0 ? 1 : ($soll ? 0 : -1), au_t('TEST.F_DIENST'),
        $pid > 0 ? au_t('TEST.A_DIENST_LAEUFT') . ' ' . $pid
                 : (au_dienst_soll() ? au_t('TEST.A_DIENST_SOLL_TOT') : au_t('TEST.A_DIENST_GESTOPPT')));

    $anm = au_anmeldung();
    if (!$anm['da']) {
        $zeilen[] = au_pruefzeile(0, au_t('TEST.F_ANMELDUNG'),
            au_t($z['email'] !== '' && $z['laenge'] > 0 ? 'TEST.A_ANMELDUNG_ALT' : 'TEST.A_ANMELDUNG_FEHLT'));
    } elseif ($anm['abgelehnt']) {
        $zeilen[] = au_pruefzeile(0, au_t('TEST.F_ANMELDUNG'),
            sprintf(au_t('TEST.A_ANMELDUNG_ABGELEHNT'), date('d.m.Y H:i', $anm['abgelehnt'])));
    } else {
        $zeilen[] = au_pruefzeile(1, au_t('TEST.F_ANMELDUNG'), sprintf(au_t('TEST.A_ANMELDUNG_DA'),
            date('d.m.Y H:i', $anm['seit']), $anm['erneuert'] > 0 ? date('d.m.Y H:i', $anm['erneuert']) : '-'));
    }
    $soll_c = au_anmeldung_connectoren();
    if ($f['connector'] === '' || !$soll_c) {
        $zeilen[] = au_pruefzeile(-1, au_t('TEST.F_ANSCHLUSS'), au_t('TEST.A_ANSCHLUSS_UNKLAR'));
    } elseif (in_array($f['connector'], $soll_c, true)) {
        $zeilen[] = au_pruefzeile(1, au_t('TEST.F_ANSCHLUSS'), sprintf(au_t('TEST.A_ANSCHLUSS_DA'), au_e($f['connector'])));
    } else {
        $zeilen[] = au_pruefzeile(0, au_t('TEST.F_ANSCHLUSS'),
            sprintf(au_t('TEST.A_ANSCHLUSS_NEIN'), au_e($f['connector']), au_e(implode(', ', $soll_c))));
    }
    $zeilen[] = au_pruefzeile(-1, au_t('TEST.F_KONTO'),
        $z['email'] !== '' || $z['laenge'] > 0 ? au_t('TEST.A_KONTO_DA') : au_t('TEST.A_KONTO_FEHLT'));

    /* Die S-PIN ist nur dann Pflicht, wenn eingreifende Befehle freigegeben
     * sind: ohne sie weist der Connector Ver- und Entriegeln ab. */
    if (!empty($cfg['gefahr_ein'])) {
        $zeilen[] = au_pruefzeile($z['spin_laenge'] === 4 ? 1 : 0, au_t('TEST.F_SPIN'),
            $z['spin_laenge'] === 4 ? au_t('TEST.A_SPIN_DA') : au_t('TEST.A_SPIN_FEHLT'));
    } else {
        $zeilen[] = au_pruefzeile(-1, au_t('TEST.F_SPIN'),
            $z['spin_laenge'] > 0 ? au_t('TEST.A_SPIN_DA') : au_t('TEST.A_SPIN_UNNOETIG'));
    }

    $rechte = is_file($p['zugang']) ? (fileperms($p['zugang']) & 0777) : -1;
    // U13: ueber eine fehlende Datei wird nicht geurteilt - grau.
    $zeilen[] = au_pruefzeile($rechte < 0 ? -1 : (($rechte & 0077) === 0 ? 1 : 0),
        au_t('TEST.F_RECHTE'),
        $rechte >= 0 ? '0' . decoct($rechte) : au_t('TEST.A_ZUGANGSDATEI_FEHLT'));

    // In der Markendatei der Bibliothek stehen Anmeldemarken. Sie darf
    // niemandem sonst lesbar sein; die Bibliothek setzt die Rechte nicht
    // selbst, der Dienst holt es nach.
    $adatei = $p['datadir'] . '/anmeldung.json';
    $ar = is_file($adatei) ? (fileperms($adatei) & 0777) : -1;
    $zeilen[] = au_pruefzeile($ar < 0 ? -1 : (($ar & 0077) === 0 ? 1 : 0), au_t('TEST.F_ANMELDEDATEI'),
        $ar >= 0 ? '0' . decoct($ar) : au_t('TEST.A_MARKE_FEHLT'));
    $marke = $p['datadir'] . '/token.json';
    if (is_file($marke)) {
        $mr = fileperms($marke) & 0777;
        $zeilen[] = au_pruefzeile(($mr & 0077) === 0 ? 1 : 0, au_t('TEST.F_MARKE'),
            '0' . decoct($mr));
    } else {
        $zeilen[] = au_pruefzeile(-1, au_t('TEST.F_MARKE'), au_t('TEST.A_MARKE_FEHLT'));
    }

    /* Zwei getrennte Token. Sind sie gleich, ist die Trennung wirkungslos -
     * das kann nur von Hand in der audi.json kommen. */
    $lese = (string) $cfg['aktionstoken'];
    $schalt = (string) $cfg['schalttoken'];
    if ($lese === '' || $schalt === '') {
        $zeilen[] = au_pruefzeile(0, au_t('TEST.F_TOKEN'), au_t('TEST.A_TOKEN_FEHLT'));
    } elseif ($lese === $schalt) {
        $zeilen[] = au_pruefzeile(0, au_t('TEST.F_TOKEN'), au_t('TEST.A_TOKEN_GLEICH'));
    } else {
        $zeilen[] = au_pruefzeile(1, au_t('TEST.F_TOKEN'), au_t('TEST.A_TOKEN_OK'));
    }

    $fahrzeuge = au_fahrzeuge();
    $zeilen[] = au_pruefzeile(count($fahrzeuge) > 0 ? 1 : 0, au_t('TEST.F_FAHRZEUGE'),
        count($fahrzeuge) > 0 ? sprintf(au_t('TEST.A_FAHRZEUGE'), count($fahrzeuge))
                              : au_t('TEST.A_KEINE_FAHRZEUGE'));

    // Ausgefallene Einzelabrufe benennen, statt sie zu verschweigen. Ein
    // Fahrzeug, das die Klimasteuerung nicht kennt, ist kein Fehler - ein
    // stillschweigend leeres Feld dagegen schon.
    $aus = array();
    foreach ($fahrzeuge as $nr => $f2) {
        if (!empty($f2['ausfaelle']) && is_array($f2['ausfaelle'])) {
            foreach (array_keys($f2['ausfaelle']) as $name) {
                $aus[] = $nr . ':' . $name;
            }
        }
    }
    if ($aus) {
        $zeilen[] = au_pruefzeile(0, au_t('TEST.F_AUSFAELLE'), au_e(implode(', ', $aus)));
    } elseif ($fahrzeuge) {
        $zeilen[] = au_pruefzeile(1, au_t('TEST.F_AUSFAELLE'), au_t('TEST.A_KEINE_AUSFAELLE'));
    }

    /* U13: ueber einen Dienst, der nicht laeuft, wird kein Herzschlag
     * beurteilt (Regeln/04, Klasse 8). Bis 0.9.21 stand bei angehaltenem
     * Dienst ein zweites Kreuz fuer dieselbe Ursache (gemessen, p6 A2). */
    $alter = au_alter();
    if ($alter < 0) {
        $zeilen[] = au_pruefzeile($pid > 0 ? 0 : -1, au_t('TEST.F_ABRUF'), au_t('TEST.A_NIE_ABGERUFEN'));
    } else {
        $frisch = $alter <= max(600, 3 * (int) $cfg['intervall']);
        $zeilen[] = au_pruefzeile($frisch ? 1 : ($pid > 0 ? 0 : -1), au_t('TEST.F_ABRUF'),
            sprintf(au_t('TEST.A_ABRUF_ALTER'), $alter)
            . (($frisch || $pid > 0) ? '' : ' &mdash; ' . au_t('TEST.A_ABRUF_DIENST_AUS')));
    }

    $zu = au_zustand();
    if (!empty($zu['fehler'])) {
        $zeilen[] = au_pruefzeile(0, au_t('TEST.F_LETZTER_FEHLER'), au_e($zu['fehler']));
    }

    /* Veroeffentlicht DIESES Plugin ueberhaupt? (Regeln/04, B46 aus
     * BatterieBMS 0.9.17, 06.09.2026)
     *
     * Die Zeile darunter liest den Autostart des GATEWAYS aus der
     * general.json - das ist eine Aussage ueber LoxBerry, nicht ueber dieses
     * Plugin. Steht der eigene Schalter auf aus, geht nichts an den Broker
     * und damit nichts an Loxone; der Reiter zeigte dazu trotzdem einen
     * gruenen Haken und konnte die beiden Faelle gar nicht unterscheiden.
     * Am Geraet gemessen (BatterieBMS, 06.09.2026): Dienst lief, Gateway
     * lief, 35 s Mithoeren am Broker bei 30 s Takt - keine einzige Nachricht.
     *
     * Grau statt rot: ausgeschaltet ist eine Entscheidung, kein Fehler. */
    // 0.9.52: faellt das Themen-Praefix auf einen gemeinsamen Bereich unter haus/ (Regeln/07)?
    $au_hb = au_pruef_praefix_haus($cfg);
    $zeilen[] = au_pruefzeile($au_hb[0], au_e(au_t('HAUSBEREICH.F_TEST')), $au_hb[1]);
    $mqttEin = !empty($cfg['mqtt_ein']);
    $zeilen[] = au_pruefzeile($mqttEin ? 1 : -1, au_t('TEST.F_MQTT_EIN'),
        au_t($mqttEin ? 'TEST.A_MQTT_EIN_JA' : 'TEST.A_MQTT_EIN_NEIN'));

    $m = au_mqtt_zustand();
    if (!$m['gefunden']) {
        $zeilen[] = au_pruefzeile(0, au_t('TEST.F_MQTT'), au_t('TEST.A_MQTT_NICHT_GEFUNDEN'));
    } elseif ($m['autostart']) {
        $zeilen[] = au_pruefzeile(1, au_t('TEST.F_MQTT'),
            au_e($m['broker']) . ':' . au_e($m['brokerport']) . ' (UDP ' . (int) $m['udpport'] . ')');
    } else {
        $zeilen[] = au_pruefzeile(0, au_t('TEST.F_MQTT'), au_t('TEST.A_MQTT_AUS'));
    }

    /* Der Horcher: erwartete Themen gegen die tatsaechlich abonnierten.
     *
     * Genau dafuer steht die Themenliste an ZWEI Stellen - hier und in
     * bin/audi.py. Weichen sie ab, hat der Dienst eine Aenderung der
     * Einstellungen nicht nachgezogen; die Vorklimatisierung loest dann nie
     * aus, und das sieht aus wie ein Fehler des Abfahrtsassistenten. */
    if ($themen) {
        $h = au_horcher_zustand();
        $fehlend = array_diff($themen, $h['themen']);
        if ($h['fehler'] !== '') {
            $zeilen[] = au_pruefzeile(0, au_t('TEST.F_HORCHER'), au_e($h['fehler']));
        } elseif (!$h['verbunden']) {
            $zeilen[] = au_pruefzeile(0, au_t('TEST.F_HORCHER'), au_t('TEST.A_HORCHER_AUS'));
        } elseif ($fehlend) {
            $zeilen[] = au_pruefzeile(0, au_t('TEST.F_HORCHER'),
                sprintf(au_t('TEST.A_HORCHER_FEHLT'), au_e(implode(', ', $fehlend))));
        } else {
            $zeilen[] = au_pruefzeile(1, au_t('TEST.F_HORCHER'),
                au_e(implode(', ', $h['themen'])));
        }
    }

    $zeilen[] = au_pruefzeile(!empty($cfg['steuerung_ein']) ? 1 : -1, au_t('TEST.F_STEUERUNG'),
        !empty($cfg['steuerung_ein']) ? au_t('TEST.A_STEUERUNG_EIN') : au_t('TEST.A_STEUERUNG_AUS'));
    $zeilen[] = au_pruefzeile(-1, au_t('TEST.F_GEFAHR'),
        !empty($cfg['gefahr_ein']) ? au_t('TEST.A_GEFAHR_EIN') : au_t('TEST.A_GEFAHR_AUS'));
    if (!empty($cfg['probe_ein'])) {
        $zeilen[] = au_pruefzeile(-1, au_t('TEST.F_PROBE'), au_t('TEST.A_PROBE_EIN'));
    }

    /* Gruppe 41 (0.9.30): Gateway V2 (einheitliche Pruefzeile), Befehlsbruecke, HTTP-Endpunkt,
     * Haus-Quellen und Vorklimatisierung. Grau (-1) heisst: nicht feststellbar oder bewusst aus. */
    list($au_v2ok, $au_v2txt) = au_v2_haken_lage($cfg);
    $zeilen[] = au_pruefzeile($au_v2ok === 2 ? -1 : (int) $au_v2ok, au_t('PRUEF.V2_FRAGE'), au_e($au_v2txt));
    list($au_bbok, $au_bbtxt) = au_bruecke_lage();
    $zeilen[] = au_pruefzeile($au_bbok === true ? 1 : ($au_bbok === null ? -1 : 0), au_t('BEFEHL.F_BRUECKE'), au_e($au_bbtxt));
    if (!empty($cfg['befehle_mqtt_ein'])) {
        // befehlsbruecke.php --pruefen (Einrichtung: Zuordnung, mosquitto_sub/_pub, Optionsdatei) - nur mit Haken.
        list($au_prc, $au_pz) = au_bruecke_pruefen();
        $au_pf = array_values(preg_grep('/^\[FEHL\]/', $au_pz));
        $zeilen[] = au_pruefzeile($au_prc === 0 ? 1 : 0, au_t('BEFEHL.F_PRUEFEN'),
            $au_prc === 0 ? au_t('BEFEHL.T_PRUEFEN_OK') : au_e(implode(' ', array_slice($au_pf, 0, 3))));
    }
    $zeilen[] = au_pruefzeile(-1, au_t('TEST.F_HTTP_ENDPUNKT'),
        !empty($cfg['endpunkt_ein']) ? au_t('TEST.A_ENDPUNKT_EIN') : au_t('TEST.A_ENDPUNKT_AUS'));
    foreach (au_haus_pruefzeilen($cfg) as $au_hz) {
        $zeilen[] = au_pruefzeile((int) $au_hz[1], au_e($au_hz[0]), au_e($au_hz[2]));
    }
    list($au_sb_ok, $au_sb_satz) = schaubild_pruefzeile(require __DIR__ . '/schaubild_linie.php');
    $zeilen[] = au_pruefzeile($au_sb_ok ? 1 : 0, au_t('SCHAUBILD.PRUEFUNG'), au_e($au_sb_satz));
    list($au_sfs, $au_sft) = au_sammel_lage($cfg);
    $zeilen[] = au_pruefzeile($au_sfs, au_t('EINST.F_HAUS_FAHRZEUG'), au_e($au_sft));
    if (!empty($cfg['abfahrt_ein'])) {
        $au_mk = au_json_lesen($p['datadir'] . '/merker.json');
        $au_vnr = (string) max(1, (int) $cfg['abfahrt_fahrzeug']);
        $au_vm = (isset($au_mk['vorklima'][$au_vnr]) && is_array($au_mk['vorklima'][$au_vnr])) ? $au_mk['vorklima'][$au_vnr] : array();
        $zeilen[] = au_pruefzeile(-1, au_t('TEST.F_VORKLIMA'), isset($au_vm['kennung'])
            ? au_e(sprintf(au_t('TEST.A_VORKLIMA'), $au_vnr, date('d.m. H:i', (int) $au_vm['kennung']),
                isset($au_vm['versuche']) ? (int) $au_vm['versuche'] : 0, au_vorklima_wert($au_vm, time())))
            : au_e(sprintf(au_t('TEST.A_VORKLIMA_KEINE'), $au_vnr)));
    }

    /* Drosselung: hier steht, was gerade gilt - und wie viele Befehle in der
     * letzten Stunde wirklich hinausgingen. Ohne diese Zahl merkt niemand,
     * dass ein Baustein in Loxone flattert, bevor Audi das Konto sperrt. */
    $bisher = isset($zu['befehle_stunde']) ? (int) $zu['befehle_stunde'] : 0;
    $grenze = (int) $cfg['befehle_stunde'];
    $zeilen[] = au_pruefzeile(($grenze === 0 || $bisher < $grenze) ? 1 : 0,
        au_t('TEST.F_DROSSEL'),
        sprintf(au_t('TEST.A_DROSSEL'), $bisher, $grenze === 0 ? au_t('TEST.A_OHNE_GRENZE') : $grenze,
                (int) $cfg['abruf_abstand'], (int) $cfg['strom_abstand']));

    /* Die Zutaten der gerechneten Groessen. Fehlen sie, entstehen die Werte
     * nicht - das ist kein Fehler, aber es gehoert gesagt. */
    $zeilen[] = au_pruefzeile((int) $cfg['kapazitaet'] > 0 ? 1 : -1, au_t('TEST.F_KAPAZITAET'),
        (int) $cfg['kapazitaet'] > 0 ? ((int) $cfg['kapazitaet']) . ' kWh'
                                     : au_t('TEST.A_KAPAZITAET_LEER'));
    $heim = (trim((string) $cfg['heim_breite']) !== '' && trim((string) $cfg['heim_laenge']) !== '');
    $zeilen[] = au_pruefzeile($heim ? 1 : -1, au_t('TEST.F_HEIM'),
        $heim ? sprintf(au_t('TEST.A_HEIM_DA'), (int) $cfg['heim_radius'])
              : au_t('TEST.A_HEIM_LEER'));
    if (empty($cfg['gps_ein'])) {
        $zeilen[] = au_pruefzeile(-1, au_t('TEST.F_GPS'), au_t('TEST.A_GPS_AUS'));
    }

    $ladungen = au_ladungen_lesen(500);
    $zeilen[] = au_pruefzeile(-1, au_t('TEST.F_LADUNGEN'),
        $ladungen ? sprintf(au_t('TEST.A_LADUNGEN'), count($ladungen))
                  : au_t('TEST.A_KEINE_LADUNGEN'));

    /* U12 (Durchgang 29.09.2026): die Pflichtzeilen aus Regeln/04. Bis
     * 0.9.21 fehlten alle sechs (gemessen, p6 L0). */
    list($s, $t) = au_pruef_konfiguration();
    $zeilen[] = au_pruefzeile($s, au_t('TEST.F_KONFIG'), $t);
    list($s, $t) = au_pruef_endpunkt();
    $zeilen[] = au_pruefzeile($s, au_t('TEST.F_ENDPUNKT'), $t);
    if (isset($oberflaeche['quelle'])) {
        list($s, $t) = au_pruef_reiter($oberflaeche['quelle'],
            isset($oberflaeche['liste']) ? $oberflaeche['liste'] : array());
        $zeilen[] = au_pruefzeile($s, au_t('TEST.F_REITER'), $t);
        list($s, $t) = au_pruef_formulare($oberflaeche['quelle']);
        $zeilen[] = au_pruefzeile($s, au_t('TEST.F_FORMULARE'), $t);
    }
    list($s, $t) = au_pruef_themen();
    $zeilen[] = au_pruefzeile($s, au_t('TEST.F_THEMEN'), $t);
    list($s, $t) = au_pruef_vorlagen();
    $zeilen[] = au_pruefzeile($s, au_t('TEST.F_VORLAGE'), $t);

    // Nr. 36 b (seit 0.9.25): die Sprachausgabe. Alexa-NG/Chromecast werden nur gefragt, wenn der
    // Reiter Test der offene ist (selftest=1, spricht nicht); der Music Server nie.
    /* Gemeinsames Uhrmodul (Frage 95): Systemuhr gegen die Kopfzeile Date der Cloud - nur melden. */
    list($uhr_s, $uhr_t) = uhr_pruefzeile(array('ordner' => $p['datadir'], 'dienst' => 'Audi', 't' => 'au_t'));
    $uhr_z = au_pruefzeile($uhr_s === 1 ? 1 : -1, htmlspecialchars(uhr_frage(array('t' => 'au_t')), ENT_QUOTES, 'UTF-8'),
        htmlspecialchars($uhr_t, ENT_QUOTES, 'UTF-8'));
    $uhr_z['uhr'] = $uhr_s;
    $zeilen[] = $uhr_z;

    $zeilen[] = au_ansage_zeile(isset($GLOBALS['au_tab']) && $GLOBALS['au_tab'] === 'tab-test');

    return $zeilen;
}

/**
 * U12: War die Konfiguration heil, bevor die Selbstheilung sie anfasste?
 * Liest den Befund, den au_config() beim ersten heilenden Aufruf dieses
 * Seitenaufbaus festgehalten hat. Rueckgabe array(Stand, Antwort).
 */
function au_pruef_konfiguration()
{
    $b = au_config_erstbefund();
    if (!is_array($b)) {
        return array(-1, au_t('TEST.A_KONFIG_UNKLAR'));
    }
    if (!empty($b['geheilt'])) {
        return array(0, sprintf(au_t('TEST.A_KONFIG_GEHEILT'), au_e($b['zustand']))
            . ($b['kaputt'] !== '' ? ' ' . sprintf(au_t('TEST.A_KONFIG_KAPUTT_DATEI'), au_e($b['kaputt'])) : ''));
    }
    if ($b['zustand'] === 'heil') {
        return array(1, au_t('TEST.A_KONFIG_HEIL'));
    }
    if ($b['zustand'] === 'fehlt' || $b['zustand'] === 'leer') {
        return array(-1, au_t('TEST.A_KONFIG_NEU'));
    }
    return array(0, sprintf(au_t('TEST.A_KONFIG_KAPUTT'), au_e($b['zustand'])));
}

/**
 * U12: Antwortet der EIGENE Endpunkt? Aufgerufen wird er ueber 127.0.0.1 mit
 * dem Lesetoken und aktion=fahrzeuge. Drei Ausgaenge: er antwortet mit seiner
 * Zeile (Haken), er antwortet anders (Kreuz, samt erster Zeile), er ist nicht
 * zu erreichen (grau: nicht feststellbar, kein Urteil). Ohne
 * $http_response_header (PHP 8.5): die Kopfzeilen kommen aus
 * stream_get_meta_data().
 */
function au_pruef_endpunkt()
{
    $p = au_paths();
    $cfg = au_config();
    $token = is_string($cfg['aktionstoken']) ? $cfg['aktionstoken'] : '';
    $port = (isset($_SERVER['SERVER_PORT']) && preg_match('/^[0-9]{1,5}\z/', (string) $_SERVER['SERVER_PORT']))
        ? (int) $_SERVER['SERVER_PORT'] : 80;
    $url = 'http://127.0.0.1:' . $port . '/plugins/' . rawurlencode($p['plugin'])
         . '/index.php?token=' . rawurlencode($token) . '&aktion=fahrzeuge';
    $ctx = stream_context_create(array('http' => array('timeout' => 3, 'ignore_errors' => true,
                                                       'follow_location' => 0)));
    $fh = @fopen($url, 'r', false, $ctx);
    if ($fh === false) {
        return array(-1, sprintf(au_t('TEST.A_ENDPUNKT_UNKLAR'), au_e('127.0.0.1:' . $port)));
    }
    $meta = @stream_get_meta_data($fh);
    $rumpf = (string) @stream_get_contents($fh, 4096);
    @fclose($fh);
    $status = '?';
    if (isset($meta['wrapper_data']) && is_array($meta['wrapper_data'])) {
        foreach ($meta['wrapper_data'] as $z) {
            if (preg_match('#^HTTP/\S+\s+([0-9]{3})#', (string) $z, $m)) {
                $status = $m[1];
            }
        }
    }
    $erste = trim((string) strtok($rumpf, "\n"));
    if (strpos($rumpf, 'FAHRZEUGE;') === 0) {
        return array(1, sprintf(au_t('TEST.A_ENDPUNKT_OK'), au_e($status), au_e($erste)));
    }
    return array(0, sprintf(au_t('TEST.A_ENDPUNKT_FALSCH'), au_e($status), au_e(substr($erste, 0, 80))));
}

/**
 * U12/U11: Passen Reiterleiste, Bereiche und Positivliste zusammen? Gezaehlt
 * im Quelltext der Oberflaeche (Bauform abfahrt_pruef_reiter(),
 * Abfahrts-Assistent 1.6.16): jeder Reiter muss in allen dreien stehen, und
 * sm-active setzt der Server an Leiste und Bereich.
 */
function au_pruef_reiter($quelle, $liste)
{
    preg_match_all('/<a class="sm-tab(.*?)"\s+data-ziel="(tab-[a-z]+)"/', (string) $quelle, $ml);
    preg_match_all('/<div class="sm-seite(.*?)"\s+id="(tab-[a-z]+)"/', (string) $quelle, $mb);
    $leiste = $ml[2];
    $bereiche = $mb[2];
    $soll = array();
    foreach ((array) $liste as $r) {
        $soll[] = 'tab-' . $r;
    }
    $fehl = array();
    if (!$leiste || !$bereiche || !$soll) {
        $fehl[] = au_t('TEST.P_LEER');
    }
    foreach (array_unique(array_merge($leiste, $bereiche, $soll)) as $r) {
        if (!in_array($r, $leiste, true)) {
            $fehl[] = sprintf(au_t('TEST.P_NICHT_LEISTE'), $r);
        }
        if (!in_array($r, $bereiche, true)) {
            $fehl[] = sprintf(au_t('TEST.P_NICHT_BEREICH'), $r);
        }
        if (!in_array($r, $soll, true)) {
            $fehl[] = sprintf(au_t('TEST.P_NICHT_LISTE'), $r);
        }
    }
    foreach (array($ml, $mb) as $x) {
        foreach ($x[2] as $i => $r) {
            if (strpos($x[1][$i], "'" . $r . "'") === false || strpos($x[1][$i], 'sm-active') === false) {
                $fehl[] = sprintf(au_t('TEST.P_KEIN_ACTIVE'), $r);
            }
        }
    }
    if ($fehl) {
        return array(0, sprintf(au_t('TEST.A_REITER_FEHL'), count($leiste), count($bereiche),
            count($soll), au_e(implode('; ', array_unique($fehl)))));
    }
    return array(1, sprintf(au_t('TEST.A_REITER_OK'), count($soll)));
}

/**
 * U12: Tragen alle POST-Formulare das Formularmerkmal? Gezaehlt im Quelltext
 * (Bauform abfahrt_pruef_formulare()); ein Formular traegt es, wenn es
 * au_formfelder() ruft oder das Feld selbst schreibt - und au_formfelder()
 * muss es wirklich ausgeben. Eine leere Menge ist kein Haken.
 */
function au_pruef_formulare($quelle)
{
    $q = (string) $quelle;
    $mit_fn = preg_match('/function au_formfelder\b[^{]*\{[^}]*name="formtoken"/s', $q) === 1;
    $n = 0;
    $ohne = 0;
    foreach (preg_split('/<form\b/i', $q) as $i => $teil) {
        if ($i === 0) {
            continue;
        }
        $ende = stripos($teil, '</form>');
        $block = ($ende === false) ? $teil : substr($teil, 0, $ende);
        if (!preg_match('/^[^>]*method="post"/i', $block)) {
            continue;
        }
        $n++;
        $traegt = strpos($block, 'name="formtoken"') !== false
               || ($mit_fn && strpos($block, 'au_formfelder(') !== false);
        if (!$traegt) {
            $ohne++;
        }
    }
    if ($n === 0) {
        return array(0, au_t('TEST.A_FORM_LEER'));
    }
    if ($ohne > 0) {
        return array(0, sprintf(au_t('TEST.A_FORM_FEHL'), $ohne, $n));
    }
    return array(1, sprintf(au_t('TEST.A_FORM_OK'), $n));
}

/**
 * U12/M7: Stimmt die Themenliste der Oberflaeche mit dem Sendecode ueberein -
 * in beide Richtungen, samt Retain-Merker? Der Sendecode antwortet ueber
 * "audi.py --themen" (legt nichts an). Ohne virtuelle Umgebung: grau.
 */
function au_pruef_themen()
{
    $p = au_paths();
    $py = $p['bindir'] . '/venv/bin/python3';
    $skript = $p['bindir'] . '/audi.py';
    if (!is_file($py) || !is_file($skript)) {
        return array(-1, au_t('TEST.A_THEMEN_UNKLAR'));
    }
    $aus = array();
    $rc = 0;
    @exec(escapeshellarg($py) . ' ' . escapeshellarg($skript) . ' --themen 2>/dev/null', $aus, $rc);
    $code = json_decode(implode("\n", $aus), true);
    $liste = au_mqtt_tabelle();
    if (!is_array($code) || !$code || !$liste) {
        return array(0, sprintf(au_t('TEST.A_THEMEN_LEER'), count($liste), is_array($code) ? count($code) : 0));
    }
    $fehl = array();
    foreach ($code as $t => $r) {
        if (!isset($liste[$t])) {
            $fehl[] = sprintf(au_t('TEST.P_NUR_CODE'), $t);
        } elseif ($r === null || (int) $r !== $liste[$t]['retain']) {
            $fehl[] = sprintf(au_t('TEST.P_RETAIN_ANDERS'), $t);
        }
    }
    foreach ($liste as $t => $e) {
        if (!array_key_exists($t, $code)) {
            $fehl[] = sprintf(au_t('TEST.P_NUR_LISTE'), $t);
        }
    }
    if ($fehl) {
        return array(0, au_e(implode('; ', $fehl)));
    }
    $n = 0;
    foreach ($liste as $e) {
        $n += $e['retain'];
    }
    return array(1, sprintf(au_t('TEST.A_THEMEN_OK'), count($liste), $n));
}

/** U12: Sind die erzeugbaren Vorlagen (vier VI, eine VO) wohlgeformt? */
function au_pruef_vorlagen()
{
    if (!function_exists('simplexml_load_string') || !function_exists('libxml_use_internal_errors')) {
        return array(-1, au_t('TEST.A_VORLAGE_UNKLAR'));
    }
    $dateien = array();
    foreach (array('status', 'laden', 'wartung', 'position') as $art) {
        $v = au_vorlage(1, $art);
        $dateien[$v[0]] = $v[1];
    }
    $v = au_vorlage_vo(1);
    $dateien[$v[0]] = $v[1];
    $alt = libxml_use_internal_errors(true);
    $kaputt = array();
    foreach ($dateien as $name => $xml) {
        if (simplexml_load_string($xml) === false) {
            $kaputt[] = $name;
        }
    }
    libxml_clear_errors();
    libxml_use_internal_errors($alt);
    if ($kaputt) {
        return array(0, sprintf(au_t('TEST.A_VORLAGE_KAPUTT'), au_e(implode(', ', $kaputt))));
    }
    return array(1, sprintf(au_t('TEST.A_VORLAGE_OK'), count($dateien)));
}

/**
 * Fuehrt eine Aktion des Reiters Test aus.
 * Rueckgabe: array(stand, Meldung) - stand wie bei au_befehl_absetzen.
 *
 * SEIT 0.9.8 WIRD ZUERST GEPRUEFT, OB DER DIENST LAEUFT.
 * Der Endpunkt hatte diesen Riegel (HTTP 503 DIENST_LAEUFT_NICHT), der Reiter
 * Test nicht. Bei gestopptem Dienst blockierte er je nach Aktion acht bis
 * dreissig Sekunden und meldete dann "Eingereiht, aber Ergebnis unbekannt" -
 * die Datei blieb liegen und wurde beim naechsten Start ausgefuehrt. Genau
 * dieselbe Regression beschreibt au_lib.php in au_dienst_pid() als behoben.
 */
/** Die Zeile der Sprachausgabe: Ausgabeart, letzte Ansage und die eingeschalteten Anlaesse. */
function au_ansage_zeile($offen)
{
    $cfg = au_config();
    list($st, $html) = ansage_pruefzeile(au_ansage_pruefblock(), (bool) $offen, au_ansage_k());
    $an = array();
    foreach (au_ansage_anlaesse() as $a) {
        if ((string) (isset($cfg[$a[0]]) ? $cfg[$a[0]] : '') === '1') {
            $an[] = au_e(au_t($a[1]));
        }
    }
    $html .= ' ' . sprintf(au_t('TEST.A_ANSAGE_ANLAESSE'), count($an),
                           $an ? implode('; ', $an) : au_e(au_t('TEST.A_ANSAGE_KEINE')));
    // -2 (aus, nicht gefragt) ist hier ein Hinweis, kein Haken.
    /* Frage 46 (18.11.2026): ein verworfener unbekannter Eintrag im Block tts - nur der Name, nie der Wert. Fragen 58/59:
     * auch jeder ungueltige Eintrag, mit den Saetzen des Sprachmoduls 1.4.4; die Ausgabe gilt dann als aus. */
    au_tts(false);
    $au_tm = au_tts_saetze(au_tts_lage());
    if ($au_tm) {
        $html .= ' ' . au_e(implode(' ', $au_tm));
        $st = 0;
    }
    return au_pruefzeile($st === -2 ? -1 : $st, au_t('TEST.F_ANSAGE'), $html);
}

function au_test_aktion($aktion)
{
    $cfg = au_config();
    $befehle = au_befehle();
    if (!isset($befehle[$aktion])) {
        return array(0, au_t('TEST.M_UNBEKANNT'));
    }
    $eig = $befehle[$aktion];

    if (au_dienst_pid() === 0) {
        return array(0, au_t('TEST.M_DIENST_TOT'));
    }
    if ($aktion !== 'abruf' && empty($cfg['steuerung_ein'])) {
        return array(0, au_t('TEST.M_STEUERUNG_AUS'));
    }
    if ($eig['gefahr'] && empty($cfg['gefahr_ein'])) {
        return array(0, au_t('TEST.M_EINGRIFF_GESPERRT'));
    }

    $nr = isset($_POST['test_fahrzeug']) ? (string) $_POST['test_fahrzeug'] : '1';
    if (!preg_match('/^[0-9]{1,2}\z/', $nr)) {
        return array(0, au_t('TEST.M_FAHRZEUG_UNGUELTIG'));
    }

    $befehl = array('aktion' => $aktion);
    if (!$eig['ohne_fz']) {
        $befehl['fahrzeug'] = $nr;
    }
    // Der Probelauf-Knopf des Reiters Test setzt diese Marke. Sie wirkt
    // zusaetzlich zum dauerhaften Probelauf aus den Einstellungen.
    if (!empty($_POST['test_probe'])) {
        $befehl['probe'] = 1;
    }

    if ($eig['zusatz'] === 'temp') {
        $temp = isset($_POST['test_temp']) ? str_replace(',', '.', (string) $_POST['test_temp']) : '';
        if (!preg_match('/^[0-9]{1,2}(\.[05])?\z/', $temp)) {
            return array(0, au_t('TEST.M_TEMP_UNGUELTIG'));
        }
        $befehl['temp'] = $temp;
    } elseif ($eig['zusatz'] === 'prozent') {
        $pz = isset($_POST['test_prozent']) ? (string) $_POST['test_prozent'] : '';
        if (!preg_match('/^[0-9]{1,3}\z/', $pz)) {
            return array(0, au_t('TEST.M_PROZENT_UNGUELTIG'));
        }
        $befehl['prozent'] = (int) $pz;
    } elseif ($eig['zusatz'] === 'ampere') {
        $a = isset($_POST['test_ampere']) ? (string) $_POST['test_ampere'] : '';
        if (!preg_match('/^[0-9]{1,2}\z/', $a)) {
            return array(0, au_t('TEST.M_AMPERE_UNGUELTIG'));
        }
        $befehl['ampere'] = (int) $a;
    } elseif ($eig['zusatz'] === 'dauer') {
        $d = isset($_POST['test_dauer']) ? (string) $_POST['test_dauer'] : '';
        if ($d !== '' && !preg_match('/^[0-9]{1,2}\z/', $d)) {
            return array(0, au_t('TEST.M_DAUER_UNGUELTIG'));
        }
        if ($d !== '') {
            $befehl['dauer'] = (int) $d;
        }
    } elseif ($eig['zusatz'] === 'einstellung') {
        $bekannt = au_einstellungen();
        $name = isset($_POST['test_einstellung']) ? (string) $_POST['test_einstellung'] : '';
        if (!isset($bekannt[$name])) {
            return array(0, au_t('TEST.M_EINSTELLUNG_UNGUELTIG'));
        }
        $wert = isset($_POST['test_ewert']) ? (string) $_POST['test_ewert'] : '';
        if ($wert !== '0' && $wert !== '1') {
            return array(0, au_t('TEST.M_EWERT_UNGUELTIG'));
        }
        $befehl['name'] = $name;
        $befehl['wert'] = $wert;
    }

    // Der Abruf ist in Sekunden durch - da lohnt kein langes Warten.
    $erg = au_befehl_absetzen($befehl, $aktion === 'abruf' ? 10 : null);
    /* X-7 (B-Nachzug 01.10.2026): dieser Befehl ging an der Befehlsbremse des
     * Endpunkts vorbei. Hat er etwas gesendet, verwirft er den Eintrag seiner
     * Gruppe - sonst hielte die Bremse den naechsten Sollwert aus Loxone fuer
     * "unveraendert", obwohl das Fahrzeug gerade etwas anderes bekam. */
    $gr = au_bremse_gruppe($aktion, $befehl);
    if ($gr !== null && (int) $erg[0] !== 0 && empty($befehl['probe']) && empty($cfg['probe_ein'])) {
        $alle = au_fahrzeuge();
        au_bremse_vergessen(au_bremse_fz(isset($alle[$nr]) ? $alle[$nr] : null, $nr) . '|' . $gr[0]);
    }
    return $erg;
}

/**
 * Mini-SVG: Fuellstand ueber einen Tag (0 bis 24 h, 0 bis 100 %).
 *
 * $tag ist 'Ymd'; leer bedeutet heute. Bis 0.9.7 gab es nur heute - die
 * Messpunkte der uebrigen bis zu 90 Tage wurden geschrieben, aufgeraeumt und
 * nie gezeigt.
 */
function au_soc_svg($punkte, $tag = '')
{
    $w = 720; $h = 120; $x0 = 34; $y0 = 8; $pw = $w - $x0 - 8; $ph = $h - $y0 - 20;
    if ($tag === '') {
        $tag0 = strtotime('today 00:00');
    } else {
        $tag0 = strtotime(substr($tag, 0, 4) . '-' . substr($tag, 4, 2) . '-' . substr($tag, 6, 2)
                          . ' 00:00');
        if ($tag0 === false) {
            $tag0 = strtotime('today 00:00');
        }
    }
    $svg = '<svg viewBox="0 0 ' . $w . ' ' . $h . '" style="width:100%;max-width:' . $w
         . 'px;height:auto;background:#fafafa;border:1px solid #e0e0e0;border-radius:8px;"'
         . ' xmlns="http://www.w3.org/2000/svg">';
    foreach (array(0, 25, 50, 75, 100) as $pct) {
        $y = $y0 + $ph - $ph * $pct / 100;
        $svg .= '<line x1="' . $x0 . '" y1="' . $y . '" x2="' . ($x0 + $pw) . '" y2="' . $y
              . '" stroke="#e5e5e5" stroke-width="1"/>';
        $svg .= '<text x="' . ($x0 - 5) . '" y="' . ($y + 3)
              . '" font-size="9" fill="#999" text-anchor="end">' . $pct . '</text>';
    }
    foreach (array(0, 6, 12, 18, 24) as $hh) {
        $x = $x0 + $pw * $hh / 24;
        $svg .= '<line x1="' . $x . '" y1="' . $y0 . '" x2="' . $x . '" y2="' . ($y0 + $ph)
              . '" stroke="#eeeeee" stroke-width="1"/>';
        $svg .= '<text x="' . $x . '" y="' . ($h - 6)
              . '" font-size="9" fill="#999" text-anchor="middle">' . $hh . ':00</text>';
    }
    $poly = array();
    foreach ($punkte as $pt) {
        $anteil = ($pt[0] - $tag0) / 86400;
        if ($anteil < 0 || $anteil > 1) {
            continue;
        }
        // Hart auf Fliesskomma wandeln. PHP 8 wirft bei einer Rechnung mit
        // einer nicht-numerischen Zeichenkette einen TypeError - unter PHP 7
        // war das nur eine Warnung. Die Messpunkte kommen aus einer
        // CSV-Datei; bricht der Strom mitten im Schreiben ab, steht dort eine
        // halbe Zeile, und der Reiter Einstellungen liesse sich nicht mehr
        // oeffnen, weil die Tagesgrafik ihn mitreisst.
        $wert = isset($pt[1]) && is_numeric($pt[1]) ? (float) $pt[1] : 0.0;
        $poly[] = round($x0 + $pw * $anteil, 1) . ','
                . round($y0 + $ph - $ph * max(0.0, min(100.0, $wert)) / 100, 1);
    }
    if (count($poly) >= 2) {
        $erst = explode(',', $poly[0]);
        $letzt = explode(',', $poly[count($poly) - 1]);
        $svg .= '<polygon points="' . $erst[0] . ',' . ($y0 + $ph) . ' ' . implode(' ', $poly) . ' '
              . $letzt[0] . ',' . ($y0 + $ph) . '" fill="#6dac20" opacity="0.15"/>';
        $svg .= '<polyline points="' . implode(' ', $poly) . '" fill="none" stroke="#6dac20" stroke-width="2"/>';
        $svg .= '<circle cx="' . $letzt[0] . '" cy="' . $letzt[1] . '" r="3" fill="#6dac20"/>';
    } else {
        $svg .= '<text x="' . ($x0 + $pw / 2) . '" y="' . ($y0 + $ph / 2)
              . '" font-size="11" fill="#aaa" text-anchor="middle">'
              . au_e(au_t('TEST.KEINE_MESSPUNKTE')) . '</text>';
    }
    return $svg . '</svg>';
}

/**
 * Der Verlauf als CSV zum Herunterladen.
 *
 * Die Tagesdateien liegen bis zu 90 Tage; bis 0.9.7 kam man an sie nur ueber
 * die Kommandozeile. Hier werden sie zu einer Datei zusammengefasst, mit
 * lesbarem Zeitstempel und Kopfzeile.
 */
function au_verlauf_csv($nummer)
{
    $aus = "zeit;unixzeit;fuellstand_prozent;reichweite_km;kilometerstand\n";
    foreach (array_reverse(au_verlauf_tage($nummer)) as $tag) {
        foreach (au_verlauf_lesen($nummer, $tag) as $pt) {
            $aus .= date('Y-m-d H:i:s', (int) $pt[0]) . ';' . (int) $pt[0] . ';'
                  . $pt[1] . ';' . ($pt[2] === 0 ? '' : $pt[2]) . ';'
                  . ($pt[3] === null ? '' : $pt[3]) . "\n";
        }
    }
    return $aus;
}
