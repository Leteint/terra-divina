"""Anleitung — Deutsch."""
PAGES = [
    ("Anleitung",
     "Terra Divina ist ein Götterspiel. Du befiehlst deinen Gläubigen nicht: du formst das Land für sie, "
     "und sie bauen, wachsen und ziehen los, um zu erobern. Deine Macht, der Glaube, kommt aus ihrer Zahl.\n\n"
     "Wähle ein Kapitel oder blättere mit ← und → (oder mit den Knöpfen unten).",
     None),
    ("Das Ziel des Spiels",
     "Jedes Volk beginnt auf seiner Insel mit einer Handvoll Gläubiger. Lösche die feindlichen Völker aus: "
     "ein Volk ohne Behausung und ohne Gläubige ist ausgeschieden, das letzte überlebende siegt.\n\n"
     "• Ebne das Land: auf einer großen ebenen Fläche bauen deine Gläubigen größere Behausungen.\n"
     "• Je mehr Bewohner du hast, desto mehr Glauben gewinnst du und desto mehr Kräfte kannst du wirken.\n"
     "• Die Inseln sind durch das Meer getrennt: hebe Land im Wasser an, um eine Brücke zum Feind zu bauen.\n"
     "• Eine volle Behausung schickt die Hälfte ihrer Bewohner hinaus: sie bauen weiter entfernt "
     "oder greifen eine nahe feindliche Behausung an.\n\n"
     "Der Balken oben zeigt die Stärke jedes Volkes: für alle Behausungen und alle Gläubigen unterwegs "
     "die Bewohner mal die Stärke ihrer Behausung.",
     None),
    ("Das Land formen",
     "Die erste Kraft, immer verfügbar, kostet 1 Glaubenspunkt pro bewegtem Eckpunkt.\n\n"
     "• Einen Eckpunkt anheben hebt das Land (im Meer taucht es auf).\n"
     "• Einen Eckpunkt absenken senkt es (bis es versinkt).\n\n"
     "Du wirkst nur in deinem Gebiet: der Zone um deine Behausungen und Gläubigen, "
     "gepunktet umrandet (Taste T zum Ein- und Ausblenden). Die Hänge bleiben sanft: "
     "ein Eckpunkt liegt nie mehr als eine Stufe über seinen Nachbarn, das Land folgt.\n\n"
     "Achtung: eine Behausung, deren Boden nicht mehr eben ist, verfällt, und ihre Bewohner kommen heraus.",
     None),
    ("Behausungen und Stärke",
     "Die Größe einer Behausung hängt vom ebenen, freien Boden um sie herum ab. Je größer sie ist, "
     "desto stärker ihre Bewohner, aber desto langsamer werden sie geboren.\n\n"
     "• Die Stärke einer Behausung = ihre Bewohner × die Stärke eines Bewohners.\n"
     "• Eine Gruppe Gläubiger, die stärker ist als eine feindliche Behausung, erobert sie; sonst schwächt sie sie.\n"
     "• Eine wachsende Behausung nimmt die kleinen Behausungen ihres Volkes auf, die im Weg sind.\n"
     "• Häuser und Herrenhäuser belegen 2×2 Felder, die Burg 3×3.",
     "demeures"),
    ("Die Gläubigen",
     "Gläubige, die eine Behausung verlassen, bilden Gruppen: ihre Stärke ist die der Bewohner darin. "
     "Je nach Stärke sieht man sie als Vagabunden, Bauern, Milizionäre, Ritter oder Prinzen.\n\n"
     "• Außerhalb einer Behausung nutzt sich ein Gläubiger ab: sein kleiner Lebensbalken leert sich in 80 Sekunden.\n"
     "• Er lässt sich nicht sterben: fast erschöpft geht er, wenn er nicht bauen kann, in eine Behausung "
     "seines Volkes, die Platz hat.\n"
     "• Fällt er ins Wasser, schwimmt er ans Ufer, aber sein Leben schwindet in 5 Sekunden.\n"
     "• Zwei feindliche Gruppen, die sich begegnen, kämpfen im Duell: jeder Schlag kostet beide, "
     "der Stärkere behält etwa die Differenz.\n"
     "• Eine sehr starke Gruppe (über 120) baut nicht mehr: sie zieht los, um zu erobern.",
     None),
    ("Die Kräfte (1 bis 4)",
     "Jede Kraft hat einen festen Preis in Glauben. Der Glaube kommt von deinen Bewohnern, jede Sekunde ein wenig.\n\n"
     "• Formen (1 pro Eckpunkt): anheben, absenken.\n"
     "• Erdbeben (150): die Erde bebt um das Ziel; Behausungen, die nicht mehr eben stehen, verfallen.\n"
     "• Zu den Waffen (40): du setzt eine Fahne für 30 Sekunden; deine Gläubigen unterwegs sammeln sich dort, "
     "verschmelzen und greifen dann die nahen feindlichen Behausungen an.\n"
     "• Sumpf (90): auf ebenem Boden, auch beim Feind. Er verschlingt die Behausungen der Zone, "
     "dann verschlingt jedes Sumpffeld eine Gruppe Gläubiger und schließt sich.",
     "pouvoirs_a"),
    ("Die Kräfte (5 bis 8)",
     "• Berg (200): ein Berg erhebt sich um das Ziel, auch außerhalb deines Gebiets; "
     "alles, was dort eben war, wird aufgewühlt.\n"
     "• Ritter (120): siehe nächste Seite.\n"
     "• Sintflut (450): das Wasser steigt, alles Land sinkt um eine Stufe, bei allen. "
     "Die Völker, die tief wohnen, verlieren am meisten.\n"
     "• Armageddon (800): die Endschlacht, siehe weiter hinten.\n\n"
     "Mit der Tastatur wählst du eine Kraft mit den Ziffern 1 bis 8, zielst mit dem Cursor und wirkst mit Eingabe. "
     "Mit Maus oder Finger tippst du auf ihren Knopf unten und dann auf das Ziel.",
     "pouvoirs_b"),
    ("Der Ritter",
     "Wirke den Zauber in deinem Gebiet: er setzt einen Sammelpunkt für höchstens 45 Sekunden.\n\n"
     "• Solange er besteht, marschieren deine Gläubigen unterwegs dorthin und verschmelzen zu einem einzigen "
     "Ritter, der immer stärker wird.\n"
     "• Wirke den Zauber erneut (kostenlos), um das Sammeln zu beenden: der Ritter greift dann den Feind an. "
     "Der Knopf des Zaubers zeigt die verbleibende Zeit.\n"
     "• Der Ritter erobert keine Behausungen: er zerstört sie, eine nach der anderen, solange er stärker "
     "ist als sie. Er braucht einen Weg zu Fuß: ohne Brücke wartet er.\n"
     "• Er nutzt sich nicht ab. Fällt er, wirst du benachrichtigt.",
     None),
    ("Armageddon",
     "Die teuerste Kraft (800) beendet das Spiel.\n\n"
     "• Sie bricht sofort in der Mitte der Karte aus: eine Arena steigt aus dem Meer, mit jeder Insel durch einen Damm verbunden.\n"
     "• Alle Behausungen leeren sich: alle Bewohner aller Völker marschieren zur Arena und kämpfen dort.\n"
     "• Niemand kann mehr eine Kraft wirken, nicht einmal das Land formen.\n"
     "• Dort läuft und schlägt man dreimal so schnell. Ein Gläubiger ohne Weg zur Arena "
     "erschöpft sich in wenigen Sekunden.\n"
     "• Nach höchstens 30 Sekunden siegt das stärkste Volk (oder Team).\n\n"
     "Es zählt die Gesamtstärke, nicht der Glaube: wirke sie, wenn dein Volk deutlich stärker ist.",
     None),
    ("Mehrere Völker, Teams",
     "Es spielen 2 bis 4 Völker: Blaue, Rote, Grüne und Gelbe. Zu zweit stehen sich zwei Inseln gegenüber; "
     "zu dritt oder viert gibt es vier Inseln (zu dritt bleibt eine frei).\n\n"
     "• Jeder für sich: ein ausgeschiedenes Volk schaut zu, das letzte überlebende siegt.\n"
     "• Zwei gegen zwei (zu viert): die Blauen und die Grünen, auf den zwei Inseln derselben Seite, gegen die "
     "Roten und die Gelben. Verbündete bekämpfen sich nicht und nehmen sich keine Behausungen weg; ihr Ritter "
     "und Armageddon zielen nur auf das gegnerische Team.\n"
     "• Geländezauber (Erdbeben, Sintflut, Berg) treffen alle: ertränke nicht deinen Verbündeten!\n"
     "• Ein Team siegt, wenn das andere verschwunden ist, auch wenn eines seiner Völker unterwegs gefallen ist.\n\n"
     "Gegen den Computer wählst du 1, 2 oder 3 Rivalen oder „Teams“: dann sind die Grünen deine Verbündeten.",
     None),
    ("Im lokalen Netzwerk spielen",
     "PCs und Android-Handys spielen zusammen im selben Netzwerk (derselbe Router oder dasselbe WLAN), "
     "ohne Internet.\n\n"
     "• Eröffnen: du spielst die Blauen; die anderen Geräte wählen „Spiel beitreten“, "
     "das Spiel erscheint von selbst (sonst die vom Gastgeber angezeigte Adresse eingeben).\n"
     "• Server: ein PC lässt das Spiel laufen, ohne mitzuspielen, zum Beispiel für mehrere Handys.\n"
     "• Wähle zuerst die Zahl der Völker. Das Spiel startet, wenn alle Plätze belegt sind, "
     "oder früher mit „Spiel jetzt starten“: der Computer übernimmt die freien Plätze.\n"
     "• Geht ein Spieler, übernimmt der Computer.\n"
     "• Alle Geräte brauchen dieselbe Spielversion. Jedes behält seine eigene Sprache.",
     None),
    ("Die Steuerung",
     "Maus: Linksklick zum Anheben, Rechtsklick zum Absenken, Mausrad zum Zoomen; die Ansicht scrollt, wenn "
     "die Maus den Bildschirmrand berührt. Handy: ein Finger wendet das unten gewählte Werkzeug an ("
     "„Anheben“ halten trägt Land ab), Wischen verschiebt die Ansicht, zwei Finger zoomen.\n\n"
     "Deine Tasten (änderbar unter Einstellungen → Tastenbelegung):",
     "touches"),
    ("Tipps",
     "• Ebne am Anfang um deine ersten Zelte: Hütten, dann Häuser, füllen sich schneller.\n"
     "• Lege Glauben zurück: ein gut platziertes Erdbeben auf den großen feindlichen Behausungen ist mehr wert "
     "als zehn kleine Umformungen.\n"
     "• Eine schmale Brücke lässt sich gut verteidigen: Ritter und Fahnen müssen darüber.\n"
     "• Der Sumpf ist auf dicht bewohntem ebenem Boden gefürchtet, aber er hält nicht lange.\n"
     "• Wirke Armageddon nicht, um aus einer Notlage zu kommen: der Stärkere siegt.\n"
     "• Zu schnell? Einstellungen → Spieltempo: langsamere Geburten oder das ganze Spiel langsamer.\n"
     "• F1 im Spiel: die Kurzübersicht der Steuerung. Esc: das Menü.",
     None),
]
