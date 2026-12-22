#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
export SOURCE_DATE_EPOCH="${SOURCE_DATE_EPOCH:-1767225600}"
version=$(cat VERSION)
out="${1:-../auralis_${version}_all.deb}"
stage="$(mktemp -d)"
trap 'rm -rf "$stage"' EXIT
base="$stage/usr/share/auralis"
install -d "$stage/DEBIAN" "$stage/usr/bin" "$base/engine" "$base/packaging" "$stage/usr/share/doc/auralis"
install -m755 auralis "$base/auralis"
install -m644 engine/*.py "$base/engine/"
install -m644 packaging/auralis.svg "$base/packaging/"
cp -r examples "$base/"
ln -s ../share/auralis/auralis "$stage/usr/bin/auralis"
install -Dm644 packaging/auralis.desktop "$stage/usr/share/applications/auralis.desktop"
install -Dm644 packaging/auralis.svg "$stage/usr/share/icons/hicolor/scalable/apps/auralis.svg"
install -d "$stage/usr/share/doc/auralis/docs"
install -m644 README.md SECURITY.md CONTRIBUTING.md CHANGELOG.md "$stage/usr/share/doc/auralis/"
install -m644 docs/* "$stage/usr/share/doc/auralis/docs/"
install -m644 LICENSE "$stage/usr/share/doc/auralis/copyright"
cat > "$stage/DEBIAN/control" <<EOF
Package: auralis
Version: $version
Architecture: all
Section: graphics
Priority: optional
Maintainer: Auralis Project <auralis@localhost.invalid>
Depends: python3 (>= 3.10), python3-pyqt5, python3-numpy, python3-pil, libqt5svg5, libegl1, libgl1, liblz4-1, ffmpeg, x11-xserver-utils, x11-utils
Recommends: libgl1-mesa-dri, python3-gi, gir1.2-gtk-3.0, libgtk-layer-shell0, qtwayland5, pulseaudio-utils
Suggests: gir1.2-webkit2-4.1, bubblewrap
Description: Native Linux desktop wallpaper library and scene editor
 Local live wallpaper management with a Qt interface, a session daemon,
 OpenGL scenes, FFmpeg video and partial Wallpaper Engine compatibility.
EOF
find "$stage" -type d -exec chmod 755 {} +
find "$stage" -type f ! -name auralis -exec chmod 644 {} +
dpkg-deb --root-owner-group -Zxz -z6 --build "$stage" "$out"
