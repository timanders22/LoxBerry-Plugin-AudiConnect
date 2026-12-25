<?php
/**
 * Audi Connect - Bedienoberflaeche
 *
 * Reiter: Einstellungen | MQTT | Einbindung in Loxone | Ladevorgaenge | Test |
 *         Logdateien
 *
 * Diese Datei ist NUR Oberflaeche. Der Datenabruf laeuft im Dienst
 * (bin/audi.py), der Miniserver spricht mit webfrontend/html/index.php.
 * Ein Plugin, das den Abruf hier erledigt, ist falsch gebaut - auch wenn es
 * funktioniert.
 *
 * Praefix 'au_', weil LBWeb::lbheader() SDK-Globale setzt (unter anderem $cfg
 * aus der general.json als stdClass) und gleichnamige Plugin-Variablen
 * ueberschreiben wuerde.
 * Kompatibel mit PHP 7.4 und PHP 8.x (LoxBerry 3.x/4.x).
 */

require_once __DIR__ . '/eingaben.php';
eingaben_pruefen(array('tts_ziel_art' => 1, 'tts_ziel_ein' => 1, 'tts_ziel_laut' => 1, 'tts_ziel_loeschen' => 1,
    'tts_ziel_sprache' => 1, 'tts_ziel_wo' => 1));
error_reporting(E_ALL & ~E_DEPRECATED & ~E_NOTICE);

/* Bibliothek einbinden. Sie liegt unter webfrontend/html/, weil der
 * Miniserver-Endpunkt sie ebenfalls braucht - installiert unter
 * .../html/plugins/<ordner>/, im Archiv unter ../html/. */
$au_gefunden = false;
foreach (array(
    // installiert: <home>/webfrontend/htmlauth/plugins/<ordner>  ->
    //              <home>/webfrontend/html/plugins/<ordner>
    dirname(dirname(__DIR__)) . '/html/plugins/' . basename(__DIR__) . '/au_lib.php',
    dirname(dirname(dirname(__DIR__))) . '/html/plugins/' . basename(__DIR__) . '/au_lib.php',
    // im Archiv: <plugin>/webfrontend/htmlauth -> <plugin>/webfrontend/html
    dirname(__DIR__) . '/html/au_lib.php',
) as $au_kandidat) {
    if (is_file($au_kandidat)) {
        require_once $au_kandidat;
        $au_gefunden = true;
        break;
    }
}
if (!$au_gefunden) {
    echo '<p><b>Fehler:</b> au_lib.php wurde nicht gefunden. Bitte das Plugin neu installieren.</p>';
    exit;
}
require_once __DIR__ . '/au_test.php';

$au_p = au_paths();
if ($au_p['home'] !== '' && is_file($au_p['home'] . '/libs/phplib/loxberry_system.php')) {
    require_once $au_p['home'] . '/libs/phplib/loxberry_system.php';
    require_once $au_p['home'] . '/libs/phplib/loxberry_web.php';
}

/* ==================================================================
 * DIE REITERLISTE STEHT GENAU EINMAL
 *
 * Bis 0.9.7 stand sie dreimal: als Positivliste im Muster, als Leiste im
 * Markup und als sechs Bereiche. Wer einen Reiter hinzufuegt und die
 * Positivliste vergisst, bekommt einen Reiter, der sichtbar und anklickbar
 * ist - aber nach jedem Absenden springt die Seite zurueck auf
 * "Einstellungen", ohne dass jemand den Grund sieht.
 *
 * Jetzt entsteht die Positivliste aus diesem einen Feld. Die Leiste steht
 * SEIT 0.9.22 ausgeschrieben im Markup (U11, Regeln/04: mit einer Schleife
 * findet die Pruefung die Reiter nicht); die Pruefzeile im Reiter Test haelt
 * Liste, Leiste und Bereiche gegeneinander.
 * ================================================================== */
$au_reiter = array(
    'settings' => 'REITER.EINSTELLUNGEN',
    'schaubild' => 'SCHAUBILD.REITER',
    'mqtt'     => 'MQTT',
    'loxone'   => 'REITER.LOXONE',
    'ladungen' => 'REITER.LADUNGEN',
    'test'     => 'REITER.TEST',
    'log'      => 'REITER.LOG',
);
$au_muster = '/^tab-(' . implode('|', array_keys($au_reiter)) . ')\z/';
$au_tab = 'tab-settings';
if (isset($_POST['activetab']) && preg_match($au_muster, (string) $_POST['activetab'])) {
    $au_tab = (string) $_POST['activetab'];
} elseif (isset($_GET['form']) && preg_match($au_muster, 'tab-' . (string) $_GET['form'])) {
    $au_tab = 'tab-' . (string) $_GET['form'];
}

/* ---------- X-2: Eingaben nach einer Beanstandung (B-Nachzug 01.10.2026) ----------
 *
 * Regeln/04, "Nach einer Beanstandung stehen die eingetippten Werte wieder im
 * Formular". Seit der Umleitung nach jedem POST (U1) zeigte der GET nach einer
 * Beanstandung die GESPEICHERTEN Werte; wer drei Felder richtig und eines
 * falsch eingab, tippte alle vier neu.
 *
 * Mit der Einmalmeldung reisen unter 'eingaben' die Felder des EINEN
 * beanstandeten Formulars und die Namen der beanstandeten Felder. Nie mit
 * reisen Passwort und S-PIN - sie stehen in keiner Liste; ihre Felder werden
 * nur markiert. Ein Wert, der keine Zeichenkette in gueltigem UTF-8 ist oder
 * laenger als 512 Byte, reist nicht mit; sein Feld zeigt dann den
 * gespeicherten Wert (und bleibt markiert). Bauform Abfahrtsassistent 1.6.19. */
function au_eingabe_felder($formular)
{
    $f = array(
        'einst'     => array('email', 'intervall', 'takt_wartung', 'verlauf_tage', 'temp_min',
                             'temp_max', 'wartezeit', 'abruf_abstand', 'befehle_stunde',
                             'strom_abstand', 'steuerung_ein', 'gefahr_ein', 'probe_ein',
                             'gps_ein', 'melden_ein', 'nur_miniserver'),
        'automatik' => array('kapazitaet', 'heim_breite', 'heim_laenge', 'heim_radius',
                             'abfahrt_ein', 'abfahrt_praefix', 'abfahrt_vorlauf', 'abfahrt_temp',
                             'abfahrt_fahrzeug', 'abfahrt_alter', 'ladeempf_ein', 'ladeempf_thema',
                             'ladeempf_grenze', 'ladeempf_unter', 'ladeempf_alter',
                             'signal_kabel', 'vorklima_nur_kabel', 'kabel_soc', 'kabel_uhr', 'kabel_abfahrt_min', 'vorklima_min_soc',
                             // 0.9.39 (Bestandspruefung 09.11.2026): die Felder der Gruppe 41, die der Handler
                             // save_automatik liest, fehlten hier - nach einer Beanstandung standen die gespeicherten
                             // Werte da, und vorklima_kalt_unter / ankunft_quelle verloren auch ihre Markierung.
                             'haus_abfahrt_ein', 'vorklima_anwesend_ein', 'vorklima_wetter_ein', 'ankunft_ein',
                             'haus_strompreis_ein', 'signal_ein', 'signal_laden_fertig', 'signal_laden_abbruch',
                             'signal_offen', 'signal_ausfall', 'signal_vorklima',
                             'vorklima_kalt_unter', 'vorklima_heiss_ueber', 'ankunft_quelle', 'ladeempf_quelle'),     // 0.9.52: ohne signal_praefix
        'mqtt'      => array('mqtt_ein', 'mqtt_topic', 'haus_fahrzeug_ein'),
    );
    /* Nr. 36 b: die Sprachausgabe und die Anlass-Haken - nie die Sprechtoken (ansage_x2_felder()). */
    $f['einst'] = array_merge($f['einst'], ansage_x2_felder(au_ansage_opt()), ansage_regeln_x2_felder(),
        array('ansage_tafel_ein', 'ansage_tafel_namen', 'ansage_homepod_ein', 'ansage_homepod_geraet'),     // 0.9.35: Tafel und HomePod dazu: ansage_regeln_formular() beanstandet sie, ohne Eintrag hier ging die Beanstandung samt Eingaben verloren.
        array('ansage_laden_fertig', 'ansage_laden_abbruch', 'ansage_offen', 'ansage_licht',
              'ansage_klima', 'ansage_ausfall', 'ansage_kabel_vergessen'),
        au_ziele_x2_felder());     // Welle Mehrfach-Ziele (0.9.30): die Tabelle flach als name.N
    return isset($f[$formular]) ? $f[$formular] : array();
}
/* Geheimnisfelder: werden markiert, ihr Wert reist nie mit. */
function au_eingabe_geheim()
{
    // Nr. 36 b: die Sprechtoken werden markiert, ihr Wert reist nie mit.
    return array('passwort', 'spin', 'tts_alexa_token', 'tts_google_token');
}
function au_eingabe_tauglich($w)
{
    return is_string($w) && strlen($w) <= 512 && preg_match('//u', $w) === 1;
}
/* Ein Feld beanstanden; ohne Argument die Liste. */
function au_bean($feld = null)
{
    static $liste = array();
    if ($feld !== null && !in_array((string) $feld, $liste, true)) {
        $liste[] = (string) $feld;
    }
    return $liste;
}
/* Die Eingaben eines Formulars aus $_POST - nur die Felder der Liste. */
function au_eingaben_sammeln($formular)
{
    $werte = array();
    foreach (au_eingabe_felder($formular) as $f) {
        if (isset($_POST[$f]) && au_eingabe_tauglich($_POST[$f])) {
            $werte[$f] = $_POST[$f];
        }
        /* Welle Mehrfach-Ziele (0.9.30): die Tabelle kommt als name[N] und reist flach als name.N. */
        $zt = explode('.', $f);
        if (count($zt) === 2 && isset($_POST[$zt[0]]) && is_array($_POST[$zt[0]]) && isset($_POST[$zt[0]][$zt[1]])
            && au_eingabe_tauglich($_POST[$zt[0]][$zt[1]])) {
            $werte[$f] = $_POST[$zt[0]][$zt[1]];
        }
    }
    return array('formular' => $formular, 'werte' => $werte, 'falsch' => au_bean());
}
/* Beim GET: die Eingaben aus der Einmalmeldung pruefen und ablegen. */
function au_eingaben($setzen = null)
{
    static $e = null;
    if ($setzen !== null) {
        $e = null;
        if (is_array($setzen) && isset($setzen['formular'], $setzen['werte'], $setzen['falsch'])
            && is_string($setzen['formular']) && is_array($setzen['werte'])
            && is_array($setzen['falsch']) && au_eingabe_felder($setzen['formular'])) {
            $erlaubt = au_eingabe_felder($setzen['formular']);
            $werte = array();
            foreach ($setzen['werte'] as $f => $w) {
                if (in_array((string) $f, $erlaubt, true) && au_eingabe_tauglich($w)) {
                    $werte[(string) $f] = $w;
                }
            }
            $falsch = array();
            foreach ($setzen['falsch'] as $n) {
                if (is_string($n) && (in_array($n, $erlaubt, true)
                                      || in_array($n, au_eingabe_geheim(), true))) {
                    $falsch[] = $n;
                }
            }
            $e = array('formular' => $setzen['formular'], 'werte' => $werte, 'falsch' => $falsch);
        }
    }
    return $e;
}
/* Gilt fuer dieses Feld eine Eingabe? Nur im beanstandeten Formular. */
function au_eingabe_aktiv($feld)
{
    $e = au_eingaben();
    return $e !== null && in_array($feld, au_eingabe_felder($e['formular']), true);
}
/* Wert eines Textfelds: die Eingabe, sonst der gespeicherte Wert. */
function au_ein_w($feld, $gespeichert)
{
    if (au_eingabe_aktiv($feld)) {
        $e = au_eingaben();
        if (isset($e['werte'][$feld]) && is_string($e['werte'][$feld])) {
            return $e['werte'][$feld];
        }
    }
    return (string) $gespeichert;
}
/* Haken: nach einer Beanstandung so, wie er abgeschickt wurde. */
function au_ein_h($feld, $gespeichert)
{
    if (!au_eingabe_aktiv($feld)) {
        return (bool) $gespeichert;
    }
    $e = au_eingaben();
    return isset($e['werte'][$feld]);
}
/* Markierung eines beanstandeten Felds (Attribute, schon maskiert). */
function au_ein_m($feld)
{
    $e = au_eingaben();
    return ($e !== null && in_array($feld, $e['falsch'], true))
        ? ' class="sm-beanstandet" aria-invalid="true"' : '';
}

$au_meldungen = array();   // Erfolgsmeldungen
$au_fehler = array();      // Beanstandungen - gesammelt, nicht ueberschrieben
/* Zwei Listen mehr SEIT 0.9.15. Bis 0.9.14 landete alles, was nicht
 * geklappt hatte, in $au_fehler - und die steht unter der Ueberschrift der
 * Beanstandungsliste ("... nichts gespeichert. Bitte ... berichtigen").
 * Am Geraet gemessen (11.09.2026): der Knopf "Dienst starten" meldete damit
 * eine Beanstandung des Speicherns, obwohl gar nichts gespeichert werden
 * sollte. Und zwei blosse Hinweise (Regeln/05: ein Hinweis gehoert nicht in
 * die Beanstandungsliste) verhinderten das ganze Speichern, obwohl ihr
 * Kommentar und ihr Text das Gegenteil sagten.
 *   $au_stoerungen - ein Knopf, der nichts speichert, hat nicht geklappt
 *   $au_hinweise   - gespeichert wird trotzdem, aber das sollte man wissen */
$au_stoerungen = array();
$au_hinweise = array();
$au_testausgabe = '';
$au_post = (isset($_SERVER['REQUEST_METHOD']) ? $_SERVER['REQUEST_METHOD'] : '') === 'POST';
// U1: war es ein POST? Bleibt wahr, auch wenn das Formularmerkmal nicht passt.
$au_post_roh = $au_post;
$au_eingaben = null;       // X-2: die Eingaben eines beanstandeten Formulars
$au_sb = require __DIR__ . '/schaubild_linie.php';
if (!$au_post) { schaubild_abruf($au_sb, '<input data-role="none" type="hidden" name="activetab" value="tab-schaubild"><input data-role="none" type="hidden" name="formtoken" value="' . au_e(au_formtoken()) . '">'); }

/* U1 (Durchgang 29.09.2026): die Einmalmeldung der vorigen Anfrage - NUR beim
 * GET. Beim POST sind die Listen zugleich die Sammler der Eingabepruefung. */
if (!$au_post) {
    $au_einmal = au_einmal_lesen();
    if ($au_einmal !== null) {
        $au_meldungen = $au_einmal['meldungen'];
        $au_fehler = $au_einmal['fehler'];
        $au_stoerungen = $au_einmal['stoerungen'];
        $au_hinweise = $au_einmal['hinweise'];
        $au_testausgabe = $au_einmal['test'];
        au_eingaben($au_einmal['eingaben']);     // X-2
    }
}

/* Beide Token anlegen, BEVOR das Formulartoken geprueft wird - es leitet sich
 * aus dem Lesetoken ab. */
au_token('lesen');

/* ---------------- Formulartoken ----------------
 * Die Oberflaeche liegt hinter der LoxBerry-Anmeldung, aber ein Formular, das
 * jede POST-Anfrage ausfuehrt, laesst sich von einer fremden Seite aus
 * abschicken, solange der Browser noch angemeldet ist. Betroffen waeren
 * Dienststart, Tokenwechsel und - schlimmer - die schaltenden Knoepfe des
 * Reiters Test, die auf ein Fahrzeug wirken. */
if ($au_post && !au_formtoken_pruefen()) {
    $au_fehler[] = au_t('ALLG.FORMTOKEN');
    $au_post = false;      // nichts ausfuehren; die Meldung reist per Umleitung (U1)
}

/* ==================================================================
 * DIE HANDLER STEHEN VOR lbheader() - DAS IST BAUVORSCHRIFT
 * ==================================================================
 *
 * Stand der Kopf davor, war er beim Aufruf von header() schon
 * geschrieben - "Cannot modify header information", und der Knopf
 * "Einstellungen sichern" lieferte eine Seite mit angehaengtem JSON
 * statt einer Datei.
 *
 * Am PHP-CLI ist das unsichtbar: header() ist dort wirkungslos und
 * headers_sent() immer falsch. Und wer OHNE gueltiges Formularmerkmal
 * misst, wird vom Wachposten abgewiesen, bevor der Handler anlaeuft.
 * Beides hat den Fehler lange verdeckt.
 *
 * Reihenfolge: Bibliothek, Konfiguration, Wachposten, Reiterwahl,
 * ALLE Handler samt Downloads, dann erst lbheader(), dann HTML.
 * ================================================================== */
/* ---------------- Vorlagen herunterladen ---------------- */
if ($au_post && isset($_POST['vorlage'])) {
    $au_nr = preg_match('/^[0-9]{1,2}\z/', (string) $_POST['vorlage']) ? (int) $_POST['vorlage'] : 1;
    $au_art = isset($_POST['vorlage_art']) ? (string) $_POST['vorlage_art'] : 'status';
    if (!in_array($au_art, array('status', 'laden', 'wartung', 'position'), true)) {
        $au_art = 'status';
    }
    list($au_name, $au_inhalt) = au_vorlage($au_nr, $au_art);
    while (ob_get_level() > 0) { @ob_end_clean(); }
    header('Content-Type: application/xml; charset=utf-8');
    header('Content-Disposition: attachment; filename="' . $au_name . '"');
    echo $au_inhalt;
    exit;
}
if ($au_post && isset($_POST['vorlage_vo'])) {
    $au_nr = preg_match('/^[0-9]{1,2}\z/', (string) $_POST['vorlage_vo']) ? (int) $_POST['vorlage_vo'] : 1;
    list($au_name, $au_inhalt) = au_vorlage_vo($au_nr);
    while (ob_get_level() > 0) { @ob_end_clean(); }
    header('Content-Type: application/xml; charset=utf-8');
    header('Content-Disposition: attachment; filename="' . $au_name . '"');
    echo $au_inhalt;
    exit;
}
/* Gruppe 41 (G2): Vorlage "Befehle ueber MQTT" aus der Befehlsbruecke (bb_vorlage(), CRLF). */
if ($au_post && isset($_POST['vorlage_befehle'])) {
    list($au_name, $au_inhalt) = au_vorlage_befehle();
    if ($au_inhalt !== '') {
        while (ob_get_level() > 0) { @ob_end_clean(); }
        header('Content-Type: application/xml; charset=utf-8');
        header('Content-Disposition: attachment; filename="' . $au_name . '"');
        echo $au_inhalt;
        exit;
    }
}
if ($au_post && isset($_POST['verlauf_csv'])) {
    $au_nr = preg_match('/^[0-9]{1,2}\z/', (string) $_POST['verlauf_csv']) ? (int) $_POST['verlauf_csv'] : 1;
    while (ob_get_level() > 0) { @ob_end_clean(); }
    header('Content-Type: text/csv; charset=utf-8');
    header('Content-Disposition: attachment; filename="audi_verlauf_' . $au_nr . '.csv"');
    echo au_verlauf_csv($au_nr);
    exit;
}

/* ---------------- Einstellungen speichern ---------------- */
if ($au_post && isset($_POST['speichern'])) {
    $au_cfg = au_config();

    /* Die Grenzen stehen seit 0.9.12 in au_grenzen() - EINE Liste fuer
     * Formular und Sicherung. Bis dahin standen sie zweimal hier und gar
     * nicht in der Sicherung; die pruefte nur Schluesselnamen. */
    $au_alle_grenzen = au_grenzen();
    foreach (array('intervall', 'takt_wartung', 'temp_min', 'temp_max',
                   'verlauf_tage', 'wartezeit', 'abruf_abstand',
                   'befehle_stunde', 'strom_abstand') as $au_feld) {
        $au_grenzen = $au_alle_grenzen[$au_feld];
        $au_wert = isset($_POST[$au_feld]) ? trim((string) $_POST[$au_feld]) : '';
        if (!preg_match('/^[0-9]+\z/', $au_wert)) {
            $au_fehler[] = sprintf(au_t('EINST.FEHLER_ZAHL'), au_t('EINST.L_' . strtoupper($au_feld)));
            au_bean($au_feld);     // X-2
            continue;
        }
        $au_zahl = (int) $au_wert;
        if ($au_zahl < $au_grenzen[0] || $au_zahl > $au_grenzen[1]) {
            $au_fehler[] = sprintf(au_t('EINST.FEHLER_BEREICH'),
                au_t('EINST.L_' . strtoupper($au_feld)), $au_grenzen[0], $au_grenzen[1]);
            au_bean($au_feld);     // X-2
            continue;
        }
        $au_cfg[$au_feld] = $au_zahl;
    }
    if (isset($au_cfg['temp_min'], $au_cfg['temp_max'])
        && $au_cfg['temp_min'] > $au_cfg['temp_max']) {
        $au_fehler[] = au_t('EINST.FEHLER_TEMP_TAUSCH');
        au_bean('temp_min');     // X-2
        au_bean('temp_max');
    }

    $au_cfg['steuerung_ein']  = isset($_POST['steuerung_ein']) ? 1 : 0;
    $au_cfg['gefahr_ein']     = isset($_POST['gefahr_ein']) ? 1 : 0;
    $au_cfg['probe_ein']      = isset($_POST['probe_ein']) ? 1 : 0;
    $au_cfg['gps_ein']        = isset($_POST['gps_ein']) ? 1 : 0;
    $au_cfg['melden_ein']     = isset($_POST['melden_ein']) ? 1 : 0;
    $au_cfg['nur_miniserver'] = isset($_POST['nur_miniserver']) ? 1 : 0;

    /* Der zweite Haken ohne S-PIN ist eine Freigabe ins Leere: der Connector
     * weist Ver- und Entriegeln ohne S-PIN ab. Beanstanden, nicht das ganze
     * Speichern verhindern - der Anwender traegt die S-PIN gleich nach.
     *
     * BERICHTIGT IN 0.9.15. Beide Hinweise standen in $au_fehler, und der
     * Speichern-Zweig darunter speichert nur bei leerer Liste. Gemessen
     * (au_startweg_test.py, Fall A und B, PHP 7.4 und 8.4): nichts wurde
     * gespeichert, auch die gueltig geaenderten Felder nicht. Jetzt
     * Hinweise - der Haken wird gespeichert, und die Seite sagt, was fehlt. */
    $au_zg_vorher = au_zugang();
    $au_spin_neu = isset($_POST['spin']) ? trim((string) $_POST['spin']) : '';
    if ($au_cfg['gefahr_ein'] && $au_spin_neu === '' && $au_zg_vorher['spin_laenge'] === 0) {
        $au_hinweise[] = au_e(au_t('EINST.WARN_GEFAHR_OHNE_SPIN'));
    }
    if ($au_cfg['nur_miniserver'] && !au_miniserver_adressen()) {
        $au_hinweise[] = au_e(au_t('EINST.WARN_KEIN_MINISERVER'));
    }

    /* Zugangsdaten: eigene Datei mit Rechten 0600.
     *
     * REIHENFOLGE BERICHTIGT IN 0.9.8. Bis dahin wurden sie geschrieben,
     * BEVOR feststand, ob die Zahlenfelder in Ordnung sind. Fiel eine
     * Zahlenpruefung durch, erschien "Es wurde nichts gespeichert." - und die
     * Zugangsdaten standen trotzdem schon in der Datei. Jetzt wird zuerst
     * alles geprueft und erst danach geschrieben.
     *
     * Ein leer zurueckgegebenes Passwortfeld loescht nichts. */
    // isset(): unter PHP 8.4 gibt ein fehlendes Feld sonst
    // "Warning: Undefined array key" aus - und zwar VOR lbheader().
    // Die Maske in Zeile 19 deckt das seit PHP 8 nicht mehr ab.
    /* U9 (Durchgang 29.09.2026): abweisen statt still zurechtbiegen. Bis
     * 0.9.21 wurden Anfuehrungszeichen und Steuerzeichen entfernt -
     * o'brien@example.com wurde mit gruener Meldung als obrien@example.com
     * gespeichert, ein anderes Konto (gemessen, p9). */
    $au_email = (isset($_POST['email']) && is_string($_POST['email'])) ? trim($_POST['email']) : '';
    $au_pw = isset($_POST['passwort']) ? (string) $_POST['passwort'] : '';
    if ($au_email !== '' && (preg_match('/[\x00-\x1F\x7F]/', $au_email)
            || !filter_var($au_email, FILTER_VALIDATE_EMAIL))) {
        $au_fehler[] = au_t('EINST.FEHLER_EMAIL');
        au_bean('email');     // X-2
    }
    /* Das Feld zeigt die gespeicherte E-Mail an; leer wird es nur, wenn jemand sie loescht. Gebraucht
     * wird sie nicht mehr, also geht sie samt Passwort, und die Seite sagt es. */
    $au_konto_weg = isset($_POST['email']) && $au_email === '' && $au_zg_vorher['email'] !== '';
    if ($au_spin_neu !== '' && !preg_match('/^[0-9]{4}\z/', $au_spin_neu)) {
        // Ist die FORM eines Geheimnisses erkennbar falsch, wird beim Speichern
        // abgewiesen, statt den Benutzer in eine Fehlermeldung des Anbieters
        // laufen zu lassen.
        $au_fehler[] = au_t('EINST.FEHLER_SPIN');
        au_bean('spin');     // X-2 (der Wert reist nie mit)
    }

    /* Nr. 36 b (Stufe 2, seit 0.9.25): Sprachausgabe und Anlaesse. Jede Beanstandung verhindert
     * das Speichern (Nr. 16); kein Sprechtoken steht in einer Meldung, ein leeres Tokenfeld heisst
     * "behalten", der Haken loescht, beides zugleich ist ein Widerspruch. */
    foreach (au_ansage_anlaesse() as $au_a) {
        $au_cfg[$au_a[0]] = isset($_POST[$au_a[0]]) ? 1 : 0;
    }
    $au_tmangel = array();
    $au_tbean = array();
    $au_thinw = array();     // Welle Mehrfach-Ziele (Sprachmodul 1.2.1): Hinweise des Moduls, die das Speichern nicht verhindern
    $au_cfg['tts'] = ansage_formular_lesen($_POST, au_tts(), $au_tmangel, $au_tbean,
        array('modi' => au_ansage_modi(), 'ziele' => au_mit_zielen(), 'token_vor_ort' => true, 'aus_gewinnt' => true), au_ansage_k(), $au_thinw);
    list($au_cfg['ansage_regeln']) = ansage_regeln_formular($_POST, au_ansage_regeln($au_cfg), array(), $au_tmangel, $au_tbean, au_ansage_k());     // S2: Wann gesprochen wird (Stamm)
    // 0.9.35: ein eingetipptes oder geloeschtes Sprechtoken ist nicht mehr vom Nachbarn; bis 0.9.34 ueberschrieb es der naechste Abgleich.
    $au_cfg['ansage_token_herkunft'] = ansage_token_herkunft_formular($_POST, isset($au_cfg['ansage_token_herkunft']) ? $au_cfg['ansage_token_herkunft'] : array());
    foreach ($au_tmangel as $au_tm) {
        $au_fehler[] = au_e($au_tm['text']);
    }
    foreach ($au_tbean as $au_tb) {
        au_bean(au_ziele_x2_name($au_tb));     // X-2 (0.9.30: name[N] der Tabelle -> name.N)
    }

    if (!$au_fehler) {
        if ($au_konto_weg && !au_zugang_konto_leeren()) {
            $au_fehler[] = au_t('EINST.FEHLER_ZUGANG_SPEICHERN');
        } elseif (!au_zugang_speichern($au_email !== '' ? $au_email : null, $au_pw, $au_spin_neu)) {
            $au_fehler[] = au_t('EINST.FEHLER_ZUGANG_SPEICHERN');
        } elseif (au_config_speichern($au_cfg)) {
            $au_meldungen[] = au_t('EINST.GESPEICHERT');
            if ($au_konto_weg) { $au_hinweise[] = au_e(au_t('EINST.KONTO_ENTFERNT')); }
            foreach ($au_thinw as $au_th) { $au_hinweise[] = $au_th['text']; }     // Welle Mehrfach-Ziele: erst nach dem Speichern
        } else {
            $au_fehler[] = sprintf(au_t('EINST.FEHLER_SPEICHERN'), $au_p['config']);
        }
    }
    if ($au_fehler) {
        $au_eingaben = au_eingaben_sammeln('einst');     // X-2
    }
    $au_tab = 'tab-settings';

    /* mqtt_ein, mqtt_topic und die Automatik werden hier bewusst NICHT
     * angefasst: sie haben eigene Formulare mit eigenen Handlern. Die
     * Konfiguration kommt aus au_config(), die Werte ueberleben also
     * unveraendert. Stuende hier weiter "isset($_POST['mqtt_ein']) ? 1 : 0",
     * wuerde jedes Speichern der Einstellungen MQTT stillschweigend
     * abschalten. */
}

/* ---------------- Automatik und gerechnete Groessen ----------------
 *
 * Eigenes Formular UND eigener Handler gehoeren zusammen. Loesten mehrere
 * Formulare denselben Handler aus, setzte dieser die Haken des jeweils nicht
 * abgeschickten Formulars per isset() auf 0 - der Benutzer verloere Werte,
 * die er nie gesehen hat. */
if ($au_post && isset($_POST['save_automatik'])) {
    $au_acfg = au_config();
    $au_acfg['abfahrt_ein']  = isset($_POST['abfahrt_ein']) ? 1 : 0;
    $au_acfg['ladeempf_ein'] = isset($_POST['ladeempf_ein']) ? 1 : 0;
    $au_acfg['ladeempf_unter'] = isset($_POST['ladeempf_unter']) ? 1 : 0;
    // Gruppe 41 (0.9.30): Haus-Themen, Vorklimatisierung, Ankunft, Strompreis, SignalBot.
    foreach (array('haus_abfahrt_ein', 'vorklima_anwesend_ein', 'vorklima_wetter_ein', 'ankunft_ein',
                   'haus_strompreis_ein', 'signal_ein', 'signal_laden_fertig', 'signal_laden_abbruch',
                   'signal_offen', 'signal_ausfall', 'signal_vorklima', 'signal_kabel', 'vorklima_nur_kabel') as $au_feld) {
        $au_acfg[$au_feld] = isset($_POST[$au_feld]) ? 1 : 0;
    }
    foreach (array('vorklima_kalt_unter', 'vorklima_heiss_ueber', 'ankunft_quelle', 'ladeempf_quelle',
                   'kabel_soc', 'kabel_uhr', 'kabel_abfahrt_min', 'vorklima_min_soc') as $au_feld) {     // 0.9.52: ohne signal_praefix (haus/meldung)
        $au_roh = (isset($_POST[$au_feld]) && is_string($_POST[$au_feld])) ? $_POST[$au_feld] : '';
        $au_neu = au_wert_g41($au_feld, $au_roh);
        if ($au_neu === null) {
            $au_fehler[] = sprintf(au_t('EINST.FEHLER_G41'), au_t('EINST.L_' . strtoupper($au_feld)));
            au_bean($au_feld);     // X-2
            continue;
        }
        $au_acfg[$au_feld] = in_array($au_feld, array('vorklima_kalt_unter', 'vorklima_heiss_ueber', 'kabel_soc', 'kabel_abfahrt_min', 'vorklima_min_soc'), true)
            ? (int) $au_neu : $au_neu;
    }
    if ((int) $au_acfg['vorklima_kalt_unter'] >= (int) $au_acfg['vorklima_heiss_ueber']) {
        $au_fehler[] = au_t('EINST.FEHLER_KALT_HEISS');
        au_bean('vorklima_kalt_unter');
        au_bean('vorklima_heiss_ueber');
    }
    if (!empty($au_acfg['ankunft_ein']) && trim((string) $au_acfg['ankunft_quelle']) === '') {
        $au_fehler[] = au_t('EINST.FEHLER_ANKUNFT_LEER');
        au_bean('ankunft_quelle');
    }

    $au_alle_grenzen = au_grenzen();
    foreach (array('abfahrt_vorlauf', 'abfahrt_temp', 'abfahrt_alter',
                   'abfahrt_fahrzeug', 'ladeempf_alter', 'kapazitaet',
                   'heim_radius') as $au_feld) {
        $au_grenzen = $au_alle_grenzen[$au_feld];
        $au_wert = isset($_POST[$au_feld]) ? trim((string) $_POST[$au_feld]) : '';
        if (!preg_match('/^[0-9]+\z/', $au_wert)) {
            $au_fehler[] = sprintf(au_t('EINST.FEHLER_ZAHL'), au_t('EINST.L_' . strtoupper($au_feld)));
            au_bean($au_feld);     // X-2
            continue;
        }
        $au_zahl = (int) $au_wert;
        if ($au_zahl < $au_grenzen[0] || $au_zahl > $au_grenzen[1]) {
            $au_fehler[] = sprintf(au_t('EINST.FEHLER_BEREICH'),
                au_t('EINST.L_' . strtoupper($au_feld)), $au_grenzen[0], $au_grenzen[1]);
            au_bean($au_feld);     // X-2
            continue;
        }
        $au_acfg[$au_feld] = $au_zahl;
    }

    // Der Ladeempfehlungs-Schwellwert darf negativ und gebrochen sein: an der
    // Boerse kostet Strom zeitweise weniger als nichts.
    $au_gr = isset($_POST['ladeempf_grenze']) ? trim((string) $_POST['ladeempf_grenze']) : '';
    $au_gr = str_replace(',', '.', $au_gr);
    if ($au_gr === '' || !preg_match('/^-?[0-9]+(\.[0-9]+)?\z/', $au_gr)) {
        $au_fehler[] = sprintf(au_t('EINST.FEHLER_ZAHL'), au_t('EINST.L_LADEEMPF_GRENZE'));
        au_bean('ladeempf_grenze');     // X-2
    } else {
        $au_acfg['ladeempf_grenze'] = (float) $au_gr;
    }

    /* U3/U9 (Durchgang 29.09.2026): dieselbe Pruefung wie die Sicherung
     * (au_thema_gueltig), abweisen statt still zurechtbiegen. Bis 0.9.21
     * stand beim Thema der Begrenzer # in der Zeichenklasse - preg_match gab
     * false, JEDES Thema wurde abgewiesen, die Ladeempfehlung war nie
     * einzuschalten (gemessen p3b/p3c). Beim Praefix wurden Anfuehrungs-
     * zeichen und Rand-Schraegstriche still entfernt (gemessen p9). */
    $au_pr = (isset($_POST['abfahrt_praefix']) && is_string($_POST['abfahrt_praefix']))
        ? trim($_POST['abfahrt_praefix']) : '';
    if (!au_thema_gueltig($au_pr, 64, false)) {
        $au_fehler[] = au_t('EINST.FEHLER_PRAEFIX');
        au_bean('abfahrt_praefix');     // X-2
    } else {
        $au_acfg['abfahrt_praefix'] = $au_pr;
    }

    $au_th = (isset($_POST['ladeempf_thema']) && is_string($_POST['ladeempf_thema']))
        ? trim($_POST['ladeempf_thema']) : '';
    if ($au_th !== '' && !au_thema_gueltig($au_th, 128, true)) {
        $au_fehler[] = au_t('EINST.FEHLER_THEMA');
        au_bean('ladeempf_thema');     // X-2
    } else {
        $au_acfg['ladeempf_thema'] = $au_th;
    }
    if ($au_acfg['ladeempf_ein'] && $au_acfg['ladeempf_thema'] === '' && $au_acfg['ladeempf_quelle'] !== 'haus') {
        $au_fehler[] = au_t('EINST.FEHLER_THEMA_LEER');
        au_bean('ladeempf_thema');     // X-2
    }

    // 0.9.36: beide Zahlen aus der Karte zusammen ins Feld Breitengrad kopiert ("50.123, 8.456") - hier aufteilen,
    // wenn Laengengrad leer ist oder schon die zweite Zahl traegt. Eine Kommazahl allein ("51,3") bleibt eine Zahl.
    if (isset($_POST['heim_breite']) && is_string($_POST['heim_breite'])
        && !preg_match('/^\s*-?\d+,\d+\s*\z/', $_POST['heim_breite'])
        && preg_match('/^\s*(-?\d{1,3}(?:\.\d+)?)\s*[,;\/ ]\s*(-?\d{1,3}(?:\.\d+)?)\s*\z/', $_POST['heim_breite'], $au_pm)
        && (!isset($_POST['heim_laenge']) || !is_string($_POST['heim_laenge']) || trim($_POST['heim_laenge']) === ''
            || str_replace(',', '.', trim($_POST['heim_laenge'])) === $au_pm[2])) {
        $_POST['heim_breite'] = $au_pm[1]; $_POST['heim_laenge'] = $au_pm[2];
    }
    // Heimatposition: entweder beide oder keine. Eine halbe Koordinate ergibt
    // keinen Punkt, und ZUHAUSE bliebe stumm leer.
    foreach (array('heim_breite' => array(-90, 90), 'heim_laenge' => array(-180, 180))
             as $au_feld => $au_gr2) {
        $au_wert = isset($_POST[$au_feld]) ? trim(str_replace(',', '.', (string) $_POST[$au_feld])) : '';
        if ($au_wert === '') {
            $au_acfg[$au_feld] = '';
            continue;
        }
        if (!preg_match('/^-?[0-9]{1,3}(\.[0-9]{1,8})?\z/', $au_wert)
            || (float) $au_wert < $au_gr2[0] || (float) $au_wert > $au_gr2[1]) {
            $au_fehler[] = sprintf(au_t('EINST.FEHLER_BEREICH'),
                au_t('EINST.L_' . strtoupper($au_feld)), $au_gr2[0], $au_gr2[1]);
            au_bean($au_feld);     // X-2
            continue;
        }
        $au_acfg[$au_feld] = $au_wert;
    }
    if ((trim((string) $au_acfg['heim_breite']) === '')
        !== (trim((string) $au_acfg['heim_laenge']) === '')) {
        $au_fehler[] = au_t('EINST.FEHLER_HEIM_HALB');
        au_bean('heim_breite');     // X-2
        au_bean('heim_laenge');
    }

    if (!$au_fehler) {
        if (au_config_speichern($au_acfg)) {
            $au_meldungen[] = au_t('EINST.GESPEICHERT');
        } else {
            $au_fehler[] = sprintf(au_t('EINST.FEHLER_SPEICHERN'), $au_p['config']);
        }
    }
    if ($au_fehler) {
        $au_eingaben = au_eingaben_sammeln('automatik');     // X-2
    }
    $au_tab = 'tab-settings';
}

/* ---------------- MQTT (eigener Reiter, eigenes Formular) ---------------- */
if ($au_post && isset($_POST['save_mqtt'])) {
    $au_mcfg = au_config();
    $au_mcfg['mqtt_ein'] = isset($_POST['mqtt_ein']) ? 1 : 0;
    $au_mcfg['haus_fahrzeug_ein'] = isset($_POST['haus_fahrzeug_ein']) ? 1 : 0;
    /* M11/U9 (Durchgang 29.09.2026): beanstanden statt still zurechtbiegen.
     * Bis 0.9.21 wurden au"di und /audi/ mit gruener Meldung als audi
     * gespeichert, und a//b wurde angenommen (gemessen, praefix_probe.php). */
    $au_mtopic = (isset($_POST['mqtt_topic']) && is_string($_POST['mqtt_topic']))
        ? trim($_POST['mqtt_topic']) : '';
    if (!au_thema_gueltig($au_mtopic, 64, false)) {
        $au_fehler[] = au_t('EINST.FEHLER_TOPIC');
        au_bean('mqtt_topic');     // X-2
    } elseif (hb_bereich($au_mtopic) !== '' && $au_mtopic !== (string) $au_mcfg['mqtt_topic']) {   // nur NEUE Eingaben: ein schon gespeichertes Praefix sperrt das Speichern
        // des Reiters nicht (Regeln/07; Bauart Einspeisebremse 0.9.25)
        /* 0.9.52 (Entscheidung des Hausherrn 23.11.2026 "Nur gemeinsame Bereiche", Regeln/07): kein Praefix auf einem
         * gemeinsamen Bereich unter haus/ - nur hier und beim Zurueckspielen, nicht in der Pruefung beim Lesen der
         * Konfiguration: ein schon gespeichertes bleibt in Betrieb, der Reiter Test meldet es. */
        $au_fehler[] = sprintf(au_t('HAUSBEREICH.FEHLER'), au_e($au_mtopic), au_e(hb_bereich($au_mtopic)));
        au_bean('mqtt_topic');     // X-2
    } else {
        $au_mcfg['mqtt_topic'] = $au_mtopic;
    }
    if (!$au_fehler) {
        if (au_config_speichern($au_mcfg)) {
            $au_meldungen[] = au_t('EINST.GESPEICHERT');
            // M10: die Abodatei des Gateways folgt dem Praefix.
            au_abo_datei_nachfuehren($au_mcfg['mqtt_topic']);
        } else {
            $au_fehler[] = sprintf(au_t('EINST.FEHLER_SPEICHERN'), $au_p['config']);
        }
    }
    if ($au_fehler) {
        $au_eingaben = au_eingaben_sammeln('mqtt');     // X-2
    }
    $au_tab = 'tab-mqtt';
}

/* ---------------- Befehle ueber MQTT und HTTP-Endpunkt (Gruppe 41, eigenes Formular) ----------------
 * befehle_mqtt_ein / befehle_mqtt_steuern (G2, E4/E5) und endpunkt_ein (G3). Nach dem Speichern wird die
 * Bruecke gestartet bzw. angehalten; ihr Waechter in cron.01min haelt den Zustand danach. */
if ($au_post && isset($_POST['save_befehle'])) {
    $au_bcfg = au_config();
    $au_bcfg['befehle_mqtt_ein'] = isset($_POST['befehle_mqtt_ein']) ? 1 : 0;
    $au_bcfg['befehle_mqtt_steuern'] = isset($_POST['befehle_mqtt_steuern']) ? 1 : 0;
    $au_bcfg['endpunkt_ein'] = isset($_POST['endpunkt_ein']) ? 1 : 0;
    if (au_config_speichern($au_bcfg)) {
        $au_meldungen[] = au_t('EINST.GESPEICHERT');
        list($au_brc, $au_bwas, $au_baus) = au_bruecke_schalten($au_bcfg);
        if ($au_bwas !== '' && $au_brc !== null && (int) $au_brc !== 0) {
            $au_fehler[] = sprintf(au_t('BEFEHL.M_SCHALTEN_FEHL'), au_e($au_bwas),
                au_e(trim(is_array($au_baus) ? implode(' ', $au_baus) : (string) $au_baus)));
        }
    } else {
        $au_fehler[] = sprintf(au_t('EINST.FEHLER_SPEICHERN'), $au_p['config']);
    }
    $au_tab = 'tab-mqtt';
}

/* ---------------- Dienst starten, anhalten, neu starten ---------------- */
if ($au_post && isset($_POST['dienst'])) {
    $au_befehl = (string) $_POST['dienst'];
    /* SEIT 0.9.15: ohne Zugangsdaten gar nicht erst anlaufen lassen, und es
     * in der Sprache der Oberflaeche sagen. dienst.sh prueft dasselbe noch
     * einmal (fuer den Waechter und den Aufruf von Hand) - hier geht es um
     * die Meldung: die von dienst.sh ist deutsch und nennt Pfade.
     * Anhalten bleibt immer erlaubt. */
    /* Liegt die Marke aus preupgrade.sh, startet bin/dienst.sh nicht - und
     * meldet das mit Rueckgabewert 0. Ohne diesen Zweig stuende auf der
     * Seite "Dienst gestartet:" und darunter die Zeile, dass gerade eine
     * Aktualisierung laeuft: eine Erfolgsmeldung fuer etwas, das nicht
     * geschehen ist (Hausregeln Punkt 2). Anhalten bleibt erlaubt - wer den
     * Dienst waehrend einer Installation anhalten will, darf das. */
    $au_marke_jetzt = au_marke();
    if (in_array($au_befehl, array('start', 'restart'), true)
        && $au_marke_jetzt !== null && $au_marke_jetzt['gilt']) {
        $au_hinweise[] = au_e(au_t('EINST.DIENST_UPGRADE_LAEUFT'));
    } elseif (in_array($au_befehl, array('start', 'restart'), true)
        && !au_zugang_da()) {
        $au_stoerungen[] = au_e(au_t('EINST.DIENST_OHNE_ZUGANG'));
    } else {
        list($au_ok, $au_ausgabe) = au_dienst($au_befehl);
        if ($au_ok) {
            $au_meldungen[] = au_t('EINST.DIENST_' . strtoupper($au_befehl)) . ' ' . au_e($au_ausgabe);
        } else {
            // Mehrzeilig seit 0.9.15: dienst.sh haengt die letzten
            // Protokollzeilen an, und die sollen lesbar untereinander stehen.
            $au_stoerungen[] = nl2br(au_e($au_ausgabe));
        }
    }
    $au_tab = 'tab-settings';
}

/* ---------------- Bei myAudi anmelden ---------------- */
if ($au_post && isset($_POST['anmeldung_beginnen'])) {
    list($au_erg, $au_zus) = au_anmeldung_aufruf('link');
    if ($au_erg === 'ok') {
        $au_meldungen[] = au_t('EINST.ANM_BEGONNEN');
    } else {
        $au_stoerungen[] = au_anmeldung_text($au_erg, $au_zus);
    }
    $au_tab = 'tab-settings';
}
if ($au_post && isset($_POST['anmeldung_abschliessen'])) {
    $au_adr = (isset($_POST['anmelde_adresse']) && is_string($_POST['anmelde_adresse'])
               && strlen($_POST['anmelde_adresse']) <= 8000) ? $_POST['anmelde_adresse'] : '';
    list($au_erg, $au_zus) = au_anmeldung_aufruf('tausch', $au_adr);
    au_log('Anmeldung bei myAudi: ' . ($au_erg === 'ok' ? 'gelungen.' : trim($au_erg . ' ' . $au_zus)));
    if ($au_erg === 'ok') {
        $au_meldungen[] = au_t('EINST.ANM_GELUNGEN');
        if (au_dienst_pid() > 0) {
            list($au_ok, $au_ausgabe) = au_dienst('restart');
            if ($au_ok) {
                $au_meldungen[] = au_t('EINST.ANM_DIENST_NEU');
            } else {
                $au_stoerungen[] = nl2br(au_e($au_ausgabe));
            }
        } else {
            $au_hinweise[] = au_t('EINST.ANM_DIENST_AUS');
        }
    } else {
        $au_stoerungen[] = au_anmeldung_text($au_erg, $au_zus);
    }
    $au_tab = 'tab-settings';
}

/* ---------------- Zugangstoken verwerfen ---------------- */
if ($au_post && isset($_POST['sitzung_verwerfen'])) {
    $au_datei = $au_p['datadir'] . '/token.json';
    if (is_file($au_datei) && @unlink($au_datei)) {
        $au_meldungen[] = au_t('EINST.SITZUNG_VERWORFEN');
    } else {
        $au_meldungen[] = au_t('EINST.SITZUNG_KEINE');
    }
    $au_tab = 'tab-settings';
}

/* ---------------- Zugangsdaten loeschen ----------------
 * Ein leeres Feld loescht nichts (siehe Speichern-Handler). Wer sie wirklich
 * entfernen will, braucht deshalb einen eigenen Knopf - sonst bleibt ein
 * altes Passwort fuer immer stehen. */
if ($au_post && isset($_POST['zugang_loeschen'])) {
    /* U8 (Durchgang 29.09.2026): nur mit Bestaetigungshaken, und die
     * Anmeldemarken (token.json) gehen mit. Bis 0.9.21 loeschte ein Klick
     * sofort, und token.json blieb liegen (gemessen, p8). Regeln/04: ein
     * loeschender Knopf traegt einen Haken und sagt, was NICHT geschieht. */
    if (empty($_POST['zugang_loeschen_ja'])) {
        $au_stoerungen[] = au_e(au_t('EINST.ZUGANG_LOESCHEN_HAKEN'));
    } elseif (au_datei_schreiben($au_p['zugang'], json_encode(array(
            'email' => '', 'passwort' => '', 'spin' => '')), 0600)) {
        $au_bleibt = au_anmeldung_loeschen();
        if ($au_bleibt) {
            $au_stoerungen[] = au_e(sprintf(au_t('EINST.ZUGANG_MARKEN_BLEIBEN'), implode(', ', $au_bleibt)));
        }
        $au_meldungen[] = au_t('EINST.ZUGANG_GELOESCHT');
    } else {
        $au_fehler[] = au_t('EINST.FEHLER_ZUGANG_SPEICHERN');
    }
    $au_tab = 'tab-settings';
}

/* ---------------- Neue Token ---------------- */
if ($au_post && isset($_POST['token_neu'])) {
    $au_art = (string) $_POST['token_neu'];
    /* NEU IN 0.9.12: unbekannte Art abweisen. Bis 0.9.11 meldete ein POST
     * mit token_neu=<irgendetwas> gruen "Es wurde ein neues Token erzeugt",
     * ohne eines erzeugt zu haben - und schrieb die Konfiguration ohne Not
     * neu. Der Anwender sucht danach in Loxone Config nach einem Token,
     * das sich nicht geaendert hat. */
    if (!in_array($au_art, array('lesen', 'schalten', 'beide'), true)) {
        $au_fehler[] = au_t('LOX.TOKEN_ART_UNBEKANNT');
        $au_tab = 'tab-loxone';
        $au_art = '';
    }
    $au_cfg = au_config();
    if ($au_art === 'lesen' || $au_art === 'beide') {
        $au_cfg['aktionstoken'] = au_token_erzeugen();
    }
    if ($au_art === 'schalten' || $au_art === 'beide') {
        $au_cfg['schalttoken'] = au_token_erzeugen();
    }
    if ($au_art !== '') {
        if (au_config_speichern($au_cfg)) {
            $au_meldungen[] = au_t('LOX.TOKEN_NEU');
        } else {
            $au_fehler[] = sprintf(au_t('EINST.FEHLER_SPEICHERN'), $au_p['config']);
        }
        $au_tab = 'tab-loxone';
    }
}

/* ---------------- Log leeren ---------------- */
if ($au_post && isset($_POST['log_leeren'])) {
    @mkdir(dirname($au_p['log']), 0775, true);
    @file_put_contents($au_p['log'], '[' . date('Y-m-d H:i:s') . '] ' . au_t('LOG.GELEERT') . "\n");
    $au_meldungen[] = au_t('LOG.GELEERT');
    $au_tab = 'tab-log';
}

/* ---------------- Aktionen des Reiters Test ---------------- */
if ($au_post && isset($_POST['test'])) {
    list($au_stand, $au_text) = au_test_aktion((string) $_POST['test']);
    if ($au_stand === 1) {
        $au_meldungen[] = au_e($au_text);
    } else {
        $au_stoerungen[] = au_e($au_text);
    }
    $au_tab = 'tab-test';
}
/* ---------------- Testansage (Nr. 36 b, seit 0.9.25) ----------------
 * Spricht den Pruefsatz des Moduls ueber die eingestellte Ausgabeart - unabhaengig
 * von den Anlaessen. Ins Protokoll nur die Kurzform ohne Text und Token. F5 nach dem
 * Knopf spricht nicht erneut: der PRG-Block unten leitet um. */
/* Welle Mehrfach-Ziele (Sprachmodul 1.2.1): die Knoepfe "Testansage an Ziel n" schicken ansage_test_ziel=n - es spricht
 * nur dieses Ziel; der bisherige Knopf spricht an alle Ziele gleichzeitig. Eine unbrauchbare Nummer spricht nichts. */
if ($au_post && (isset($_POST['ansage_test']) || isset($_POST['ansage_test_ziel']))) {
    $au_tk = au_ansage_k();
    $au_tnur = (isset($_POST['ansage_test_ziel']) && au_mit_zielen()) ? ansage_test_ziel($_POST) : 0;
    if (isset($_POST['ansage_test_ziel']) && $au_tnur === 0) {
        $au_tr = array('stand' => 0, 'kennung' => 'ZIEL_UNBEKANNT|-', 'art' => '-', 'http' => 0, 'zeile' => '', 'zeichen' => 0);
    } elseif ($au_tnur >= 1) {
        $au_tr = ansage_testansage(au_ansage_vor_ort(), $au_tk, $au_tnur);
    } else {
        $au_tr = ansage_testansage(au_ansage_vor_ort(), $au_tk);
    }
    au_log('Testansage' . ($au_tnur >= 1 ? ' an Ziel ' . $au_tnur : '') . ': ' . ansage_kurz($au_tr));
    if ($au_tr['stand'] === 1) {
        $au_meldungen[] = au_e(au_t('TEST.M_ANSAGE_TEST_OK'));
    } elseif ($au_tr['stand'] === -1) {
        $au_meldungen[] = au_e(sprintf(au_t('TEST.M_ANSAGE_TEST_NICHTS'),
                                       ansage_kennung_text($au_tr['kennung'], $au_tk)));
    } else {
        $au_stoerungen[] = au_e(sprintf(au_t('TEST.M_ANSAGE_TEST_FEHL'),
                                        ansage_kennung_text($au_tr['kennung'], $au_tk)));
    }
    $au_tab = 'tab-test';
}
if ($au_post && isset($_POST['selbsttest'])) {
    $au_testausgabe = au_selbsttest();
    $au_tab = 'tab-test';
}
/* ---------------- Testmeldung an SignalBot (Gruppe 41, Ruecktragen aus VW 0.9.33; ab Werk wirkungslos) ---------------- */
if ($au_post && isset($_POST['signal_test'])) {
    list($au_sl, $au_st) = au_signal_test();
    au_log('Testmeldung an SignalBot: ' . $au_sl . '.');
    if ($au_sl === 'angenommen') {
        $au_meldungen[] = au_e($au_st);
    } elseif ($au_sl === 'aus') {
        $au_hinweise[] = au_e($au_st);
    } else {
        $au_stoerungen[] = au_e($au_st);
    }
    $au_tab = 'tab-settings';
}

/* ---------------- Einstellungen zurueckspielen ----------------
 *
 * DIESER HANDLER STEHT VOR DEM LADEBLOCK - DAS IST BAUVORSCHRIFT.
 * Bis 0.9.11 stand er dahinter. Gemessen: nach einem erfolgreichen
 * Zurueckspielen zeigte die ausgelieferte Seite den ALTEN Stand - alte
 * Werte in den Feldern, die ALTEN Token in der Adresstabelle des Reiters
 * Loxone, und ein Formularmerkmal, das nicht mehr passte. Der Anwender
 * schrieb die verworfenen Token nach Loxone Config ab, und jeder Knopf der
 * Seite war bis zum naechsten Neuladen tot.
 *
 * is_uploaded_file() ZUERST: ohne diese Pruefung liesse sich jede Datei des
 * Servers unterschieben. Dann die Groessengrenze - eine Sicherung dieses
 * Plugins ist wenige Kilobyte gross; alles darueber wird gar nicht gelesen. */
if ($au_post && isset($_POST['au_zurueck'])) {
    /* 0.9.44: Haken, hochgeladene Datei und Groessengrenze prueft das gemeinsame Sicherungsmodul
     * (sicherung_eingang(), Modul 1.1.0, Entscheidung des Hausherrn 12.11.2026) - in jeder Linie gleich, und
     * vor is_uploaded_file() steht der Haken zurueck_ok: ohne ihn wird nichts gelesen und nichts geaendert. */
    list($au_roh, $au_ein_ab) = sicherung_eingang(au_sicherung_beschreibung(), $_POST, $_FILES, 'au_sicherung');
    if ($au_ein_ab !== null) {
        $au_ein_m = sicherung_meldungen(au_sicherung_beschreibung(), $au_ein_ab);
        foreach ($au_ein_m['fehler'] as $au_ein_x) { $au_fehler[] = $au_ein_x; }
    } else {
        /* 0.9.44: das gemeinsame Sicherungsmodul (sicherung_zurueckspielen(), Beschreibung
         * au_sicherung_beschreibung()) liest, prueft, verwirft Unbekanntes mit Namen, laesst leere Werte
         * den bisherigen stehen und aendert bei einer Beanstandung GAR NICHTS (alle Beanstandungen, nicht
         * nur die erste). Die Schritte dieser Linie davor und danach stehen in den Rueckrufen - dieselben
         * wie bis 0.9.43. */
        $au_b = au_sicherung_beschreibung();
        $au_spaet = array();
        $au_b['vorbereiten'] = function ($neu, $jetzt, $r) use (&$au_spaet) {
            list($neu, $au_spaet) = au_sicherung_vorbereiten($neu, $jetzt, $r);
            return $neu;
        };
        /* U4 (Durchgang 29.09.2026): Erfolg erst nach dem ZURUECKLESEN. Bis 0.9.21 hiess es "35 Werte
         * uebernommen", waehrend der naechste au_config() im selben Seitenaufbau den Stand wieder verwarf.
         * au_config_speichern() zieht die Zweitschrift mit; das Modul misst danach, ob sie inhaltsgleich ist. */
        $au_b['speichern'] = function ($neu) use ($au_p) {
            if (!au_config_speichern($neu)) { return false; }
            $zurueck = au_inhalt_oder_null($au_p['config']);
            if (!is_array($zurueck) || !au_config_hat_inhalt($zurueck)) { return false; }
            foreach ($neu as $k => $v) {
                if (!array_key_exists($k, $zurueck) || json_encode($zurueck[$k]) !== json_encode($v)) { return false; }
            }
            return true;
        };
        $au_b['zweitschrift'] = function () use ($au_p) { return array($au_p['config'], $au_p['sicherung']); };
        $au_b['nachziehen'] = function ($neu, $jetzt, $r) use (&$au_fehler, &$au_spaet) {
            $h = array();
            /* Die Zugangsdaten liegen in ihrer eigenen Datei mit Rechten 0600 und werden nur geschrieben, wenn
             * die Sicherung sie traegt. Eine aeltere Sicherung ohne den Block laesst sie unberuehrt. Eine leere
             * E-Mail heisst - wie im Formular - "unveraendert", nie "loeschen" (U5); zum Loeschen gibt es den
             * eigenen Knopf. */
            $zg = isset($r['teile']['zugang']) && is_array($r['teile']['zugang']) ? $r['teile']['zugang'] : null;
            if ($zg !== null
                && !au_zugang_speichern($zg['email'] !== '' ? $zg['email'] : null, $zg['passwort'], $zg['spin'])) {
                $au_fehler[] = au_t('EINST.FEHLER_ZUGANG_SPEICHERN');
            }
            if ($zg !== null && $zg['anmeldung'] !== ''
                && !au_anmeldung_uebernehmen($zg['anmeldung'], $zg['anmeldung_kennung'])) {
                $au_fehler[] = au_t('EINST.ANM_E_SCHREIBEN');
            }
            if (!au_zugang_da()) {
                $h[] = au_t('EINST.SICH_OHNE_ANMELDUNG');
            }
            /* Nr. 36 b: eine Sicherung von 0.9.24 oder frueher kennt die Sprachausgabe nicht - deren
             * Einstellungen bleiben, und die Seite sagt es. */
            if (in_array('tts', $r['fehlt_behalten'], true)) {
                $h[] = au_t('EINST.SICH_OHNE_ANSAGE');
            }
            /* Welle Mehrfach-Ziele (0.9.30): fehlte die Liste der weiteren Ziele in der Sicherung (aeltere
             * Fassung), gelten die jetzigen weiteren Ziele - der Hinweis nennt sie. */
            if ($au_spaet) {
                $h[] = au_e(sprintf(au_t('EINST.SICH_SPAET'), implode(', ', $au_spaet)));
            }
            // M10: die Abodatei des Gateways folgt dem zurueckgespielten Praefix.
            au_abo_datei_nachfuehren((string) $neu['mqtt_topic']);
            /* Punkt 7 des Hausstandards: den Dienst nachziehen UND sagen, was mit ihm geschah. intervall,
             * mqtt_topic und die Automatikwerte liest bin/audi.py beim Start; ein laufender Dienst arbeitete
             * sonst mit dem alten Stand weiter, waehrend die Seite den neuen zeigt. */
            if (au_dienst_pid() > 0) {
                /* au_dienst() gibt array(ok, Ausgabe) zurueck - der Rueckgabewert allein ist immer wahr. */
                list($dok, $daus) = au_dienst('restart');
                $h[] = $dok ? au_t('EINST.SICH_DIENST_NEU') : au_t('EINST.SICH_DIENST_FEHL') . ' ' . au_e($daus);
            } else {
                $h[] = au_t('EINST.SICH_DIENST_AUS');
            }
            return $h;
        };
        $au_b['log'] = 'au_log';
        $au_r = sicherung_zurueckspielen($au_b, $au_roh);
        $au_m = sicherung_meldungen($au_b, $au_r);
        foreach ($au_m['fehler'] as $au_x) { $au_fehler[] = $au_x; }
        foreach ($au_m['hinweise'] as $au_x) { $au_meldungen[] = $au_x; }
    }
    $au_tab = 'tab-settings';
}


if ($au_post && isset($_POST['action']) && $_POST['action'] === 'schaubild') {
    list($au_sb_ok, $au_sb_satz) = schaubild_absenden($au_sb, $_POST);
    if ($au_sb_ok) { $au_meldungen[] = au_e($au_sb_satz); } else { $au_stoerungen[] = au_e($au_sb_satz); }
    $au_tab = 'tab-schaubild';
}

/* ---------------- U1: nach jedem POST umleiten ----------------
 * Regeln/04 (Klasse 4): jeder POST-Handler endet mit 303, das Ergebnis reist
 * als Einmalmeldung. Bis 0.9.21 renderten alle 11 Zweige direkt (HTTP 200,
 * gemessen p2) - F5 wiederholte die Handlung, und "Neues Lesetoken wuerfeln"
 * machte das eben abgeschriebene Token wieder ungueltig (U2).
 * Die Downloads (Vorlagen, CSV, Sicherung) liefern vorher selbst und enden
 * mit exit. Scheitert das Schreiben der Einmalmeldung, wird wie bisher direkt
 * gerendert - lieber ohne Umleitung als ohne Meldung. */
if ($au_post_roh && !($au_post && isset($_POST['au_sichern']))) {
    if (au_einmal_schreiben(array('meldungen' => $au_meldungen, 'fehler' => $au_fehler,
            'stoerungen' => $au_stoerungen, 'hinweise' => $au_hinweise,
            'test' => $au_testausgabe, 'eingaben' => $au_eingaben))) {
        header('Location: index.php?form=' . rawurlencode(substr($au_tab, 4)), true, 303);
        exit;
    }
    // Die Umleitung scheiterte, die Seite wird direkt gezeigt: dann auch hier
    // mit den eingetippten Werten (X-2).
    if ($au_eingaben !== null) {
        au_eingaben($au_eingaben);
    }
}

/* ---------------- Laden ---------------- */
$au_cfg = au_config();
$au_token = au_token('lesen');
$au_stoken = au_token('schalten');
$au_ftoken = au_formtoken($au_cfg);
$au_zg = au_zugang();
$au_anm = au_anmeldung();
$au_vorgang = au_anmeldung_vorgang();
$au_fahrzeuge = au_fahrzeuge();
$au_zustand = au_zustand();
$au_alter = au_alter();
$au_pid = au_dienst_pid();
$au_mqtt = au_mqtt_zustand();
$au_horcher = au_horcher_zustand();
$au_pyv = au_python_fassung();
$au_libv = au_bibliothek_fassung();
$au_fassungen = au_bibliothek_fassungen();
$au_host = au_host();
$au_basis = 'http://' . $au_host . '/plugins/' . $au_p['plugin'] . '/index.php';
$au_logzeilen = array_reverse(au_log_ende($au_p['log'], 400));
$au_ladungen = au_ladungen_lesen(200);

/* Welcher Tag wird im Verlauf gezeigt? */
$au_vtag = isset($_GET['tag']) && preg_match('/^[0-9]{8}\z/', (string) $_GET['tag'])
    ? (string) $_GET['tag'] : date('Ymd');

$au_rahmen = class_exists('LBWeb', false);

/** Ein verstecktes Feld-Paar, das in JEDES Formular gehoert. */
function au_formfelder($tab, $ftoken)
{
    echo '<input data-role="none" type="hidden" name="activetab" value="' . au_e($tab) . '">'
       . '<input data-role="none" type="hidden" name="formtoken" value="' . au_e($ftoken) . '">';
}

/* ---------------- Einstellungen sichern ----------------
 *
 * Ausgegeben wird die VOLLE Konfiguration - samt Aktionstoken. Ohne ihn
 * stuenden nach dem Zurueckspielen alle Felder richtig, und das Plugin
 * kaeme trotzdem nicht an die Anlage; die Datei waere wertlos. Damit
 * traegt sie ein Geheimnis, und der Hinweis am Knopf sagt das. */
if ($au_post && isset($_POST['au_sichern'])) {
    /* au_sicherung_bauen() statt au_config(): die Datei traegt seit 0.9.12
     * auch die Zugangsdaten (Hausstandard) und einen lesbaren Kopf, aber
     * NICHT das Formulargeheimnis. */
    $au_js = json_encode(au_sicherung_bauen(),
        JSON_PRETTY_PRINT | JSON_UNESCAPED_UNICODE | JSON_UNESCAPED_SLASHES);
    if ($au_js !== false) {
        while (ob_get_level() > 0) { @ob_end_clean(); }
        header('Content-Type: application/json; charset=utf-8');
        header('Content-Disposition: attachment; filename="audiconnect_einstellungen_'
               . date('Ymd_His') . '.json"');
        echo $au_js;
        exit;
    }
    $au_stoerungen[] = au_t('EINST.SICH_SCHREIBFEHLER');
}

if ($au_rahmen) {
    require_once __DIR__ . '/fassung.php';   // Fassung im Titel: gemeinsames Stueck fassung.php (21.11.2026)
    LBWeb::lbheader(plugin_kopftitel('Audi Connect', __DIR__), 'https://wiki.loxberry.de/', 'help.html');
}

?>
<style>
/* Hausstandard, wortgetreu aus VORLAGE_hausstandard.css.html uebernommen.
   Nicht neu erfinden: der Knopf-Fehler vom 30.07.2026 steckte in sieben
   Plugins gleichzeitig, weil jedes seine eigene Kopie hatte. */
.sm-wrap { max-width: 980px; margin: 0 auto; font-family: -apple-system, 'Segoe UI', Roboto, sans-serif; color: #333; }
.sm-wrap, .sm-wrap *, .sm-tabs, .sm-tabs * { text-shadow: none !important; }
.sm-wrap h2 { color: #6dac20; margin: 24px 0 10px; font-size: 1.15em; border-bottom: 2px solid #e0e0e0; padding-bottom: 6px; }
.sm-wrap h3 { color: #4f7d17; font-size: 1.0em; font-weight: 700; margin: 16px 0 2px; }
.sm-tabs { display: flex; gap: 4px; margin: 14px 0 0; border-bottom: 2px solid #6dac20; flex-wrap: wrap; }
.sm-tab { background: #eee; border: 1px solid #ccc; border-bottom: 0; border-radius: 8px 8px 0 0;
          padding: 9px 18px; font-size: 0.95em; color: #444 !important; text-decoration: none; display: inline-block; }
.sm-tab.sm-active { background: #6dac20; color: #fff !important; border-color: #6dac20; font-weight: 600; }
.sm-feld { margin: 14px 0; }
.sm-feld > label { display: block; font-weight: 600; font-size: 0.9em; color: #555; margin: 0 0 4px; }
.sm-feld .ui-input-text, .sm-feld .ui-select, .sm-feld .ui-textinput { max-width: 520px; }
.sm-feld .ui-input-text input, .sm-feld .ui-input-text textarea { font-size: 0.95em; }
.sm-hilfe { font-size: 0.85em; color: #555; margin: 4px 0 0; max-width: 640px; }
.sm-step { border: 1px solid #ddd; border-left: 4px solid #6dac20; background: #fafafa;
    border-radius: 6px; padding: 12px 14px; margin: 12px 0; font-size: 0.92em; line-height: 1.5; }
.sm-tbl { border-collapse: collapse; width: 100%; margin: 8px 0; font-size: 0.9em; }
.sm-tbl th, .sm-tbl td { border: 1px solid #ccc; padding: 5px 7px; text-align: left; vertical-align: top; }
.sm-tbl th { background: #eef3e6; font-weight: 600; }
.sm-breit { overflow-x: auto; -webkit-overflow-scrolling: touch; margin: 10px 0; }
.sm-breit .sm-tbl { margin: 0; min-width: 760px; }
.sm-mono { font-family: Consolas, "Courier New", monospace; background: #f0f0f0;
    padding: 1px 4px; border-radius: 3px; font-size: 0.94em; word-break: break-all; }
.sm-pre { background: #f4f4f4; border: 1px solid #ccc; padding: 10px; font-size: 0.85em;
    overflow: auto; margin: 8px 0; white-space: pre-wrap; }
.sm-knopfreihe { display: flex; flex-wrap: wrap; gap: 10px; margin: 10px 0 4px; align-items: stretch; }
.sm-knopfreihe form { margin: 0; display: flex; flex-wrap: wrap; gap: 10px; max-width: 100%; }
.sm-knopfreihe form > label, .sm-knopfreihe form > input { align-self: center; }
@media (max-width: 640px) {
    .sm-wrap .sm-knopfreihe .sm-btn, .sm-wrap a.sm-btn, .sm-wrap button.sm-btn { min-width: 0; max-width: 100%; box-sizing: border-box; white-space: normal; flex-shrink: 1; }
    .sm-wrap select[data-role], .sm-wrap textarea[data-role], .sm-wrap input[data-role] { max-width: 100%; box-sizing: border-box; }
    .sm-wrap label { white-space: normal; }
    .sm-wrap code, .sm-wrap .sm-mono { overflow-wrap: anywhere; }
}
.sm-wrap .sm-knopfreihe .sm-btn, .sm-wrap a.sm-btn, .sm-wrap button.sm-btn {
    flex: 0 0 auto; min-width: 250px; text-align: center; display: inline-flex;
    align-items: center; justify-content: center; line-height: 1.25;
    padding: 10px 14px !important; border-radius: 6px !important;
    color: #fff !important; text-decoration: none !important; font-size: 0.92em;
    border: 0 !important; cursor: pointer; font-weight: 600 !important;
    text-shadow: none !important; box-shadow: none !important;
    opacity: 1 !important; margin: 0 !important; width: auto !important; }
.sm-kacheln { display: flex; flex-wrap: wrap; gap: 10px; margin: 10px 0; }
.sm-kachel { border: 1px solid #ddd; border-radius: 10px; padding: 10px 14px; min-width: 130px; }
.sm-kachel b { display: block; font-size: 1.35em; color: #33691e; }
.sm-legende { display: flex; flex-wrap: wrap; gap: 14px; margin: 10px 0 2px; font-size: 0.86em; color: #555; }
.sm-legende span { display: inline-flex; align-items: center; gap: 6px; }
.sm-punkt { width: 13px; height: 13px; border-radius: 3px; display: inline-block; }
.sm-wrap .sm-btn.sm-b-lesen   { background: #6dac20 !important; }
.sm-wrap .sm-btn.sm-b-technik { background: #546e7a !important; }
.sm-wrap .sm-btn.sm-b-aktion  { background: #e0620d !important; }
.sm-wrap .sm-btn.sm-b-lesen:hover,   .sm-wrap .sm-btn.sm-b-lesen:focus   { background: #5c9219 !important; color: #fff !important; }
.sm-wrap .sm-btn.sm-b-technik:hover, .sm-wrap .sm-btn.sm-b-technik:focus { background: #435962 !important; color: #fff !important; }
.sm-wrap .sm-btn.sm-b-aktion:hover,  .sm-wrap .sm-btn.sm-b-aktion:focus  { background: #b84f0a !important; color: #fff !important; }
.sm-punkt.sm-b-lesen   { background: #6dac20; }
.sm-punkt.sm-b-technik { background: #546e7a; }
.sm-punkt.sm-b-aktion  { background: #e0620d; }
.sm-seite { display: none; padding-top: 4px; }
.sm-seite.sm-active { display: block; }
.sm-hinweis { border: 1px solid #cfe3b0; background: #f2f8ea; border-radius: 6px;
    padding: 10px 12px; margin: 12px 0; font-size: 0.9em; }
.sm-warnung { border: 1px solid #f0c9a0; background: #fdf4ec; border-radius: 6px;
    padding: 10px 12px; margin: 12px 0; font-size: 0.9em; }
.sm-fehler { border: 1px solid #ef9a9a; background: #ffebee; border-radius: 6px;
    padding: 10px 12px; margin: 12px 0; font-size: 0.9em; }
.sm-an  { color: #1a7f1a; font-weight: 700; }
.sm-aus { color: #b00000; font-weight: 700; }
.sm-leer { color: #888; font-style: italic; }
.sm-log { background: #1e1e1e; color: #d4d4d4; font-family: Consolas, "Courier New", monospace;
    font-size: 0.82em; padding: 12px; border-radius: 8px; max-height: 480px; overflow: auto;
    white-space: pre-wrap; }
/* Ein Auswahlfeld muss man als Auswahlfeld erkennen. Nachgezogen am
   05.09.2026 nach Regeln/04; Wortlaut aus VORLAGE_hausstandard.css.html.

   Am Geraet gemessen (LoxBerry 4.0.0.15, components.css): die Rahmen-CSS
   zeichnet seit der neuen Oberflaeche selbst einen Pfeil - Regel
   ".lb-content select". Darauf kann sich eine Plugin-Oberflaeche nicht
   verlassen: die Regel gibt es erst seit dieser Fassung, und die eigene
   Feldregel loescht sie, sobald sie die Kurzform "background:" benutzt.
   Dann steht ein Auswahlfeld da, das aussieht wie ein Textfeld.

   Die Raute im SVG wird als %23 geschrieben: eine rohe Raute beendet in
   einer CSS-Adresse den Wert. */
.sm-wrap select {
    appearance: none; -webkit-appearance: none; -moz-appearance: none;
    background-image: url("data:image/svg+xml;charset=UTF-8,%3Csvg xmlns='http://www.w3.org/2000/svg' width='14' height='9' viewBox='0 0 14 9'%3E%3Cpath d='M1 1l6 6 6-6' fill='none' stroke='%234f7d17' stroke-width='2'/%3E%3C/svg%3E");
    background-repeat: no-repeat; background-position: right 10px center;
    padding-right: 32px; cursor: pointer; }
.sm-tbl select { padding-right: 28px; background-position: right 7px center; }
/* X-2 (B-Nachzug 01.10.2026): ein beanstandetes Feld nach der Umleitung -
   eigene Zutat, nicht Teil der Hausvorlage. */
.sm-wrap .sm-beanstandet { border: 2px solid #c62828 !important; background: #fff5f5 !important; }

/* Welle Bild 17 (0.9.28): vier Seiten aus dem Musterprojekt in Schritt 8 - Bild, Ueberschrift, Schritte und
   Hinweise je Seite (wie Weissware 0.9.42). */
.sm-bild { margin: 12px 0; }
.sm-bild img { max-width: 100%; height: auto; border: 1px solid #ccc; border-radius: 4px; background: #fff; }
.sm-bild figcaption { font-size: .9em; color: #555; margin-top: 4px; }
.sm-wrap h4.sm-h4 { color: #4f7d17; font-size: 0.98em; font-weight: 700; margin: 22px 0 4px;
    padding-top: 10px; border-top: 1px solid #e0e0e0; }
.sm-schritte { margin: 6px 0 0 18px; padding: 0; }
.sm-schritte li { margin: 3px 0; }

</style>
<div class="sm-wrap">

<?php foreach ($au_meldungen as $au_m) { ?>
<div class="sm-hinweis"><?= $au_m ?></div>
<?php } ?>
<?php if ($au_fehler) { ?>
<div class="sm-fehler"><b><?= au_e(au_t('ALLG.BEANSTANDUNG')) ?></b>
<ul style="margin:6px 0 0 18px;padding:0;">
<?php foreach ($au_fehler as $au_f) { ?><li><?= $au_f ?></li><?php } ?>
</ul></div>
<?php } ?>
<?php if ($au_stoerungen) { ?>
<div class="sm-fehler"><b><?= au_e(au_t('ALLG.VORGANG_FEHLER')) ?></b>
<ul style="margin:6px 0 0 18px;padding:0;">
<?php foreach ($au_stoerungen as $au_stoer) { ?><li><?= $au_stoer ?></li><?php } ?>
</ul></div>
<?php } ?>
<?php foreach ($au_hinweise as $au_hinw) { ?>
<div class="sm-warnung"><?= $au_hinw ?></div>
<?php } ?>

<?php if (!empty($au_cfg['probe_ein'])) { ?>
<div class="sm-warnung"><b><?= au_e(au_t('EINST.L_PROBE_EIN')) ?></b> <?= au_t('EINST.PROBE_LAEUFT') ?></div>
<?php } ?>

<!-- ================= Statuskacheln ================= -->
<div class="sm-kacheln">
  <div class="sm-kachel"><?= au_e(au_t('ALLG.DIENST')) ?>
    <b class="<?= $au_pid ? 'sm-an' : 'sm-aus' ?>"><?= $au_pid ? au_e(au_t('ALLG.LAEUFT')) : au_e(au_t('ALLG.GESTOPPT')) ?></b>
    <span class="sm-hilfe"><?= $au_pid ? 'PID ' . (int) $au_pid : au_e(au_t('ALLG.KEINE_PID')) ?></span>
  </div>
  <div class="sm-kachel"><?= au_e(au_t('ALLG.LETZTER_ABRUF')) ?>
    <b><?= $au_alter < 0 ? '&ndash;' : (int) $au_alter . ' s' ?></b>
    <span class="sm-hilfe"><?= $au_alter < 0 ? au_e(au_t('ALLG.NIE')) : au_e(date('d.m.Y H:i:s', time() - $au_alter)) ?></span>
  </div>
  <div class="sm-kachel"><?= au_e(au_t('ALLG.FAHRZEUGE')) ?>
    <b><?= count($au_fahrzeuge) ?></b>
    <span class="sm-hilfe"><?= $au_libv !== '' ? au_e($au_libv) : au_e(au_t('ALLG.LIB_FEHLT')) ?></span>
  </div>
  <!-- Der grosse Wert ist die MQTT-Veroeffentlichung DIESES Plugins (mqtt_ein),
       der Autostart des Gateways steht klein darunter. Bis 0.9.19 stand hier
       der Autostart des Gateways; "MQTT ein" las sich, als sende das Plugin,
       auch wenn es gar nicht veroeffentlichte.
       Vorbild ZendureSolarFlow 0.9.21 und BatterieBMS 0.9.22. Ohne
       MQTT-Abschnitt in general.json heisst der Autostart "nicht feststellbar"
       statt "aus". -->
  <div class="sm-kachel">MQTT
    <b class="<?= !empty($au_cfg['mqtt_ein']) ? 'sm-an' : 'sm-aus' ?>"><?= !empty($au_cfg['mqtt_ein']) ? au_e(au_t('ALLG.EIN')) : au_e(au_t('ALLG.AUS')) ?></b>
    <span class="sm-hilfe"><?= au_e(sprintf(au_t('ALLG.KACHEL_MQTT_HILFE'),
        !$au_mqtt['gefunden'] ? au_t('ALLG.NICHT_FESTSTELLBAR')
        : ($au_mqtt['autostart'] ? au_t('ALLG.EIN') : au_t('ALLG.AUS')),
        (!$au_mqtt['gefunden'] || (int) $au_mqtt['fassung'] <= 0) ? au_t('ALLG.NICHT_FESTSTELLBAR')
        : 'V' . (int) $au_mqtt['fassung'])) ?></span>
  </div>
  <div class="sm-kachel"><?= au_e(au_t('ALLG.BEFEHLE_STUNDE')) ?>
    <b><?= (int) (isset($au_zustand['befehle_stunde']) ? $au_zustand['befehle_stunde'] : 0) ?></b>
    <span class="sm-hilfe"><?= (int) $au_cfg['befehle_stunde'] === 0
        ? au_e(au_t('TEST.A_OHNE_GRENZE'))
        : au_e(sprintf(au_t('ALLG.VON_N'), (int) $au_cfg['befehle_stunde'])) ?></span>
  </div>
</div>

<?php if (!empty($au_zustand['fehler'])) { ?>
<div class="sm-warnung"><b><?= au_e(au_t('ALLG.LETZTE_STOERUNG')) ?></b> <?= au_e($au_zustand['fehler']) ?>
<?php if (isset($au_zustand['fehler_code'])) { ?>
<span class="sm-hilfe">(<?= au_e(au_t('ALLG.FEHLERKLASSE')) ?> <?= (int) $au_zustand['fehler_code'] ?>)</span>
<?php } ?>
</div>
<?php } ?>

<?php foreach ($au_fahrzeuge as $au_nr => $au_fz) { ?>
<div class="sm-hinweis">
<b><?= au_e(!empty($au_fz['modell']) ? $au_fz['modell'] : au_t('ALLG.OHNE_NAMEN')) ?></b>
(<?= au_e(au_t('ALLG.FAHRZEUG')) ?> <?= au_e($au_nr) ?>)
&middot; <?= au_e(au_t('ALLG.SOC')) ?> <b><?= !isset($au_fz['soc']) || $au_fz['soc'] === null ? '&ndash;' : au_e($au_fz['soc']) . ' %' ?></b>
&middot; <?= au_e(au_t('ALLG.REICHWEITE')) ?> <?= !isset($au_fz['reichweite_km']) || $au_fz['reichweite_km'] === null ? '&ndash;' : au_e($au_fz['reichweite_km']) . ' km' ?>&#32;
&middot; <?= au_e(au_t('ALLG.KM')) ?> <?= !isset($au_fz['kilometerstand']) || $au_fz['kilometerstand'] === null ? '&ndash;' : au_e($au_fz['kilometerstand']) . ' km' ?>&#32;
&middot; <?= au_e(au_t('ALLG.VERRIEGELT')) ?>
<?php if (!isset($au_fz['verriegelt']) || $au_fz['verriegelt'] === null) { ?>&ndash;<?php
      } elseif ($au_fz['verriegelt']) { ?><span class="sm-an"><?= au_e(au_t('ALLG.JA')) ?></span><?php
      } else { ?><span class="sm-aus"><?= au_e(au_t('ALLG.NEIN')) ?></span><?php } ?>
<?php if (!empty($au_fz['tueren_namen'])) { ?>
&middot; <?= au_e(au_t('ALLG.OFFEN')) ?> <span class="sm-mono"><?= au_e($au_fz['tueren_namen']) ?></span>
<?php } ?>
<?php if (isset($au_fz['zuhause']) && $au_fz['zuhause'] !== null) { ?>
&middot; <?= $au_fz['zuhause'] ? au_e(au_t('ALLG.ZUHAUSE_JA')) : au_e(au_t('ALLG.ZUHAUSE_NEIN')) ?>
<?php if (isset($au_fz['entfernung_m']) && $au_fz['entfernung_m'] !== null) { ?>
(<?= (int) $au_fz['entfernung_m'] ?> m)
<?php } } ?>
<div style="margin-top:8px;"><?= au_soc_svg(au_verlauf_lesen((int) $au_nr, $au_vtag), $au_vtag) ?></div>
<div class="sm-hilfe"><?= au_e(au_t('ALLG.VERLAUF_HINWEIS')) ?>
<?php $au_tage = au_verlauf_tage((int) $au_nr); if (count($au_tage) > 1) { ?>
<br><?= au_e(au_t('ALLG.TAG_WAEHLEN')) ?>
<?php foreach (array_slice($au_tage, 0, 14) as $au_t1) { ?>
<a href="index.php?form=settings&amp;tag=<?= au_e($au_t1) ?>"<?= $au_t1 === $au_vtag ? ' style="font-weight:700;"' : '' ?>><?= au_e(substr($au_t1, 6, 2) . '.' . substr($au_t1, 4, 2) . '.') ?></a>
<?php } } ?>
</div>
<?php if (!empty($au_fz['ausfaelle']) && is_array($au_fz['ausfaelle'])) { ?>
<div class="sm-hilfe"><b><?= au_e(au_t('ALLG.AUSFAELLE')) ?></b>
<?php foreach ($au_fz['ausfaelle'] as $au_ep => $au_gr) { ?>
<br><span class="sm-mono"><?= au_e($au_ep) ?></span>: <?= au_e($au_gr) ?>
<?php } ?>
</div>
<?php } ?>
</div>
<?php } ?>

<!-- Reiterleiste: echte Links, JavaScript faengt den Klick ab. So bleibt jeder
     Reiter verlinkbar, Eingaben in anderen Reitern gehen nicht verloren, und
     faellt das Skript aus, ist die Seite weiterhin bedienbar.

     WELCHER REITER OFFEN IST, ENTSCHEIDET DER SERVER. Die Klasse sm-active
     steht deshalb AUCH hier und an jedem Bereich - bis 0.9.7 tat sie das
     nicht, und weil .sm-seite auf display:none steht, war die Seite ohne
     JavaScript vollstaendig leer. Nur die Reiterleiste war zu sehen. -->
<div class="sm-tabs">
	<a class="sm-tab<?= $au_tab === 'tab-settings' ? ' sm-active' : '' ?>" data-ziel="tab-settings" href="index.php?form=settings"><?= au_e(au_t('REITER.EINSTELLUNGEN')) ?></a>
	<a class="sm-tab<?= $au_tab === 'tab-schaubild' ? ' sm-active' : '' ?>" data-ziel="tab-schaubild" href="index.php?form=schaubild"><?= au_e(au_t('SCHAUBILD.REITER')) ?></a>
	<a class="sm-tab<?= $au_tab === 'tab-mqtt' ? ' sm-active' : '' ?>" data-ziel="tab-mqtt" href="index.php?form=mqtt">MQTT</a>
	<a class="sm-tab<?= $au_tab === 'tab-loxone' ? ' sm-active' : '' ?>" data-ziel="tab-loxone" href="index.php?form=loxone"><?= au_e(au_t('REITER.LOXONE')) ?></a>
	<a class="sm-tab<?= $au_tab === 'tab-ladungen' ? ' sm-active' : '' ?>" data-ziel="tab-ladungen" href="index.php?form=ladungen"><?= au_e(au_t('REITER.LADUNGEN')) ?></a>
	<a class="sm-tab<?= $au_tab === 'tab-test' ? ' sm-active' : '' ?>" data-ziel="tab-test" href="index.php?form=test"><?= au_e(au_t('REITER.TEST')) ?></a>
	<a class="sm-tab<?= $au_tab === 'tab-log' ? ' sm-active' : '' ?>" data-ziel="tab-log" href="index.php?form=log"><?= au_e(au_t('REITER.LOG')) ?></a>
</div>

<!-- ================= Reiter: Einstellungen ================= -->
<div class="sm-seite<?= $au_tab === 'tab-settings' ? ' sm-active' : '' ?>" id="tab-settings">
<div class="sm-hinweis"><?= au_t('EINST.WAS_IST_DAS') ?></div>

<!-- U10: EINE Legende oben im Reiter, mit genau den Farben seiner Knoepfe. -->
<div class="sm-legende">
<span><i class="sm-punkt sm-b-lesen"></i> <?= au_t('LEGENDE.LESEN') ?></span>
<span><i class="sm-punkt sm-b-aktion"></i> <?= au_t('LEGENDE.AKTION') ?></span>
</div>

<?php if ($au_pyv !== '' && version_compare($au_pyv, '3.9.0', '<')) { ?>
<div class="sm-fehler"><?= au_t('EINST.PYTHON_ZU_ALT') ?></div>
<?php } ?>

<h2><?= au_e(au_t('EINST.H_ANMELDUNG')) ?></h2>
<?php if ($au_anm['da'] && !$au_anm['abgelehnt']) { ?>
<div class="sm-hinweis"><?= sprintf(au_t('EINST.ANM_DA'), date('d.m.Y H:i', $au_anm['seit'])) ?></div>
<?php } elseif ($au_anm['da']) { ?>
<div class="sm-fehler"><?= sprintf(au_t('EINST.ANM_ABGELEHNT'), date('d.m.Y H:i', $au_anm['abgelehnt'])) ?></div>
<?php } elseif ($au_zg['email'] !== '' && $au_zg['laenge'] > 0) { ?>
<div class="sm-fehler"><?= au_t('EINST.ANM_FEHLT_ALT') ?></div>
<?php } else { ?>
<div class="sm-warnung"><?= au_t('EINST.ANM_FEHLT') ?></div>
<?php } ?>
<div class="sm-step"><?= au_t('EINST.ANM_SCHRITTE') ?></div>
<div class="sm-knopfreihe">
  <form action="index.php" method="post">
    <?php au_formfelder('tab-settings', $au_ftoken); ?>
    <button data-role="none" class="sm-btn sm-b-aktion" type="submit" name="anmeldung_beginnen" value="1"><?= au_e(au_t('EINST.K_ANM_BEGINNEN')) ?></button>
  </form>
<?php if ($au_vorgang !== null) { ?>
  <a data-role="none" class="sm-btn sm-b-lesen" href="<?= au_e($au_vorgang[0]) ?>" target="_blank" rel="noopener noreferrer"><?= au_e(au_t('EINST.K_ANM_LINK')) ?></a>
<?php } ?>
</div>
<?php if ($au_vorgang !== null) { ?>
<form action="index.php" method="post" autocomplete="off">
  <?php au_formfelder('tab-settings', $au_ftoken); ?>
  <div class="sm-feld">
    <label for="anmelde_adresse"><?= au_e(au_t('EINST.L_ANM_ADRESSE')) ?></label>
    <input data-role="none" type="text" id="anmelde_adresse" name="anmelde_adresse" value="" autocomplete="off" spellcheck="false" placeholder="http://localhost:8080/myaudi-callback?code=...&amp;state=...">
    <div class="sm-hilfe"><?= sprintf(au_t('EINST.H_ANM_ADRESSE'), max(1, (int) ceil($au_vorgang[1] / 60))) ?></div>
  </div>
  <div class="sm-knopfreihe">
    <button data-role="none" class="sm-btn sm-b-aktion" type="submit" name="anmeldung_abschliessen" value="1"><?= au_e(au_t('EINST.K_ANM_ABSCHLIESSEN')) ?></button>
  </div>
</form>
<?php } ?>

<h2><?= au_e(au_t('EINST.H_DIENST')) ?></h2>
<p class="sm-hilfe"><?= au_t('EINST.DIENST_ERKLAERUNG') ?></p>
<div class="sm-knopfreihe">
  <form action="index.php" method="post">
    <?php au_formfelder('tab-settings', $au_ftoken); ?>
    <button data-role="none" class="sm-btn sm-b-lesen" type="submit" name="dienst" value="start"><?= au_e(au_t('EINST.K_START')) ?></button>
  </form>
  <form action="index.php" method="post">
    <?php au_formfelder('tab-settings', $au_ftoken); ?>
    <button data-role="none" class="sm-btn sm-b-aktion" type="submit" name="dienst" value="restart"><?= au_e(au_t('EINST.K_NEUSTART')) ?></button>
  </form>
  <form action="index.php" method="post">
    <?php au_formfelder('tab-settings', $au_ftoken); ?>
    <button data-role="none" class="sm-btn sm-b-aktion" type="submit" name="dienst" value="stop"><?= au_e(au_t('EINST.K_STOPP')) ?></button>
  </form>
  <form action="index.php" method="post">
    <?php au_formfelder('tab-settings', $au_ftoken); ?>
    <button data-role="none" class="sm-btn sm-b-aktion" type="submit" name="sitzung_verwerfen" value="1"><?= au_e(au_t('EINST.K_SITZUNG')) ?></button>
  </form>
</div>

<form action="index.php" method="post" autocomplete="off">
<input data-role="none" type="hidden" name="speichern" value="1">
<?php au_formfelder('tab-settings', $au_ftoken); ?>

<h2><?= au_e(au_t('EINST.H_KONTO')) ?></h2>
<div class="sm-hinweis"><?= au_t('EINST.KONTO_ERKLAERUNG') ?></div>
<div class="sm-feld">
  <label for="email"><?= au_e(au_t('EINST.L_EMAIL')) ?></label>
  <input data-role="none" type="text" id="email" name="email" value="<?= au_e(au_ein_w('email', $au_zg['email'])) ?>"<?= au_ein_m('email') ?> placeholder="name@example.com">
  <div class="sm-hilfe"><?= au_t('EINST.H_EMAIL') ?></div>
</div>
<div class="sm-feld">
  <label for="passwort"><?= au_e(au_t('EINST.L_PASSWORT')) ?></label>
  <input data-role="none" type="password" id="passwort" name="passwort" value=""<?= au_ein_m('passwort') ?> placeholder="<?= $au_zg['laenge'] > 0 ? au_e(sprintf(au_t('EINST.PW_GESETZT'), $au_zg['laenge'])) : au_e(au_t('EINST.PW_LEER')) ?>">
  <div class="sm-hilfe"><?= au_t('EINST.H_PASSWORT') ?></div>
</div>
<div class="sm-feld">
  <label for="spin"><?= au_e(au_t('EINST.L_SPIN')) ?></label>
  <input data-role="none" type="password" id="spin" name="spin" value=""<?= au_ein_m('spin') ?> maxlength="4" placeholder="<?= $au_zg['spin_laenge'] > 0 ? au_e(au_t('EINST.SPIN_GESETZT')) : au_e(au_t('EINST.SPIN_LEER')) ?>">
  <div class="sm-hilfe"><?= au_t('EINST.H_SPIN') ?></div>
</div>
<div class="sm-hinweis"><?= au_t('EINST.SITZUNG_ERKLAERUNG') ?></div>

<h2><?= au_e(au_t('EINST.H_TAKT')) ?></h2>
<div class="sm-warnung"><?= au_t('EINST.TAKT_WARNUNG') ?></div>
<div class="sm-feld">
  <label for="intervall"><?= au_e(au_t('EINST.L_INTERVALL')) ?></label>
  <input data-role="none" type="number" id="intervall" name="intervall" value="<?= au_e(au_ein_w('intervall', (int) $au_cfg['intervall'])) ?>"<?= au_ein_m('intervall') ?> min="180" max="3600">
  <div class="sm-hilfe"><?= au_t('EINST.H_INTERVALL') ?></div>
</div>
<div class="sm-feld">
  <label for="takt_wartung"><?= au_e(au_t('EINST.L_TAKT_WARTUNG')) ?></label>
  <input data-role="none" type="number" id="takt_wartung" name="takt_wartung" value="<?= au_e(au_ein_w('takt_wartung', (int) $au_cfg['takt_wartung'])) ?>"<?= au_ein_m('takt_wartung') ?> min="1" max="240">
  <div class="sm-hilfe"><?= au_t('EINST.H_TAKT_WARTUNG') ?></div>
</div>
<div class="sm-feld">
  <label for="verlauf_tage"><?= au_e(au_t('EINST.L_VERLAUF_TAGE')) ?></label>
  <input data-role="none" type="number" id="verlauf_tage" name="verlauf_tage" value="<?= au_e(au_ein_w('verlauf_tage', (int) $au_cfg['verlauf_tage'])) ?>"<?= au_ein_m('verlauf_tage') ?> min="1" max="90">
  <div class="sm-hilfe"><?= au_t('EINST.H_VERLAUF_TAGE') ?></div>
</div>

<h2><?= au_e(au_t('EINST.H_STEUERUNG')) ?></h2>
<div class="sm-warnung"><?= au_t('EINST.STEUERUNG_ERKLAERUNG') ?></div>
<div class="sm-feld">
  <label style="display:inline-flex;align-items:center;gap:8px;">
    <input data-role="none" type="checkbox" name="steuerung_ein" value="1" <?= au_ein_h('steuerung_ein', !empty($au_cfg['steuerung_ein'])) ? 'checked' : '' ?>>
    <?= au_e(au_t('EINST.L_STEUERUNG_EIN')) ?>
  </label>
</div>
<div class="sm-fehler"><?= au_t('EINST.GEFAHR_ERKLAERUNG') ?></div>
<div class="sm-feld">
  <label style="display:inline-flex;align-items:center;gap:8px;">
    <input data-role="none" type="checkbox" name="gefahr_ein" value="1" <?= au_ein_h('gefahr_ein', !empty($au_cfg['gefahr_ein'])) ? 'checked' : '' ?>>
    <?= au_e(au_t('EINST.L_GEFAHR_EIN')) ?>
  </label>
  <div class="sm-hilfe"><?= au_t('EINST.H_GEFAHR_EIN') ?></div>
</div>
<div class="sm-feld">
  <label style="display:inline-flex;align-items:center;gap:8px;">
    <input data-role="none" type="checkbox" name="probe_ein" value="1" <?= au_ein_h('probe_ein', !empty($au_cfg['probe_ein'])) ? 'checked' : '' ?>>
    <?= au_e(au_t('EINST.L_PROBE_EIN')) ?>
  </label>
  <div class="sm-hilfe"><?= au_t('EINST.H_PROBE_EIN') ?></div>
</div>
<div class="sm-feld">
  <label for="temp_min"><?= au_e(au_t('EINST.L_TEMP_MIN')) ?></label>
  <input data-role="none" type="number" id="temp_min" name="temp_min" value="<?= au_e(au_ein_w('temp_min', (int) $au_cfg['temp_min'])) ?>"<?= au_ein_m('temp_min') ?> min="10" max="30">
</div>
<div class="sm-feld">
  <label for="temp_max"><?= au_e(au_t('EINST.L_TEMP_MAX')) ?></label>
  <input data-role="none" type="number" id="temp_max" name="temp_max" value="<?= au_e(au_ein_w('temp_max', (int) $au_cfg['temp_max'])) ?>"<?= au_ein_m('temp_max') ?> min="10" max="30">
  <div class="sm-hilfe"><?= au_t('EINST.H_TEMP') ?></div>
</div>
<div class="sm-feld">
  <label for="wartezeit"><?= au_e(au_t('EINST.L_WARTEZEIT')) ?></label>
  <input data-role="none" type="number" id="wartezeit" name="wartezeit" value="<?= au_e(au_ein_w('wartezeit', (int) $au_cfg['wartezeit'])) ?>"<?= au_ein_m('wartezeit') ?> min="0" max="30">
  <div class="sm-hilfe"><?= au_t('EINST.H_WARTEZEIT') ?></div>
</div>

<h2><?= au_e(au_t('EINST.H_DROSSEL')) ?></h2>
<div class="sm-warnung"><?= au_t('EINST.DROSSEL_ERKLAERUNG') ?></div>
<div class="sm-feld">
  <label for="abruf_abstand"><?= au_e(au_t('EINST.L_ABRUF_ABSTAND')) ?></label>
  <input data-role="none" type="number" id="abruf_abstand" name="abruf_abstand" value="<?= au_e(au_ein_w('abruf_abstand', (int) $au_cfg['abruf_abstand'])) ?>"<?= au_ein_m('abruf_abstand') ?> min="0" max="3600">
  <div class="sm-hilfe"><?= au_t('EINST.H_ABRUF_ABSTAND') ?></div>
</div>
<div class="sm-feld">
  <label for="befehle_stunde"><?= au_e(au_t('EINST.L_BEFEHLE_STUNDE')) ?></label>
  <input data-role="none" type="number" id="befehle_stunde" name="befehle_stunde" value="<?= au_e(au_ein_w('befehle_stunde', (int) $au_cfg['befehle_stunde'])) ?>"<?= au_ein_m('befehle_stunde') ?> min="0" max="500">
  <div class="sm-hilfe"><?= au_t('EINST.H_BEFEHLE_STUNDE') ?></div>
</div>
<div class="sm-feld">
  <label for="strom_abstand"><?= au_e(au_t('EINST.L_STROM_ABSTAND')) ?></label>
  <input data-role="none" type="number" id="strom_abstand" name="strom_abstand" value="<?= au_e(au_ein_w('strom_abstand', (int) $au_cfg['strom_abstand'])) ?>"<?= au_ein_m('strom_abstand') ?> min="0" max="3600">
  <div class="sm-hilfe"><?= au_t('EINST.H_STROM_ABSTAND') ?></div>
</div>

<h2><?= au_e(au_t('EINST.H_DATENSCHUTZ')) ?></h2>
<div class="sm-feld">
  <label style="display:inline-flex;align-items:center;gap:8px;">
    <input data-role="none" type="checkbox" name="gps_ein" value="1" <?= au_ein_h('gps_ein', !empty($au_cfg['gps_ein'])) ? 'checked' : '' ?>>
    <?= au_e(au_t('EINST.L_GPS_EIN')) ?>
  </label>
  <div class="sm-hilfe"><?= au_t('EINST.H_GPS_EIN') ?></div>
</div>
<div class="sm-feld">
  <label style="display:inline-flex;align-items:center;gap:8px;">
    <input data-role="none" type="checkbox" name="nur_miniserver" value="1" <?= au_ein_h('nur_miniserver', !empty($au_cfg['nur_miniserver'])) ? 'checked' : '' ?>>
    <?= au_e(au_t('EINST.L_NUR_MINISERVER')) ?>
  </label>
  <div class="sm-hilfe"><?= au_t('EINST.H_NUR_MINISERVER') ?>
  <?php $au_ms = au_miniserver_adressen(); if ($au_ms) { ?>
  <br><span class="sm-mono"><?= au_e(implode(', ', $au_ms)) ?></span>
  <?php } else { ?>
  <br><span class="sm-leer"><?= au_e(au_t('EINST.KEIN_MINISERVER')) ?></span>
  <?php } ?>
  </div>
</div>
<div class="sm-feld">
  <label style="display:inline-flex;align-items:center;gap:8px;">
    <input data-role="none" type="checkbox" name="melden_ein" value="1" <?= au_ein_h('melden_ein', !empty($au_cfg['melden_ein'])) ? 'checked' : '' ?>>
    <?= au_e(au_t('EINST.L_MELDEN_EIN')) ?>
  </label>
  <div class="sm-hilfe"><?= au_t('EINST.H_MELDEN_EIN') ?></div>
</div>

<h2><?= au_e(au_t('EINST.H_ANSAGE')) ?></h2>
<div class="sm-hinweis"><?= au_t('EINST.ANSAGE_ERKLAERUNG') ?></div>
<?= ansage_formular_html(au_tts(), array(
    'w' => function ($n, $g) { return au_ein_w($n, $g); },
    'm' => function ($n) { return au_ein_m(au_ziele_x2_name($n)); },     // 0.9.30: name[N] -> name.N
    'c' => function ($n, $g) { return au_ein_h($n, $g); },
    'modi' => au_ansage_modi(),
/* Welle Mehrfach-Ziele (Sprachmodul 1.2.1): Tabelle der weiteren Ausgabeziele; nach einer Beanstandung traegt sie das Eingetippte. */
'ziele' => au_mit_zielen(),
'ziele_post' => au_eingabe_aktiv('tts_ziel_art.2') ? au_ziele_x2_post(au_eingaben()['werte']) : null), au_ansage_k()); ?>
<?= ansage_regeln_html(au_ansage_regeln($au_cfg), array(), array(), array(
    'w' => function ($n, $g) { return au_ein_w($n, $g); },
    'm' => function ($n) { return au_ein_m(au_ziele_x2_name($n)); },
    'c' => function ($n, $g) { return au_ein_h($n, $g); },
    'token_vor_ort' => true), au_ansage_k()) ?>
<h3><?= au_e(au_t('EINST.H_ANSAGE_ANLAESSE')) ?></h3>
<?php foreach (au_ansage_anlaesse() as $au_a) { ?>
<div class="sm-feld">
  <label style="display:inline-flex;align-items:center;gap:8px;">
    <input data-role="none" type="checkbox" name="<?= au_e($au_a[0]) ?>" value="1" <?= au_ein_h($au_a[0], !empty($au_cfg[$au_a[0]])) ? 'checked' : '' ?><?= au_ein_m($au_a[0]) ?>>
    <?= au_e(au_t($au_a[1])) ?>
  </label>
</div>
<?php } ?>
<div class="sm-hilfe"><?= au_t('EINST.H_ANSAGE_ANLAESSE_HILFE') ?></div>

<div class="sm-knopfreihe">
  <button data-role="none" class="sm-btn sm-b-aktion" type="submit"><?= au_e(au_t('ALLG.SPEICHERN')) ?></button>
</div>
</form>

<div class="sm-knopfreihe">
  <form action="index.php" method="post">
    <?php au_formfelder('tab-settings', $au_ftoken); ?>
    <label style="display:inline-flex;align-items:center;gap:8px;margin-right:10px;">
      <input data-role="none" type="checkbox" name="zugang_loeschen_ja" value="1">
      <?= au_e(au_t('EINST.L_ZUGANG_LOESCHEN_JA')) ?>
    </label>
    <button data-role="none" class="sm-btn sm-b-aktion" type="submit" name="zugang_loeschen" value="1"><?= au_e(au_t('EINST.K_ZUGANG_LOESCHEN')) ?></button>
  </form>
</div>
<p class="sm-hilfe"><?= au_t('EINST.H_ZUGANG_LOESCHEN') ?></p>

<!-- ---------------- Automatik: eigenes Formular, eigener Handler ---------------- -->
<form action="index.php" method="post">
<input data-role="none" type="hidden" name="save_automatik" value="1">
<?php au_formfelder('tab-settings', $au_ftoken); ?>

<h2><?= au_e(au_t('EINST.H_GERECHNET')) ?></h2>
<p class="sm-hilfe"><?= au_t('EINST.GERECHNET_ERKLAERUNG') ?></p>
<div class="sm-feld">
  <label for="kapazitaet"><?= au_e(au_t('EINST.L_KAPAZITAET')) ?></label>
  <input data-role="none" type="number" id="kapazitaet" name="kapazitaet" value="<?= au_e(au_ein_w('kapazitaet', (int) $au_cfg['kapazitaet'])) ?>"<?= au_ein_m('kapazitaet') ?> min="0" max="500">
  <div class="sm-hilfe"><?= au_t('EINST.H_KAPAZITAET') ?></div>
</div>
<div class="sm-feld">
  <label for="heim_breite"><?= au_e(au_t('EINST.L_HEIM_BREITE')) ?></label>
  <input data-role="none" type="text" id="heim_breite" name="heim_breite" value="<?= au_e(au_ein_w('heim_breite', $au_cfg['heim_breite'])) ?>"<?= au_ein_m('heim_breite') ?> placeholder="51.318">
  <div class="sm-hilfe"><a href="<?= au_e('https://mapatlas.eu/' . (au_sprache() === 'de' ? 'de' : 'en') . '/tools/coordinates') ?>" target="_blank" rel="noopener"><?= au_e(au_t('EINST.KARTE')) ?></a>. <?= au_e(au_t('EINST.KARTE_ZUSAMMEN')) ?></div>
</div>
<div class="sm-feld">
  <label for="heim_laenge"><?= au_e(au_t('EINST.L_HEIM_LAENGE')) ?></label>
  <input data-role="none" type="text" id="heim_laenge" name="heim_laenge" value="<?= au_e(au_ein_w('heim_laenge', $au_cfg['heim_laenge'])) ?>"<?= au_ein_m('heim_laenge') ?> placeholder="9.490">
</div>
<div class="sm-feld">
  <label for="heim_radius"><?= au_e(au_t('EINST.L_HEIM_RADIUS')) ?></label>
  <input data-role="none" type="number" id="heim_radius" name="heim_radius" value="<?= au_e(au_ein_w('heim_radius', (int) $au_cfg['heim_radius'])) ?>"<?= au_ein_m('heim_radius') ?> min="20" max="5000">
  <div class="sm-hilfe"><?= au_t('EINST.H_HEIM') ?></div>
</div>

<h2><?= au_e(au_t('EINST.H_ABFAHRT')) ?></h2>
<div class="sm-warnung"><?= au_t('EINST.ABFAHRT_ERKLAERUNG') ?></div>
<div class="sm-feld">
  <label style="display:inline-flex;align-items:center;gap:8px;">
    <input data-role="none" type="checkbox" name="abfahrt_ein" value="1" <?= au_ein_h('abfahrt_ein', !empty($au_cfg['abfahrt_ein'])) ? 'checked' : '' ?>>
    <?= au_e(au_t('EINST.L_ABFAHRT_EIN')) ?>
  </label>
</div>
<div class="sm-feld">
  <label for="abfahrt_praefix"><?= au_e(au_t('EINST.L_ABFAHRT_PRAEFIX')) ?></label>
  <input data-role="none" type="text" id="abfahrt_praefix" name="abfahrt_praefix" value="<?= au_e(au_ein_w('abfahrt_praefix', $au_cfg['abfahrt_praefix'])) ?>"<?= au_ein_m('abfahrt_praefix') ?> placeholder="abfahrt">
  <div class="sm-hilfe"><?= au_t('EINST.H_ABFAHRT_PRAEFIX') ?></div>
</div>
<div class="sm-feld">
  <label for="abfahrt_vorlauf"><?= au_e(au_t('EINST.L_ABFAHRT_VORLAUF')) ?></label>
  <input data-role="none" type="number" id="abfahrt_vorlauf" name="abfahrt_vorlauf" value="<?= au_e(au_ein_w('abfahrt_vorlauf', (int) $au_cfg['abfahrt_vorlauf'])) ?>"<?= au_ein_m('abfahrt_vorlauf') ?> min="1" max="120">
  <div class="sm-hilfe"><?= au_t('EINST.H_ABFAHRT_VORLAUF') ?></div>
</div>
<div class="sm-feld">
  <label for="abfahrt_temp"><?= au_e(au_t('EINST.L_ABFAHRT_TEMP')) ?></label>
  <input data-role="none" type="number" id="abfahrt_temp" name="abfahrt_temp" value="<?= au_e(au_ein_w('abfahrt_temp', (int) $au_cfg['abfahrt_temp'])) ?>"<?= au_ein_m('abfahrt_temp') ?> min="10" max="30">
</div>
<div class="sm-feld">
  <label for="abfahrt_fahrzeug"><?= au_e(au_t('EINST.L_ABFAHRT_FAHRZEUG')) ?></label>
  <input data-role="none" type="number" id="abfahrt_fahrzeug" name="abfahrt_fahrzeug" value="<?= au_e(au_ein_w('abfahrt_fahrzeug', (int) $au_cfg['abfahrt_fahrzeug'])) ?>"<?= au_ein_m('abfahrt_fahrzeug') ?> min="1" max="99">
  <div class="sm-hilfe"><?= au_t('EINST.H_ABFAHRT_FAHRZEUG') ?></div>
</div>
<div class="sm-feld">
  <label for="abfahrt_alter"><?= au_e(au_t('EINST.L_ABFAHRT_ALTER')) ?></label>
  <input data-role="none" type="number" id="abfahrt_alter" name="abfahrt_alter" value="<?= au_e(au_ein_w('abfahrt_alter', (int) $au_cfg['abfahrt_alter'])) ?>"<?= au_ein_m('abfahrt_alter') ?> min="60" max="3600">
  <div class="sm-hilfe"><?= au_t('EINST.H_ABFAHRT_ALTER') ?></div>
</div>
<h3><?= au_e(au_t('EINST.H_HAUS_ABFAHRT')) ?></h3>
<div class="sm-hinweis"><?= au_t('EINST.HAUS_ABFAHRT_ERKLAERUNG') ?></div>
<div class="sm-feld">
  <label style="display:inline-flex;align-items:center;gap:8px;">
    <input data-role="none" type="checkbox" name="haus_abfahrt_ein" value="1" <?= au_ein_h('haus_abfahrt_ein', !empty($au_cfg['haus_abfahrt_ein'])) ? 'checked' : '' ?>>
    <?= au_e(au_t('EINST.L_HAUS_ABFAHRT_EIN')) ?>
  </label>
  <div class="sm-hilfe"><?= au_t('EINST.H_HAUS_ABFAHRT_EIN') ?></div>
</div>
<div class="sm-feld">
  <label style="display:inline-flex;align-items:center;gap:8px;">
    <input data-role="none" type="checkbox" name="vorklima_anwesend_ein" value="1" <?= au_ein_h('vorklima_anwesend_ein', !empty($au_cfg['vorklima_anwesend_ein'])) ? 'checked' : '' ?>>
    <?= au_e(au_t('EINST.L_VORKLIMA_ANWESEND_EIN')) ?>
  </label>
  <div class="sm-hilfe"><?= au_t('EINST.H_VORKLIMA_ANWESEND_EIN') ?></div>
</div>
<div class="sm-feld">
  <label style="display:inline-flex;align-items:center;gap:8px;">
    <input data-role="none" type="checkbox" name="vorklima_wetter_ein" value="1" <?= au_ein_h('vorklima_wetter_ein', !empty($au_cfg['vorklima_wetter_ein'])) ? 'checked' : '' ?>>
    <?= au_e(au_t('EINST.L_VORKLIMA_WETTER_EIN')) ?>
  </label>
  <div class="sm-hilfe"><?= au_t('EINST.H_VORKLIMA_WETTER_EIN') ?></div>
</div>
<div class="sm-feld">
  <label for="vorklima_kalt_unter"><?= au_e(au_t('EINST.L_VORKLIMA_KALT_UNTER')) ?></label>
  <input data-role="none" type="number" id="vorklima_kalt_unter" name="vorklima_kalt_unter" value="<?= au_e(au_ein_w('vorklima_kalt_unter', (int) $au_cfg['vorklima_kalt_unter'])) ?>"<?= au_ein_m('vorklima_kalt_unter') ?> min="-30" max="45">
</div>
<div class="sm-feld">
  <label for="vorklima_heiss_ueber"><?= au_e(au_t('EINST.L_VORKLIMA_HEISS_UEBER')) ?></label>
  <input data-role="none" type="number" id="vorklima_heiss_ueber" name="vorklima_heiss_ueber" value="<?= au_e(au_ein_w('vorklima_heiss_ueber', (int) $au_cfg['vorklima_heiss_ueber'])) ?>"<?= au_ein_m('vorklima_heiss_ueber') ?> min="-30" max="45">
</div>
<div class="sm-feld">
  <label for="vorklima_min_soc"><?= au_e(au_t('EINST.L_VORKLIMA_MIN_SOC')) ?></label>
  <input data-role="none" type="number" id="vorklima_min_soc" name="vorklima_min_soc" value="<?= au_e(au_ein_w('vorklima_min_soc', (string) $au_cfg['vorklima_min_soc'])) ?>"<?= au_ein_m('vorklima_min_soc') ?> min="0" max="100">
  <div class="sm-hilfe"><?= au_t('EINST.H_VORKLIMA_MIN_SOC') ?></div>
</div>
<div class="sm-feld">
  <label style="display:inline-flex;align-items:center;gap:8px;">
    <input data-role="none" type="checkbox" name="vorklima_nur_kabel" value="1" <?= au_ein_h('vorklima_nur_kabel', !empty($au_cfg['vorklima_nur_kabel'])) ? 'checked' : '' ?><?= au_ein_m('vorklima_nur_kabel') ?>>
    <?= au_e(au_t('EINST.L_VORKLIMA_NUR_KABEL')) ?>
  </label>
  <div class="sm-hilfe"><?= au_t('EINST.H_VORKLIMA_NUR_KABEL') ?></div>
</div>

<h2><?= au_e(au_t('EINST.H_SAMMEL_KABEL')) ?></h2>
<p class="sm-hilfe"><?= au_t('EINST.SAMMEL_KABEL_HILFE') ?></p>
<div class="sm-feld">
  <label for="kabel_soc"><?= au_e(au_t('EINST.L_KABEL_SOC')) ?></label>
  <input data-role="none" type="number" id="kabel_soc" name="kabel_soc" value="<?= au_e(au_ein_w('kabel_soc', (string) $au_cfg['kabel_soc'])) ?>"<?= au_ein_m('kabel_soc') ?> min="1" max="100">
</div>
<div class="sm-feld">
  <label for="kabel_uhr"><?= au_e(au_t('EINST.L_KABEL_UHR')) ?></label>
  <input data-role="none" type="time" id="kabel_uhr" name="kabel_uhr" value="<?= au_e(au_ein_w('kabel_uhr', (string) $au_cfg['kabel_uhr'])) ?>"<?= au_ein_m('kabel_uhr') ?>>
</div>
<div class="sm-feld">
  <label for="kabel_abfahrt_min"><?= au_e(au_t('EINST.L_KABEL_ABFAHRT_MIN')) ?></label>
  <input data-role="none" type="number" id="kabel_abfahrt_min" name="kabel_abfahrt_min" value="<?= au_e(au_ein_w('kabel_abfahrt_min', (string) $au_cfg['kabel_abfahrt_min'])) ?>"<?= au_ein_m('kabel_abfahrt_min') ?> min="0" max="720">
  <div class="sm-hilfe"><?= au_t('EINST.H_KABEL_ABFAHRT_MIN') ?></div>
</div>
<div class="sm-feld">
  <label style="display:inline-flex;align-items:center;gap:8px;">
    <input data-role="none" type="checkbox" name="signal_kabel" value="1" <?= au_ein_h('signal_kabel', !empty($au_cfg['signal_kabel'])) ? 'checked' : '' ?><?= au_ein_m('signal_kabel') ?>>
    <?= au_e(au_t('EINST.L_SIGNAL_KABEL')) ?>
  </label>
</div>
<h2><?= au_e(au_t('EINST.H_ANKUNFT')) ?></h2>
<div class="sm-feld">
  <label style="display:inline-flex;align-items:center;gap:8px;">
    <input data-role="none" type="checkbox" name="ankunft_ein" value="1" <?= au_ein_h('ankunft_ein', !empty($au_cfg['ankunft_ein'])) ? 'checked' : '' ?>>
    <?= au_e(au_t('EINST.L_ANKUNFT_EIN')) ?>
  </label>
  <div class="sm-hilfe"><?= au_t('EINST.H_ANKUNFT_EIN') ?></div>
</div>
<div class="sm-feld">
  <label for="ankunft_quelle"><?= au_e(au_t('EINST.L_ANKUNFT_QUELLE')) ?></label>
  <input data-role="none" type="text" id="ankunft_quelle" name="ankunft_quelle" value="<?= au_e(au_ein_w('ankunft_quelle', $au_cfg['ankunft_quelle'])) ?>"<?= au_ein_m('ankunft_quelle') ?> placeholder="tag:schluessel_anna,person:anna">
  <div class="sm-hilfe"><?= au_t('EINST.H_ANKUNFT_QUELLE') ?></div>
</div>

<h2><?= au_e(au_t('EINST.H_LADEEMPF')) ?></h2>
<div class="sm-warnung"><?= au_t('EINST.LADEEMPF_ERKLAERUNG') ?></div>
<div class="sm-feld">
  <label style="display:inline-flex;align-items:center;gap:8px;">
    <input data-role="none" type="checkbox" name="ladeempf_ein" value="1" <?= au_ein_h('ladeempf_ein', !empty($au_cfg['ladeempf_ein'])) ? 'checked' : '' ?>>
    <?= au_e(au_t('EINST.L_LADEEMPF_EIN')) ?>
  </label>
</div>
<div class="sm-feld">
  <label for="ladeempf_thema"><?= au_e(au_t('EINST.L_LADEEMPF_THEMA')) ?></label>
  <input data-role="none" type="text" id="ladeempf_thema" name="ladeempf_thema" value="<?= au_e(au_ein_w('ladeempf_thema', $au_cfg['ladeempf_thema'])) ?>"<?= au_ein_m('ladeempf_thema') ?> placeholder="awattar/preis_jetzt">
  <div class="sm-hilfe"><?= au_t('EINST.H_LADEEMPF_THEMA') ?></div>
</div>
<div class="sm-feld">
  <label for="ladeempf_grenze"><?= au_e(au_t('EINST.L_LADEEMPF_GRENZE')) ?></label>
  <input data-role="none" type="text" id="ladeempf_grenze" name="ladeempf_grenze" value="<?= au_e(au_ein_w('ladeempf_grenze', $au_cfg['ladeempf_grenze'])) ?>"<?= au_ein_m('ladeempf_grenze') ?> placeholder="0">
  <div class="sm-hilfe"><?= au_t('EINST.H_LADEEMPF_GRENZE') ?></div>
</div>
<div class="sm-feld">
  <label style="display:inline-flex;align-items:center;gap:8px;">
    <input data-role="none" type="checkbox" name="ladeempf_unter" value="1" <?= au_ein_h('ladeempf_unter', !empty($au_cfg['ladeempf_unter'])) ? 'checked' : '' ?>>
    <?= au_e(au_t('EINST.L_LADEEMPF_UNTER')) ?>
  </label>
  <div class="sm-hilfe"><?= au_t('EINST.H_LADEEMPF_UNTER') ?></div>
</div>
<div class="sm-feld">
  <label for="ladeempf_alter"><?= au_e(au_t('EINST.L_LADEEMPF_ALTER')) ?></label>
  <input data-role="none" type="number" id="ladeempf_alter" name="ladeempf_alter" value="<?= au_e(au_ein_w('ladeempf_alter', (int) $au_cfg['ladeempf_alter'])) ?>"<?= au_ein_m('ladeempf_alter') ?> min="60" max="86400">
  <div class="sm-hilfe"><?= au_t('EINST.H_LADEEMPF_ALTER') ?></div>
</div>
<div class="sm-feld">
  <label for="ladeempf_quelle"><?= au_e(au_t('EINST.L_LADEEMPF_QUELLE')) ?></label>
  <select data-role="none" id="ladeempf_quelle" name="ladeempf_quelle"<?= au_ein_m('ladeempf_quelle') ?>>
<?php foreach (array('thema' => 'EINST.O_LADEEMPF_THEMA', 'haus' => 'EINST.O_LADEEMPF_HAUS') as $au_o => $au_ot) { ?>
    <option value="<?= au_e($au_o) ?>"<?= au_ein_w('ladeempf_quelle', $au_cfg['ladeempf_quelle']) === $au_o ? ' selected' : '' ?>><?= au_e(au_t($au_ot)) ?></option>
<?php } ?>
  </select>
  <div class="sm-hilfe"><?= au_t('EINST.H_LADEEMPF_QUELLE') ?></div>
</div>

<h2><?= au_e(au_t('EINST.H_STROMPREIS')) ?></h2>
<div class="sm-feld">
  <label style="display:inline-flex;align-items:center;gap:8px;">
    <input data-role="none" type="checkbox" name="haus_strompreis_ein" value="1" <?= au_ein_h('haus_strompreis_ein', !empty($au_cfg['haus_strompreis_ein'])) ? 'checked' : '' ?>>
    <?= au_e(au_t('EINST.L_HAUS_STROMPREIS_EIN')) ?>
  </label>
  <div class="sm-hilfe"><?= au_t('EINST.H_HAUS_STROMPREIS_EIN') ?></div>
</div>

<h2><?= au_e(au_t('EINST.H_SIGNAL')) ?></h2>
<div class="sm-hinweis"><?= au_t('EINST.SIGNAL_ERKLAERUNG') ?></div>
<div class="sm-feld">
  <label style="display:inline-flex;align-items:center;gap:8px;">
    <input data-role="none" type="checkbox" name="signal_ein" value="1" <?= au_ein_h('signal_ein', !empty($au_cfg['signal_ein'])) ? 'checked' : '' ?>>
    <?= au_e(au_t('EINST.L_SIGNAL_EIN')) ?>
  </label>
  <div class="sm-hilfe"><?= au_t('EINST.H_SIGNAL_EIN') ?></div>
</div>
<?php /* 0.9.52: das Feld Praefix entfaellt - Meldungen gehen unter haus/meldung/<ordner> (gemeinsames Modul) */ ?>
<div class="sm-feld">
  <label style="display:inline-flex;align-items:center;gap:8px;">
    <input data-role="none" type="checkbox" name="signal_laden_fertig" value="1" <?= au_ein_h('signal_laden_fertig', !empty($au_cfg['signal_laden_fertig'])) ? 'checked' : '' ?>>
    <?= au_e(au_t('EINST.L_SIGNAL_LADEN_FERTIG')) ?>
  </label>
</div>
<div class="sm-feld">
  <label style="display:inline-flex;align-items:center;gap:8px;">
    <input data-role="none" type="checkbox" name="signal_laden_abbruch" value="1" <?= au_ein_h('signal_laden_abbruch', !empty($au_cfg['signal_laden_abbruch'])) ? 'checked' : '' ?>>
    <?= au_e(au_t('EINST.L_SIGNAL_LADEN_ABBRUCH')) ?>
  </label>
</div>
<div class="sm-feld">
  <label style="display:inline-flex;align-items:center;gap:8px;">
    <input data-role="none" type="checkbox" name="signal_offen" value="1" <?= au_ein_h('signal_offen', !empty($au_cfg['signal_offen'])) ? 'checked' : '' ?>>
    <?= au_e(au_t('EINST.L_SIGNAL_OFFEN')) ?>
  </label>
</div>
<div class="sm-feld">
  <label style="display:inline-flex;align-items:center;gap:8px;">
    <input data-role="none" type="checkbox" name="signal_ausfall" value="1" <?= au_ein_h('signal_ausfall', !empty($au_cfg['signal_ausfall'])) ? 'checked' : '' ?>>
    <?= au_e(au_t('EINST.L_SIGNAL_AUSFALL')) ?>
  </label>
</div>
<div class="sm-feld">
  <label style="display:inline-flex;align-items:center;gap:8px;">
    <input data-role="none" type="checkbox" name="signal_vorklima" value="1" <?= au_ein_h('signal_vorklima', !empty($au_cfg['signal_vorklima'])) ? 'checked' : '' ?>>
    <?= au_e(au_t('EINST.L_SIGNAL_VORKLIMA')) ?>
  </label>
</div>

<?php if (au_horcher_themen($au_cfg)) { ?>
<div class="<?= ($au_horcher['fehler'] === '' && $au_horcher['verbunden']) ? 'sm-hinweis' : 'sm-fehler' ?>">
<b><?= au_e(au_t('EINST.HORCHER_ZUSTAND')) ?></b>
<?php if ($au_horcher['fehler'] !== '') { ?>
<?= au_e($au_horcher['fehler']) ?>
<?php } elseif (!$au_horcher['verbunden']) { ?>
<?= au_t('EINST.HORCHER_AUS') ?>
<?php } else { ?>
<?= au_e(implode(', ', $au_horcher['themen'])) ?>
<?php } ?>
<?php if ($au_fassungen['paho'] === '') { ?>
<br><?= au_t('EINST.PAHO_FEHLT') ?>
<?php } ?>
</div>
<?php } ?>

<div class="sm-knopfreihe">
  <button data-role="none" class="sm-btn sm-b-aktion" type="submit"><?= au_e(au_t('ALLG.SPEICHERN')) ?></button>
</div>
</form>
<h3><?= au_e(au_t('SIGNAL.H_TEST')) ?></h3>
<p class="sm-hilfe"><?= au_t('SIGNAL.H_TEST_TEXT') ?></p>
<div class="sm-knopfreihe">
  <form action="index.php" method="post">
    <?php au_formfelder('tab-settings', $au_ftoken); ?>
    <button data-role="none" class="sm-btn sm-b-aktion" type="submit" name="signal_test" value="1"><?= au_e(au_t('SIGNAL.K_TEST')) ?></button>
  </form>
</div>

<h2><?= au_e(au_t('EINST.H_ERKANNT')) ?></h2>
<?php if (!$au_fahrzeuge) { ?>
<div class="sm-warnung"><?= au_t('EINST.KEINE_FAHRZEUGE') ?></div>
<?php } else { ?>
<table class="sm-tbl">
<tr><th><?= au_e(au_t('EINST.T_NR')) ?></th><th><?= au_e(au_t('EINST.T_MODELL')) ?></th>
    <th><?= au_e(au_t('EINST.T_KENNZEICHEN')) ?></th><th><?= au_e(au_t('EINST.T_VIN')) ?></th>
    <th><?= au_e(au_t('EINST.T_ANTRIEB')) ?></th><th><?= au_e(au_t('EINST.T_BATTERIE')) ?></th>
    <th><?= au_e(au_t('EINST.T_SOFTWARE')) ?></th></tr>
<?php foreach ($au_fahrzeuge as $au_nr => $au_fz) { ?>
<tr><td><?= au_e($au_nr) ?></td><td><?= empty($au_fz['modell']) ? '<span class="sm-leer">' . au_e(au_t('EINST.NICHT_GELIEFERT')) . '</span>' : au_e($au_fz['modell']) ?></td>
    <td><?= empty($au_fz['kennzeichen']) ? '<span class="sm-leer">' . au_e(au_t('EINST.NICHT_GELIEFERT')) . '</span>' : au_e($au_fz['kennzeichen']) ?></td>
    <td><?= empty($au_fz['vin']) ? '<span class="sm-leer">' . au_e(au_t('EINST.NICHT_GELIEFERT')) . '</span>' : '<span class="sm-mono">' . au_e($au_fz['vin']) . '</span>' ?></td>
    <td><?= empty($au_fz['antriebsart']) ? '<span class="sm-leer">' . au_e(au_t('EINST.NICHT_GELIEFERT')) . '</span>' : au_e($au_fz['antriebsart']) ?></td>
    <td><?= empty($au_fz['batterie_kwh']) ? '<span class="sm-leer">' . au_e(au_t('EINST.NICHT_GELIEFERT')) . '</span>' : au_e($au_fz['batterie_kwh']) . ' kWh' ?></td>
    <td><?= empty($au_fz['software']) ? '<span class="sm-leer">' . au_e(au_t('EINST.NICHT_GELIEFERT')) . '</span>' : au_e($au_fz['software']) ?></td></tr>
<?php } ?>
</table>
<p class="sm-hilfe"><?= au_t('EINST.VIN_HINWEIS') ?></p>
<div class="sm-warnung"><?= au_t('EINST.NICHT_GELIEFERT_ERKLAERUNG') ?></div>
<?php } ?>

<h2><?= au_t('EINST.H_SICHERUNG') ?></h2>
<div class="sm-hinweis"><?= au_t('EINST.SICH_ERKLAERUNG') ?></div>
<div class="sm-warnung"><?= au_t('EINST.SICH_WARNUNG') ?></div>
<div class="sm-hinweis"><?= au_t('EINST.SICH_OHNE_SPRECHTOKEN') ?></div>
<?php /* X-3 (B-Nachzug 01.10.2026): Wuerde das Zurueckspielen die eigene
         Sicherung abweisen, steht es hier - gelb, nur Namen, nie Werte. Die
         Sicherung wird trotzdem vollstaendig geliefert, ihr Kopf traegt
         '_warnung'. */
$au_sich_warn = au_rueckspiel_altwerte();
if ($au_sich_warn) { ?>
<div class="sm-warnung"><?= au_e(sprintf(au_t('EINST.SICH_WARN_KNOPF'), implode(', ', $au_sich_warn))) ?></div>
<?php } ?>
<div class="sm-knopfreihe">
  <!-- ZWEI GETRENNTE Formulare. Das Sichern schickt einen Download und ruft
       exit auf; das Zurueckspielen braucht enctype="multipart/form-data".
       Wer beides in ein Formular legt, bekommt entweder keinen Upload oder
       einen Download, der das Speichern verschluckt. -->
  <form action="index.php" method="post">
    <input data-role="none" type="hidden" name="activetab" value="tab-settings">
    <input data-role="none" type="hidden" name="formtoken" value="<?= au_e($au_ftoken) ?>">
    <button data-role="none" class="sm-btn sm-b-lesen" type="submit" name="au_sichern" value="1"><?= au_t('EINST.K_SICHERN') ?></button>
  </form>
  <form action="index.php" method="post" enctype="multipart/form-data">
    <input data-role="none" type="hidden" name="activetab" value="tab-settings">
    <input data-role="none" type="hidden" name="formtoken" value="<?= au_e($au_ftoken) ?>">
    <input data-role="none" type="file" name="au_sicherung" accept=".json">
    <?= sicherung_haken_zeile(au_sicherung_beschreibung()) ?>
    <button data-role="none" class="sm-btn sm-b-aktion" type="submit" name="au_zurueck" value="1"><?= au_t('EINST.K_ZURUECK') ?></button>
  </form>
</div>
</div>

<!-- ================= Reiter: Schaubild ================= -->
<div class="sm-seite<?= $au_tab === 'tab-schaubild' ? ' sm-active' : '' ?>" id="tab-schaubild">
<h2><?= au_e(au_t('SCHAUBILD.REITER')) ?></h2>
<?= schaubild_reiter_html($au_sb, '<input data-role="none" type="hidden" name="activetab" value="tab-schaubild"><input data-role="none" type="hidden" name="formtoken" value="' . au_e($au_ftoken) . '">') ?>
</div>

<!-- ================= Reiter: MQTT ================= -->
<div class="sm-seite<?= $au_tab === 'tab-mqtt' ? ' sm-active' : '' ?>" id="tab-mqtt">
<div class="sm-legende"><span><i class="sm-punkt sm-b-aktion"></i> <?= au_t('LEGENDE.AKTION') ?></span></div>

<h2>MQTT</h2>
<form action="index.php" method="post">
<input data-role="none" type="hidden" name="save_mqtt" value="1">
<?php au_formfelder('tab-mqtt', $au_ftoken); ?>
<div class="sm-feld">
  <label style="display:inline-flex;align-items:center;gap:8px;">
    <input data-role="none" type="checkbox" name="mqtt_ein" value="1" <?= au_ein_h('mqtt_ein', !empty($au_cfg['mqtt_ein'])) ? 'checked' : '' ?>>
    <?= au_e(au_t('EINST.L_MQTT_EIN')) ?>
  </label>
</div>
<div class="sm-feld">
  <label for="mqtt_topic"><?= au_e(au_t('EINST.L_MQTT_TOPIC')) ?></label>
  <input data-role="none" type="text" id="mqtt_topic" name="mqtt_topic" value="<?= au_e(au_ein_w('mqtt_topic', $au_cfg['mqtt_topic'])) ?>"<?= au_ein_m('mqtt_topic') ?> placeholder="audi">
  <div class="sm-hilfe"><?= au_t('EINST.H_MQTT_TOPIC') ?></div>
</div>
<div class="sm-feld">
  <label style="display:inline-flex;align-items:center;gap:8px;">
    <input data-role="none" type="checkbox" name="haus_fahrzeug_ein" value="1" <?= au_ein_h('haus_fahrzeug_ein', !empty($au_cfg['haus_fahrzeug_ein'])) ? 'checked' : '' ?>>
    <?= au_e(au_t('EINST.L_HAUS_FAHRZEUG_EIN')) ?>
  </label>
  <div class="sm-hilfe"><?= au_t('EINST.H_HAUS_FAHRZEUG_EIN') ?></div>
</div>
<div class="sm-knopfreihe">
  <button data-role="none" class="sm-btn sm-b-aktion" type="submit"><?= au_e(au_t('ALLG.SPEICHERN')) ?></button>
</div>
</form>
<h2><?= au_e(au_t('MQTT.H_ZUSTAND')) ?></h2>
<p class="sm-hilfe"><?= au_t('MQTT.GATEWAY_ERKLAERUNG') ?></p>

<?php if (!$au_mqtt['gefunden']) { ?>
<div class="sm-fehler"><?= au_t('MQTT.NICHT_GEFUNDEN') ?></div>
<?php } elseif (!$au_mqtt['autostart']) { ?>
<div class="sm-fehler"><?= au_t('MQTT.AUTOSTART_AUS') ?></div>
<?php } else { ?>
<div class="sm-hinweis"><?= au_t('MQTT.AUTOSTART_EIN') ?></div>
<?php } ?>

<table class="sm-tbl">
<tr><th><?= au_e(au_t('ALLG.EIGENSCHAFT')) ?></th><th><?= au_e(au_t('ALLG.WERT')) ?></th></tr>
<tr><td><?= au_e(au_t('MQTT.T_AUTOSTART')) ?></td><td class="<?= $au_mqtt['autostart'] ? 'sm-an' : 'sm-aus' ?>"><?= $au_mqtt['autostart'] ? au_e(au_t('ALLG.EIN')) : au_e(au_t('ALLG.AUS')) ?></td></tr>
<tr><td><?= au_e(au_t('MQTT.T_BROKER')) ?></td><td><span class="sm-mono"><?= au_e($au_mqtt['broker']) ?>:<?= au_e($au_mqtt['brokerport']) ?></span></td></tr>
<tr><td><?= au_e(au_t('MQTT.T_UDP')) ?></td><td><span class="sm-mono"><?= (int) $au_mqtt['udpport'] ?></span></td></tr>
<tr><td><?= au_e(au_t('MQTT.T_PLUGIN')) ?></td><td class="<?= !empty($au_cfg['mqtt_ein']) ? 'sm-an' : 'sm-aus' ?>"><?= !empty($au_cfg['mqtt_ein']) ? au_e(au_t('ALLG.EIN')) : au_e(au_t('ALLG.AUS')) ?></td></tr>
<tr><td><?= au_e(au_t('MQTT.T_HORCHER')) ?></td>
    <td><?= au_horcher_themen($au_cfg)
        ? au_e(implode(', ', $au_horcher['themen'])) . ($au_horcher['verbunden'] ? '' : ' (' . au_e(au_t('EINST.HORCHER_AUS')) . ')')
        : '<span class="sm-leer">' . au_e(au_t('MQTT.HORCHER_KEINE')) . '</span>' ?></td></tr>
</table>

<?php if ((int) $au_mqtt['fassung'] !== 1) { /* Gruppe 41 (G1): Gateway V2 - Hakenliste; bei unbekannter Fassung beides */ ?>
<h2><?= au_e(au_t('MQTT.H_V2')) ?></h2>
<p class="sm-hilfe"><?= au_t('MQTT.V2_ERKLAERUNG') ?></p>
<?php list($au_v2ok, $au_v2txt) = au_v2_haken_lage($au_cfg); ?>
<div class="<?= $au_v2ok === 1 ? 'sm-hinweis' : ($au_v2ok === 0 ? 'sm-fehler' : 'sm-warnung') ?>"><?= au_e($au_v2txt) ?></div>
<table class="sm-tbl">
<tr><th><?= au_e(au_t('MQTT.T_THEMA')) ?></th><th><?= au_e(au_t('MQTT.T_GATEWAYNAME')) ?></th>
    <th><?= au_e(au_t('MQTT.T_NONCACHED')) ?></th><th><?= au_e(au_t('MQTT.T_BEDEUTUNG')) ?></th></tr>
<?php foreach (au_v2_haken($au_cfg) as $au_h) { ?>
<tr><td><span class="sm-mono"><?= au_e($au_h['thema']) ?></span></td><td><span class="sm-mono"><?= au_e($au_h['name']) ?></span></td>
    <td><?= $au_h['noncached'] ? au_e(au_t('ALLG.JA')) : au_e(au_t('ALLG.NEIN')) ?></td><td><?= $au_h['bez'] !== '' ? au_t($au_h['bez']) : '' ?></td></tr>
<?php } ?>
</table>
<?php } ?>
<?php if ((int) $au_mqtt['fassung'] !== 2) { ?>
<h2><?= au_e(au_t('MQTT.H_ABO')) ?></h2>
<div class="sm-warnung"><?= au_abo_text() ?></div>
<div class="sm-step">
<?= au_t('MQTT.ABO_SCHRITTE') ?>
<p><span class="sm-mono"><?= au_e($au_cfg['mqtt_topic']) ?>/#</span></p>
</div>
<?php } ?>

<h2><?= au_e(au_t('BEFEHL.H_TITEL')) ?></h2>
<div class="sm-warnung"><?= au_t('BEFEHL.UDP_HINWEIS') ?></div>
<form action="index.php" method="post">
<input data-role="none" type="hidden" name="save_befehle" value="1">
<?php au_formfelder('tab-mqtt', $au_ftoken); ?>
<div class="sm-feld">
  <label style="display:inline-flex;align-items:center;gap:8px;">
    <input data-role="none" type="checkbox" name="befehle_mqtt_ein" value="1" <?= au_ein_h('befehle_mqtt_ein', !empty($au_cfg['befehle_mqtt_ein'])) ? 'checked' : '' ?>>
    <?= au_e(au_t('BEFEHL.L_ANNEHMEN')) ?>
  </label>
  <div class="sm-hilfe"><?= au_t('BEFEHL.H_ANNEHMEN') ?></div>
</div>
<div class="sm-feld">
  <label style="display:inline-flex;align-items:center;gap:8px;">
    <input data-role="none" type="checkbox" name="befehle_mqtt_steuern" value="1" <?= au_ein_h('befehle_mqtt_steuern', !empty($au_cfg['befehle_mqtt_steuern'])) ? 'checked' : '' ?>>
    <?= au_e(au_t('BEFEHL.L_STEUERN')) ?>
  </label>
  <div class="sm-hilfe"><?= au_t('BEFEHL.H_STEUERN') ?></div>
</div>
<div class="sm-feld">
  <label style="display:inline-flex;align-items:center;gap:8px;">
    <input data-role="none" type="checkbox" name="endpunkt_ein" value="1" <?= au_ein_h('endpunkt_ein', !empty($au_cfg['endpunkt_ein'])) ? 'checked' : '' ?>>
    <?= au_e(au_t('BEFEHL.L_ENDPUNKT')) ?>
  </label>
  <div class="sm-hilfe"><?= au_t('BEFEHL.H_ENDPUNKT') ?></div>
</div>
<div class="sm-knopfreihe">
  <button data-role="none" class="sm-btn sm-b-aktion" type="submit"><?= au_e(au_t('ALLG.SPEICHERN')) ?></button>
</div>
</form>
<?php list($au_bbok, $au_bbtxt) = au_bruecke_lage(); ?>
<div class="<?= $au_bbok === true ? 'sm-hinweis' : ($au_bbok === null ? 'sm-warnung' : 'sm-fehler') ?>"><b><?= au_e(au_t('BEFEHL.F_BRUECKE')) ?>:</b> <?= au_e($au_bbtxt) ?></div>
<?php list($au_bl, $au_blf) = au_bruecke_liste(); ?>
<?php if ($au_bl === null) { ?>
<div class="sm-fehler"><?= au_e($au_blf) ?></div>
<?php } else { ?>
<table class="sm-tbl">
<tr><th><?= au_e(au_t('MQTT.T_THEMA')) ?></th><th><?= au_e(au_t('BEFEHL.T_ART')) ?></th><th><?= au_e(au_t('BEFEHL.T_TITEL')) ?></th></tr>
<?php foreach ($au_bl['befehle'] as $au_b) { ?>
<tr><td><span class="sm-mono"><?= au_e($au_b['thema']) ?></span></td>
    <td><?= au_e($au_b['art']) . (!empty($au_b['eingreifend']) ? ' &middot; ' . au_e(au_t('BEFEHL.T_EINGREIFEND')) : '') ?></td>
    <td><?= au_e($au_b['titel']) ?></td></tr>
<?php } ?>
</table>
<div class="sm-knopfreihe">
  <form action="index.php" method="post">
    <?php au_formfelder('tab-mqtt', $au_ftoken); ?>
    <button data-role="none" class="sm-btn sm-b-aktion" type="submit" name="vorlage_befehle" value="1"><?= au_e(au_t('BEFEHL.K_VORLAGE')) ?></button>
  </form>
</div>
<?php } ?>

<h2><?= au_e(au_t('MQTT.H_THEMEN')) ?></h2>
<p class="sm-hilfe"><?= au_t('MQTT.THEMEN_ERKLAERUNG') ?></p>
<table class="sm-tbl">
<tr><th><?= au_e(au_t('MQTT.T_THEMA')) ?></th><th><?= au_e(au_t('MQTT.T_BEDEUTUNG')) ?></th>
    <th><?= au_e(au_t('MQTT.T_RETAINED')) ?></th></tr>
<?php /* U15/M1: aus bin/au_themen.json - derselben Tabelle, nach der der Dienst sendet. */
foreach (au_mqtt_tabelle() as $au_thema => $au_te) { ?>
<tr><td><span class="sm-mono"><?= au_e($au_cfg['mqtt_topic'] . '/' . $au_thema) ?></span></td>
    <td><?= au_t($au_te['bez']) ?></td>
    <td><?= $au_te['retain'] ? au_e(au_t('ALLG.JA')) : au_e(au_t('ALLG.NEIN')) ?></td></tr>
<?php } ?>
</table>
<p class="sm-hilfe"><?= au_t('MQTT.PLATZHALTER') ?></p>
</div>

<!-- ================= Reiter: Einbindung in Loxone ================= -->
<div class="sm-seite<?= $au_tab === 'tab-loxone' ? ' sm-active' : '' ?>" id="tab-loxone">
<!-- U10: Vorlage-Knoepfe sind grau (Regeln/04), die Token-Knoepfe orange. -->
<div class="sm-legende">
<span><i class="sm-punkt sm-b-technik"></i> <?= au_t('LEGENDE.VORLAGE') ?></span>
<span><i class="sm-punkt sm-b-aktion"></i> <?= au_t('LEGENDE.AKTION_TOKEN') ?></span>
</div>
<div class="<?= !empty($au_cfg['endpunkt_ein']) ? 'sm-hinweis' : 'sm-warnung' ?>"><?= au_t('LOX.G41_NEUER_WEG') ?><?php
    if (empty($au_cfg['endpunkt_ein'])) { ?> <?= au_t('LOX.G41_ENDPUNKT_AUS') ?><?php } ?></div>
<h2><?= au_e(au_t('LOX.H_TITEL')) ?></h2>
<p><?= au_t('LOX.EINLEITUNG') ?></p>

<div class="sm-step"><b><?= au_e(au_t('LOX.S1_TITEL')) ?></b><br>
<?= au_t('LOX.S1_TEXT') ?>
</div>

<div class="sm-step"><b><?= au_e(au_t('LOX.S2_TITEL')) ?></b><br>
<?= au_t('LOX.S2_TEXT') ?>
<p><span class="sm-mono"><?= au_e($au_cfg['mqtt_topic']) ?>/#</span></p>
<div class="sm-warnung"><?= au_abo_text() ?></div>
</div>

<div class="sm-step"><b><?= au_e(au_t('LOX.S3_TITEL')) ?></b><br>
<?= au_t('LOX.S3_TEXT') ?>
<?php
/* Je Endpunkt ein Kasten: Adresse, Feldtabelle und ein Knopf, der genau
 * diese Vorlage erzeugt. Bis 0.9.7 gab es nur den Statusknopf - die uebrigen
 * drei Endpunkte hatten Tabellen ohne Vorlage. */
$au_endpunkte = array(
    'status'   => array('AUDI',     'LOX.EP_STATUS'),
    'laden'    => array('LADEN',    'LOX.EP_LADEN'),
    'wartung'  => array('WARTUNG',  'LOX.EP_WARTUNG'),
    'position' => array('POSITION', 'LOX.EP_POSITION'),
);
$au_nummern = $au_fahrzeuge ? array_keys($au_fahrzeuge) : array('1');
foreach ($au_endpunkte as $au_art => $au_info) {
?>
<h3><?= au_e(au_t($au_info[1])) ?></h3>
<table class="sm-tbl">
<tr><th><?= au_e(au_t('ALLG.EIGENSCHAFT')) ?></th><th><?= au_e(au_t('ALLG.WERT')) ?></th></tr>
<tr><td><?= au_e(au_t('LOX.T_ADRESSE')) ?></td>
    <td><span class="sm-mono"><?= au_e($au_basis) ?>?token=<?= au_e($au_token) ?>&amp;aktion=<?= au_e($au_art) ?>&amp;fahrzeug=1</span></td></tr>
<tr><td><?= au_e(au_t('LOX.T_ZYKLUS')) ?></td><td><?= (int) $au_cfg['intervall'] ?> <?= au_e(au_t('ALLG.SEKUNDEN')) ?></td></tr>
</table>
<table class="sm-tbl">
<tr><th><?= au_e(au_t('LOX.T_TITEL')) ?></th><th><?= au_e(au_t('LOX.T_BEFEHL')) ?></th>
    <th><?= au_e(au_t('LOX.T_EINHEIT')) ?></th><th><?= au_e(au_t('LOX.T_HERKUNFT')) ?></th>
    <th><?= au_e(au_t('LOX.T_BEDEUTUNG')) ?></th></tr>
<?php foreach (au_felder_von($au_art) as $au_feld => $au_fi) { ?>
<tr><td><span class="sm-mono">AUDI_1_<?= au_e($au_feld) ?></span></td>
    <td><span class="sm-mono"><?= $au_feld === 'FEHLERTEXT' ? '&mdash;' : au_e(au_check($au_feld)) ?></span></td>
    <td><?= $au_fi['einheit'] ?></td>
    <td<?= $au_fi['herkunft'] === 'leer' ? ' class="sm-leer"' : '' ?>><?= au_e(au_herkunft_text($au_fi['herkunft'])) ?></td>
    <td><?= au_t($au_fi['bez']) ?></td></tr>
<?php } ?>
</table>
<div class="sm-knopfreihe">
<?php foreach ($au_nummern as $au_nr2) { ?>
  <form action="index.php" method="post">
    <?php au_formfelder('tab-loxone', $au_ftoken); ?>
    <input data-role="none" type="hidden" name="vorlage_art" value="<?= au_e($au_art) ?>">
    <button data-role="none" class="sm-btn sm-b-technik" type="submit" name="vorlage" value="<?= au_e($au_nr2) ?>"><?= au_e(sprintf(au_t('LOX.K_VORLAGE_N'), au_t($au_info[1]), $au_nr2)) ?></button>
  </form>
<?php } ?>
</div>
<?php } ?>
<div class="sm-warnung"><?= au_t('LOX.S3_STRICH') ?></div>
<div class="sm-hinweis"><?= au_t('LOX.S3_ADRESSE_ZEILE') ?></div>
<?php if (count($au_fahrzeuge) > 1) { ?>
<p><b><?= au_e(au_t('LOX.MEHRERE_FAHRZEUGE')) ?></b></p>
<table class="sm-tbl">
<tr><th><?= au_e(au_t('ALLG.FAHRZEUG')) ?></th><th><?= au_e(au_t('EINST.T_MODELL')) ?></th><th><?= au_e(au_t('LOX.T_ADRESSE')) ?></th></tr>
<?php foreach ($au_fahrzeuge as $au_nr => $au_fz) { ?>
<tr><td><?= au_e($au_nr) ?></td><td><?= empty($au_fz['modell']) ? '<span class="sm-leer">' . au_e(au_t('EINST.NICHT_GELIEFERT')) . '</span>' : au_e($au_fz['modell']) ?></td>
    <td><span class="sm-mono"><?= au_e($au_basis) ?>?token=<?= au_e($au_token) ?>&amp;aktion=status&amp;fahrzeug=<?= au_e($au_nr) ?></span></td></tr>
<?php } ?>
</table>
<?php } ?>
</div>

<div class="sm-step"><b><?= au_e(au_t('LOX.S4_TITEL')) ?></b><br>
<?= au_t('LOX.S4_TEXT') ?>
<table class="sm-tbl">
<tr><th><?= au_e(au_t('ALLG.EIGENSCHAFT')) ?></th><th><?= au_e(au_t('ALLG.WERT')) ?></th></tr>
<tr><td><?= au_e(au_t('LOX.T_ADRESSE')) ?></td>
    <td><span class="sm-mono"><?= au_e($au_basis) ?>?token=<?= au_e($au_token) ?>&amp;aktion=text&amp;fahrzeug=1</span></td></tr>
</table>
</div>

<div class="sm-step"><b><?= au_e(au_t('LOX.S5_TITEL')) ?></b><br>
<?= au_t('LOX.S5_TEXT') ?>
<table class="sm-tbl">
<tr><th><?= au_e(au_t('ALLG.EIGENSCHAFT')) ?></th><th><?= au_e(au_t('ALLG.WERT')) ?></th></tr>
<tr><td><?= au_e(au_t('LOX.T_VA_ADRESSE')) ?></td><td><span class="sm-mono">http://<?= au_e($au_host) ?></span></td></tr>
</table>
<table class="sm-tbl">
<tr><th><?= au_e(au_t('LOX.T_BEFEHL')) ?></th><th><?= au_e(au_t('LOX.T_ZIEL')) ?></th></tr>
<?php foreach (au_befehle() as $au_ak => $au_eig) {
    if ($au_ak === 'einstellung') { continue; }
    if ($au_eig['gefahr'] && empty($au_cfg['gefahr_ein'])) { continue; }
    /* au_e() um BEIDE eingesetzten Werte. BERICHTIGT IN 0.9.12: bis 0.9.11
     * ging das Schalttoken hier als einzige von achtzehn Stellen roh in die
     * Seite. Ein Token mit Auszeichnung darin - erreichbar ueber eine
     * zurueckgespielte Sicherung - stand danach zwoelfmal unmaskiert im
     * ausgelieferten HTML. Der Rest der Zeile bleibt roh, weil er die
     * fertigen Entitaeten &amp; und &lt;v&gt; traegt. */
    $au_z = '/plugins/' . au_e($au_p['plugin']) . '/index.php?token=' . au_e($au_stoken)
          . '&amp;aktion=' . $au_ak . ($au_eig['ohne_fz'] ? '' : '&amp;fahrzeug=1');
    /* Welle Bild 17 (0.9.28): Wertformat wie die Vorlage (au_vorlage_vo), bis 0.9.27 &lt;v&gt;. */
    if ($au_eig['zusatz'] === 'temp')    { $au_z .= '&amp;temp=&lt;v.1&gt;'; }
    if ($au_eig['zusatz'] === 'prozent') { $au_z .= '&amp;prozent=&lt;v.0&gt;'; }
    if ($au_eig['zusatz'] === 'ampere')  { $au_z .= '&amp;ampere=&lt;v.0&gt;'; }
    if ($au_eig['zusatz'] === 'dauer')   { $au_z .= '&amp;dauer=10'; }
?>
<tr><td><?= au_t($au_eig['bez']) ?><?= $au_eig['gefahr'] ? ' <b>(' . au_e(au_t('LOX.EINGRIFF')) . ')</b>' : '' ?></td>
    <td><span class="sm-mono"><?= $au_z ?></span></td></tr>
<?php } ?>
<?php foreach (au_einstellungen() as $au_en => $au_eb) { ?>
<tr><td><?= au_t($au_eb) ?></td>
    <td><span class="sm-mono">/plugins/<?= au_e($au_p['plugin']) ?>/index.php?token=<?= au_e($au_stoken) ?>&amp;aktion=einstellung&amp;fahrzeug=1&amp;name=<?= au_e($au_en) ?>&amp;wert=1</span></td></tr>
<?php } ?>
</table>
<div class="sm-warnung"><?= au_t('LOX.S5_WARNUNG') ?></div>
<div class="sm-knopfreihe">
<?php foreach ($au_nummern as $au_nr2) { ?>
  <form action="index.php" method="post">
    <?php au_formfelder('tab-loxone', $au_ftoken); ?>
    <button data-role="none" class="sm-btn sm-b-technik" type="submit" name="vorlage_vo" value="<?= au_e($au_nr2) ?>"><?= au_e(sprintf(au_t('LOX.K_VORLAGE_VO'), $au_nr2)) ?></button>
  </form>
<?php } ?>
</div>
</div>

<div class="sm-step"><b><?= au_e(au_t('LOX.S6_TITEL')) ?></b><br>
<table class="sm-tbl">
<tr><th><?= au_e(au_t('ALLG.EIGENSCHAFT')) ?></th><th><?= au_e(au_t('ALLG.WERT')) ?></th></tr>
<tr><td><?= au_e(au_t('LOX.T_TOKEN_LESEN')) ?></td><td><span class="sm-mono"><?= au_e($au_token) ?></span></td></tr>
<tr><td><?= au_e(au_t('LOX.T_TOKEN_SCHALTEN')) ?></td><td><span class="sm-mono"><?= au_e($au_stoken) ?></span></td></tr>
</table>
<?= au_t('LOX.S6_TEXT') ?>
<div class="sm-knopfreihe">
  <form action="index.php" method="post">
    <?php au_formfelder('tab-loxone', $au_ftoken); ?>
    <button data-role="none" class="sm-btn sm-b-aktion" type="submit" name="token_neu" value="lesen"><?= au_e(au_t('LOX.K_TOKEN_LESEN')) ?></button>
  </form>
  <form action="index.php" method="post">
    <?php au_formfelder('tab-loxone', $au_ftoken); ?>
    <button data-role="none" class="sm-btn sm-b-aktion" type="submit" name="token_neu" value="schalten"><?= au_e(au_t('LOX.K_TOKEN_SCHALTEN')) ?></button>
  </form>
</div>
</div>

<div class="sm-step"><b><?= au_e(au_t('LOX.S7_TITEL')) ?></b><br>
<?= au_t('LOX.S7_TEXT') ?>
</div>

<?php
/**
 * Die Baustein-Listen fuer Schritt 8 (Welle Bild 17, 0.9.28; Hausherr 11.10.2026: Vollausstattung, ein
 * absoluter Laie soll das Maximum leicht uebernehmen koennen; Entwurf Welle 17 au, Entscheidung 15, gemeinsame
 * Form der fuenf Auto-Plugins). Vier Seiten aus dem LoxBerry-Plugins Musterprojekt, dort in Loxone Config gebaut
 * und verbunden (Musterprojekt/baustein_listen.txt, Abschnitte "AudiConnect" 33, "AudiConnect Laden" 36,
 * "AudiConnect Klima und Befehle" 33 und "AudiConnect Fahrzeug" 35 Zeilen, wortgleich). Je Tabellenzeile EIN
 * Sprachschluessel BAUSTEIN.Z<seite>_<nn> = "Typ | Name | Parameter | Eingaenge" ohne Auszeichnung, jedes
 * Prozentzeichen verdoppelt (sonst hielte sprachplatzhalter_pruefen "20 % oder" fuer eine Umwandlung); jede Zelle
 * und jeder Satz wird maskiert ausgegeben.
 *
 * Bis 0.9.27 stand hier au_bausteine() mit 43 Zeilen. Dort trafen "Audi Klima ein/aus" die eigene Vorlage nicht
 * (die Klimatisierung ist ein Analogbefehl mit der Temperatur), die Schwellwertschalter fuer Akku und Tank
 * standen bei einem nie gelieferten Wert (0) dauerhaft ein, und eine Schwelle auf ALTER loeste bei stehendem
 * LoxBerry nie aus (Entwurf Welle 17 au, Abschnitt 1, Befunde).
 *
 * Rueckgabe: je Seite 'kopf' (Name der Musterseite), 'bild', 'schritte' und 'hinweise' (Saetze), 'zeilen'
 * (je ein Text mit vier Zellen, %% fuer ein Prozentzeichen) - alles reiner Text, noch nicht durch sprintf()
 * bzw. au_bs_text().
 */
function au_bausteinseiten()
{
    return array(
        array('kopf' => 'AudiConnect', 'bild' => 'einbindung_loxone.png',
              'schritte' => array(
                  sprintf(au_t('BAUSTEIN.S1_SCHRITT1'), au_t('REITER.EINSTELLUNGEN'), au_t('EINST.K_START'), au_t('REITER.TEST'), au_t('TEST.K_ABRUF')),
                  sprintf(au_t('BAUSTEIN.S1_SCHRITT2'), au_t('REITER.LOXONE'), au_t('LOX.EP_STATUS'), au_t('LOX.EP_LADEN'), au_t('LOX.EP_WARTUNG'), au_t('LOX.EP_POSITION')),
                  au_t('BAUSTEIN.S1_SCHRITT3'),
                  au_t('BAUSTEIN.S1_SCHRITT4'),
                  au_t('BAUSTEIN.S1_SCHRITT5'),
                  au_t('BAUSTEIN.S1_SCHRITT6')),
              'zeilen' => array(
                  au_t('BAUSTEIN.Z1_01'),
                  au_t('BAUSTEIN.Z1_02'),
                  au_t('BAUSTEIN.Z1_03'),
                  au_t('BAUSTEIN.Z1_04'),
                  au_t('BAUSTEIN.Z1_05'),
                  au_t('BAUSTEIN.Z1_06'),
                  au_t('BAUSTEIN.Z1_07'),
                  au_t('BAUSTEIN.Z1_08'),
                  au_t('BAUSTEIN.Z1_09'),
                  au_t('BAUSTEIN.Z1_10'),
                  au_t('BAUSTEIN.Z1_11'),
                  au_t('BAUSTEIN.Z1_12'),
                  au_t('BAUSTEIN.Z1_13'),
                  au_t('BAUSTEIN.Z1_14'),
                  au_t('BAUSTEIN.Z1_15'),
                  au_t('BAUSTEIN.Z1_16'),
                  au_t('BAUSTEIN.Z1_17'),
                  au_t('BAUSTEIN.Z1_18'),
                  au_t('BAUSTEIN.Z1_19'),
                  au_t('BAUSTEIN.Z1_20'),
                  au_t('BAUSTEIN.Z1_21'),
                  au_t('BAUSTEIN.Z1_22'),
                  au_t('BAUSTEIN.Z1_23'),
                  au_t('BAUSTEIN.Z1_24'),
                  au_t('BAUSTEIN.Z1_25'),
                  au_t('BAUSTEIN.Z1_26'),
                  au_t('BAUSTEIN.Z1_27'),
                  au_t('BAUSTEIN.Z1_28'),
                  au_t('BAUSTEIN.Z1_29'),
                  au_t('BAUSTEIN.Z1_30'),
                  au_t('BAUSTEIN.Z1_31'),
                  au_t('BAUSTEIN.Z1_32'),
                  au_t('BAUSTEIN.Z1_33')),
              'hinweise' => array(
                  au_t('BAUSTEIN.S1_H1'),
                  au_t('BAUSTEIN.S1_H2'),
                  au_t('BAUSTEIN.S1_H3'),
                  au_t('BAUSTEIN.S1_H4'),
                  au_t('BAUSTEIN.S1_H5'),
                  au_t('BAUSTEIN.S1_H6'),
                  sprintf(au_t('BAUSTEIN.S1_H7'), au_t('LOX.K_TOKEN_LESEN')))),
        array('kopf' => 'AudiConnect Laden', 'bild' => 'einbindung_loxone_laden.png',
              'schritte' => array(
                  sprintf(au_t('BAUSTEIN.S2_SCHRITT1'), au_t('REITER.EINSTELLUNGEN'), au_t('EINST.H_GERECHNET'), au_t('EINST.L_LADEEMPF_EIN')),
                  sprintf(au_t('BAUSTEIN.S2_SCHRITT2'), au_t('REITER.EINSTELLUNGEN'), au_t('EINST.L_STEUERUNG_EIN'), au_t('EINST.L_GEFAHR_EIN'), au_t('REITER.LOXONE')),
                  au_t('BAUSTEIN.S2_SCHRITT3'),
                  au_t('BAUSTEIN.S2_SCHRITT4'),
                  au_t('BAUSTEIN.S2_SCHRITT5'),
                  au_t('BAUSTEIN.S2_SCHRITT6')),
              'zeilen' => array(
                  au_t('BAUSTEIN.Z2_01'),
                  au_t('BAUSTEIN.Z2_02'),
                  au_t('BAUSTEIN.Z2_03'),
                  au_t('BAUSTEIN.Z2_04'),
                  au_t('BAUSTEIN.Z2_05'),
                  au_t('BAUSTEIN.Z2_06'),
                  au_t('BAUSTEIN.Z2_07'),
                  au_t('BAUSTEIN.Z2_08'),
                  au_t('BAUSTEIN.Z2_09'),
                  au_t('BAUSTEIN.Z2_10'),
                  au_t('BAUSTEIN.Z2_11'),
                  au_t('BAUSTEIN.Z2_12'),
                  au_t('BAUSTEIN.Z2_13'),
                  au_t('BAUSTEIN.Z2_14'),
                  au_t('BAUSTEIN.Z2_15'),
                  au_t('BAUSTEIN.Z2_16'),
                  au_t('BAUSTEIN.Z2_17'),
                  au_t('BAUSTEIN.Z2_18'),
                  au_t('BAUSTEIN.Z2_19'),
                  au_t('BAUSTEIN.Z2_20'),
                  au_t('BAUSTEIN.Z2_21'),
                  au_t('BAUSTEIN.Z2_22'),
                  au_t('BAUSTEIN.Z2_23'),
                  au_t('BAUSTEIN.Z2_24'),
                  au_t('BAUSTEIN.Z2_25'),
                  au_t('BAUSTEIN.Z2_26'),
                  au_t('BAUSTEIN.Z2_27'),
                  au_t('BAUSTEIN.Z2_28'),
                  au_t('BAUSTEIN.Z2_29'),
                  au_t('BAUSTEIN.Z2_30'),
                  au_t('BAUSTEIN.Z2_31'),
                  au_t('BAUSTEIN.Z2_32'),
                  au_t('BAUSTEIN.Z2_33'),
                  au_t('BAUSTEIN.Z2_34'),
                  au_t('BAUSTEIN.Z2_35'),
                  au_t('BAUSTEIN.Z2_36')),
              'hinweise' => array(
                  au_t('BAUSTEIN.S2_H1'),
                  au_t('BAUSTEIN.S2_H2'),
                  au_t('BAUSTEIN.S2_H3'),
                  au_t('BAUSTEIN.S2_H4'),
                  au_t('BAUSTEIN.S2_H5'),
                  au_t('BAUSTEIN.S2_H6'))),
        array('kopf' => 'AudiConnect Klima und Befehle', 'bild' => 'einbindung_loxone_klima_befehle.png',
              'schritte' => array(
                  sprintf(au_t('BAUSTEIN.S3_SCHRITT1'), au_t('EINST.L_STEUERUNG_EIN')),
                  au_t('BAUSTEIN.S3_SCHRITT2'),
                  au_t('BAUSTEIN.S3_SCHRITT3'),
                  au_t('BAUSTEIN.S3_SCHRITT4'),
                  au_t('BAUSTEIN.S3_SCHRITT5')),
              'zeilen' => array(
                  au_t('BAUSTEIN.Z3_01'),
                  au_t('BAUSTEIN.Z3_02'),
                  au_t('BAUSTEIN.Z3_03'),
                  au_t('BAUSTEIN.Z3_04'),
                  au_t('BAUSTEIN.Z3_05'),
                  au_t('BAUSTEIN.Z3_06'),
                  au_t('BAUSTEIN.Z3_07'),
                  au_t('BAUSTEIN.Z3_08'),
                  au_t('BAUSTEIN.Z3_09'),
                  au_t('BAUSTEIN.Z3_10'),
                  au_t('BAUSTEIN.Z3_11'),
                  au_t('BAUSTEIN.Z3_12'),
                  au_t('BAUSTEIN.Z3_13'),
                  au_t('BAUSTEIN.Z3_14'),
                  au_t('BAUSTEIN.Z3_15'),
                  au_t('BAUSTEIN.Z3_16'),
                  au_t('BAUSTEIN.Z3_17'),
                  au_t('BAUSTEIN.Z3_18'),
                  au_t('BAUSTEIN.Z3_19'),
                  au_t('BAUSTEIN.Z3_20'),
                  au_t('BAUSTEIN.Z3_21'),
                  au_t('BAUSTEIN.Z3_22'),
                  au_t('BAUSTEIN.Z3_23'),
                  au_t('BAUSTEIN.Z3_24'),
                  au_t('BAUSTEIN.Z3_25'),
                  au_t('BAUSTEIN.Z3_26'),
                  au_t('BAUSTEIN.Z3_27'),
                  au_t('BAUSTEIN.Z3_28'),
                  au_t('BAUSTEIN.Z3_29'),
                  au_t('BAUSTEIN.Z3_30'),
                  au_t('BAUSTEIN.Z3_31'),
                  au_t('BAUSTEIN.Z3_32'),
                  au_t('BAUSTEIN.Z3_33')),
              'hinweise' => array(
                  au_t('BAUSTEIN.S3_H1'),
                  au_t('BAUSTEIN.S3_H2'),
                  sprintf(au_t('BAUSTEIN.S3_H3'), au_t('EINST.L_ABFAHRT_EIN')),
                  au_t('BAUSTEIN.S3_H4'),
                  au_t('BAUSTEIN.S3_H5'),
                  sprintf(au_t('BAUSTEIN.S3_H6'), au_t('EINST.L_GEFAHR_EIN')),
                  au_t('BAUSTEIN.S3_H7'))),
        array('kopf' => 'AudiConnect Fahrzeug', 'bild' => 'einbindung_loxone_fahrzeug.png',
              'schritte' => array(
                  sprintf(au_t('BAUSTEIN.S4_SCHRITT1'), au_t('REITER.EINSTELLUNGEN'), au_t('EINST.L_GPS_EIN')),
                  au_t('BAUSTEIN.S4_SCHRITT2'),
                  au_t('BAUSTEIN.S4_SCHRITT3'),
                  au_t('BAUSTEIN.S4_SCHRITT4'),
                  au_t('BAUSTEIN.S4_SCHRITT5')),
              'zeilen' => array(
                  au_t('BAUSTEIN.Z4_01'),
                  au_t('BAUSTEIN.Z4_02'),
                  au_t('BAUSTEIN.Z4_03'),
                  au_t('BAUSTEIN.Z4_04'),
                  au_t('BAUSTEIN.Z4_05'),
                  au_t('BAUSTEIN.Z4_06'),
                  au_t('BAUSTEIN.Z4_07'),
                  au_t('BAUSTEIN.Z4_08'),
                  au_t('BAUSTEIN.Z4_09'),
                  au_t('BAUSTEIN.Z4_10'),
                  au_t('BAUSTEIN.Z4_11'),
                  au_t('BAUSTEIN.Z4_12'),
                  au_t('BAUSTEIN.Z4_13'),
                  au_t('BAUSTEIN.Z4_14'),
                  au_t('BAUSTEIN.Z4_15'),
                  au_t('BAUSTEIN.Z4_16'),
                  au_t('BAUSTEIN.Z4_17'),
                  au_t('BAUSTEIN.Z4_18'),
                  au_t('BAUSTEIN.Z4_19'),
                  au_t('BAUSTEIN.Z4_20'),
                  au_t('BAUSTEIN.Z4_21'),
                  au_t('BAUSTEIN.Z4_22'),
                  au_t('BAUSTEIN.Z4_23'),
                  au_t('BAUSTEIN.Z4_24'),
                  au_t('BAUSTEIN.Z4_25'),
                  au_t('BAUSTEIN.Z4_26'),
                  au_t('BAUSTEIN.Z4_27'),
                  au_t('BAUSTEIN.Z4_28'),
                  au_t('BAUSTEIN.Z4_29'),
                  au_t('BAUSTEIN.Z4_30'),
                  au_t('BAUSTEIN.Z4_31'),
                  au_t('BAUSTEIN.Z4_32'),
                  au_t('BAUSTEIN.Z4_33'),
                  au_t('BAUSTEIN.Z4_34'),
                  au_t('BAUSTEIN.Z4_35')),
              'hinweise' => array(
                  au_t('BAUSTEIN.S4_H1'),
                  au_t('BAUSTEIN.S4_H2'),
                  au_t('BAUSTEIN.S4_H3'),
                  sprintf(au_t('BAUSTEIN.S4_H4'), au_t('EINST.L_GPS_EIN')),
                  sprintf(au_t('BAUSTEIN.S4_H5'), au_t('EINST.L_TAKT_WARTUNG')),
                  au_t('BAUSTEIN.S4_H6'))),
    );
}

/**
 * Ein Text der Baustein-Seiten fuer die Ausgabe: die Namen der Vorlagen (Behaelter "Audi 1 ...", Befehle AUDI_1_... und "AUDI 1 ...", "Fahrzeug 1") auf das
 * gezeigte Fahrzeug gerechnet - wie die Vorlagen-Knoepfe je Fahrzeug (Entwurf Welle 17 au, Abschnitt 4: die
 * Nummer wird gerechnet, nicht abgeschrieben). Das Musterprojekt zeigt Fahrzeug 1.
 */
function au_bs_text($s, $nr)
{
    $s = (string) $s;
    $nr = (int) $nr;
    if ($nr === 1) {
        return $s;
    }
    return str_replace(array('AUDI_1_', 'AUDI 1 ', 'Audi 1 ', 'Fahrzeug 1', 'vehicle 1'),
                       array('AUDI_' . $nr . '_', 'AUDI ' . $nr . ' ', 'Audi ' . $nr . ' ', 'Fahrzeug ' . $nr,
                             'vehicle ' . $nr), $s);
}

// Gezeigt wird das Fahrzeug mit der kleinsten Nummer (ohne Fahrzeug: 1, wie das Musterprojekt).
$au_bnr = 1;
if ($au_fahrzeuge) {
    $au_bnr = max(1, min(99, (int) min(array_map('intval', array_keys($au_fahrzeuge)))));
}
?>

<div class="sm-step"><b><?= au_e(au_t('LOX.S8_TITEL')) ?></b><br>
<?= au_t('LOX.S8_TEXT') ?>
<?php foreach (au_bausteinseiten() as $au_bs) { ?>
<h4 class="sm-h4"><?= au_e($au_bs['kopf']) ?></h4>
<div class="sm-hinweis"><b><?= au_e(au_t('BAUSTEIN.SCHRITTE_TITEL')) ?></b>
<ol class="sm-schritte">
<?php foreach ($au_bs['schritte'] as $au_bx) { ?>
<li><?= au_e(au_bs_text($au_bx, $au_bnr)) ?></li>
<?php } ?>
</ol></div>
<table class="sm-tbl">
<tr><th>#</th><th><?= au_e(au_t('LOX.T_BAUSTEIN')) ?></th><th><?= au_e(au_t('LOX.T_NAMENSVORSCHLAG')) ?></th>
    <th><?= au_e(au_t('LOX.T_PARAMETER')) ?></th><th><?= au_e(au_t('LOX.T_EINGAENGE')) ?></th></tr>
<?php foreach ($au_bs['zeilen'] as $au_i => $au_bz) {
    /* Jede Zeile traegt ihre Prozentzeichen verdoppelt (%%); sprintf() ohne Argumente macht daraus eines
     * (einheitliche Form der Auto-Linien, Welle Bild 17). */
    $au_c = array_pad(explode(' | ', au_bs_text(sprintf($au_bz), $au_bnr), 4), 4, ''); ?>
<tr><td><?= (int) $au_i + 1 ?></td><td><?= au_e($au_c[0]) ?></td><td><?= au_e($au_c[1]) ?></td>
    <td><?= au_e($au_c[2]) ?></td><td><?= au_e($au_c[3]) ?></td></tr>
<?php } ?>
</table>
<div class="sm-warnung"><b><?= au_e(au_t('BAUSTEIN.HINWEISE_TITEL')) ?></b>
<ul class="sm-schritte">
<?php foreach ($au_bs['hinweise'] as $au_bx) { ?>
<li><?= au_e(au_bs_text($au_bx, $au_bnr)) ?></li>
<?php } ?>
</ul></div>
<figure class="sm-bild">
<img src="<?= au_e($au_bs['bild']) ?>" alt="<?= au_e(au_t('LOX.BILD_ALT')) ?>" loading="lazy">
<figcaption><?= au_e(sprintf(au_t('LOX.BILD_UNTERSCHRIFT'), $au_bs['kopf'])) ?></figcaption>
</figure>
<div class="sm-hilfe"><?= au_t('LOX.MUSTERPROJEKT') ?></div>
<?php } ?>
</div>

<div class="sm-step"><b><?= au_e(au_t('LOX.S9_TITEL')) ?></b><br>
<?= au_t('LOX.S9_TEXT') ?>
<table class="sm-tbl">
<tr><th><?= au_e(au_t('LOX.T_PRUEFUNG')) ?></th><th><?= au_e(au_t('LOX.T_ERWARTUNG')) ?></th></tr>
<tr><td><span class="sm-mono"><?= au_e($au_basis) ?>?token=<?= au_e($au_token) ?>&amp;aktion=status</span></td>
    <td><span class="sm-mono">AUDI;OK=1;SOC=...</span></td></tr>
<tr><td><span class="sm-mono"><?= au_e($au_basis) ?>?aktion=status</span></td>
    <td><span class="sm-mono">FEHLER;OK=0;GRUND=TOKEN</span> (HTTP 403)</td></tr>
<tr><td><span class="sm-mono"><?= au_e($au_basis) ?>?token=<?= au_e($au_token) ?>&amp;aktion=quatsch</span></td>
    <td><span class="sm-mono">FEHLER;OK=0;GRUND=UNBEKANNTE_AKTION</span> (HTTP 400)</td></tr>
<tr><td><span class="sm-mono"><?= au_e($au_basis) ?>?token=<?= au_e($au_token) ?>&amp;aktion=wecken</span></td>
    <td><span class="sm-mono">FEHLER;OK=0;GRUND=LESETOKEN_SCHALTET_NICHT</span> (HTTP 403)</td></tr>
</table>
</div>
</div>

<!-- ================= Reiter: Ladevorgaenge ================= -->
<div class="sm-seite<?= $au_tab === 'tab-ladungen' ? ' sm-active' : '' ?>" id="tab-ladungen">
<div class="sm-legende">
<span><i class="sm-punkt sm-b-lesen"></i> <?= au_t('LEGENDE.LESEN') ?></span>
</div>
<h2><?= au_e(au_t('LADUNG.H_TITEL')) ?></h2>
<p class="sm-hilfe"><?= au_t('LADUNG.ERKLAERUNG') ?></p>
<?php if ((int) $au_cfg['kapazitaet'] === 0) { ?>
<div class="sm-warnung"><?= au_t('LADUNG.OHNE_KAPAZITAET') ?></div>
<?php } ?>
<?php if (!$au_ladungen) { ?>
<div class="sm-hinweis"><?= au_t('LADUNG.LEER') ?></div>
<?php } else { ?>
<table class="sm-tbl">
<tr><th><?= au_e(au_t('LADUNG.T_FAHRZEUG')) ?></th><th><?= au_e(au_t('LADUNG.T_START')) ?></th>
    <th><?= au_e(au_t('LADUNG.T_ENDE')) ?></th><th><?= au_e(au_t('LADUNG.T_DAUER')) ?></th>
    <th><?= au_e(au_t('LADUNG.T_SOC')) ?></th><th><?= au_e(au_t('LADUNG.T_KWH')) ?></th>
    <th><?= au_e(au_t('LADUNG.T_KM')) ?></th><th><?= au_e(au_t('LADUNG.T_KOSTEN')) ?></th>
    <th><?= au_e(au_t('LADUNG.T_PREIS')) ?></th></tr>
<?php $au_summe = 0.0; foreach ($au_ladungen as $au_l) {
    if ($au_l['kwh'] !== null) { $au_summe += (float) $au_l['kwh']; } ?>
<tr><td><?= au_e($au_l['fahrzeug']) ?></td>
    <td><?= au_e(date('d.m.Y H:i', $au_l['start'])) ?></td>
    <td><?= au_e(date('d.m.Y H:i', $au_l['ende'])) ?></td>
    <td><?= $au_l['dauer'] === null ? '&ndash;' : (int) $au_l['dauer'] . ' min' ?></td>
    <td><?= $au_l['soc_start'] === null ? '&ndash;' : au_e($au_l['soc_start']) . ' &rarr; ' . au_e($au_l['soc_ende']) . ' %' ?></td>
    <td><?= $au_l['kwh'] === null ? '<span class="sm-leer">&ndash;</span>' : au_e($au_l['kwh']) . ' kWh' ?></td>
    <td><?= $au_l['km'] === null ? '&ndash;' : au_e($au_l['km']) . ' km' ?></td>
    <td><?= $au_l['kosten'] === null ? '&ndash;' : au_e(number_format((float) $au_l['kosten'], 2, ',', '')) . ' &euro;' ?></td>
    <td><?= $au_l['preis'] === null ? '&ndash;' : au_e(number_format((float) $au_l['preis'], 1, ',', '')) . ' ct' ?></td></tr>
<?php } ?>
</table>
<p class="sm-hilfe"><?= au_e(sprintf(au_t('LADUNG.SUMME'), count($au_ladungen), round($au_summe, 2))) ?></p>
<?php } ?>

<h2><?= au_e(au_t('LADUNG.H_VERLAUF')) ?></h2>
<p class="sm-hilfe"><?= au_t('LADUNG.VERLAUF_ERKLAERUNG') ?></p>
<div class="sm-knopfreihe">
<?php foreach ($au_nummern as $au_nr2) { ?>
  <form action="index.php" method="post">
    <?php au_formfelder('tab-ladungen', $au_ftoken); ?>
    <button data-role="none" class="sm-btn sm-b-lesen" type="submit" name="verlauf_csv" value="<?= au_e($au_nr2) ?>"><?= au_e(sprintf(au_t('LADUNG.K_CSV'), $au_nr2)) ?></button>
  </form>
<?php } ?>
  <a class="sm-btn sm-b-lesen" href="<?= au_e($au_basis) ?>?token=<?= au_e($au_token) ?>&amp;aktion=ladungen" target="_blank"><?= au_e(au_t('LADUNG.K_ENDPUNKT')) ?></a>
</div>
</div>

<!-- ================= Reiter: Test ================= -->
<div class="sm-seite<?= $au_tab === 'tab-test' ? ' sm-active' : '' ?>" id="tab-test">
<div class="sm-legende">
<span><i class="sm-punkt sm-b-lesen"></i> <?= au_t('LEGENDE.LESEN') ?></span>
<span><i class="sm-punkt sm-b-technik"></i> <?= au_t('LEGENDE.TECHNIK') ?></span>
<span><i class="sm-punkt sm-b-aktion"></i> <?= au_t('LEGENDE.AKTION') ?></span>
</div>
<h2><?= au_e(au_t('TEST.H_SELBSTPRUEFUNG')) ?></h2>
<p class="sm-hilfe"><?= au_t('TEST.EINLEITUNG') ?></p>
<table class="sm-tbl">
<tr><th style="width:36px;">&nbsp;</th><th><?= au_e(au_t('TEST.T_FRAGE')) ?></th><th><?= au_e(au_t('TEST.T_BEFUND')) ?></th></tr>
<?php foreach (au_pruefungen(array('quelle' => (string) @file_get_contents(__FILE__),
                                   'liste' => array_keys($au_reiter))) as $au_z) { ?>
<tr><td style="text-align:center;"><?php
    if (isset($au_z['uhr'])) { echo uhr_zeichen($au_z['uhr']); }
    elseif ($au_z['stand'] === 1) { echo '<span class="sm-an">&#10004;</span>'; }
    elseif ($au_z['stand'] === 0) { echo '<span class="sm-aus">&#10008;</span>'; }
    else { echo '<span style="color:#888;">&#9679;</span>'; }
?></td><td><?= $au_z['frage'] ?></td><td><?= $au_z['antwort'] ?></td></tr>
<?php } ?>
</table>

<h3><?= au_e(au_t('TEST.H_LESEN')) ?></h3>
<div class="sm-knopfreihe">
  <a class="sm-btn sm-b-lesen" href="<?= au_e($au_basis) ?>?token=<?= au_e($au_token) ?>&amp;aktion=status&amp;fahrzeug=1" target="_blank"><?= au_e(au_t('TEST.K_STATUS')) ?></a>
  <a class="sm-btn sm-b-lesen" href="<?= au_e($au_basis) ?>?token=<?= au_e($au_token) ?>&amp;aktion=laden&amp;fahrzeug=1" target="_blank"><?= au_e(au_t('TEST.K_LADEN')) ?></a>
  <a class="sm-btn sm-b-lesen" href="<?= au_e($au_basis) ?>?token=<?= au_e($au_token) ?>&amp;aktion=wartung&amp;fahrzeug=1" target="_blank"><?= au_e(au_t('TEST.K_WARTUNG')) ?></a>
  <a class="sm-btn sm-b-lesen" href="<?= au_e($au_basis) ?>?token=<?= au_e($au_token) ?>&amp;aktion=position&amp;fahrzeug=1" target="_blank"><?= au_e(au_t('TEST.K_POSITION')) ?></a>
  <a class="sm-btn sm-b-lesen" href="<?= au_e($au_basis) ?>?token=<?= au_e($au_token) ?>&amp;aktion=text&amp;fahrzeug=1" target="_blank"><?= au_e(au_t('TEST.K_TEXT')) ?></a>
  <a class="sm-btn sm-b-lesen" href="<?= au_e($au_basis) ?>?token=<?= au_e($au_token) ?>&amp;aktion=fahrzeuge" target="_blank"><?= au_e(au_t('TEST.K_FAHRZEUGE')) ?></a>
</div>

<h3><?= au_e(au_t('TEST.H_TECHNIK')) ?></h3>
<div class="sm-knopfreihe">
  <form action="index.php" method="post">
    <?php au_formfelder('tab-test', $au_ftoken); ?>
    <button data-role="none" class="sm-btn sm-b-technik" type="submit" name="selbsttest" value="1"><?= au_e(au_t('TEST.K_SELBSTTEST')) ?></button>
  </form>
  <a class="sm-btn sm-b-technik" href="<?= au_e($au_basis) ?>?token=<?= au_e($au_token) ?>&amp;aktion=roh" target="_blank"><?= au_e(au_t('TEST.K_ROH')) ?></a>
</div>
<?php if ($au_testausgabe !== '') { ?>
<div class="sm-pre"><?= au_e($au_testausgabe) ?></div>
<?php } ?>

<h3><?= au_e(au_t('TEST.H_ANSAGE')) ?></h3>
<p class="sm-hilfe"><?= au_e(au_t('TEST.ANSAGE_TEST_TEXT')) ?></p>
<div class="sm-knopfreihe">
  <form action="index.php" method="post">
    <?php au_formfelder('tab-test', $au_ftoken); ?>
    <button data-role="none" class="sm-btn sm-b-aktion" type="submit" name="ansage_test" value="1"><?= au_e(au_t('TEST.K_ANSAGE_TEST')) ?></button>
<?php /* Welle Mehrfach-Ziele (Sprachmodul 1.2.1): je weiteres Ziel ein Knopf "Testansage an Ziel n (Geraet (Plugin))";
   ohne weitere Ziele nichts. */
if (au_mit_zielen()) { echo ansage_testknoepfe_html(au_tts(), au_ansage_k(), array('klasse' => 'sm-btn sm-b-aktion')); } ?>
  </form>
<?= au_ansage_lage_html() ?>
</div>

<h3><?= au_e(au_t('TEST.H_SCHALTEN')) ?></h3>
<div class="sm-warnung"><?= au_t('TEST.SCHALTEN_WARNUNG') ?></div>
<?php if (empty($au_cfg['steuerung_ein'])) { ?>
<div class="sm-hinweis"><?= au_t('TEST.SCHALTEN_GESPERRT') ?></div>
<?php } ?>
<form action="index.php" method="post">
<?php au_formfelder('tab-test', $au_ftoken); ?>
<div class="sm-feld">
  <label style="display:inline-flex;align-items:center;gap:8px;">
    <input data-role="none" type="checkbox" name="test_probe" value="1">
    <?= au_e(au_t('TEST.L_PROBE')) ?>
  </label>
  <div class="sm-hilfe"><?= au_t('TEST.H_PROBE') ?></div>
</div>
<div class="sm-feld">
  <label for="test_fahrzeug"><?= au_e(au_t('TEST.L_FAHRZEUG')) ?></label>
  <input data-role="none" type="number" id="test_fahrzeug" name="test_fahrzeug" value="1" min="1" max="99">
</div>
<div class="sm-feld">
  <label for="test_temp"><?= au_e(au_t('TEST.L_TEMP')) ?></label>
  <input data-role="none" type="text" id="test_temp" name="test_temp" value="<?= (int) $au_cfg['temp_min'] ?>">
  <div class="sm-hilfe"><?= au_t('TEST.H_TEMP') ?></div>
</div>
<div class="sm-feld">
  <label for="test_prozent"><?= au_e(au_t('TEST.L_PROZENT')) ?></label>
  <input data-role="none" type="number" id="test_prozent" name="test_prozent" value="80" min="10" max="100">
  <div class="sm-hilfe"><?= au_t('TEST.H_PROZENT') ?></div>
</div>
<div class="sm-feld">
  <label for="test_ampere"><?= au_e(au_t('TEST.L_AMPERE')) ?></label>
  <select data-role="none" id="test_ampere" name="test_ampere">
    <option value="5">5 A</option>
    <option value="6">6 A</option>
    <option value="10">10 A</option>
    <option value="13">13 A</option>
    <option value="16" selected>16 A</option>
    <option value="32">32 A</option>
  </select>
  <div class="sm-hilfe"><?= au_t('TEST.H_AMPERE') ?></div>
</div>
<div class="sm-knopfreihe">
  <button data-role="none" class="sm-btn sm-b-aktion" type="submit" name="test" value="abruf"><?= au_e(au_t('TEST.K_ABRUF')) ?></button>
  <button data-role="none" class="sm-btn sm-b-aktion" type="submit" name="test" value="klima_start"><?= au_e(au_t('TEST.K_KLIMA_EIN')) ?></button>
  <button data-role="none" class="sm-btn sm-b-aktion" type="submit" name="test" value="klima_stop"><?= au_e(au_t('TEST.K_KLIMA_AUS')) ?></button>
  <button data-role="none" class="sm-btn sm-b-aktion" type="submit" name="test" value="zieltemperatur"><?= au_e(au_t('TEST.K_ZIELTEMP')) ?></button>
  <button data-role="none" class="sm-btn sm-b-aktion" type="submit" name="test" value="laden_start"><?= au_e(au_t('TEST.K_LADEN_EIN')) ?></button>
  <button data-role="none" class="sm-btn sm-b-aktion" type="submit" name="test" value="laden_stop"><?= au_e(au_t('TEST.K_LADEN_AUS')) ?></button>
  <button data-role="none" class="sm-btn sm-b-aktion" type="submit" name="test" value="ladegrenze"><?= au_e(au_t('TEST.K_LADEGRENZE')) ?></button>
  <button data-role="none" class="sm-btn sm-b-aktion" type="submit" name="test" value="ladestrom"><?= au_e(au_t('TEST.K_LADESTROM')) ?></button>
  <button data-role="none" class="sm-btn sm-b-aktion" type="submit" name="test" value="scheibe_ein"><?= au_e(au_t('TEST.K_SCHEIBE_EIN')) ?></button>
  <button data-role="none" class="sm-btn sm-b-aktion" type="submit" name="test" value="scheibe_aus"><?= au_e(au_t('TEST.K_SCHEIBE_AUS')) ?></button>
  <button data-role="none" class="sm-btn sm-b-aktion" type="submit" name="test" value="wecken"><?= au_e(au_t('TEST.K_WECKEN')) ?></button>
  <button data-role="none" class="sm-btn sm-b-aktion" type="submit" name="test" value="spin_pruefen"><?= au_e(au_t('TEST.K_SPIN')) ?></button>
</div>

<h3><?= au_e(au_t('TEST.H_EINSTELLUNG')) ?></h3>
<p class="sm-hilfe"><?= au_t('TEST.EINSTELLUNG_ERKLAERUNG') ?></p>
<div class="sm-feld">
  <label for="test_einstellung"><?= au_e(au_t('TEST.L_EINSTELLUNG')) ?></label>
  <select data-role="none" id="test_einstellung" name="test_einstellung">
<?php foreach (au_einstellungen() as $au_en => $au_eb) { ?>
    <option value="<?= au_e($au_en) ?>"><?= au_e(au_klartext(au_t($au_eb))) ?></option>
<?php } ?>
  </select>
</div>
<div class="sm-feld">
  <label for="test_ewert"><?= au_e(au_t('TEST.L_EWERT')) ?></label>
  <select data-role="none" id="test_ewert" name="test_ewert">
    <option value="1"><?= au_e(au_t('ALLG.EIN')) ?></option>
    <option value="0"><?= au_e(au_t('ALLG.AUS')) ?></option>
  </select>
</div>
<div class="sm-knopfreihe">
  <button data-role="none" class="sm-btn sm-b-aktion" type="submit" name="test" value="einstellung"><?= au_e(au_t('TEST.K_EINSTELLUNG')) ?></button>
</div>

<h3><?= au_e(au_t('TEST.H_EINGRIFF')) ?></h3>
<div class="sm-fehler"><?= au_t('TEST.EINGRIFF_WARNUNG') ?></div>
<?php if (empty($au_cfg['gefahr_ein'])) { ?>
<div class="sm-hinweis"><?= au_t('TEST.EINGRIFF_GESPERRT') ?></div>
<?php } else { ?>
<div class="sm-feld">
  <label for="test_dauer"><?= au_e(au_t('TEST.L_DAUER')) ?></label>
  <input data-role="none" type="number" id="test_dauer" name="test_dauer" value="10" min="1" max="60">
  <div class="sm-hilfe"><?= au_t('TEST.H_DAUER') ?></div>
</div>
<div class="sm-knopfreihe">
  <button data-role="none" class="sm-btn sm-b-aktion" type="submit" name="test" value="verriegeln"><?= au_e(au_t('TEST.K_VERRIEGELN')) ?></button>
  <button data-role="none" class="sm-btn sm-b-aktion" type="submit" name="test" value="entriegeln"><?= au_e(au_t('TEST.K_ENTRIEGELN')) ?></button>
  <button data-role="none" class="sm-btn sm-b-aktion" type="submit" name="test" value="lichthupe"><?= au_e(au_t('TEST.K_LICHTHUPE')) ?></button>
  <button data-role="none" class="sm-btn sm-b-aktion" type="submit" name="test" value="hupe"><?= au_e(au_t('TEST.K_HUPE')) ?></button>
</div>
<?php } ?>
</form>

<div class="sm-warnung"><b><?= au_e(au_t('TEST.H_UNGEPRUEFT')) ?></b><br><?= au_t('TEST.UNGEPRUEFT') ?></div>
</div>

<!-- ================= Reiter: Logdateien ================= -->
<div class="sm-seite<?= $au_tab === 'tab-log' ? ' sm-active' : '' ?>" id="tab-log">
<div class="sm-legende">
<span><i class="sm-punkt sm-b-aktion"></i> <?= au_t('LEGENDE.AKTION_LOG') ?></span>
</div>
<h2><?= au_e(au_t('LOG.H_TITEL')) ?></h2>
<?php
if (class_exists('LBWeb', false) && method_exists('LBWeb', 'loglist_html')) {
    echo LBWeb::loglist_html();
}
?>
<p class="sm-hilfe"><?= au_t('LOG.ERKLAERUNG') ?><br>
<span class="sm-mono"><?= au_e($au_p['log']) ?></span></p>
<?php if ($au_logzeilen) { ?>
<div class="sm-log"><?= au_e(implode("\n", $au_logzeilen)) ?></div>
<?php } else { ?>
<div class="sm-hinweis"><?= au_t('LOG.LEER') ?></div>
<?php } ?>
<?php foreach (array('befehle_start.log', 'cron.err') as $au_ld) {
    $au_lz = au_log_ende($au_p['logdir'] . '/' . $au_ld, 40);
    if ($au_lz) { ?>
<h3><span class="sm-mono"><?= au_e($au_ld) ?></span></h3>
<div class="sm-log"><?= au_e(implode("\n", array_reverse($au_lz))) ?></div>
<?php } } ?>
<div class="sm-knopfreihe">
  <form action="index.php" method="post">
    <?php au_formfelder('tab-log', $au_ftoken); ?>
    <button data-role="none" class="sm-btn sm-b-aktion" type="submit" name="log_leeren" value="1"><?= au_e(au_t('LOG.K_LEEREN')) ?></button>
  </form>
</div>
</div>

</div><!-- /sm-wrap -->

<script>
(function () {
	var reiter = document.querySelectorAll('.sm-tab');
	function zeige(id) {
		reiter.forEach(function (r) { r.classList.toggle('sm-active', r.dataset.ziel === id); });
		document.querySelectorAll('.sm-seite').forEach(function (s) { s.classList.toggle('sm-active', s.id === id); });
		document.querySelectorAll('input[name="activetab"]').forEach(function (f) { f.value = id; });
		if (history.replaceState) { history.replaceState(null, '', 'index.php?form=' + id.replace('tab-', '')); }
	}
	reiter.forEach(function (r) {
		r.addEventListener('click', function (e) { e.preventDefault(); zeige(r.dataset.ziel); });
	});
	zeige(<?= json_encode($au_tab) ?>);
})();
</script>
<script src="beschriftung.js?v=<?= (int) @filemtime(__DIR__ . '/beschriftung.js') ?>" defer></script>
<?php
if ($au_rahmen) {
    LBWeb::lbfooter();
}
