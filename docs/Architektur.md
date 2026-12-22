# Auralis • Architekturentscheidung 01

Ziel ist die lokale Wiedergabe vorhandener Projekte. Jede Quelle durchläuft dieselbe Importgrenze. Dateien werden in ein privates Zwischenverzeichnis kopiert. Ein begrenzter Leser prüft Archivpfade, Größen und Versionen. Erst danach wird das Projekt über eine ID im SQLite-Katalog veröffentlicht. Die Quellverzeichnisse bleiben schreibgeschützt aus Sicht der Anwendung. Der Katalog hält die Auswahl je Ausgang und die Parameter getrennt vom Inhalt.

Die Qt-Oberfläche steuert über einen privaten Unix-Socket den Sitzungsdienst. Dieser gleicht die gespeicherte Zuordnung mit angeschlossenen Ausgängen ab und überwacht getrennte Wiedergabeprozesse. Ein Fehler im Shadercompiler soll die Verwaltung nicht beenden. Video, Web und Szenen bekommen eigene Lader. Ein interner Adapter übersetzt die unterstützten Bildmodelle, Materialien und Shader in dieselbe GL-Ausgabe wie eigene Projekte. Optional kann ein separat installiertes linux-wallpaperengine komplexere Szenen übernehmen. Webinhalte gehören ausschließlich in eine abgeschottete Browser-Laufzeit. Der Szenenleser führt kein SceneScript aus.

Die vorgefundene Debian-Umgebung bietet CPython mit PyQt5, SQLite, NumPy, Pillow, GTK 3, EGL/GLES und FFmpeg. Rust, Cargo, Qt-6-Entwicklungsdateien, GTK 4 und GStreamer-Typbibliotheken für Python fehlen. Daher verwendet die erste Ausgabe System-Python zur Steuerung, native Qt-Widgets, Desktop-OpenGL über EGL für Shader, native Decoder über FFmpeg und die Pulse-Schnittstelle für PipeWire. Damit lassen sich dieselben Codepfade ohne Compiler-Download testen. Der Preis ist eine zusätzliche Rückkopie der GL-Bilder für Qt und GTK und Prozessaufwand pro Ausgabe.

## Implementierungsfolge

1. Katalog, Projektauflösung, Medien, Dienst und X11.
2. Ausgangsgeometrie, Layer-Shell, Audioanalyse, Pausen.
3. GL-Szenen, Originalshader und eigene Animationen.
4. Bearbeitung, portable Archive, Webisolierung, Paketierung und Abnahmetests.

Eine positive Importprüfung allein belegt keine Wiedergabetreue. Der Bericht trennt Struktur, Laufzeitproben und offene Merkmale. Eine visuelle Originalabnahme braucht die konkreten Projekte samt Referenz.
