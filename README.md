# Auralis

**Animierte Hintergründe für Linux** · Version 0.1.0 · Experimentell · [GPL-3.0](LICENSE)

Auralis verwaltet lokale Bilder, Videos und OpenGL-Szenen in einer Qt-Oberfläche. Du kannst jedem Monitor einen Hintergrund zuweisen, eigene Szenen mit Keyframes gestalten und ausgewählte Wallpaper-Engine-Projekte importieren. Ein separater Dienst übernimmt die Wiedergabe, wenn du das Fenster schließt.

![Auralis mit sechs mitgelieferten Szenen in der Bibliothek](docs/bibliothek.png)

[Änderungen](CHANGELOG.md) · [Prüfbericht](docs/Pruefbericht.md) · [Mitmachen](CONTRIBUTING.md) · [Sicherheit](SECURITY.md)

## Was funktioniert auf meinem Desktop?

| Umgebung | Stand |
| --- | --- |
| X11 | Desktopfenster, einzelne Ausgänge und monitorübergreifende Fläche. Das Verhalten hängt vom Fenstermanager ab. |
| Sway und Hyprland | Experimentelle Ausgabe über GTK Layer Shell. |
| KDE Plasma | Eine eigene Desktopfläche kann den Hintergrund verdecken. |
| GNOME auf Wayland | Fenstervorschau. Für den Desktop fehlt eine Shell-Erweiterung. |

Die sechs eigenen Beispielszenen funktionieren ohne Steam. Die Kompatibilität mit Wallpaper Engine ist teilweise umgesetzt. Proprietäre Assets und das optionale Testprojekt Beach sind nicht enthalten. Verwende nur vertrauenswürdige Projekte.

## Schnellstart für Debian und Ubuntu

Falls noch kein Debian-Paket vorliegt, siehe [Start aus dem Quellcode](#start-aus-dem-quellcode). Ein aktuelles Debian mit Python 3.10 oder höher, FFmpeg und einem OpenGL-3.3-Kompatibilitätsprofil ist das Zielsystem. Das Paket wird mit dem System-Python ausgeführt. Den folgenden Befehl im Verzeichnis der heruntergeladenen Datei ausführen.

```sh
sudo apt install ./auralis_0.1.0_all.deb
auralis
```

1. In der Bibliothek eine Beispielszene auswählen oder unter **Importieren** ein eigenes Video, ein Projektarchiv oder einen Projektordner hinzufügen. Projekte mit **scene.pkg** zusammen mit dem zugehörigen Projektordner importieren.
2. In **Bibliothek** die Kachel wählen und **Kompatibilität** anklicken. Die Prüfung erstellt Bilder in einem eigenen Prozess. Bei Beach müssen alle fünf Texturen sowie die verknüpften Shader für Flow und Sway auftauchen. Die Meldungen zu Kompatibilitätsmakros und zum internen Standardshader sind bei diesem Archiv zu erwarten.
3. **Vorschau** öffnet ein Fenster. **Eigenschaften** enthält die Regler je Zielausgang. Bei Beach steuern die Materialwerte Speed und Amount Wasser und Palmen. Scroll 1 X steuert die Wolken. Der Scene-Renderer liest Änderungen mehrmals pro Sekunde neu ein. Die Scheme-Farbe im Projekt ist eine Palette und hat keine Bindung an die beiden Fragmentshader.
4. Unten einen Ausgang oder alle Monitore wählen und **Aktivieren** anklicken. Ein Doppelklick aktiviert die Auswahl ebenfalls. Die übergreifende Fläche setzt X11 voraus. Das Schließen der Verwaltung lässt den Dienst laufen. **■** entfernt die Zuweisung. **Monitore → Dienst beenden** behält die Zuweisung für den nächsten Start.
5. Unter **Einstellungen** kann der Dienst beim Anmelden starten. Audioanalyse und systemweite Mausposition sind standardmäßig aus. Der Audiomonitor hört ausschließlich den Standardausgang über PulseAudio oder pipewire-pulse ab. Ein Mikrofon wird nicht angefordert.
6. In **Entdecken** erscheinen lokal installierte Workshop-Projekte. Den zusätzlichen Suchpfad direkt auf `steamapps/workshop/content/431960` setzen. Der optionale Ressourcenpfad muss auf das Verzeichnis mit `materials/`, `shaders/` usw. zeigen. Die App lädt keine Workshop-Dateien herunter.

## Start aus dem Quellcode

Bei einem Git-Checkout im Projektverzeichnis beginnen. Die ersten beiden Befehle gelten nur für das Release-Archiv.

```sh
tar -xzf auralis-0.1.0.tar.gz
cd auralis-0.1.0
sudo apt install python3 python3-pyqt5 python3-numpy python3-pil libqt5svg5 libegl1 libgl1 libgl1-mesa-dri liblz4-1 ffmpeg x11-xserver-utils x11-utils desktop-file-utils make dpkg-dev
./auralis
```

Für Layer-Shell werden zusätzlich `python3-gi gir1.2-gtk-3.0 libgtk-layer-shell0 qtwayland5` benötigt. Für die Audioreaktion ist `pulseaudio-utils` erforderlich. Webprojekte benötigen außerdem `gir1.2-webkit2-4.1 bubblewrap` und die funktionierende WebKit-Prozesssandbox. Die Webintegration ist experimentell.

## Ohne grafische Sitzung prüfen

```sh
id=$(./auralis import examples/0)
./auralis check "$id" --size 960x540
./auralis render "$id" vorschau.png --time 2.5 --size 1920x1080
./auralis list
./auralis export "$id" szene.aur
```

Das Bildkommando zeigt bei Videos den ersten Frame. Die Zeitoption gehört zum Szenenrenderer. Bei aktiviertem Desktop etwa `./auralis apply "$id" --screen DP-1` verwenden. `status`, `pause`, `stop` und `quit` steuern den Dienst. `./auralis daemon` startet ihn im Vordergrund. Auf dem installierten System das Präfix `./` weglassen.

## Eigenes Projekt

Im Editor eine Ebene anlegen, auswählen und auf der Bühne positionieren. Der Ursprung der Studio-Koordinaten liegt oben links. Breite, Höhe, Winkel, Deckkraft und Farbe im Inspector setzen. Für Bewegung pausieren, zwei Zeitpunkte mit verschiedenen Werten wählen und jeweils **◆ Setzen** drücken. Die zehnsekündige Schleife interpoliert Position, Größe, Winkel und Deckkraft linear. **Leeren** entfernt die Keys der gewählten Ebene. Die Ebenenliste entspricht der Zeichenreihenfolge von hinten nach vorn.

Der Editor speichert den letzten Entwurf lokal. **Als Kopie sichern** legt ein neues Bibliotheksprojekt an. Über das Kontextmenü exportieren. Eigene Szenen sind wieder editierbar. Fremde WE-Szenen bleiben im Originalformat, ihre Parameter lassen sich separat bedienen. Bei selbst geschriebenen Fragmentshadern zeigt der Editor Compilerfehler unter der Bühne an. Die mitgelieferten Beispiele enthalten die nutzbaren Uniforms.

## Build und Tests

```sh
make check
make test
BEACH_ZIP=/absoluter/pfad/beach.zip make test
make deb
```

Der Debian-Build schreibt ins Elternverzeichnis. Für andere Ziele `sh packaging/build-deb.sh /pfad/ausgabe.deb` ausführen. Die Shell-Datei setzt eine feste Build-Epoche und verwendet die installierte dpkg-Version. Der Quellcode wird direkt ausgeführt. Die Testdaten entstehen lokal. Ohne die Nutzer-ZIP wird nur der Beach-Test übersprungen. Für einen isolierten X11-Lauf werden xvfb und xauth benötigt.

```sh
timeout 60 xvfb-run -a -s '-screen 0 1280x720x24' tests/x11.sh
```

## GitHub und Releases

Die Linux-Pipeline prüft Pull Requests und Änderungen auf main. Sie baut nach erfolgreichem Test das Debian-Paket, ein Quellarchiv und SHA256SUMS. Ein passender Versions-Tag löst zusätzlich einen Release-Entwurf aus. Die [Release-Anleitung](docs/Release.md) beschreibt den Ablauf.

## Speicher und Deinstallation

Daten liegen unter `$XDG_DATA_HOME/auralis`, normalerweise `~/.local/share/auralis`. Dort befinden sich index.db, projects, draft und die Protokolle service.log, render-N.log und preview.log. Für isolierte Tests kann AURALIS_HOME auf ein eigenes leeres Verzeichnis zeigen. Der Dienst verwendet `$XDG_RUNTIME_DIR/auralis-run/control.sock` und fällt bei fehlendem Laufzeitverzeichnis auf das private Datenverzeichnis zurück.

Zuerst den Autostart in den Einstellungen deaktivieren und den Dienst über Monitore beenden. Anschließend `sudo apt remove auralis` ausführen. Eine Quellinstallation lässt sich durch Entfernen des entpackten Ordners löschen. Die Bibliothekskopien bleiben erhalten. Wer auch diese löschen möchte, sollte zuvor die gewünschten Projekte exportieren und danach das genannte Auralis-Datenverzeichnis entfernen.

## Stand und Lizenz

Die [Architektur](docs/Architektur.md), der [Prüfbericht und die Grenzen](docs/Pruefbericht.md) und die [Formatspezifikation](docs/Formate.md) gehören zum Quellarchiv. Die Ausgabe ist keine vollständige Nachbildung der Windows-Laufzeit. Insbesondere fehlen SceneScript, das proprietäre Skelettsystem und die vollständige Effektkette. Vor dem Import unbekannter Quellen die Sicherheitshinweise lesen.

Auralis und eigene Beispiele stehen unter GPL-3.0. Fremde Medien und Projektdateien behalten ihre jeweilige Lizenz. Es besteht keine Verbindung zum Hersteller von Wallpaper Engine.
