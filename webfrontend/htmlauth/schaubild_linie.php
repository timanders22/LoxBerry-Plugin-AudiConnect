<?php
/** Schaubild der Linie: was gezeigt und bedient wird. Zeichnen, Pruefen und Senden macht schaubild.php. */
if (!function_exists('au_config')) {
    $au_sb = basename(dirname(__DIR__)) === 'plugins' ? dirname(__DIR__, 3) . '/html/plugins/' . basename(__DIR__) : dirname(__DIR__) . '/html';
    require_once $au_sb . '/au_lib.php';
}
if (PHP_SAPI !== 'cli' && realpath((string) $_SERVER['SCRIPT_FILENAME']) === realpath(__FILE__)) { http_response_code(403); exit; }

if (!function_exists('au_schaubild')) {

/** Eine gespeicherte Zahl oder null. */
function au_schaubild_zahl(array $f, $k)
{
    return isset($f[$k]) && is_numeric($f[$k]) && is_finite((float) $f[$k]) ? $f[$k] + 0 : null;
}

/** 1, 0 oder null (keine Angabe). */
function au_schaubild_ja(array $f, $k)
{
    $w = au_schaubild_zahl($f, $k);
    return $w === null || ($w != 0 && $w != 1) ? null : (int) $w;
}

function au_schaubild_mit($wert, $einheit, $stellen = 0)
{
    return schaubild_mit($wert, array('einheit' => $einheit, 'stellen' => $stellen), array('t' => 'au_t'));
}

function au_schaubild_uhr($ts)
{
    return date(date('Ymd', $ts) === date('Ymd') ? 'H:i' : 'd.m. H:i', $ts);
}

/** Offen (1), zu (0) oder ohne Angabe (null) je Stelle; dazu die offenen Teile, die das Bild nicht zeigt. */
function au_schaubild_stellen(array $orte, $offen, $zahl, $namen)
{
    $aus = array_fill_keys(array_values($orte), null);
    if ($offen === null && $zahl === null) { return array($aus, ''); }
    if ($offen !== 1 && !$zahl) { return array(array_fill_keys(array_values($orte), 0), ''); }
    $n = array_filter(array_map('trim', explode(',', is_string($namen) ? $namen : '')), 'strlen');
    if (!$n) {
        foreach (array('vl', 'vr', 'hl', 'hr') as $o) { $aus[$o] = 1; }
        return array($aus, '');
    }
    $aus = array_fill_keys(array_values($orte), 0);
    $rest = array();
    foreach ($n as $x) {
        $k = strtolower(preg_replace('/[^A-Za-z]/', '', $x));
        if (isset($orte[$k])) { $aus[$orte[$k]] = 1; } else { $rest[] = $k === 'sunroof' ? au_t('BILD.DACH') : $x; }
    }
    return array($aus, implode(', ', $rest));
}

function au_schaubild_stand() { $l = au_loxone(); return isset($l['ts']) && is_numeric($l['ts']) && $l['ts'] > 0 ? (int) $l['ts'] : null; }

function au_schaubild_takt(array $c) { return is_numeric($c['intervall']) ? (int) $c['intervall'] : 300; }

/** Die Fahrzeuge des Abbilds in einheitlicher Form, Schluessel = feste Nummer. */
function au_schaubild_fahrzeuge(array $c)
{
    $aus = array();
    $orte = array('frontleft' => 'vl', 'frontright' => 'vr', 'rearleft' => 'hl', 'rearright' => 'hr');
    foreach (au_fahrzeuge() as $nr => $f) {
        if (!is_array($f)) { continue; }
        $z = function ($k) use ($f) { return au_schaubild_zahl($f, $k); };
        $j = function ($k) use ($f) { return au_schaubild_ja($f, $k); };
        list($t, $tr) = au_schaubild_stellen($orte + array('bonnet' => 'haube', 'trunk' => 'klappe'), $j('tueren_offen'), $z('tueren_anzahl'), isset($f['tueren_namen']) ? $f['tueren_namen'] : '');
        list($w, $wr) = au_schaubild_stellen($orte, $j('fenster_offen'), $z('fenster_anzahl'), isset($f['fenster_namen']) ? $f['fenster_namen'] : '');
        $modell = isset($f['modell']) ? trim((string) $f['modell']) : '';
        $name = isset($f['name']) ? trim((string) $f['name']) : '';
        $tank = $z('tank_prozent');
        $aus[(int) $nr] = array(
            'name' => $name !== '' ? $name : ($modell !== '' ? $modell : sprintf(au_t('BILD.FAHRZEUG'), (int) $nr)), 'modell' => $modell,
            'ok' => !isset($f['ok']) || (int) $f['ok'] === 1, 'erreichbar' => $j('erreichbar'),
            'soc' => $z('soc'), 'tank' => $tank, 'grenze' => $z('ladegrenze'),
            'reichweite' => $z('reichweite_elektro_km') !== null || $tank !== null ? $z('reichweite_elektro_km') : $z('reichweite_km'), 'reichweite_gesamt' => $z('reichweite_km'),
            'laedt' => $j('laedt'), 'leistung' => $z('ladeleistung_kw'), 'fertig' => $z('laden_fertig_um'),
            'klima' => $j('klima_an'), 'zieltemp' => $z('zieltemperatur'), 'aussen' => $z('aussentemperatur'), 'km' => $z('kilometerstand'),
            'fahrzeug' => au_schaubild_oben($t, $w, $j('verriegelt'), $j('kabel_verbunden'), $j('laedt')),
            'sammel' => array('T' => $j('tueren_offen') === 1 && empty($f['tueren_namen']), 'F' => $j('fenster_offen') === 1 && empty($f['fenster_namen'])),
            'weitere' => implode(', ', array_filter(array($tr, $wr), 'strlen')), 'mehr' => array(),
            'scheibe' => $j('scheibenheizung'));
    }
    ksort($aus);
    return $aus;
}

function au_schaubild_verlauf($nr)
{
    $p = array();
    for ($i = 6; $i >= 0; $i--) {
        foreach (au_verlauf_lesen($nr, date('Ymd', strtotime('today -' . $i . ' days'))) as $x) { $p[] = array($x[0], $x[1]); }
    }
    return $p;
}

function au_schaubild_hinweis(array $c) { return empty($c['probe_ein']) ? '' : au_t('BILD.PROBE'); }

function au_schaubild_weitere(array $alle, array $c) { return array(); }

function au_schaubild_regler($nr, array $x, array $c)
{
    if ($nr < 1 || $nr > 9) { return array(); }
    $r = array();
    $still = array('rueckmeldung' => false);
    if ($x['soc'] !== null || $x['grenze'] !== null) {
        $r[] = au_schaubild_ein_regler($nr, 'ladegrenze', au_t('BILD.GRENZE'), 'ladegrenze&prozent={w}', $c, array('wert' => $x['grenze'], 'einheit' => '%', 'schritt' => 10));
        $r[] = au_schaubild_ein_regler($nr, 'laden', au_t('BILD.R_LADEN'), $x['laedt'] === 1 ? 'laden_stop' : 'laden_start', $c, array('wert' => $x['laedt']));
    }
    $r[] = au_schaubild_ein_regler($nr, 'klima_an', au_t('BILD.R_KLIMA_AN'), 'klima_start&temp={w}', $c, $still + array('einheit' => '°C', 'stellen' => 1, 'schritt' => 0.5,
        'min' => (float) $c['temp_min'], 'max' => (float) $c['temp_max'], 'anfang' => max((float) $c['temp_min'], min((float) $c['temp_max'], $x['zieltemp'] === null ? 21 : $x['zieltemp']))));
    $r[] = au_schaubild_ein_regler($nr, 'klima_aus', au_t('BILD.R_KLIMA_AUS'), 'klima_stop', $c, $still);
    $r[] = au_schaubild_ein_regler($nr, 'scheibe', au_t('BILD.R_SCHEIBE'), $x['scheibe'] === 1 ? 'scheibe_aus' : 'scheibe_ein', $c, array('wert' => $x['scheibe']));
    $r[] = au_schaubild_ein_regler($nr, 'verriegeln', au_t('BILD.R_ZU'), 'verriegeln', $c, $still + array('gefahr' => true, 'frage' => sprintf(au_t('BILD.F_ZU'), $x['name'])));
    $r[] = au_schaubild_ein_regler($nr, 'entriegeln', au_t('BILD.R_AUF'), 'entriegeln', $c, $still + array('gefahr' => true, 'frage' => sprintf(au_t('BILD.F_AUF'), $x['name'])));
    return $r;
}

/** Was den Befehl jetzt aufhielte, in der Reihenfolge von au_befehl_annehmen() und des Dienstes. */
function au_schaubild_sperre($befehl, $wert)
{
    $c = au_config(false);
    $b = preg_replace('#^.*/#', '', $befehl);
    $g = array();
    if ($b !== 'auffrischen') {
        if (empty($c['steuerung_ein'])) { $g[] = sprintf(au_t('BILD.S_HAKEN'), au_t('EINST.L_STEUERUNG_EIN')); }
        if (in_array($b, array('verriegeln', 'entriegeln'), true)) {
            if (empty($c['gefahr_ein'])) { $g[] = sprintf(au_t('BILD.S_HAKEN'), au_t('EINST.L_GEFAHR_EIN')); }
            if (au_zugang()['spin_laenge'] !== 4) { $g[] = au_t('BILD.S_SPIN'); }
        }
        $s = $b === 'entriegeln' ? au_json_lesen(au_paths()['datadir'] . '/pin_sperre.json') : array();
        if (isset($s['bis']) && is_numeric($s['bis']) && $s['bis'] > time()) { $g[] = sprintf(au_t('BILD.S_SPINPAUSE'), date('H:i', (int) $s['bis'])); }
    }
    if (au_dienst_pid() === 0) { $g[] = au_t('BILD.S_DIENST'); }
    return implode(' ', $g);
}

/** Das Feld 'fahrzeug' der Karte, oder null, wenn das Fahrzeug nichts davon meldet. */
function au_schaubild_oben(array $t, array $f, $verriegelt, $kabel, $laedt)
{
    $o = array('tueren' => array($t['vl'], $t['vr'], $t['hl'], $t['hr']), 'fenster' => array($f['vl'], $f['vr'], $f['hl'], $f['hr']),
               'haube' => $t['haube'], 'klappe' => $t['klappe'], 'stecker' => $laedt === 1 ? 2 : $kabel, 'verriegelt' => $verriegelt);
    $da = array_filter(array_merge($o['tueren'], $o['fenster'], array($o['haube'], $o['klappe'], $o['stecker'], $o['verriegelt'])), function ($x) { return $x !== null; });
    return $da ? $o : null;
}

function au_schaubild_offen(array $x)
{
    $o = $x['fahrzeug'];
    return $x['weitere'] !== '' || ($o !== null && in_array(1, array_merge($o['tueren'], $o['fenster'], array($o['haube'], $o['klappe'])), true));
}

function au_schaubild_karte(array $x, array $regler)
{
    $w = array();
    if ($x['laedt'] === 1 && $x['leistung'] !== null) { $w[] = array(au_t('BILD.W_LEISTUNG'), au_schaubild_mit($x['leistung'], 'kW', 1)); }
    if ($x['laedt'] === 1 && $x['fertig'] !== null && $x['fertig'] > time()) { $w[] = array(au_t('BILD.W_FERTIG'), au_schaubild_uhr($x['fertig'])); }
    if ($x['klima'] !== null) { $w[] = array(au_t('BILD.W_KLIMA'), au_t($x['klima'] === 1 ? 'SCHAUBILD.AN' : 'SCHAUBILD.AUS')); }
    if ($x['zieltemp'] !== null) { $w[] = array(au_t('BILD.W_ZIELTEMP'), au_schaubild_mit($x['zieltemp'], '°C', 1)); }
    if ($x['aussen'] !== null) { $w[] = array(au_t('BILD.W_AUSSEN'), au_schaubild_mit($x['aussen'], '°C', 1)); }
    if ($x['km'] !== null) { $w[] = array(au_t('BILD.W_KM'), au_schaubild_mit($x['km'], 'km')); }
    if (!empty($x['sammel']['T'])) { $w[] = array(au_t('BILD.W_TUEREN'), au_t('BILD.EINE_TUER')); }
    if (!empty($x['sammel']['F'])) { $w[] = array(au_t('BILD.W_FENSTER'), au_t('BILD.EIN_FENSTER')); }
    if ($x['weitere'] !== '') { $w[] = array(au_t('BILD.W_WEITERE'), $x['weitere']); }
    foreach ($x['mehr'] as $m) { $w[] = $m; }
    $lage = !$x['ok'] ? 'fehler' : ($x['erreichbar'] === 0 ? 'weg' : (au_schaubild_offen($x) ? 'warn' : ($x['laedt'] === 1 ? 'an' : 'aus')));
    $text = !$x['ok'] ? au_t('BILD.Z_AUSFALL') : ($x['erreichbar'] === 0 ? au_t('BILD.Z_WEG') : ($x['modell'] === $x['name'] ? '' : $x['modell']));
    $k = array('name' => $x['name'], 'text' => $text, 'lage' => $lage, 'werte' => $w, 'regler' => $regler);
    if ($x['fahrzeug'] !== null) { $k['fahrzeug'] = $x['fahrzeug']; }
    return $k;
}

function au_schaubild_ringe(array $x)
{
    $aus = array();
    if ($x['soc'] !== null) {
        $aus[] = array('name' => $x['name'], 'wert' => $x['soc'], 'einheit' => '%',
            'unter' => $x['reichweite'] === null ? '' : sprintf(au_t('BILD.REICHWEITE'), au_schaubild_mit($x['reichweite'], 'km')),
            'art' => $x['soc'] < 10 ? 'schlecht' : ($x['soc'] < 20 ? 'warn' : 'gut'),
            'marken' => $x['grenze'] === null ? array() : array(array('name' => au_t('BILD.GRENZE'), 'wert' => $x['grenze'])));
    }
    if ($x['tank'] !== null) {
        $aus[] = array('name' => sprintf(au_t('BILD.TANK'), $x['name']), 'wert' => $x['tank'], 'einheit' => '%',
            'unter' => $x['reichweite_gesamt'] === null ? '' : sprintf(au_t('BILD.REICHWEITE'), au_schaubild_mit($x['reichweite_gesamt'], 'km')),
            'art' => $x['tank'] < 10 ? 'warn' : 'gut');
    }
    return $aus;
}

function au_schaubild()
{
    $c = au_config(false);
    $L = array('karten' => array(), 'ringe' => array(), 'reihen' => array(), 'linien' => array(), 'regler' => array());
    $alle = au_schaubild_fahrzeuge($c);
    foreach ($alle as $nr => $x) {
        $r = au_schaubild_regler($nr, $x, $c);
        $ids = array_column($r, 'id');
        $L['karten'][] = au_schaubild_karte($x, $ids);
        $L['ringe'] = array_merge($L['ringe'], au_schaubild_ringe($x));
        $L['regler'] = array_merge($L['regler'], $r);
        $p = au_schaubild_verlauf($nr);
        if ($p) { $L['reihen'][] = array('name' => $x['soc'] === null && $x['tank'] !== null ? sprintf(au_t('BILD.TANK'), $x['name']) : $x['name'], 'punkte' => $p); }
        if ($p && $x['grenze'] !== null) {
            $g = array('name' => au_t('BILD.GRENZE') . (count($alle) > 1 ? ' ' . $x['name'] : ''), 'wert' => $x['grenze'], 'art' => 'plan');
            if (in_array('f' . $nr . '_ladegrenze', $ids, true)) { $g['regler'] = 'f' . $nr . '_ladegrenze'; }
            $L['linien'][] = $g;
        }
    }
    $teile = array(
        array('art' => 'karten', 'id' => 'fahrzeuge', 'titel' => au_t('BILD.T_KARTEN'), 'text' => $alle ? au_t('BILD.X_KARTEN') : '', 'karten' => $L['karten'], 'leer' => au_t('BILD.L_KARTEN')),
        array('art' => 'ring', 'id' => 'ladestand', 'titel' => au_t('BILD.T_RING'), 'ringe' => $L['ringe'], 'leer' => au_t('BILD.L_RING')),
        array('art' => 'verlauf', 'id' => 'verlauf', 'titel' => au_t('BILD.T_VERLAUF'), 'einheit' => '%', 'min' => 0, 'max' => 100, 'von' => strtotime('today -6 days'), 'bis' => time(),
              'luecke' => max(3600, 3 * au_schaubild_takt($c)), 'reihen' => $L['reihen'], 'linien' => $L['linien'], 'leer' => au_t('BILD.L_VERLAUF')),
    );
    if ($alle) {
        $L['regler'][] = array('id' => 'auffrischen', 'name' => au_t('BILD.R_ABRUF'), 'befehl' => 'auffrischen', 'rueckmeldung' => false, 'http' => au_schaubild_adresse('abruf', 0, $c));
    }
    return array('stand' => au_schaubild_stand(), 'alt_ab' => 3 * max(180, au_schaubild_takt($c)), 'hinweis' => au_schaubild_hinweis($c),
                 'teile' => array_merge($teile, au_schaubild_weitere($alle, $c)), 'regler' => $L['regler']);
}

/** Der offene Aufruf desselben Befehls; '' ohne Aktionstoken oder bei abgeschaltetem Endpunkt. */
function au_schaubild_adresse($aktion, $nr, array $c)
{
    if ($aktion === '' || empty($c['endpunkt_ein']) || (string) $c['schalttoken'] === '') { return ''; }
    return 'http://' . au_host() . '/plugins/' . au_paths()['plugin'] . '/index.php?token=' . rawurlencode((string) $c['schalttoken']) . '&aktion=' . $aktion . ($nr > 0 ? '&fahrzeug=' . $nr : '');
}

/** Ein Regler je Fahrzeug: Fahrzeug 1 unter <name>, die weiteren unter {nr}/<name>. */
function au_schaubild_ein_regler($nr, $befehl, $name, $aktion, array $c, array $mehr = array())
{
    return $mehr + array('id' => 'f' . $nr . '_' . $befehl, 'name' => $name, 'befehl' => ($nr === 1 ? '' : '{nr}/') . $befehl,
                         'teile' => $nr === 1 ? array() : array('nr' => $nr), 'http' => au_schaubild_adresse($aktion, $nr, $c));
}

function au_schaubild_speichern($block)
{
    $c = au_config(false);
    $c['schaubild'] = $block;
    return au_config_speichern($c) ? true : au_t('BILD.F_SPEICHERN');
}

/** Die Befehlstabelle der Bruecke, mit der Oberflaeche als Quelle: der Dienst antwortet, statt nur zu uebernehmen. */
function au_schaubild_befehle()
{
    foreach (array(au_paths()['bindir'] . '/befehle_zuordnung.php', dirname(__DIR__, 2) . '/bin/befehle_zuordnung.php') as $f) {
        if (!is_file($f)) { continue; }
        $z = require $f;
        foreach ($au_def as $n => $d) {
            $wie = end($d);
            foreach (array($n, '{nr}/' . $n) as $k) {
                if (!isset($z['befehle'][$k])) { continue; }
                $z['befehle'][$k]['tun'] = function ($w, $t) use ($wie) {
                    list($aktion, $param) = $wie((string) $w);
                    $e = au_befehl_annehmen($aktion, $param, isset($t['nr']) ? $t['nr'] : '1', 'web');
                    return (int) $e['ok'] >= 1 ? array(true, '') : array(false, isset($e['text']) && $e['text'] !== '' ? $e['text'] : $e['grund']);
                };
            }
        }
        return $z;
    }
    return array();
}

function au_schaubild_linie()
{
    return array('t' => 'au_t', 'titel' => 'Audi connect', 'bild' => 'au_schaubild', 'cfg' => function () { return au_config(false); },
                 'speichern' => 'au_schaubild_speichern', 'befehle' => 'au_schaubild_befehle', 'sperre' => 'au_schaubild_sperre');
}
}
return au_schaubild_linie();
