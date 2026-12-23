#!/bin/bash
# Build dist/linux-waves_<version>_all.deb (no root needed; installing it needs sudo).
set -euo pipefail
cd "$(dirname "$0")/.."
VERSION=$(python3 -c "import re;print(re.search(r'VERSION = \"(.+?)\"', open('core/version.py').read()).group(1))")
# Optional Debian revision for rebuilt test packages of the same app version: DEB_REVISION=2 -> 0.0.4-2
# Optional pre-release tag for test packages before the release: DEB_PRE=stage3 -> 0.0.5~stage3 (sorts below 0.0.5)
DEB_VERSION="$VERSION${DEB_PRE:+~$DEB_PRE}${DEB_REVISION:+-$DEB_REVISION}"
PKG=linux-waves
WORK=$(mktemp -d)
ROOT=$WORK/${PKG}_${VERSION}_all
SHARE=$ROOT/usr/share/$PKG
trap 'rm -rf "$WORK"' EXIT

mkdir -p "$ROOT/DEBIAN" "$ROOT/usr/bin" "$SHARE" "$ROOT/usr/share/applications" \
         "$ROOT/usr/share/icons/hicolor/scalable/apps" "$ROOT/usr/share/doc/$PKG"
cp -r app core modules ui resources "$SHARE/"
find "$SHARE" -name "__pycache__" -prune -exec rm -rf {} +
install -m 755 linux-waves "$ROOT/usr/bin/linux-waves"
install -m 644 packaging/com.jgu.LinuxWaves.desktop "$ROOT/usr/share/applications/"
install -m 644 resources/icons/hicolor/scalable/apps/*.svg "$ROOT/usr/share/icons/hicolor/scalable/apps/"
install -m 644 README.md "$ROOT/usr/share/doc/$PKG/README.md"
install -m 644 CHANGELOG.md "$ROOT/usr/share/doc/$PKG/CHANGELOG.md"
install -m 644 packaging/copyright "$ROOT/usr/share/doc/$PKG/copyright"
install -m 644 LICENSE "$ROOT/usr/share/doc/$PKG/LICENSE"

SIZE=$(du -sk "$ROOT/usr" | cut -f1)
cat > "$ROOT/DEBIAN/control" <<CONTROL
Package: $PKG
Version: $DEB_VERSION
Section: hamradio
Priority: optional
Architecture: all
Installed-Size: $SIZE
Depends: python3 (>= 3.12), python3-gi, python3-gi-cairo, python3-cairo, gir1.2-gtk-4.0, gir1.2-adw-1 (>= 1.6), librsvg2-common, python3-websockets (>= 13), gir1.2-gstreamer-1.0, gstreamer1.0-plugins-base, gstreamer1.0-plugins-good, libopus0, libgsm1, gir1.2-secret-1, python3-numpy
Recommends: librtlsdr0, iso-codes, fonts-noto-color-emoji, gstreamer1.0-pipewire, gstreamer1.0-plugins-bad
Maintainer: JGu <noreply@github.com>
Homepage: https://github.com/jgu-linux-apps/linux-waves
Description: Linux Waves - global radio communication and SDR platform
 Listen to railway, ports and airports near you through public receivers,
 talk with people on voice servers with push-to-talk, and see both on a
 map. With a spectrum analyzer and waterfall, in Aurora Dark and Light.
 With your own RTL-SDR USB receiver it plays railway, ports and airports
 around you without the internet.
 Version 0.0.13 works around any city in the world, lists short-wave stations
 that are on the air now, and supports an RTL-SDR USB receiver (not yet tried
 on real hardware).
 Version 0.0.12 opens on Listen: cards for railway, ports and airports that
 say whether a receiver has a free place, railway lines of all Poland, a new
 Talk page, and a daily check for a newer release on GitHub.
 Version 0.0.11 has a tab for finding receivers: it asks the nearest ones
 which of them have airports, ports or railway, and knows Polish city names.
 Version 0.0.10 plays the hiss between calls on FM channels and the airband
 much quieter, only for the user.
 Version 0.0.9 has a readable world map with grouped receivers, a large
 now-playing card with Connect and Disconnect, and one source at a time.
 Version 0.0.8 lists airports (civil and military), Polish ports and railway
 lines near you with their frequencies and tunes a public receiver to them.
 Version 0.0.6 added OpenWebRX (VHF/UHF) receivers, a "What do you
 want to listen to?" view (airports, ports, railway, radio amateurs,
 PMR446, satellites) with the receivers nearest to you, a radio-style
 tuning dial and an optional scan that stops on a signal.
 Version 0.0.5 added a Polish radio community catalogue, the real
 spectrum and waterfall from the connected KiwiSDR receiver, a warning
 before talking on servers linked to radio gateways, and a Free Radio
 Network (FRN) client: log in with your own FRN account (password kept
 in the GNOME keyring), listen to the net and talk with push-to-talk.
 Since 0.0.3 it talks for real: push-to-talk voice over the internet with
 people on a Mumble voice server the user chooses (a short checked list,
 live user counts, or any address), with Opus audio, noise suppression and
 the microphone open only while TALK is held. It also receives real audio
 from KiwiSDR receivers (public list on request) and speaks Polish and
 English. The app never keys a radio itself; on servers linked to radio
 gateways your voice can go on air through those gateways, and the app
 asks before your first transmission there.
 Created by: JGu. Supported by Claude.
CONTROL

cat > "$ROOT/DEBIAN/postinst" <<'POST'
#!/bin/sh
set -e
if command -v gtk-update-icon-cache >/dev/null 2>&1; then
    gtk-update-icon-cache -q -t -f /usr/share/icons/hicolor || true
fi
if command -v update-desktop-database >/dev/null 2>&1; then
    update-desktop-database -q /usr/share/applications || true
fi
exit 0
POST
cp "$ROOT/DEBIAN/postinst" "$ROOT/DEBIAN/postrm"
chmod 755 "$ROOT/DEBIAN/postinst" "$ROOT/DEBIAN/postrm"

mkdir -p dist
dpkg-deb --root-owner-group --build "$ROOT" "dist/${PKG}_${DEB_VERSION}_all.deb" >/dev/null
echo "Built dist/${PKG}_${DEB_VERSION}_all.deb"
