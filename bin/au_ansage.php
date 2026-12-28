<?php
/**
 * Audi Connect - Ansage auf Zuruf des Abrufdienstes (Nr. 36 b, Stufe 2, seit 0.9.25)
 *
 * Aufruf:  php au_ansage.php <Pluginordner>      (Auftrag als JSON auf der Standardeingabe)
 *
 * Der Dienst bin/audi.py ist in Python geschrieben; die gemeinsame Sprachausgabe
 * der Plugins dieses Hauses (sprachausgabe.php neben au_lib.php) gibt es nur in
 * PHP. Diese Bruecke nimmt einen Anlass entgegen, baut den Satz aus der
 * Sprachdatei (Abschnitt AU_ANSAGE) und spricht ihn mit ansage_cli() ueber die
 * eingestellte Ausgabeart (Block tts der Konfiguration, ab Werk aus).
 *
 * Der Auftrag kommt auf der STANDARDEINGABE, nie auf der Kommandozeile - die
 * sieht jeder in der Prozessliste:
 *   {"anlass": "laden_fertig", "nr": 1, "name": "e-tron", "soc": 80, "grenze": 80}
 * Angenommen werden nur die Anlaesse aus au_ansage_anlaesse(); der Satz entsteht
 * hier, der Dienst schickt keinen freien Text.
 *
 * Antwort: EINE Zeile ohne Text und ohne Token, z. B.
 *   ANSAGE;STAND=1;ART=musicserver;KENNUNG=-;HTTP=200;ZEICHEN=39
 * Mit weiteren Ausgabezielen (seit 0.9.30, Stamm 1.2.1, Welle Mehrfach-Ziele) sprechen alle gleichzeitig, jedes
 * hoechstens 'frist' = 20 s (au_ansage_k()); die Zeile traegt dann zusaetzlich ;ZIELE=x/y - der Dienst liest nur
 * die Felder, die er kennt (B8).
 * Rueckgabewert wie ansage_cli(): 0 gesendet, 1 gescheitert, 3 nichts gesendet
 * ohne Fehler (Ausgabe aus), 2 Aufruf falsch. 1 auch, wenn die Bibliothek fehlt.
 *
 * Der Pluginordner wird mitgegeben wie bei den *_notify.php-Stuecken anderer
 * Linien: dem Dienst koennen die LoxBerry-Umgebungsvariablen fehlen, und bei
 * einer Zweitinstallation heisst der Ordner audiconnect_01.
 */

error_reporting(E_ALL & ~E_DEPRECATED & ~E_NOTICE);

if (PHP_SAPI !== 'cli') {
    http_response_code(403);
    echo "ANSAGE;OK=0;GRUND=KEIN_ENDPUNKT\n";
    exit;
}

/* Den LoxBerry-Wurzelordner ohne festen Systempfad bestimmen - dieselbe Regel
 * wie au_lib.php. DIESER BLOCK STEHT VOR SEINEM AUFRUF: PHP zieht Funktionen in
 * einem if-Block nicht vor. */
if (!function_exists('lb_wurzel_ermitteln')) {
    function lb_wurzel_ermitteln()
    {
        $d = __DIR__;
        for ($i = 0; $i < 8; $i++) {
            if (is_dir($d . '/config/plugins') && is_dir($d . '/data/plugins')
                && is_file($d . '/config/system/general.json')) {
                return $d;
            }
            $eltern = dirname($d);
            if ($eltern === $d) { break; }
            $d = $eltern;
        }
        return '';
    }
}

$au_home = getenv('LBHOMEDIR');
if (!$au_home || !is_dir($au_home . '/config/plugins') || !is_dir($au_home . '/data/plugins')) {
    $au_home = lb_wurzel_ermitteln();
}
$au_paket = isset($argv[1]) ? preg_replace('/[^A-Za-z0-9_\-]/', '', (string) $argv[1]) : '';
if ($au_paket === '') {
    $au_paket = preg_replace('/[^A-Za-z0-9_\-]/', '', basename(rtrim((string) getenv('LBPPLUGINDIR'), '/')));
}
if ($au_paket === '') {
    $au_paket = 'audiconnect';
}

/* Die Bibliothek: installiert unter <home>/webfrontend/html/plugins/<ordner>/,
 * im Archiv unter ../webfrontend/html/. */
$au_lib = '';
foreach (array(
    $au_home ? $au_home . '/webfrontend/html/plugins/' . $au_paket . '/au_lib.php' : '',
    dirname(__DIR__) . '/webfrontend/html/au_lib.php',
) as $au_kandidat) {
    if ($au_kandidat !== '' && is_file($au_kandidat)) {
        $au_lib = $au_kandidat;
        break;
    }
}
if ($au_lib === '') {
    fwrite(STDERR, "au_lib.php nicht gefunden - es wurde nichts angesagt.\n");
    echo "ANSAGE;STAND=0;KENNUNG=BIBLIOTHEK\n";
    exit(1);
}
/* Die Sprache des LoxBerry (Base.Lang) kennt erst LBSystem. */
if ($au_home && is_file($au_home . '/libs/phplib/loxberry_system.php')) {
    require_once $au_home . '/libs/phplib/loxberry_system.php';
}
require_once $au_lib;

$au_roh = stream_get_contents(STDIN);
$au_d = is_string($au_roh) && strlen($au_roh) <= 4096 ? json_decode($au_roh, true) : null;
/* 0.9.51 (Entscheidung des Hausherrn 22.11.2026, Sprachmodul 1.5.0): die Frage des Dienstes nach der Nachtruhe fuer heute (Kabelwarnung) - der
 * gemeinsame Weg ueber diese Bruecke und das Sprachmodul, kein Nachbau in Python. Antwort EINE Zeile
 * REGELN;AN=0|1;VON=HH:MM;BIS=HH:MM;NACHT=0|1 (an Nicht-Schultagen mit dem spaeteren Ende), Rueckgabe 0. */
if (is_array($au_d) && isset($au_d['frage']) && $au_d['frage'] === 'regeln_heute') {
    $au_rg = au_ansage_regeln(au_config(false));
    if (function_exists('ansage_regeln_heute_lesen')) { list($au_rg) = ansage_regeln_heute_lesen($au_rg, au_ansage_k()); }
    echo 'REGELN;AN=' . (empty($au_rg['nachtruhe']) ? 0 : 1) . ';VON=' . $au_rg['von'] . ';BIS=' . $au_rg['bis']
        . ';NACHT=' . (ansage_nachtruhe($au_rg, time()) ? 1 : 0) . "\n";
    exit(0);
}
/* Die Frage des Dienstes, ob eine Ansage ueberhaupt jemand hoeren kann: Antwort EINE Zeile HOERBAR;AN=0|1, Rueckgabe 0. */
if (is_array($au_d) && isset($au_d['frage']) && $au_d['frage'] === 'hoerbar') {
    $au_kf = au_config(false);
    echo 'HOERBAR;AN=' . (ansage_hoerbar(au_tts_von($au_kf), au_ansage_regeln($au_kf), au_ansage_k()) ? 1 : 0) . "\n";
    exit(0);
}
/* "seit": der erste Versuch eines Auftrags. Blieb die Antwort aus, kommt er noch einmal; ging er schon hinaus oder wartet er im Modul,
 * bleibt es dabei (Kennung SCHON). */
$au_seit = is_array($au_d) && isset($au_d['seit']) && is_int($au_d['seit']) ? $au_d['seit'] : 0;
/* Die Frage des Dienstes nach au_meld_nachholen(): nachholen 2 = die Stoerung wird gerade gelegt, 1 = sie haelt an, 0 = vorbei.
 * Antwort EINE Zeile NACHHOLEN;WEG=<a, m, ma oder leer>;OFFEN=0|1 (1: eine Sperre haelt sie zurueck), Rueckgabe 0. */
if (is_array($au_d) && isset($au_d['nachholen'], $au_d['anlass'], $au_d['nr']) && is_int($au_d['nachholen']) && is_int($au_d['nr'])
    && is_string($au_d['anlass']) && (isset(au_ansage_anlaesse()[$au_d['anlass']]) || array_key_exists($au_d['anlass'], au_meld_anlaesse()))) {
    $au_ns = $au_d['anlass'] . '|' . $au_d['nr'];
    $au_nw = au_meld_nachholen($au_ns, $au_d['nachholen'], $au_seit > 0 ? $au_seit : time());
    $au_no = json_decode((string) @file_get_contents(meld_ort(au_paths()['datadir'] . '/meldung_stand.json')), true);
    echo 'NACHHOLEN;WEG=' . $au_nw . ';OFFEN=' . (isset($au_no['o'][$au_ns]) ? 1 : 0) . "\n";
    exit(0);
}
/* 0.9.52 (Entscheidung des Hausherrn 24.11.2026, F1 "Abloesen"): eine Meldung an SignalBot ueber das gemeinsame Modul -
 * der Dienst gibt Anlass, Fahrzeugnummer und Text; Haken, Sperre (60 min je Anlass und Fahrzeug), Bremse und Versand
 * stehen im Modul. Antwort EINE Zeile MELDUNG;REGEL=<r>;LAGE=<l>, Rueckgabe 0 (2 bei einem unbrauchbaren Auftrag). */
if (is_array($au_d) && isset($au_d['meldung']) && is_string($au_d['meldung'])) {
    $au_ma = (isset($au_d['anlass']) && is_string($au_d['anlass'])) ? $au_d['anlass'] : '';
    $au_mn = (isset($au_d['nr']) && is_int($au_d['nr'])) ? $au_d['nr'] : 0;
    if (!array_key_exists($au_ma, au_meld_anlaesse()) || trim($au_d['meldung']) === '' || strlen($au_d['meldung']) > 2000) {
        echo "MELDUNG;REGEL=AUFRUF;LAGE=-\n";
        exit(2);
    }
    if (strpos(meld_seither($au_ma . '|' . $au_mn, $au_seit, au_paths()['datadir']), 'm') !== false) {
        echo "MELDUNG;REGEL=SCHON;LAGE=-\n";
        exit(0);
    }
    $au_mr = au_meld_senden(array(array('schluessel' => $au_ma . '|' . $au_mn, 'anlass' => $au_ma, 'text' => $au_d['meldung'])), au_config(false));
    $au_ml = (is_array($au_mr) && is_array($au_mr['q']) && isset($au_mr['q']['lage'])) ? (string) $au_mr['q']['lage'] : '-';
    echo 'MELDUNG;REGEL=' . (is_array($au_mr) ? ($au_mr['regel'] !== '' ? $au_mr['regel'] : 'GESENDET') : 'AUS')
        . ';LAGE=' . preg_replace('/[^a-z_-]/', '', $au_ml) . "\n";
    exit(0);
}
$au_anlaesse = au_ansage_anlaesse();
$au_zahl = function ($w) {
    if ($w === null) { return null; }
    if (!is_int($w) && !is_float($w)) { return false; }
    $i = (int) round((float) $w);
    return ($i >= 0 && $i <= 100) ? $i : false;
};
$au_ok = is_array($au_d)
    && isset($au_d['anlass']) && is_string($au_d['anlass']) && isset($au_anlaesse[$au_d['anlass']])
    && isset($au_d['nr']) && is_int($au_d['nr']) && $au_d['nr'] >= 0 && $au_d['nr'] <= 99
    && (!isset($au_d['name']) || is_string($au_d['name']));
$au_soc = $au_ok ? $au_zahl(isset($au_d['soc']) ? $au_d['soc'] : null) : false;
$au_grenze = $au_ok ? $au_zahl(isset($au_d['grenze']) ? $au_d['grenze'] : null) : false;
if (!$au_ok || $au_soc === false || $au_grenze === false) {
    fwrite(STDERR, "Auftrag fehlt, ist kein JSON oder nennt einen unbekannten Anlass.\n");
    echo "ANSAGE;STAND=0;KENNUNG=AUFRUF\n";
    exit(2);
}
/* Der Fahrzeugname kommt aus dem Konto; nur Steuerzeichen fallen weg, und er
 * wird auf 60 Zeichen begrenzt - er wird gesprochen, nicht gespeichert. */
$au_name = isset($au_d['name']) ? trim((string) preg_replace('/[\x00-\x1F\x7F]/u', ' ', $au_d['name'])) : '';
if (preg_match('//u', $au_name) !== 1) {
    $au_name = '';
}
if (function_exists('mb_substr')) {
    $au_name = mb_substr($au_name, 0, 60, 'UTF-8');
} elseif (strlen($au_name) > 60) {
    $au_name = '';
}

$au_text = au_ansage_satz($au_d['anlass'], $au_d['nr'], $au_name, $au_soc, $au_grenze);
/* Stamm 1.3.2 (Welle S4): Sperre, Nachtruhe und Schalter "Ansagen aus" stehen im Stamm. Die Bruecke legt nur hin, gesprochen wird in einem eigenen
 * Vorgang: Der Dienst wartet nicht auf Lautsprecher. Die Antwortzeile bleibt in der Form: STAND=1 heisst hier hingelegt. Rueckgabe 0 hingelegt, 3 Ausgabe aus. */
$au_kf = au_config(false);
$au_ausgabe = au_tts_von($au_kf);
if ((string) $au_ausgabe['mode'] === 'aus') {
    echo "ANSAGE;STAND=-1;ART=aus;KENNUNG=AUS;HTTP=0;ZEICHEN=0\n";
    exit(3);
}
if (strpos(meld_seither(($au_d['anlass'] === 'kabel_vergessen' ? 'kabel' : $au_d['anlass']) . '|' . $au_d['nr'], $au_seit, au_paths()['datadir']), 'a') !== false) {
    echo "ANSAGE;STAND=1;ART=gelegt;KENNUNG=SCHON;HTTP=0;ZEICHEN=0\n";
    exit(0);
}
au_ansage_token_pflegen($au_kf);
au_ansage_legen(array(array('schluessel' => ($au_d['anlass'] === 'kabel_vergessen' ? 'kabel' : $au_d['anlass']) . '|' . $au_d['nr'], 'text' => $au_text)));
echo 'ANSAGE;STAND=1;ART=gelegt;KENNUNG=GELEGT;HTTP=0;ZEICHEN=' . strlen((string) $au_text) . "\n";
exit(0);
