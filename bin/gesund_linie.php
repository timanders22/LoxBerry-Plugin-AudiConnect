<?php
/* Angaben fuer den Healthcheck (bin/healthcheck, gesund.php). */
return array(
    'name' => 'Audi Connect',
    'bibliothek' => 'html/au_lib.php',
    'lage' => 'au_gesund_lage',
    'takt' => array('cron.01min'),
    'konfig' => array('audi.json' => '.backup.audi.json', 'zugang.json' => '.backup.zugang.json'),
);
