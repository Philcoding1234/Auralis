# Projektformat und Implementierungsnachweise

## Auralis 1

Eine .aur-Datei ist ein ZIP-Archiv. Das Wurzelverzeichnis enthält das UTF-8-Objekt auralis.json. Ein umschließender Ordner ist zulässig. Alle Pfade sind relativ, ohne Laufwerksbuchstaben und ohne Aufstieg ins Elternverzeichnis. Für eigene Medien beschreibt file das Bild oder Video. Bei Szenen verweist file auf die Datei mit den Ebenen. Ein zusätzliches project.json kennzeichnet ein importiertes WE-Projekt. Dessen ursprünglicher Einstiegspunkt hat Vorrang.

```json
{
  "format": 1,
  "name": "Nordlicht",
  "type": "scene",
  "version": "1.0",
  "author": "Studio",
  "license": "GPL-3.0",
  "file": "scene.json",
  "preview": "preview.jpg",
  "tags": "Nacht, Licht",
  "parameters": {
    "sichtbar": {"type": "bool", "value": true}
  }
}
```

```json
{
  "width": 1920,
  "height": 1080,
  "layers": [
    {
      "name": "Himmel",
      "mode": "Verlauf",
      "color": "#131941",
      "second": "#39c9af",
      "visible": {"user": "sichtbar", "value": true},
      "x": 960, "y": 540, "w": 1920, "h": 1080,
      "angle": 0, "alpha": 1, "keys": []
    }
  ]
}
```

Optional trägt eine Ebene einen Bildpfad in image, ein OBJ in obj oder einen eigenen GLSL-Fragmenttext in frag. Animationen liegen in keys als Objekte mit t in Sekunden sowie Animationswerten. Materialregler pro Monitor bleiben in SQLite. Sie werden bei einem Export nicht als neue Originalwerte eingebrannt. Farbparameter verwenden RGB als drei Zahlen zwischen 0 und 1. Das Studio arbeitet mit 1920 × 1080 und einer zehnsekündigen Timeline.

## Kompatibilitätsweg

1. project.json liefert Typ, file, title, preview und general.properties. Das Programm führt keine Windows-Anwendungsprojekte aus.
2. Das geprüfte Beispiel nutzt die orthografische Projektion, Bildobjekte, origin, scale, angles, Modellbreite und -höhe, material, passes, textures und constantshadervalues. Auralis löst Projekte zuerst lokal und danach im konfigurierten Assets-Ordner auf. Ein vorhandenes TEX hat Vorrang vor den Bildquellen. Eingebettete Standard-Header werden über eigene GLSL-Makros abgebildet. Der interne generische Bildshader berücksichtigt Scroll, Alpha, Power und Bright. Die allgemeine Variantenlogik unterstützt einfache Integer-Combos. Compilerdiagnosen enthalten den Namen des betroffenen Shaderpaars.
3. Ein EGL-Kontext kompiliert Vertex- und Fragmentshader und bindet zeitabhängige Uniforms und Sampler. Diese Variante verwendet Desktop-GLSL 330 compatibility. Für die Qt- und GTK-Ausgabe wird das RGBA-Ergebnis in den Arbeitsspeicher übertragen. Das kostet Bandbreite, insbesondere bei 4K.
4. Im Archivreader stehen die Little-Endian-Varianten PKGV0001, PKGV0009 und PKGV0023 auf der zulässigen Liste. Dateioffsets beziehen sich auf das Ende des Index. Bei Namenskollisionen haben bereits vorhandene lose Ressourcen Vorrang. Ein eigener PKGV0009-Test prüft die Tabelle. Die übrigen Versionen wurden nicht an Originalpaketen verifiziert.
5. Für TEXV0005 und TEXI0001 werden TEXB0001 bis 0004 verzweigt. Der Leser prüft die Grenzen der Mipmaps, dekodiert die größte Ebene und beschneidet gepolsterte Texturen. Er kennt LZ4-Blöcke, RGBA8, R8, RG88, DXT1/3/5 und einige eingebettete Bildtypen. Die Originaldaten bestätigen TEXB0003, DXT5 und RGBA8. Für das nicht versionierte tex-json werden clampuvs und nointerpolation ausgewertet. Video-TEX, LUT und Mehrbildcontainer werden abgelehnt. Kein spekulativer MDL-Leser ist enthalten.
6. Eine separat installierte CLI von linux-wallpaperengine ist optional unter X11 für vertrauenswürdige Szenen auswählbar. Sie erhält eine eingeschränkte Bubblewrap-Umgebung, Ausgabename, Projekt- und Assets-Pfad, Framelimit, Skalierung und Projektparameter. Die externe Integration benötigt die entsprechenden CLI-Optionen und wurde hier nicht ausgeführt. Nicht jede Installation findet ihre Zusatzbibliotheken in dieser Umgebung. Der interne Renderer benötigt diese CLI nicht.

## Quellen und Lizenzprüfung

Die folgenden öffentlich einsehbaren Beschreibungen wurden vor der Implementierung mit dem gelieferten Projekt abgeglichen. Der Reader und die Shaderbrücke sind eigener Code. Kein fremder Renderer, proprietärer Shader und keine Steam-Ressource wurden in die Distribution übernommen.

- [Almamu/linux-wallpaperengine](https://github.com/Almamu/linux-wallpaperengine) dokumentiert GPL-3.0, OpenGL, Projektordner, X11/Wayland und die CLI-Argumente. Die CLI ist als separater Prozess verwendbar. Die externe Laufzeit hat zusätzliche Abhängigkeiten und liefert keine Garantie für jedes Workshop-Projekt.
- [portghost-dev/linux-wallpaperengine](https://github.com/portghost-dev/linux-wallpaperengine) nennt GPLv3 für den Renderer und MIT für die separate Oberfläche. Der Fork beschreibt erweiterte Funktionen und experimentelle Einschränkungen. Der Build bindet ihn nicht ein.
- [Aromatic05, Scene- und Materialfelder](https://github.com/Aromatic05/wallpaper-engine-renderer/blob/master/wpdoc/scenejson.md) erläutert Bildmaterialien, Texturslots, Combos und Shaderparameter.
- [PKGV0009-Aufbau](https://gist.github.com/takase1121/4cc8f1ac1b710ae32ede15f41ecbc887) beschreibt die Feldfolge des Index. [LiveWallpaper, Befunde zu TEX](https://github.com/manndevani/LiveWallpaper/blob/main/docs/FINDINGS.md) enthält Beobachtungen zu Headern, Formaten, Kompression und Nutzflächen. Die konkrete Zuordnung der Referenztexturen wurde zusätzlich an den mitgelieferten PNGs geprüft.
- [WebKitGTK, Prozesssandbox](https://webkitgtk.org/reference/webkit2gtk/2.42.1/method.WebContext.set_sandbox_enabled.html) beschreibt die verwendete Sandbox-API.
