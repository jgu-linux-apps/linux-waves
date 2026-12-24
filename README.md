# Linux Waves

**Global Radio Communication & SDR Platform** for Ubuntu GNOME, part of the JGu Linux Apps series.

Listen to railway, ports and airports near you through public radio receivers, talk with people over the internet
like with a walkie-talkie, and see the receivers and voice servers on a map.

> **Version 0.0.14: gentler hiss reduction.** The hiss between calls is still turned down, but no longer almost to
> silence, and weak voices are taken for hiss far less often.
>
> **Version 0.0.13: any city in the world.** Set Gdańsk, London or Kyiv under *Near*, and the cards look for receivers
> around it. **World radio** lists the short-wave stations that are on the air now, with their language. When a receiver
> is full, the large button waits for a place. A click in the spectrum takes the signal next to it and says what is there.
> Support for your own **RTL-SDR USB receiver** is new and was **not tried on real hardware yet**.
>
> Linux Waves itself never keys a radio. On servers linked to **radio gateways** (Siatka Cieni, FRN networks)
> other people's gateways can put your voice **on air**: the app says so and asks before your first
> transmission there. Demonstration data is always labelled as such (see *Real or demo?* below).

| Aurora Dark | Aurora Light |
|---|---|
| ![Talk](docs/screenshots/talk-pl.png) | ![Live map, Aurora Light](docs/screenshots/world-map-live-light-pl.png) |
| ![Listen, Aurora Dark, Polish](docs/screenshots/aurora-dark.png) | ![Listen, Aurora Light, English](docs/screenshots/aurora-light.png) |
| ![Receiver details, Polish](docs/screenshots/world-sdr-kiwisdr-pl.png) | ![Receiver details, English](docs/screenshots/world-sdr-kiwisdr-light.png) |

| Find receiver · real spectrum (KiwiSDR) | Real spectrum (OpenWebRX) |
|---|---|
| ![Find receiver](docs/screenshots/find-receiver-pl.png) | ![Real spectrum from a public OpenWebRX](docs/screenshots/world-sdr-openwebrx-pl.png) |
| ![Real spectrum from a public KiwiSDR](docs/screenshots/world-sdr-real-spectrum-pl.png) | ![Talk, before joining](docs/screenshots/talk-cards-pl.png) |

*The lists and the map show real voice servers and public receivers. The Talk screenshot with the red key is connected to a local test
voice server, the two receiver-details screenshots to a local test receiver (127.0.0.1). The two real-spectrum
screenshots show the layout before 0.0.9; they are connected to the public KiwiSDR F5LFE (7.1 MHz, levels in dBm) and
to the public OpenWebRX SP2SDK in Gdynia (on the band its owner set, levels in dB relative to the receiver's full scale).*

| Airports near you | Ports near you | Railway near you |
|---|---|---|
| ![Airports](docs/screenshots/listen-airports-pl.png) | ![Ports](docs/screenshots/listen-ports-pl.png) | ![Railway](docs/screenshots/listen-railway-pl.png) |

*Not connected in these three: they show what can be picked near Gdańsk.*

## New in v0.0.14: gentler hiss reduction

- The hiss between calls is played at 18 % instead of 5 %, so you hear that the receiver is there.
- Weak voices are far less often taken for hiss and turned down. This was tuned on simulated weak signals.
- Steady interference can still be taken for a voice and played at full volume.

## New in v0.0.13: the whole world, short wave, USB

- **Any city** under *Near*. Ports and ships work around about 60 receivers near coasts abroad, railway also in the USA
  and Canada, airports everywhere. Where nothing near has the band, the card offers the nearest receivers elsewhere.
- **World radio** lists short-wave stations on the air now, with the language and until when (EiBi schedule, winter
  2026/27). A click plays one.
- **Spectrum**: the label at the pointer shows where a click will tune; a click near a signal takes that signal. Then the
  plot says whether there is a signal, only noise, or one that never stops, which is usually interference.
- **Your own USB receiver**, below.

## Your own USB receiver (new in v0.0.13, not tried on real hardware yet)

A small **RTL-SDR** receiver (chip RTL2832U: RTL-SDR Blog V3 and V4, Nooelec and others) in a USB port plays railway,
ports and airports around you **without the internet** and without other listeners. So far this was tested only with a
simulated receiver.

1. Plug it in. If the app says that the driver library is missing: `sudo /usr/bin/apt install librtlsdr0`, then unplug the
   receiver and plug it in again. The package also sets the access rights (group `plugdev`) and takes the receiver over from
   the kernel's TV driver by itself; nothing has to be blacklisted.
2. `linux-waves --usb-check` in a terminal lists it, opens it and measures what the antenna hears.
3. In **Listen**, say once where the antenna stands. The cards then show *my antenna*.

- The antenna hears only its own surroundings, so it is offered for places within 40 km of it. For any other city under
  *Near* the cards use receivers on the internet, as they do when you turn the switch off.
- It hears 2 MHz at once: *Follow the voice* works inside this window, and any other channel moves the tuner without asking.
- Settings → *My antenna*: gain, frequency correction (ppm), the antenna's place, and which receiver when there are several.
- Levels are in dB relative to the receiver's full scale. It only receives; nothing is recorded or sent.
- RTL-SDR Blog V4: support is in the source of the library 2.0.3 that Ubuntu 26.10 has, short wave included. V3 short wave
  (direct sampling) is not supported.
- One processor core is used at about 5-10 % (measured with synthetic samples).

## Listen, Talk, Map

- **Listen** opens first. Each card says whether a receiver nearby is **free** or **full**. Its large button starts
  playing and moves to the channel where somebody is talking; the list below plays just one place. Lines that are or may
  be digital are last, with a warning. *All channels and receivers…* opens the full list.
- **Everything nearby is full?** The large button becomes *Wait for a place*: the app asks once a minute and starts by
  itself. Below it, *Elsewhere, free now* lists other cities; there you hear what goes on there, not at home.
- **Almost always works**: *Radio amateurs*, *CB and PMR*, *World radio* (short-wave stations on the air now, with their language), and *All receivers*,
  the finder, also for a typed address.
- **Moving pictures** are calm, and livelier where somebody talks. They stop with the system's animations setting.
- **Now playing** along the bottom: the station, the sound level, volume, **Stop** or **Play again**, and one line that
  says whether somebody talks, or that silence is normal and when the last voice was. **Show spectrum** opens the
  spectrum, waterfall, tuning dial, frequency, mode and band.
- **Talk**: three cards, *In Polish*, *CB radio* and *The world*, with the number of people online and **Join**. On a
  server the big TALK key is in the middle, rooms on the left, and on the right who is there and who talks. *Noise, echo
  and more…* holds the rare settings. Elsewhere the key is not shown and Space does not transmit.
- **New versions**: once a day the app asks GitHub for the number of the latest release and shows a newer one at the
  bottom right, with a link to the download page. It never downloads or installs anything. Settings → *Updates*.
- **Demonstration content** (made-up channels, people and spectrum) is off. Settings → *Demonstration content* shows the
  old demo panel again after a restart.

## Airports, ports, railway

- **Airports**: civil and military airfields nearest to you, with tower, approach, information and ATIS
  frequencies (OurAirports, 10 800 airfields worldwide). Receivers are looked for within 120 km. AM.
- **Ports** (Poland; elsewhere the channels common to the whole world, around receivers near a coast): marine channels of the harbour masters, vessel traffic services, sea rescue and channel 16,
  from the port regulations. Receivers within 60 km. FM. Some ports share a channel.
- **Railway** (Poland; in the USA and Canada the shared railway channels): the analogue train channels R1–R7, and about 170 sections of line all over the country with
  their channel. The channels come from a hobbyist list of 2011, so some may have changed. Lines on digital **GSM-R**
  (Warsaw – Gdańsk, Warsaw – Poznań, Wrocław – Opole and others since December 2025 and March 2026) are marked: they
  cannot be heard. Only a few public receivers in Poland have the railway band (Gdynia, Marki near Warsaw, Krosno), and
  they have 2 to 5 places each. When the receiver is not near you, the card says where it stands.
- **Listen** connects to a nearby public OpenWebRX receiver, moves it to the right band and tunes it. The
  receiver has one tuner for everybody, so Linux Waves asks first when other people are listening.
- **Follow the voice**: when your frequency is quiet, hops to a listed frequency in the same band where the
  receiver's real spectrum shows a signal. After a click it stays put for 30 seconds.
- **Talking now** / **heard … ago** tags, the station's name in the *Now playing* bar, and the frequencies the
  receiver's owner saved for the band.
- Expect mostly silence or hiss between short calls. Public lists can be out of date, and not every place has a
  receiver nearby. Where no port or line is known, the tile lists the nearest receivers. Listening only: nothing
  is transmitted.

## Quieter receiver hiss

- **Quieter receiver hiss** (on by default): an empty FM channel is loud, even hiss, and the
  receiver's own audio levelling makes it as loud as speech or louder. Linux Waves turns it down to about
  18 % (5 % up to version 0.0.13) within half a second. A transmission makes the loudness rise and fall with every
  syllable (and usually lifts the signal level), so it is played at full volume, and stays so for a second after the
  last word.
- Works on FM channels (ports, railway, PMR, amateur FM) and the AM airband, not on broadcast stations, where
  music can sound as even as hiss.
- Nothing is sent to the receiver: other listeners hear no difference. Switch it off to hear everything as before.
- Tuned on a 3-minute recording of a public railway receiver near Gdańsk. A very busy or unusually uneven channel
  may be played loud more often than needed.

## Receivers, spectrum and talking

- **Receivers**: public **KiwiSDR** (0-30 MHz) and **OpenWebRX** (mostly VHF/UHF) receivers play in the app; WebSDR
  receivers open in the web browser. *All receivers* finds them by service, distance or address. A band in a receiver's
  settings means it *can* hear that service, not that somebody is talking there now.
- **One tuner for everybody**: every listener of an OpenWebRX receiver shares its band. Tuning stays inside the band;
  the app asks before it switches the band while other people are listening.
- **Show spectrum**: the real spectrum and waterfall, a tuning dial (mouse wheel, Shift = 10 steps) and **SCAN**, which
  stops on the first signal it hears. KiwiSDR levels are in dBm; OpenWebRX levels are relative to the receiver.
- **Voice servers** (Mumble and FRN): hold the TALK key or **Space**. The microphone is open only while you hold it;
  losing window focus, changing the room and a limit of 60 seconds end talking too. Nothing connects at start-up.
- **Radio gateways**: on a server linked to them the first press only shows a warning. While you talk there, the key says
  that you are on air through radio gateways.
- **Certificates**: a self-signed certificate of a voice server is trusted on first use; a later change is refused.
- **Listening note**: you may listen, but in Poland (Prawo komunikacji elektronicznej, secrecy of communications) you
  must not record, publish, pass on or use messages not meant for you. Linux Waves records nothing.
- **Polish and English**, **Aurora Dark** and **Aurora Light**: in Settings.

## Real or demo?

The demo column applies only when *Demonstration content* is switched on; the demo map only without live data.

| Part | Real | Demo (labelled) |
|---|---|---|
| Talk: channels and users | after **Connect** to a Mumble or FRN server | before connecting |
| Voice (talk / listen) | Mumble and FRN, over the internet | demo: nothing is sent |
| Map | voice servers (approximate city) and public KiwiSDR receivers, when *Live data on the map* is on | stations and links when it is off |
| Receiver audio and S-meter | connected KiwiSDR or OpenWebRX receiver (tag **REAL**) | without a receiver (tag **DEMO**) |
| Spectrum and waterfall | connected receiver (**REAL SPECTRUM · KIWISDR** / **OPENWEBRX**) | otherwise (**DEMO DATA · SYNTHETIC**) |
| Channel header "active stations / latency / server EU-AMS-01" | – | always demo until a server is connected |

## FRN: what is and is not verified

- The protocol was implemented from the published FRN protocol description (freeradionetwork.eu) and
  checked against SvxLink's GPL client as a reference (no code copied).
- Log-in and receiving voice packets work with a real server and account (gridofshadows.pl, December 2026).
  Talking has not been confirmed by a listener yet, so treat FRN as a preview.
- FRN servers belong to different account systems: the dialog registers with
  `sysman.freeradionetwork.eu` (the system used by Siatka Cieni); FRN Polska may need an account from its
  own operator. If the login is refused, ask the server's operator where to register.
- A new FRN account needs an operator name like `SP2ABC, Jan`: a call sign in capitals (without a licence,
  a nickname such as `JAN`) and the name with a capital first letter. The dialog checks this before
  sending and suggests a fixed name; a refused registration (`NOK`) is explained by e-mail.
- How a transmission is ended (`RX0`, as SvxLink does, versus `TX0` in the published description) is not
  confirmed on a real server.
- The availability check of an FRN server only tells whether its port answers; FRN reports who is
  connected only after login.

## Requirements

Ubuntu 26.10 (GNOME 51, Wayland) or any system with Python ≥ 3.12, GTK 4, libadwaita ≥ 1.6, PyGObject,
pycairo, websockets ≥ 13, GStreamer 1.x (base + good plugins), libopus (Mumble voice codec), libgsm (FRN voice
codec, GSM 06.10) and libsecret's GObject bindings (FRN password in the GNOME keyring). The codecs are loaded
with ctypes; no protobuf, Mumble or FRN library is needed. The .deb pulls all of these in:

```bash
sudo apt install python3-gi python3-gi-cairo python3-cairo gir1.2-gtk-4.0 gir1.2-adw-1 python3-websockets gir1.2-gstreamer-1.0 gstreamer1.0-plugins-base gstreamer1.0-plugins-good gstreamer1.0-pipewire libopus0 libgsm1 gir1.2-secret-1
```

Optional: `gstreamer1.0-plugins-bad` for noise suppression and echo cancelling while talking. Without
GStreamer the app still starts; Listen and the voice server then say that audio is not available. Without
libgsm the FRN client says that its codec is missing; without the keyring the FRN password is simply not
remembered.

No telemetry. Accounts only where a network needs one (FRN), and only your own.

## Install and remove

Download `linux-waves_0.0.14_all.deb` from [Releases](https://github.com/jgu-linux-apps/linux-waves/releases), then:

```bash
sudo apt install ./linux-waves_0.0.14_all.deb
```

```bash
sudo apt remove linux-waves
```

Removing the package leaves your own files (settings, favourites, cache, log; see *Files*). To delete them
as well:

```bash
rm -rf ~/.config/linux-waves ~/.local/share/linux-waves ~/.cache/linux-waves
```

A saved FRN password stays in the GNOME keyring until you remove it: open **Passwords and Keys**
(seahorse) and delete *Linux Waves – FRN (…)*, or untick *Remember the password* and log in once.

## Run from source

```bash
./linux-waves
```

## Build the .deb

```bash
packaging/build_deb.sh        # -> dist/linux-waves_0.0.14_all.deb
```

## Keyboard

| Key | Action |
|---|---|
| Space (hold) | Push to talk (not while typing in a text field) |
| Ctrl+, | Settings |
| F1 | Help / About |
| Ctrl+Q | Quit |
| Map: arrows, `+`, `−`, Esc | Pan, zoom, clear selection |

## Files

| What | Where |
|---|---|
| Settings (theme, language, last receiver) | `~/.config/linux-waves/settings.json` |
| Settings: your name on voice servers, last server | `~/.config/linux-waves/settings.json` |
| Settings: FRN e-mail, call sign, name, country, city (never the password); radio-gateway consents | `~/.config/linux-waves/settings.json` |
| FRN password (only with *Remember the password*) | GNOME keyring, item *Linux Waves – FRN (e-mail)* |
| Favourites, saved receivers, added voice servers, pinned server certificates | `~/.local/share/linux-waves/userdata.json` |
| Log | `~/.cache/linux-waves/linux-waves.log` |
| Public receiver list (cache, 30 min) | `~/.cache/linux-waves/kiwisdr-directory.json` |
| Light/dark launcher icon (optional) | `~/.local/share/icons/hicolor/scalable/apps/linux-waves.svg` |

The launcher icon file is the one place outside the Linux Waves folders: GNOME has no light/dark variant for
app icons, so while Linux Waves runs it copies the matching icon there when the GNOME colour scheme changes.
It never overwrites a file it did not write; set `"dock_icon_follows_theme": false` in `settings.json` to
turn it off (delete the file to return to the default icon). Nothing keeps running after the window is
closed: the receiver connection, audio and microphone meter stop with the app.

## Network use

- **Receiver list**, only when you open *Find receiver* or press the map's tower button: one download of
  `http://rx.linkfanel.net/kiwisdr_com.js`, the machine-readable copy of kiwisdr.com/public made for map
  tools (about 0.9 MB). It is cached for 30 minutes in `~/.cache/linux-waves/kiwisdr-directory.json`.
  kiwisdr.com/public itself has a browser check, which Linux Waves does not try to get around.
- **Receiver**, only when you press **Connect**: one HTTP request to `http://<receiver>/status` and one
  WebSocket audio stream (`/kiwi/<ts>/SND`, older firmware `/<ts>/SND`) until you disconnect or quit.

- **Live map** (when on): at start-up and on the map's refresh button, the UDP ping of the voice servers on
  the list and the receiver-list download described here.
- **Voice server list**, while *Find a voice server* is open: one 12-byte UDP "ping" to each server on
  that list (the same request the official Mumble client sends for its server list), answered with the
  number of users. The official Mumble public list (publist.mumble.info) answers only the Mumble client
  itself, so Linux Waves does not use it.
- **Voice server**, only when you press **Connect**: one TLS connection to the server (default port 64738)
  until you disconnect or quit. Your voice travels inside it, only while you hold the talk key. The server
  sees your chosen name and your IP address, like with any Mumble client.

- **Spectrum** (while connected and the analyser is on): one more WebSocket to the same
  receiver (`/kiwi/<ts>/W/F`), never retried when the receiver refuses it.
- **FRN server**, only when you press *Log in and listen*: one TCP connection (port 10024) to the chosen
  server, carrying your FRN e-mail, password, call sign, name, country and city as the FRN protocol requires,
  until you disconnect or quit. One login attempt, no automatic reconnect. The availability check of the
  catalogue only opens and closes a TCP connection.
- **FRN registration**, only when you click *Send registration*: one TCP connection to
  `sysman.freeradionetwork.eu:10025` with the fields the dialog shows.

- **OpenWebRX list**, together with the KiwiSDR list: one download of `https://www.receiverbook.de/map`;
  only the receiver array is kept, for 30 minutes, in `~/.cache/linux-waves/receiverbook.json`.
- **OpenWebRX receiver**, only when you press **Connect** (or *Bands* in the finder): one HTTP
  request to `<receiver>/status.json` and, on Connect, one WebSocket (`<receiver>/ws/`) carrying audio,
  spectrum and level until you disconnect, the receiver's session limit ends it, or you quit.

- **New version check**, once a day and on *Check now*: one request to
  `https://api.github.com/repos/jgu-linux-apps/linux-waves/releases/latest`. GitHub sees your IP address and the app's
  name and version, nothing else is sent. Settings → *Updates* turns it off.
- **Free places** on the Listen page, when *Live map* is on: while the page is open, up to about ten
  OpenWebRX receivers (those known to carry these bands and the nearest others) get one `status.json` request and, when
  they have a fitting band, one short WebSocket visit that ends as soon as the receiver says whether there is room. No
  audio is requested and no band is switched. At most once in five minutes each; once a minute for a receiver you asked
  the app to wait for. The receiver you are listening to is not asked.
- **Listen** in the Airports, Ports and Railway tiles: one `status.json` request to each of up to five
  receivers near that place, nearest first, until one has the frequency; then a connection to that one. The
  answers are kept until you quit.

Downloading the list contacts no receiver. No account, no telemetry. Please respect each receiver
owner's time limit and user limit.

## Documentation

- [CHANGELOG.md](CHANGELOG.md): what changed in every version, older ones too.

## License

Freeware, no modifications. See [LICENSE](LICENSE). Map data: Natural Earth (public domain) via
world-atlas (ISC). Airfields and their frequencies: OurAirports (public domain). Port channels: port regulations
of the maritime offices in Gdynia and Szczecin. Railway channels: public hobbyist lists, checked against each
other.

Created by: JGu. Supported by Claude.
