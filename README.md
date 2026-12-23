# Linux Waves

**Global Radio Communication & SDR Platform** for Ubuntu GNOME, part of the JGu Linux Apps series.

Listen to railway, ports and airports near you through public radio receivers, talk with people over the internet
like with a walkie-talkie, and see the receivers and voice servers on a map.

> **Version 0.0.13: any city in the world.** Set Gdańsk, London or Kyiv under *Near*, and the cards look for receivers
> around it. **World radio** lists the short-wave stations that are on the air now, with their language. When a receiver
> is full, the large button waits for a place. A click in the spectrum takes the signal next to it and says what is there.
> Support for your own **RTL-SDR USB receiver** is new and was **not tried on real hardware yet**.
>
> **Version 0.0.12: Listen first.** The app opens on three cards with moving pictures, **Railway**, **Ports and
> ships** and **Airports**, that say whether a receiver has a free place before you click, or wait for one for you. The
> tabs are **Listen**, **Talk** and **Map**. One bar at the bottom shows what plays and why it may be silent. Railway
> lines of all Poland are listed, and the app tells you when a newer version is out. The made-up demo content is off
> unless you ask for it.
>
> **Version 0.0.11: a tab for finding receivers.** Say what you want to hear, and **FIND** asks the receivers
> nearest to you which of them have it, with a clear message at every step. City names work in Polish too
> (Warszawa, Gdynia, Praga).
>
> **Version 0.0.10: quieter hiss between calls.** On ports, railway and the airband the loud hiss of an empty
> channel is played much quieter, and a station that speaks is played at full volume. Only your own playback
> changes: nothing is sent to the receiver.
>
> **Version 0.0.9: a map and a centre you can read.** The map fills its tab, starts at your place, names cities
> and gathers receivers into numbered groups. A large *Now playing* card has **Connect** and a red **Disconnect**
> right under it. A receiver and a voice server never play at the same time any more.
>
> **Version 0.0.8: airports, ports and railway you can really listen to.** The tiles list airfields (civil and
> military), Polish ports and railway lines near you with their frequencies. One *Listen* click finds a public
> receiver, switches it to the right band and tunes it. **Follow the voice** moves to the frequency where
> somebody is talking.
>
> **Version 0.0.7** fixes the analyser label for OpenWebRX (dB, not dBm) and fits narrow windows from 1100 px.
>
> **Version 0.0.6: VHF/UHF receivers and "What do you want to listen to?"** Linux Waves now also listens
> to **OpenWebRX** receivers (airband, marine VHF, railway, PMR446, 2 m / 70 cm), picks receivers for you by
> what you want to hear (**Airports, Ports, Railway, Radio amateurs, PMR446, Satellites**) and by the place
> you live, and tunes with a flat **radio dial and knob** (mouse wheel too) and an optional **SCAN** that
> stops on the first signal it hears. It includes everything from 0.0.5: the Polish radio community
> catalogue, the real KiwiSDR spectrum, the radio-gateway warning and the FRN client.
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

## New in v0.0.12: Listen, Talk, Map

- **Listen** opens first. Each card says whether a receiver nearby is **free** or **full**. Its large button starts
  playing and moves to the channel where somebody is talking; the list below plays just one place. Lines that are or may
  be digital are last, with a warning. *All channels and receivers…* opens the full list.
- **Everything nearby is full?** The large button becomes *Wait for a place*: the app asks once a minute and starts by
  itself. Below it, *Elsewhere, free now* lists other cities; there you hear what goes on there, not at home.
- **Almost always works**: *Radio amateurs*, *CB and PMR*, *World radio* (short-wave stations on the air now, with their language), and *All receivers*,
  the finder (the former FIND tab), also for a typed address.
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
  old demo panel again after a restart. Older sections below call the tabs WORLD SDR (now Listen), WORLD PTT (now
  Talk), WORLD MAP (now Map) and FIND.

## New in v0.0.11: find receivers

- **FIND** tab (SZUKAJ in Polish), in place of the empty AUDIO CONTROL one; the sound settings stay on the right.
  Pick **Airports, Ports, Railway, Radio amateurs, PMR446** or **Satellites** and press **Check the nearest**: up to
  8 receivers per click are asked once each which bands they have. Those that have it move to the top.
- The line above the list says what is going on and what to do next: how many answered, which one is nearest, that
  nothing matches, or that a receiver is full. Asking does not retune any receiver.
- **City names in Polish**: *Warszawa* now works like *Warsaw*, and Gdynia, Sopot, Toruń, Kielce and others are known.
  A city in the search box lists the receivers within 150 km of it.
- **I know an address** checks a receiver that is not on the public lists, for example your own.
- A band in a receiver's settings means it *can* hear that service, not that somebody is talking there now.

## New in v0.0.10: quieter receiver hiss

- **Quieter receiver hiss** (AUDIO CONTROL, on by default): an empty FM channel is loud, even hiss, and the
  receiver's own audio levelling makes it as loud as speech or louder. Linux Waves turns it down to about 5 %
  within a third of a second. A transmission makes the loudness rise and fall with every syllable (and usually
  lifts the signal level), so it is played at full volume, and stays so for a second after the last word.
- Works on FM channels (ports, railway, PMR, amateur FM) and the AM airband, not on broadcast stations, where
  music can sound as even as hiss.
- Nothing is sent to the receiver: other listeners hear no difference. Switch it off to hear everything as before.
- Tuned on a 3-minute recording of a public railway receiver near Gdańsk. A very busy or unusually uneven channel
  may be played loud more often than needed.

## New in v0.0.9: a readable map and centre

- **WORLD MAP** uses the whole centre. It opens on the surroundings of your place (*My area*), with *Poland* and
  *World* one click away. Receivers that would overlap form a group with a number; a click on it comes closer.
  Colours: amber = receiver, blue = voice server, green = playing now.
- A click on a marker only shows what it is. The button in the card below connects.
- **Now playing** card on top: name, frequency, level, and **Connect** / **Disconnect** under each other. *Connect*
  goes back to what you listened to last. The left column has the same pair for voice servers.
- **One source at a time**: starting a receiver leaves the voice server, and the other way round.
- More stations visible in the lists, the playing one in green, and a low spectrum strip that *Enlarge* makes tall.
- When a receiver does not change its band, the app connects to it again once and says so if that fails.

## New in v0.0.8: airports, ports, railway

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

## New in v0.0.5

- **Polish radio community** (left column and *Find a voice server*): a hand-checked catalogue of Polish
  voice servers grouped by kind (CB radio, PMR, amateur radio, general), each with its source, protocol
  label **MUMBLE** or **FRN**, availability and the number of people online (Mumble only). Servers linked to
  radio gateways carry a 📡 mark.
- **Real spectrum and waterfall** in WORLD SDR: while a KiwiSDR receiver is connected, the spectrum and
  waterfall come from that receiver (dBm scale, frequency axis of the receiver's span, peaks; click to tune).
  The view says where its data comes from: **REAL SPECTRUM · KIWISDR**, **DEMO DATA · SYNTHETIC** or
  **ANALYSER OFF**, and the S-meter is tagged **REAL** or **DEMO**. The spectrum toolbar has the analyser
  switch and a dB range / contrast menu. When a receiver ends the session (its per-user time limit), the app says so.
- **Radio-gateway safety**: on a server linked to radio gateways the first press of **MÓW** only shows a
  warning (with a link to the network's rules). *I understand* never transmits; the next press talks, and
  the consent is kept for that server only. While talking there the key shows **TX • ON AIR VIA RADIO
  GATEWAYS**.
- **FRN client** (Free Radio Network, protocol 2014000): *FRN login…* in the catalogue opens a dialog to
  log in with **your own** FRN account, or to request a free account (the dialog shows exactly which fields
  are sent where, and sends them only when you click). You hear the net through the speakers, see who is
  connected, and talk with push-to-talk: the microphone opens only while the key is held **and** after the
  FRN server gave you the floor. The password is kept only in the **GNOME keyring**, and only if you ask.
  See *FRN: what is and is not verified* below.
- **Talk key fix**: holding the mouse button on **MÓW** keeps talking until you release it (0.0.4 released
  it after about 0.5 s because of a click gesture's time-out).
- **Map**: voice servers are drawn above the receivers and win a click on the same spot; each shows its
  protocol and an honest state (*status unknown*, *not reachable*, *FRN • reachable*) instead of
  "0 users"; land crossing the date line (Russia, Fiji) no longer draws a band across the whole map.

## New in v0.0.6: OpenWebRX receivers (VHF/UHF)

KiwiSDR covers 0–30 MHz. Airband (118–137 MHz AM), marine VHF (156–162 MHz), railway (~150 MHz) and other
local services need a VHF/UHF receiver, and those are mostly **OpenWebRX** receivers.

- **WORLD SDR – OpenWebRX**: type a receiver address (e.g. `https://sdr.example.org/`) or pick one in
  *Find receiver*. Linux Waves asks the address for its OpenWebRX `status.json`; a KiwiSDR answers no, and
  the KiwiSDR adapter takes over as before. Real audio (IMA ADPCM or plain PCM, 12 kHz; WFM 48 kHz), the
  real spectrum of the receiver's band, and the signal level in **dB relative to the receiver** (never dBm,
  no S units: OpenWebRX levels are not calibrated). New mode **WFM**.
- **One tuner for everybody**: an OpenWebRX receiver is on one of its owner's bands at a time, and every
  listener hears a slice of that band. Linux Waves tunes only inside the current band. *Switch band* is a
  separate button because it retunes the receiver for every listener. If someone else switches the band,
  the panel says so.
- **Find receiver**: the KiwiSDR list plus the OpenWebRX and WebSDR receivers from **receiverbook.de**, with
  a type filter. receiverbook.de gives no bands and no user counts; *Bands* asks that one receiver.
  WebSDR receivers use their own browser protocol: they open in the web browser.
- **What do you want to listen to?** Six tiles in WORLD SDR: **Airports**, **Ports**, **Railway**,
  **Radio amateurs**, **PMR446** and **Satellites**, and a **Near:** place (any town with an airport nearby,
  from OurAirports, public domain). Airports, Ports and Railway: see v0.0.8 above. The other tiles list the receivers
  nearest to you that have a band for it, ones known to fit first; *Check* asks one receiver for its bands, *Listen* connects. A tile lights up
  green when the connected receiver's band covers it. While connected, the receiver's row says
  **you are listening**, offers **Switch to <band>**, or says **connected, other band**; the app
  switches a band only when you click.
- The address, frequency, mode and band controls are under **Advanced**. The receiver panel and the
  analyser are split by a handle you can drag.
- **Channels and more…**: quick channels that are fixed internationally (marine channel 16, 121.500 MHz,
  PMR446, IARU calling, ISS) and, for airports, the live tower streams of LiveATC (opens LiveATC's page in
  the browser).
- **Tuning dial** under the spectrum: a flat radio-style scale with a red needle where you listen, a knob
  you turn by dragging, and the mouse wheel over the spectrum or the dial (Shift = 10 steps). **STEP** from
  100 Hz to 100 kHz. Tuning stays inside the receiver's current band.
- **SCAN** (optional, off until you press it): hops from signal to signal in the band shown and stops on the
  first one it hears (sensitivity low / medium / high: 15 / 10 / 6 dB above the noise). Press again for the
  next one; turning the knob stops it. It uses the spectrum the receiver already sends and never switches
  the band.
- **Listening note** (shown once): you may listen, but in Poland (Prawo komunikacji elektronicznej, secrecy
  of communications) you must not record, publish, pass on or use messages not meant for you. Linux Waves
  records nothing.

## Real or demo?

The demo column applies only when *Demonstration content* is switched on; the demo map only without live data.

| Part | Real | Demo (labelled) |
|---|---|---|
| WORLD PTT channels and users | after **Connect** to a Mumble or FRN server | before connecting |
| Voice (talk / listen) | Mumble and FRN, over the internet | demo: nothing is sent |
| Map | voice servers (approximate city) and public KiwiSDR receivers, when *Live data on the map* is on | stations and links when it is off |
| WORLD SDR audio and S-meter | connected KiwiSDR or OpenWebRX receiver (tag **REAL**) | without a receiver (tag **DEMO**) |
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

## New in v0.0.4

- **Live map** (on by default, Settings → Map → *Live data on the map*): blue dots are the voice servers of
  the list at their operator's city (approximate), with the number of people online now; amber dots
  are the public KiwiSDR receivers. Click a server → **Connect and talk**, a receiver → **Listen
  here**. Demo stations and the illustrative links are gone from the live map; the refresh button updates
  both lists. Switched off, the map is the old demo without any network use.
- **More voice servers**: *Złomformatyk.pl Voice HQ* (Warszawa, Polish community, usually quiet) and the
  **Free Software Foundation** (Boston, USA; the *Free Space* room is open for everyone). No open server in
  the UK was found: the UK radio-amateur server (BrandMeister) needs a password; add it yourself if you
  have one.

## New in v0.0.3

- **Talk for real (WORLD PTT over Mumble)**: the **Connect** button above the channel list opens **Find a
  voice server**: a short list of public servers checked by hand (open without a password: Disroot, the
  French radio amateurs of DHRS, the talkkonnect community, Freifunk, Debian, EmacsConf) with the number of
  people online right now, plus a field for **any other server address** (and its password, which is never
  saved). Pick your name (default `LW-1234`; radio amateurs use their callsign) and press **Connect**.
- The left column then shows the **server's real channels** (sub-channels marked with `·`) and **the people
  in your channel**; click a channel to move there. Whoever is talking is shown as **TX**, the radio state
  turns to **RX • MUMBLE**, the speaker meter moves and the status bar names who talks.
- **Hold MÓW or Space to talk**: the microphone opens only while the key is held, is encoded with **Opus**
  (20 ms frames, 40 kbit/s) and sent to the server; releasing sends an end-of-speech marker. All safety
  rules of the demo still apply: release, focus loss, switching channel, closing the window and the 60 s
  time-out always end talking. **Noise Gate** and **Echo Cancel** now really work (WebRTC noise
  suppression and echo cancelling, when `gstreamer1.0-plugins-bad` is installed); the microphone slider is
  the talk gain.
- Voices of several people are mixed; each has a 40 ms jitter buffer.
- **Certificates**: servers with a public certificate are verified normally; a self-signed certificate
  (common on community servers) is trusted on first use and pinned, and a later change is refused.
- Clear errors: server full, password needed, name in use, unreachable, connection lost, removed.
- **Disconnect** leaves the server. Nothing connects automatically at start-up.

## New in v0.0.2

- **Find receiver** (the FIND tab since v0.0.11, 🔍 next to the address, or the tower button on the map): the public list of about 800
  KiwiSDR receivers with search, *nearest first* / *most free places* / *name* sorting, a *only with free
  places* and a *covers this frequency* filter, distance in km and **Connect** on each row. On the map the
  real receivers replace the demo SDR markers (amber diamonds, dimmed when full); click one → **Connect and
  listen**. Distances are measured from your time zone's main city (no location service).
- **WORLD SDR – KiwiSDR**: or type a receiver address (`host` or `host:port`, default port 8073), press
  **Connect**. Linux Waves reads the receiver's `/status` first (name, location, users, frequency range) and
  does not connect when all its channels are taken. Then it opens the audio stream: frequency in kHz,
  AM / AMN / USB / LSB / CW / FM, band shortcuts, real signal strength in dBm on the S-meter, a live marker on
  the map, clear states (checking, connecting, connected, receiver busy, error) and a clean disconnect.
  Saved receivers (☆) keep their last frequency and mode. Password-protected receivers are not supported yet.
- **Polish / English**: every visible text is translatable; Settings → Language (System, Polski, English),
  applied after a restart.
- **Favourite channels**: star any channel; favourites are kept in `~/.local/share/linux-waves/userdata.json`.
- **Audio** through GStreamer (PipeWire on Ubuntu): received audio plays on the default output; the speaker
  slider is Linux Waves' own volume. **Mic level monitor** (Audio Control, off by default) shows the real
  microphone level; nothing is recorded, stored or sent.
- **Tab tips**: hovering WORLD PTT / WORLD SDR / WORLD MAP / … explains what you can do there.
- **Map fix**: coastlines were drawn too far south (since v0.0.1); stations and land now share one
  projection, checked by a test.
- **Light / dark app icon** following GNOME's colour scheme, switched inside the app while it runs (see Files).

## Features (since v0.0.1)

- **Top bar**: logo, Listen / Talk / Map, RX / TX status while connected, settings, help, themed title bar.
- **Channels**: public, private and favourite channels with search; active users with country flags and status.
- **Global Radio Map**: offline vector world map (Natural Earth). PTT stations (blue) and SDR receivers
  (amber) are told apart in the legend; dashed lines are illustrative demo links. Drag to pan, scroll / `+` `−`
  / pinch to zoom, arrow keys, click a station for details, *My area*, *Poland* and *World* buttons.
- **Radio Spectrum**: SPECTRUM (trace + waterfall) and WATERFALL views, dB and MHz scales, marked frequency
  with passband per mode (AM, FM, USB, LSB, CW), click to move the marker. Data is synthetic and labelled so.
- **Radio Control**: physical-looking PTT key. Hold the mouse button or **Space** to talk (demo).
  IDLE → TX → simulated RX reply → IDLE. Release always ends TX; losing window focus, switching channel,
  closing the window and a 60 s transmit time-out end it too.
- **Audio Control**: playback volume, mic level monitor; since v0.0.3 microphone level (talk gain), Noise
  Gate and Echo Cancel act on the Mumble voice.
- **Aurora Dark / Aurora Light** themes, switched live in Settings, independent of the GNOME theme
  (a third option follows the system).

## Requirements

Ubuntu 26.10 (GNOME 51, Wayland) or any system with Python ≥ 3.12, GTK 4, libadwaita ≥ 1.6, PyGObject,
pycairo, websockets ≥ 13, GStreamer 1.x (base + good plugins), libopus (Mumble voice codec), libgsm (FRN voice
codec, GSM 06.10) and libsecret's GObject bindings (FRN password in the GNOME keyring). The codecs are loaded
with ctypes; no protobuf, Mumble or FRN library is needed. The .deb pulls all of these in:

```bash
sudo apt install python3-gi python3-gi-cairo python3-cairo gir1.2-gtk-4.0 gir1.2-adw-1 python3-websockets gir1.2-gstreamer-1.0 gstreamer1.0-plugins-base gstreamer1.0-plugins-good gstreamer1.0-pipewire libopus0 libgsm1 gir1.2-secret-1
```

Optional: `gstreamer1.0-plugins-bad` for noise suppression and echo cancelling while talking. Without
GStreamer the app still starts; WORLD SDR and the voice server then say that audio is not available. Without
libgsm the FRN client says that its codec is missing; without the keyring the FRN password is simply not
remembered.

No telemetry. Accounts only where a network needs one (FRN), and only your own.

## Install and remove

Download `linux-waves_0.0.13_all.deb` from [Releases](https://github.com/jgu-linux-apps/linux-waves/releases), then:

```bash
sudo apt install ./linux-waves_0.0.13_all.deb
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
packaging/build_deb.sh        # -> dist/linux-waves_0.0.13_all.deb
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

- **Spectrum** (WORLD SDR, while connected and the analyser is on): one more WebSocket to the same
  receiver (`/kiwi/<ts>/W/F`), never retried when the receiver refuses it.
- **FRN server**, only when you press *Log in and listen*: one TCP connection (port 10024) to the chosen
  server, carrying your FRN e-mail, password, call sign, name, country and city as the FRN protocol requires,
  until you disconnect or quit. One login attempt, no automatic reconnect. The availability check of the
  catalogue only opens and closes a TCP connection.
- **FRN registration**, only when you click *Send registration*: one TCP connection to
  `sysman.freeradionetwork.eu:10025` with the fields the dialog shows.

- **OpenWebRX list** (v0.0.6), together with the KiwiSDR list: one download of `https://www.receiverbook.de/map`;
  only the receiver array is kept, for 30 minutes, in `~/.cache/linux-waves/receiverbook.json`.
- **OpenWebRX receiver** (v0.0.6), only when you press **Connect** (or *Bands* in the finder): one HTTP
  request to `<receiver>/status.json` and, on Connect, one WebSocket (`<receiver>/ws/`) carrying audio,
  spectrum and level until you disconnect, the receiver's session limit ends it, or you quit.

- **New version check** (v0.0.12), once a day and on *Check now*: one request to
  `https://api.github.com/repos/jgu-linux-apps/linux-waves/releases/latest`. GitHub sees your IP address and the app's
  name and version, nothing else is sent. Settings → *Updates* turns it off.
- **Free places** on the Listen page (v0.0.12), when *Live map* is on: while the page is open, up to about ten
  OpenWebRX receivers (those known to carry these bands and the nearest others) get one `status.json` request and, when
  they have a fitting band, one short WebSocket visit that ends as soon as the receiver says whether there is room. No
  audio is requested and no band is switched. At most once in five minutes each; once a minute for a receiver you asked
  the app to wait for. The receiver you are listening to is not asked.
- **Listen** in the Airports, Ports and Railway tiles (v0.0.8): one `status.json` request to each of up to five
  receivers near that place, nearest first, until one has the frequency; then a connection to that one. The
  answers are kept until you quit.

Downloading the list contacts no receiver. No account, no telemetry. Please respect each receiver
owner's time limit and user limit.

## Documentation

- [CHANGELOG.md](CHANGELOG.md): what changed in each version.

## License

Freeware, no modifications. See [LICENSE](LICENSE). Map data: Natural Earth (public domain) via
world-atlas (ISC). Airfields and their frequencies: OurAirports (public domain). Port channels: port regulations
of the maritime offices in Gdynia and Szczecin. Railway channels: public hobbyist lists, checked against each
other.

Created by: JGu. Supported by Claude.
