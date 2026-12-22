# Auralis 0.1.0 · Prüfbericht

**Stand 22. Dezember 2026.** Die interne Wiedergabe der Originalszene Beach ist teilweise verifiziert. Die vollständige Abnahme der gesamten Plattform steht aus.

## Reale Referenz

Die optionale Testdatei beach.zip ist nicht im Repository enthalten. Die Tests verändern die Quelle nicht. Das Archiv enthält 28 Dateien unter einem gemeinsamen Ordner. Der Import funktioniert als ZIP und als loser Ordner. Die Anwendung hat keinen projektnamensabhängigen Wiedergabezweig.

| Prüfpunkt | Ergebnis |
|---|---|
| Projekt und Szene | Typ scene, Einstieg scene.json, orthografische Projektion 1920 × 1080 |
| Auflösung | 3 Bildobjekte, 3 Modelle, 3 Materialien, 5 TEX-Dateien, 5 tex-json-Dateien |
| Texturebene | TEXV0005, TEXI0001, TEXB0003, LZ4, DXT5 und RGBA8 einschließlich Zuschnitt der Nutzfläche |
| Pixelprüfung | Flow- und Sway-Maske stimmen in allen RGBA-Kanälen mit den PNG-Dateien überein. Bei den drei DXT5-Bildern blieb der mittlere absolute Fehler pro Farbkanal unter 2,2 von 255. |
| Wasser | Das Originalpaar flowimage.vert und flowimage.frag kompiliert und verknüpft. Speed 0,06 und Amount 1 aus dem Material. Mit Speed 0 bleibt der isolierte Wasserpass zwischen 0 und 2 Sekunden konstant. |
| Wolken | Interne Implementierung des fehlenden genericimage mit additiver Überlagerung, Alpha 0,26 und Scroll 1 X −0,06. Die exakte Darstellung dieses fehlenden Originalshaders bleibt unbestätigt. |
| Palmen | Das Originalpaar swayimage.vert und swayimage.frag kompiliert und verknüpft. Speed 0,13 und Amount 0,25. Ein Überschreiben des Amount verändert das gerenderte Ergebnis. |
| Bewegung | Der Test vergleicht jede Ebene einzeln bei 0 und 1,2 Sekunden. Alle drei ändern Pixel. Der separate MP4-Nachweis enthält 200 berechnete Bilder, 1280 × 720, 25 Bilder/s und 8 Sekunden. Dies ist ein Offline-Render und kein Leistungsbenchmark. |
| Visueller Vergleich | Die quadratische preview.jpg zeigt einen anderen Ausschnitt. Bei der Sichtprüfung passen Motiv, Ausrichtung, Palmensilhouette und Horizont grundsätzlich zusammen. In der Vorschau wirkt das Wasser heller. Kein zeitlich synchrones Referenzvideo verfügbar, daher keine Aussage über Pixeltreue oder exakte Geschwindigkeit. |

Die beiden gemeinsamen Header common_fragment.h und common_vertex.h fehlen in der ZIP. Die Brücke stellt u. a. mul, frac und texSample2D bereit. Die mitgelieferten Shader laufen nach dieser Vorverarbeitung. Der Test erzeugt die Bildbewegungen aus den Shadern und Materialdaten. Die Bildquelle ist jeweils die TEX-Datei. Die PNGs werden im Test als Kontrollbilder verwendet.

## Ausgeführte Prüfungen

Debian 13, x86-64, System-Python 3.13, Qt 5.15.15, FFmpeg 7.1.6, Mesa 25.0.7, OpenGL 4.5 Compatibility Profile über llvmpipe. Die GUI wurde mit dem Qt-Offscreen-Plugin geöffnet. Der Test braucht weder Steam noch einen Download.

**18 von 18 Tests bestanden**, einschließlich Beach. Details stehen in tests/test_app.py und tests/test_ui.py. Das Protokoll liegt dem Quellarchiv als docs/Testlauf.txt bei.

- Der Qt-Test bedient Suche, Favoriten, animierte Vorschau, Eigenschaftendialog, Studio, Keyframe, Undo/Redo, Speichern und Seitenwechsel.
- Ein zweites Szenenprojekt und ein Video im WE-Ordnerformat sind selbst erstellte Prüfdaten. Das Video wurde als H.264 erzeugt und über zwei vollständige Schleifen gelesen. Auch ein synthetisches PKGV0009 wurde importiert. Nur Beach ist ein unabhängig geliefertes Originalprojekt.
- Getestet wurden ein absichtlich defektes Shaderpaar, ein abgeschnittenes TEX, Pfadübertritte, Symbolic Links, ungültige Paketbereiche, ein unbekannter Projekttyp, Paketexport und erneuter Import, ein OBJ-Dreieck, Nachbearbeitung, FFT mit synthetischem Bass und Monitorgeometrie mit negativen Koordinaten.
- Der Dienst startete einen separaten Renderer, pausierte ihn und ersetzte einen absichtlich beendeten Prozess. Das Befehlsprotokoll wurde über ein verbundenes Unix-Socketpaar geprüft. Das Anlegen eines benannten Unix-Sockets wurde in der Testumgebung mit EPERM abgewiesen. Der komplette Client-Server-Start über den Dateipfad ist offen.
- Das Debian-Paket wurde gebaut, separat entpackt und über seinen enthaltenen Startlink für den Beach-Import, das Rendern und eine Exportrunde verwendet. Eine systemweite apt-Installation wurde nicht durchgeführt.

## Desktopgrenzen und offene Funktionen

| Bereich | Implementiert | Noch offen oder unbestätigt |
|---|---|---|
| X11 | Qt-Desktop-Fenster, unterste Ebene, kein Fokus, Eingabedurchleitung, xrandr, EWMH-Vollbildprüfung | Kein echter X-Server im Test. Fenstermanager und Programme mit eigenen Desktop-Flächen können das Bild verdecken. Keine sichere Erkennung jeder vollständigen Verdeckung. |
| Sway und Hyprland | GTK-3-Ausgabe über gtk-layer-shell, Hintergrundebene, vier Anker, kein Tastaturfokus | Nicht live geprüft. Keine globale Zeigerposition und keine Vollbildautomatik auf Wayland. |
| KDE Plasma | X11-Backend bzw. Layer-Shell bei Unterstützung | Plasma kann ein eigenes Hintergrundfenster darüber anordnen. Kein Plasma-Wallpaper-Plugin. |
| GNOME | Fensteransicht. X11 nach Verhalten des Fenstermanagers | Ohne geeignete Layer-Shell-Schnittstelle kein nativer Wayland-Hintergrund. Keine Shell-Erweiterung enthalten. |
| Mehrere Monitore | Eigene oder gemeinsame Belegung, X11-Spanne, periodischer Abgleich, verschiebbare Übersicht | Kein echter Hotplug-Test. Die Übersicht ändert keine Systemeinstellungen. Wayland-IDs aus Modell und Index sind bei Umstecken nicht zwingend stabil. Gemischte DPI und Bildraten nicht vermessen. |
| Medien | FFmpeg mit Wiederholung, Decoder-Automatik, Zuschnitt, Tempo, Lautstärke. PNG/JPEG/WebP sowie AVIF über verfügbaren Decoder | Hardwaredecoder, H.265, AVIF und Audioausgabe nicht auf echter Hardware verifiziert. Ton und Bild verwenden getrennte Prozesse, längere Laufzeiten können zu Versatz führen. |
| Audio und Last | FFT, 32 Bänder, Glättung, RMS, Bass und Beat. FPS-Limit, Akkureduktion, X11-Vollbildpause. CPU und RSS aus procfs für UI, Dienst und direkte Renderer | Keine physische Audioquelle getestet. Hilfsprozesse fehlen in der Anzeige. Keine zuverlässige GPU-Verbrauchsmessung. Keine Leistungszusage für 4K. |
| WE | Bildebenen, Basistransformationen, ausgewählte Materialwerte und Shader, eingeschränkte Includes und Combos | Keine vollständige Effektgraph-, Skelett-, MDL-, Sprite-, Partikel-, Kamera- oder SceneScript-Kompatibilität. Nicht alle Mischmodi sind implementiert. Einige unbekannte Felder bleiben unberücksichtigt. |
| Eigenes Studio | 2D-Ebenen, Licht und Kamera für einfache OBJ-Flächen, Keyframes, Verlauf, Schnee, Regen, Funken, Spektrum, Farbkorrektur, Bloom und Fragmenteditor | Kein vollständiger 3D-Editor, keine Skelettanimation, Schattenkarten oder allgemeine Physik. Klickimpuls nur im Vorschaufenster. |
| Web | Optionaler WebKitGTK-Pfad mit isoliertem Profil und lokalem Schema | WebKit2-4.1-Typinformationen fehlen in der Testumgebung. Die Laufzeit und der Netzwerkschutz sind nicht praktisch abgenommen. Keine vollständigen WE-JavaScript-APIs. |
| Distribution | Quellarchiv, Debian-Paket, Desktop-Eintrag, SVG und CI-Konfiguration mit Xvfb-Test | CI nicht extern ausgeführt. Keine getestete Flatpak-, RPM- oder Arch-Ausgabe. |

## Vertrauensgrenzen

Fremde Archive werden in einer neuen privaten Arbeitskopie entpackt. Geprüft werden Namen, Links, Größe, Anzahl und Indizes. Grenzen pro Archiv sind 8192 Einträge, 2 GiB pro Datei und 4 GiB Nutzdaten. PKG und äußeres Archiv haben getrennte Budgets. JSON ist auf 8 MiB je Datei begrenzt, LZ4-Ausgaben auf 128 MiB je Block. Der interne Renderer lädt bis zu 512 MiB RGBA-Texturen pro Szene. Die Socket-Datei ist nur für den Benutzer zugänglich. Audioaufnahme und globale Mausabfrage sind abgeschaltet, bis der Nutzer sie einschaltet.

Webprojekte werden nur mit aktivierter WebKit-Prozesssandbox geladen. Der Pfad nutzt ein flüchtiges Profil, lokales URI-Schema, restriktive Inhaltsrichtlinien, Proxy ohne reguläre Verbindung und verweigerte Browserberechtigungen. Die Anwendung startet keine mitgelieferten Programme. Der optionale externe Szenenrenderer braucht Bubblewrap und erhält X11-Zugriff. X11 ist keine sichere Grenze zwischen Anwendungen derselben Sitzung.

**Restrisiko:** Die normalen Medien- und GL-Prozesse laufen mit den Rechten des Benutzers. Es gibt keine vollständige Betriebssystem-Sandbox oder harte Laufzeitgrenze für GPU-Shader. Ein defekter Treiber oder ein extrem aufwendiger Shader kann die Sitzung beeinträchtigen. Nur Projekte aus vertrauenswürdigen Quellen aktivieren. Vor einem öffentlichen Einsatz mit beliebigen Workshop-Dateien sind weitere Isolations- und Lasttests nötig.
