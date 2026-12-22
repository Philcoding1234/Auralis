# Zu Auralis beitragen

Bitte beschreibe bei größeren Änderungen zuerst in einem Issue, welche Linux-Sitzung und welche Art von Hintergrund betroffen sind. Für Änderungen an den Formaten helfen kleine selbst erstellte Testprojekte. Workshop-Downloads, private Archivdateien, Steam-IDs und Protokolle mit persönlichen Pfaden gehören nicht ins Repository.

## Lokale Prüfung

Installiere die Entwicklungsabhängigkeiten aus der [README](README.md) und arbeite auf einem eigenen Branch. Die Tests verwenden den Systeminterpreter unter /usr/bin/python3.

```sh
make test
make deb
git diff --check
```

Der optionale Beach-Test benötigt eine privat bereitgestellte ZIP. Ohne diese Datei wird der Test übersprungen. Für Änderungen an der Desktop-Integration bitte zusätzlich den in der README beschriebenen Xvfb-Test und nach Möglichkeit eine echte Sitzung prüfen. Gib im Pull Request an, welche Desktopumgebung, Ausgabe und Treiber du verwendet hast.

Neue Renderer gehören in engine/. Bitte trenne Projektauflösung, Wiedergabe und Oberfläche. Lege für Fehlerfälle einen Regressionstest an und aktualisiere die Dokumentation zu unterstützten Formaten. Beiträge müssen mit der Projektlizenz vereinbar sein.

Hinweise zu Sicherheitsproblemen stehen in [SECURITY.md](SECURITY.md).
