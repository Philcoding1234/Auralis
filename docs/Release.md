# GitHub und Releases

## Erstes Hochladen

Das Git-Bundle enthält den Branch main mit dem geprüften Start-Commit. Im Downloadverzeichnis ausführen.

```sh
git clone auralis.bundle auralis
cd auralis
git remote remove origin
gh repo create auralis --private --source=. --remote=origin --push
```

Dafür muss die GitHub CLI mit dem gewünschten Konto angemeldet sein. Der Befehl legt ein privates Repository an. Für ein bereits angelegtes leeres Repository stattdessen nach dem Entfernen von origin dessen Git-URL mit `git remote add origin URL` setzen und `git push -u origin main` verwenden.

Wer das ZIP verwendet, entpackt es zunächst und öffnet den Ordner mit README.md. Dann den ersten Commit mit eigener Git-Identität erstellen.

```sh
chmod +x auralis tests/x11.sh packaging/build-deb.sh
git init -b main
git add .
git diff --cached --stat
git commit -m "Initial Auralis 0.1.0 release candidate"
gh repo create auralis --private --source=. --remote=origin --push
```

## Vor dem Veröffentlichen

1. Im Repository die Sichtbarkeit, den Standardbranch main und die Berechtigungen für Actions überprüfen. Als Kurzbeschreibung eignet sich „Live-Wallpaper für Linux mit Qt, OpenGL, Szeneneditor und partiellem Wallpaper-Engine-Import“.
2. Unter Security nach Möglichkeit private Schwachstellenmeldungen aktivieren. Vor Freigabe den Maintainer-Kontakt in packaging/build-deb.sh einsetzen und die Lizenz der enthaltenen Assets prüfen.
3. Den ersten Actions-Lauf einschließlich des X11-Tests kontrollieren. Fehlende Tests auf den tatsächlich unterstützten Desktop-Sitzungen nachholen und den Prüfbericht ergänzen.
4. Bei Versionswechseln VERSION, README, CHANGELOG und die Versionsanzeige der Oberfläche aktualisieren. Änderungen committen. Im sauberen Git-Checkout `make test && make dist` ausführen und unter dist mit `sha256sum -c SHA256SUMS` verifizieren.
5. Erst nach der Prüfung mit `git tag -a v0.1.0 -m "Auralis 0.1.0"` und `git push origin v0.1.0` den Entwurf anstoßen. Der Tag muss zur Datei VERSION passen. Die Pipeline veröffentlicht nichts automatisch. Im Entwurf Paket, Prüfsummen, Versionshinweise und Kennzeichnung als Vorabversion prüfen.

Das ZIP enthält keine Git-Historie. Für die Weiterentwicklung mit vorhandenem Start-Commit ist das Bundle gedacht.
