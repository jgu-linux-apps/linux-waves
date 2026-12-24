# Changelog

## 0.0.14 – 2026-12-24

### Changed
- *Quieter receiver hiss* is gentler: the hiss between calls is played at 18 % instead of 5 %, so the receiver is still
  heard, and so is a voice that is mistaken for hiss.

### Fixed
- Weak voices under hiss were often taken for hiss and turned down with it. More of them are now played at full volume.

## 0.0.13 – 2026-12-24

### Added
- **Your own USB receiver** (RTL-SDR family, chip RTL2832U): when one is plugged in, the railway, ports and airports cards
  play from *My antenna*, without the internet and without a queue. The app asks once where the antenna stands and uses it
  only for places within 40 km of it. A switch on Listen goes back to receivers on the internet. Settings → *My antenna* has
  gain and frequency correction. `linux-waves --usb-check` tests a receiver in a terminal. New dependency:
  python3-numpy; librtlsdr0 is recommended, not required. **Not tried on a real receiver yet.**
- The railway card says when trains cannot be heard in a country (digital in Great Britain, the Netherlands and Finland).
- **Any city in the world** under *Near*: ports and ships work around about 60 receivers near coasts abroad (marine
  channels are the same everywhere), railway also in the USA and Canada, airports as before everywhere. Where nothing
  near has the band, the card offers the nearest known receivers elsewhere, with the place and the distance.
- Ukrainian cities by their Polish, English and Ukrainian names, and the two public web receivers in Ukraine (they open in
  a browser and hear only amateur bands).
- World radio lists what is aimed at the chosen part of the world, first in languages you are likely to understand,
  including Ukrainian Radio at night and the broadcasts in Polish.
- Talk is sorted for people who do not speak Polish when neither the app nor the computer's clock is Polish.
- **World radio** opens a list of short-wave stations that are on the air now, with the language and until when, and the
  next ones. A click plays one; the next click changes the station on the same receiver. The bar names the station by the
  schedule. The list is made from the EiBi schedule for the winter of 2026/27 and says so when it is out of date.

### Changed
- The large button of a card is always about the chosen city: *Listen*, *Wait for a place* when it is full, or *Try again*
  when nobody answers. Free receivers in other cities are an option in a menu below it.

### Fixed
- A click in the spectrum takes the signal next to it, says at the pointer where it will tune, and then what is there:
  a signal, only noise, or one that never stops (usually interference). Before, a click that landed beside a channel or
  on interference looked as if nothing had happened, and a tooltip covered the signals.
- Talk no longer advises "Try in the evening", which it also did in the evening.
- *All channels and receivers…*: the list fills the window while nothing plays; half of it stayed empty.
- When the receiver behind a large Listen button fails, the app goes on to the next place that has a free one.
- *World radio* tuned to 6070 kHz in the evening, where receivers in Poland hear only noise at that time.

## 0.0.12 – 2026-12-23

### Changed
- The app opens on **Listen**: three cards (railway, ports and ships, airports) with a moving picture, a large button
  and the places nearest to you. Each card says whether the receiver has a free place **before** you click. The tabs are
  now Listen, Talk and Map. The receiver finder opens from *All receivers*, the spectrum, tuning and frequency from
  *Show spectrum*; nothing was removed.
- One now-playing bar along the bottom: what plays, the sound level, volume, and one button, Stop or Play again.
- The TALK key is only in Talk (and on the map while you are on a voice server). It appears after joining a server;
  leaving the page ends talking. Space keeps its normal meaning elsewhere.
- Talk is a page of its own: three cards (in Polish, CB radio, the world) with the number of people on each server, all
  servers, and your own address. After joining: rooms on the left, the large key in the middle, who is there and who
  talks on the right. Noise and echo reduction and the other rare settings are under a fold.
- Made-up channels, people and the synthetic spectrum are off. Settings → *Demonstration content* brings them back.
- Lines that are or may be digital are at the end of the railway list with a warning.

### Added
- Free, full or no answer on every card: while Listen is open the app asks a few nearby receivers whether they have a
  place, without playing or retuning anything.
- *Play when a place is free* asks a full receiver once a minute and starts playing when somebody leaves.
- When everything nearby is full, the card offers a farther receiver and names the place. It never goes there by itself.
- Almost always works: *Radio amateurs*, *CB and PMR* (CB channel 19 is new) and *World radio*, which plays a short-wave
  broadcast band and goes on to the next receiver when one is full or ends the visit at once.
- Six moving pictures, livelier where somebody talks. They stop when they are not visible and when animations are turned
  off in the system.
- Once a day the app asks GitHub for the number of the latest release. A newer one is shown at the bottom right, with a
  link to its page; nothing is downloaded or installed by itself. Settings → *Updates* has *Check now* and the switch.
- The bar says why it is silent: "Quiet on the channel. Last voice: 2 min ago", or that the line may be digital.
- The large Listen button follows the voice from the start and tries the next place when no receiver has the first.
- When a receiver is full or does not answer, the next one nearby that has the same band is tried, each once.
- Railway lines of all Poland, not only around Gdańsk: 160 more sections with their channel. The nearest ones are
  listed; a receiver near any point of the line counts. Lines that went over to digital GSM-R are marked.
- *Listen* for the railway looks up to 150 km away and says near which town the receiver stands.
- Three public receivers that the downloaded lists lack (Krosno, Gorlice, Bogdaniec).
- Receivers known to have the wanted band are asked first, ones that were full a moment ago last.

### Fixed
- Receivers that had moved to https (three in Poland) never connected.
- A receiver whose tuner is locked played another band and the search ended there. It now says so and goes on.
- "Users 0/5" was shown for receivers before they had told how many people listen.
- Near the eastern border (Suwałki) there was no railway at all.
- After a change of the place, the railway search still used receivers near the previous one.
- In a 1100 px window labels were cut and an open station list pushed the tuning dial out of the window.
- The public receiver list could be downloaded twice at the same time.

## 0.0.11 – 2026-12-23

### Added
- FIND tab (SZUKAJ in Polish) in place of the AUDIO CONTROL tab, which only said "planned". Pick airports, ports,
  railway, radio amateurs, PMR446 or satellites, and *Check the nearest* asks up to 8 receivers per click, once each,
  which bands they have. A line above the list always says what is going on and what to do next. Receivers that were
  full or could not be reached are marked with the time. *I know an address* checks a receiver that is not on the lists.
- City names in Polish (Warszawa, Praga, Wiedeń) and 47 Polish cities with their own position (Gdynia, Toruń, Kielce).

### Changed
- A city in the search box lists the receivers within 150 km of it and those named after it in Polish or English.
- The search button of WORLD SDR opens the FIND tab instead of a dialog.

### Fixed
- "Warszawa" was not found as a place, only "Warsaw" was; Kraków was shown as Balice.

## 0.0.10 – 2026-12-22

### Added
- Quieter receiver hiss (AUDIO CONTROL, on by default): on FM channels and the AM airband the even hiss of an
  empty channel is played at about 5 %, a transmission at full volume. Hiss is told from a station by how evenly
  it sounds (spread of the loudness over 250 ms) and by a signal level clearly above the noise floor. Only the
  user's playback changes; nothing is sent to the receiver. The log notes every 20 s what was heard.

## 0.0.9 – 2026-12-21

### Changed
- World map: fills its tab, opens on the surroundings of your place, names cities, keeps the shape of countries when
  zoomed in, and gathers receivers into numbered groups. A click shows what a marker is; the button connects.
- A large "Now playing" card with Connect and a red Disconnect under each other, in WORLD SDR, WORLD MAP and
  wherever something plays. Connect goes back to the last station. The left column has the same pair of buttons.
- WORLD SDR: compact category buttons, a taller station list with the playing station in green, a low spectrum
  strip with *Enlarge*.

### Fixed
- The WORLD MAP tab left the lower half of the centre empty.
- A web receiver and a voice server could play at the same time. Starting one now stops the other.
- A Disconnect clicked while a receiver was being replaced could get lost.
- Listen in another tile (Railway, then Ports) could do nothing on a receiver that did not change its band: the app
  connects to it again once. Messages about a click stay for 8 seconds instead of vanishing at once.

## 0.0.8 – 2026-12-21

### Added
- Airports: the tile now lists the airfields nearest to you, civil and military, with their voice frequencies
  (tower, approach, information, ATIS) from OurAirports. *Listen* finds a public receiver within 120 km of the
  airfield, connects, moves it to the right band and tunes it (AM). If other people are listening, or their
  number is unknown, it asks before it moves the receiver. Listening only: nothing is transmitted.
- Ports: the tile lists the Polish ports near you with their marine channels (harbour master, VTS, rescue,
  channel 16) from the port regulations, with the same one-click *Listen* (FM, receivers within 60 km). Where no
  port is known the tile lists receivers as before, and a marine band starts on channel 16.
- Railway (Poland): the tile lists the analogue train channels R1–R7 and the lines around Gdańsk with their
  channel. Lines that moved to digital GSM-R are marked, because they cannot be heard.
- The "now playing" bar names the airfield, port or line. After a click the app stays there for 30 s before it
  follows a voice elsewhere.
- "Talking now" / "heard … ago" per frequency, from the receiver's real spectrum, and **Follow the voice**: when
  your frequency is quiet it hops to an airfield frequency port or train channel in the same band where somebody is talking.
- Frequencies the receiver's owner saved for the current band are listed too.

### Fixed
- No audio after switching to a band that belongs to another device of the same OpenWebRX server.
- 8.33 kHz airband channel names are tuned to their real carrier (118.105 is 118.1000 MHz).

## 0.0.7 – 2026-12-20

### Fixed
- The analyser no longer says "KIWISDR" and "dBm" for OpenWebRX receivers: it shows
  "REAL SPECTRUM · OPENWEBRX" and a dB axis (OpenWebRX levels are relative to the receiver's full scale,
  not calibrated dBm). KiwiSDR stays as before.
- Narrow windows: from the 1100 px minimum up, the right column (TALK, Audio Control) and the status bar
  are no longer cut off. The side columns get narrower below 1520 px and 1260 px, the spectrum view tabs
  become icons, and the status text is shortened (full text in its tooltip).
- Screenshots show the current four tabs; a new one shows a public OpenWebRX receiver.

## 0.0.6 – 2026-12-20

First public release. Includes 0.0.5, which was not released separately.

### Added
- OpenWebRX receivers (VHF/UHF): real audio, the real spectrum of the receiver's band and a relative level
  in dB; mode WFM. Linux Waves tunes only inside the receiver's current band; switching the band is always
  your click, because it retunes the receiver for every listener.
- Find receiver: KiwiSDR plus OpenWebRX and WebSDR receivers from receiverbook.de, a type filter, and a
  search by town (receivers within 150 km of a known place).
- "What do you want to listen to?": tiles for Airports, Ports, Railway, Radio amateurs, PMR446 and
  Satellites with the nearest fitting receivers, a "Near:" place, a now-playing bar, "Channels and more…"
  (fixed international channels, LiveATC tower streams) and a one-time listening note.
- Tuning dial under the spectrum: radio-style scale with a needle, a knob, mouse-wheel tuning, and a step
  of 100 Hz to 100 kHz.
- SCAN (optional): hops between signals in the band shown and stops on the first one heard.
- Map markers: square for OpenWebRX, hollow diamond for WebSDR.

### Changed
- The address, frequency, mode and band controls moved under "Advanced"; the receiver panel and the
  analyser are split by a draggable handle.

## 0.0.5 – not released separately (included in 0.0.6)

### Added
- Polish radio community catalogue: Polish voice servers grouped by kind (CB radio, PMR, amateur radio,
  general), each with its source, a **MUMBLE** / **FRN** label, availability and people online (Mumble).
  Siatka Cieni (Mumble and FRN) and FRN Polska (net "C B") are included and marked as linked to radio.
- Real spectrum and waterfall from the connected KiwiSDR receiver (separate `W/F` channel, never retried),
  with dBm scale, peaks and click-to-tune; source label REAL SPECTRUM · KIWISDR / DEMO DATA · SYNTHETIC /
  ANALYSER OFF; REAL / DEMO tag on the S-meter; analyser switch, dB range and contrast.
- Radio-gateway safety: the first press of the talk key on a server linked to radio gateways only shows a
  warning; accepting never transmits; the consent is kept per server; "TX • ON AIR VIA RADIO GATEWAYS"
  while talking there.
- FRN client (protocol 2014000), a backend separate from Mumble: log in with your own account, client list,
  receive, push-to-talk only after the server gives the floor, account request through the FRN system
  manager. GSM 06.10 codec through libgsm. Password only in the GNOME keyring, on request.
- Integration tests, skipped unless asked for: real KiwiSDR spectrum; real FRN login (listen only).

### Fixed
- Waterfall: rows of another width on the same band (seen on a real KiwiSDR after retuning) ended in an
  endless rebuild (RecursionError). Rows of the old width are dropped, and rows whose length does not match
  the receiver's FFT size are ignored.
- FRN: choosing the net after login no longer goes to the demo backend ("join failed: Unknown channel frn:…"
  in the log). The log now tells how many people are in the net, whether any voice came, whether the server
  gave the floor, and how much speech the session received (counts only, no names).
- The talk key was released about 0.5 s after the mouse button went down (click gesture time-out); it now
  stays keyed until release.
- An honest message when a KiwiSDR receiver ends the session because of its per-user time limit.
- Map: land crossing the date line (Russia, Wrangel Island, Fiji, Antarctica) drew a band across the whole
  map.
- Map: voice servers disappeared under the many receivers; they are now drawn on top and win a click.
- Map: a server without a check result, an unreachable server and an FRN server all showed "0 users"; they
  now show *status unknown*, *not reachable* and *FRN • reachable*, and the details name the protocol.
- Map: a selected demo station lingered after the live data replaced the demo stations.
- Status bar: an FRN session was labelled "Mumble".
- FRN dialog: the registration page had no fields to fill in.

### Changed
- FRN registration checks the operator name rules of the FRN system before sending (`CALLSIGN, Name`: call
  sign in capitals, name capitalised) and suggests a fixed name; the `NOK` answer is explained (the reason
  comes by e-mail). A call sign is now required for a new account; the call sign field turns what you type
  into capitals.
- FRN account form: the city alone is enough (“Gdynia”); the district (“Kraków - Nowa Huta”) is optional.
- The planned RADIO BRIDGE tab and its empty placeholder module were removed; the top bar has four tabs
  (WORLD PTT, WORLD SDR, WORLD MAP, AUDIO CONTROL). Gateway safety for TALK is unchanged.
- Package depends on `libgsm1` and `gir1.2-secret-1`.
- The package description and README no longer say that nothing goes over radio: on gateway-linked servers
  it can, and the app warns first.

### Known limitations
- FRN has not yet been tested with a real FRN server and account. The ending of a transmission (`RX0` as
  in SvxLink vs `TX0` in the published description) and which account system FRN Polska uses are not
  confirmed.
- Voice servers without a known city (the Polish radio servers among them) are listed in the catalogue but
  not shown on the map.
- The channel header (active stations, latency, server EU-AMS-01) stays demo until a server is connected.

## 0.0.4
- Live map: real Mumble voice servers with people online and public KiwiSDR receivers; servers in Poland
  (Warszawa) and the USA (Boston).

## 0.0.3
- Real conversations in WORLD PTT over Mumble (Opus, push-to-talk, certificate pinning); real KiwiSDR audio.

## 0.0.2
- KiwiSDR receiver finder and audio, Polish / English, favourites, light / dark app icon, map projection fix.

## 0.0.1
- First demo: channels, world map, synthetic spectrum and waterfall, push-to-talk key, Aurora themes.
