"""Polish translation. Keys are the English message ids used in the source."""

CATALOG: dict[str, str] = {
    "": "",
    "—": "—",
    "S9+": "S9+",
    "LINUX WAVES": "LINUX WAVES",
    "Global Radio Communication": "Globalna komunikacja radiowa",
    "Radio state. PTT is a demo; WORLD SDR receives real audio.":
        "Stan radia. PTT działa demonstracyjnie, WORLD SDR odbiera prawdziwy dźwięk.",
    "RX • DEMO": "RX • DEMO",
    "TX • DEMO": "TX • DEMO",
    "RX • KIWISDR": "RX • KIWISDR",
    "OFFLINE": "OFFLINE",
    "Demo mode: simulated server EU-AMS-01, no network connection":
        "Tryb demo: symulowany serwer EU-AMS-01, bez połączenia sieciowego",
    "KiwiSDR: receiving from {name} — {khz:.2f} kHz {mode}": "KiwiSDR: odbiór z {name} — {khz:.2f} kHz {mode}",
    "Connected KiwiSDR — real audio, {khz:.2f} kHz {mode}":
        "Połączony KiwiSDR — prawdziwy dźwięk, {khz:.2f} kHz {mode}",
    "Uptime: 0h 00m": "Czas pracy: 0 h 00 min",
    "Uptime: {h}h {m:02d}m": "Czas pracy: {h} h {m:02d} min",
    "Settings": "Ustawienia",
    "Settings (Ctrl+,)": "Ustawienia (Ctrl+,)",
    "Help": "Pomoc",
    "Help and about (F1)": "Pomoc i informacje (F1)",

    # channels
    "CHANNELS": "KANAŁY",
    "Search channels": "Szukaj kanałów",
    "PUBLIC CHANNELS": "KANAŁY PUBLICZNE",
    "PRIVATE CHANNELS": "KANAŁY PRYWATNE",
    "FAVORITES": "ULUBIONE",
    "ACTIVE USERS": "AKTYWNI UŻYTKOWNICY",
    "Add to favorites": "Dodaj do ulubionych",
    "Remove from favorites": "Usuń z ulubionych",
    "{name}, {n} users": "{name}, użytkowników: {n}",
    "Idle": "Wolny",
    "RX": "RX",
    "TX": "TX",

    # channel header
    "CURRENT CHANNEL": "BIEŻĄCY KANAŁ",
    "SIGNAL STRENGTH": "SIŁA SYGNAŁU",
    "ACTIVE STATIONS:": "AKTYWNE STACJE:",
    "LATENCY:": "OPÓŹNIENIE:",
    "SERVER:": "SERWER:",
    "{ms} ms": "{ms} ms",
    "Channel values are demonstration data. The S-meter shows the real signal while a KiwiSDR is connected.":
        "Wartości kanału są demonstracyjne. S-metr pokazuje prawdziwy sygnał, gdy połączony jest KiwiSDR.",

    # map
    "GLOBAL RADIO MAP": "GLOBALNA MAPA RADIOWA",
    "PTT station": "Stacja PTT",
    "SDR receiver": "Odbiornik SDR",
    "Demo link (illustrative)": "Połączenie demo (poglądowe)",
    "DEMO DATA": "DANE DEMO",
    "Stations, positions and links are examples. No network is used.":
        "Stacje, pozycje i połączenia są przykładowe. Sieć nie jest używana.",
    "(1 user)": "(1 użytkownik)",
    "({n} users)": "(użytkowników: {n})",
    "(SDR receiver)": "(odbiornik SDR)",
    "(connected receiver)": "(połączony odbiornik)",
    "PTT STATION": "STACJA PTT",
    "SDR RECEIVER": "ODBIORNIK SDR",
    "Location": "Lokalizacja",
    "Coordinates": "Współrzędne",
    "Users": "Użytkownicy",
    "Info": "Informacje",
    "Demo station — example position, not a live connection.":
        "Stacja demonstracyjna — przykładowa pozycja, nie prawdziwe połączenie.",

    # spectrum
    "SPECTRUM": "WIDMO",
    "WATERFALL": "WODOSPAD",
    "DEMO DATA · SYNTHETIC": "DANE DEMO · SYNTETYCZNE",
    "Generated signals for the prototype. No receiver is connected.":
        "Sygnały generowane na potrzeby prototypu. Żaden odbiornik nie jest podłączony.",
    "Synthetic demo data — not real SDR reception. Click to move the marker.":
        "Syntetyczne dane demo — to nie jest prawdziwy odbiór SDR. Kliknij, aby przesunąć znacznik.",
    "Waiting for demo data…": "Czekam na dane demo…",
    "SYNTHETIC · NOT RECEIVED": "SYNTETYCZNE · NIE ODEBRANE",
    "{mode} demodulation": "Demodulacja {mode}",

    # radio panel
    "TX READY": "GOTOWY DO NADAWANIA",
    "RX • RECEIVING": "RX • ODBIÓR",
    "TX • ON AIR (DEMO)": "TX • NADAWANIE (DEMO)",
    "TALK": "MÓW",
    "ON AIR": "NADAJĘ",
    "PUSH TO TALK": "PUSH TO TALK",
    "Push to talk (hold, or hold Space)": "Naciśnij i mów (przytrzymaj albo przytrzymaj Spację)",
    "Hold to talk (demo: no audio is sent). Keyboard: hold Space.":
        "Przytrzymaj, aby mówić (demo: dźwięk nie jest wysyłany). Klawiatura: przytrzymaj Spację.",
    "Hold to transmit": "Przytrzymaj, aby nadawać",
    "or hold Space • demo: nothing is transmitted": "lub przytrzymaj Spację • demo: nic nie jest nadawane",
    "MICROPHONE": "MIKROFON",
    "SPEAKERS": "GŁOŚNIKI",
    "AUDIO CONTROL": "STEROWANIE DŹWIĘKIEM",
    "Microphone level preference (no device is changed)":
        "Preferowany poziom mikrofonu (żadne urządzenie nie jest zmieniane)",
    "Linux Waves playback volume (system volume is not changed)":
        "Głośność odtwarzania Linux Waves (głośność systemu nie jest zmieniana)",
    "Speaker level (demo, no device is changed)": "Poziom głośnika (demo, żadne urządzenie nie jest zmieniane)",
    "Noise Gate": "Bramka szumów",
    "Echo Cancel": "Usuwanie echa",
    "Mic level monitor": "Podgląd poziomu mikrofonu",
    "Shows the real microphone level. Read only: nothing is recorded, stored or sent.":
        "Pokazuje prawdziwy poziom mikrofonu. Tylko odczyt: nic nie jest nagrywane, zapisywane ani wysyłane.",
    "{label} (preference, no audio processing yet)": "{label} (preferencja, bez przetwarzania dźwięku)",
    "Noise Gate and Echo Cancel are preferences for later versions. System audio settings are never changed.":
        "Bramka szumów i usuwanie echa to preferencje na przyszłe wersje. Ustawienia dźwięku systemu nigdy "
        "nie są zmieniane.",
    "Real level when the monitor or a receiver is on; otherwise a demo animation":
        "Prawdziwy poziom, gdy włączony jest podgląd lub odbiornik; w przeciwnym razie animacja demo",
    "No microphone available": "Brak dostępnego mikrofonu",

    # receiver panel
    "KIWISDR RECEIVER": "ODBIORNIK KIWISDR",
    "REAL AUDIO": "PRAWDZIWY DŹWIĘK",
    "Audio comes from a real receiver somewhere in the world.":
        "Dźwięk pochodzi z prawdziwego odbiornika gdzieś na świecie.",
    "DISCONNECTED": "ROZŁĄCZONY",
    "CHECKING": "SPRAWDZAM",
    "CONNECTING": "ŁĄCZENIE",
    "CONNECTED": "POŁĄCZONY",
    "RECEIVER BUSY": "ODBIORNIK ZAJĘTY",
    "ERROR": "BŁĄD",
    "Receiver address, e.g. myradio.example.org:8073": "Adres odbiornika, np. mojeradio.example.org:8073",
    "Type the address of one KiwiSDR. Linux Waves never searches or scans receivers on its own.":
        "Wpisz adres jednego odbiornika KiwiSDR. Linux Waves nigdy sam nie wyszukuje ani nie skanuje odbiorników.",
    "Saved receivers": "Zapisane odbiorniki",
    "Save this receiver": "Zapisz ten odbiornik",
    "Connect": "Połącz",
    "Disconnect": "Rozłącz",
    "Not connected. Enter an address and press Connect.": "Brak połączenia. Wpisz adres i naciśnij Połącz.",
    "FREQUENCY": "CZĘSTOTLIWOŚĆ",
    "Frequency in kHz (0–30000)": "Częstotliwość w kHz (0–30000)",
    "kHz": "kHz",
    "BANDS": "PASMA",
    "Tune to {khz:.0f} kHz {mode}": "Dostrój do {khz:.0f} kHz {mode}",
    "Spectrum below is still synthetic": "Widmo poniżej jest nadal syntetyczne",
    "Audio output is not available (GStreamer missing).": "Wyjście dźwięku jest niedostępne (brak GStreamera).",
    "Saved: {address}": "Zapisano: {address}",
    "No saved receivers yet.\nType an address and press +.":
        "Brak zapisanych odbiorników.\nWpisz adres i naciśnij +.",
    "Forget this receiver": "Usuń ten odbiornik",
    "users {n}/{m}": "użytkownicy {n}/{m}",

    # KiwiSDR adapter
    "Enter the receiver address, e.g. myradio.example.org:8073":
        "Wpisz adres odbiornika, np. mojeradio.example.org:8073",
    "The address must not contain a user name or password": "Adres nie może zawierać nazwy użytkownika ani hasła",
    "Invalid address": "Nieprawidłowy adres",
    "Invalid port": "Nieprawidłowy port",
    "The address did not answer like a KiwiSDR receiver": "Pod tym adresem nie odpowiada odbiornik KiwiSDR",
    "The receiver did not answer (time-out)": "Odbiornik nie odpowiedział (przekroczony czas)",
    "The receiver answered with HTTP error {code}": "Odbiornik odpowiedział błędem HTTP {code}",
    "Cannot reach the receiver: {reason}": "Nie można połączyć się z odbiornikiem: {reason}",
    "Checking the receiver…": "Sprawdzam odbiornik…",
    "All {n} channels of this receiver are in use. Try again later.":
        "Wszystkie kanały tego odbiornika ({n}) są zajęte. Spróbuj później.",
    "The receiver is offline": "Odbiornik jest wyłączony",
    "Connecting…": "Łączenie…",
    "Cannot open the audio connection: {reason}": "Nie można otworzyć połączenia audio: {reason}",
    "Connection lost: {reason}": "Utracono połączenie: {reason}",
    "Unsupported mode {mode}": "Nieobsługiwana modulacja {mode}",
    "Frequency outside the receiver range ({lo:.0f}–{hi:.0f} kHz)":
        "Częstotliwość poza zakresem odbiornika ({lo:.0f}–{hi:.0f} kHz)",
    "Disconnected": "Rozłączono",
    "The receiver closed the connection (time limit or kicked)":
        "Odbiornik zamknął połączenie (limit czasu albo rozłączenie przez operatora)",
    "This receiver needs a password (not supported yet)": "Ten odbiornik wymaga hasła (jeszcze nieobsługiwane)",
    "The receiver is down for maintenance": "Odbiornik jest wyłączony na czas prac serwisowych",
    "The receiver redirects to another address; enter that address instead":
        "Odbiornik przekierowuje pod inny adres; wpisz tamten adres",
    "Unexpected audio rate from the receiver": "Nieoczekiwana częstotliwość próbkowania z odbiornika",
    "Audio output failed: {reason}": "Błąd wyjścia dźwięku: {reason}",
    "Receiving": "Odbiór",
    "No audio from the receiver": "Brak dźwięku z odbiornika",

    # settings / about
    "Aurora Dark": "Aurora ciemny",
    "Aurora Light": "Aurora jasny",
    "Follow system (Aurora)": "Jak w systemie (Aurora)",
    "System language": "Język systemu",
    "General": "Ogólne",
    "Appearance": "Wygląd",
    "The Aurora theme is independent of the GNOME theme.": "Motyw Aurora jest niezależny od motywu GNOME.",
    "Theme": "Motyw",
    "Language": "Język",
    "Applied after restarting Linux Waves": "Zmiana po ponownym uruchomieniu Linux Waves",
    "Restart Linux Waves to change the language": "Uruchom ponownie Linux Waves, aby zmienić język",
    "Data": "Dane",
    "Linux Waves stores files only in these folders. No account, no telemetry.":
        "Linux Waves zapisuje pliki tylko w tych folderach. Bez konta, bez telemetrii.",
    "Favorites and saved receivers": "Ulubione i zapisane odbiorniki",
    "Logs": "Logi",
    "What is real in this version": "Co jest prawdziwe w tej wersji",
    "WORLD SDR (KiwiSDR)": "WORLD SDR (KiwiSDR)",
    "Real audio from one receiver whose address you enter. Nothing is searched or scanned automatically.":
        "Prawdziwy dźwięk z jednego odbiornika, którego adres wpiszesz. Nic nie jest automatycznie wyszukiwane "
        "ani skanowane.",
    "Demonstration": "Demonstracja",
    "Channels, users, map stations, PTT and the spectrum/waterfall are still demo data. "
    "Nothing is ever transmitted.":
        "Kanały, użytkownicy, stacje na mapie, PTT oraz widmo i wodospad to nadal dane demonstracyjne. "
        "Nic nigdy nie jest nadawane.",
    "Global radio communication and SDR platform for Ubuntu.":
        "Platforma globalnej komunikacji radiowej i SDR dla Ubuntu.",
    "WORLD SDR plays real audio from a KiwiSDR receiver you choose. PTT channels are a demo: "
    "nothing is ever transmitted.":
        "WORLD SDR odtwarza prawdziwy dźwięk z wybranego przez Ciebie odbiornika KiwiSDR. Kanały PTT są "
        "demonstracyjne: nic nigdy nie jest nadawane.",
    "Keyboard: hold Space to talk • Ctrl+, Settings • F1 Help • Ctrl+Q Quit":
        "Klawiatura: przytrzymaj Spację, aby mówić • Ctrl+, Ustawienia • F1 Pomoc • Ctrl+Q Zakończ",
    "Map: drag to pan, scroll or +/− to zoom, click a station for details.":
        "Mapa: przeciągnij, aby przesunąć, kółko lub +/− przybliża, kliknij stację, aby zobaczyć szczegóły.",
    "Freeware. Created by: JGu. Supported by Claude.": "Freeware. Created by: JGu. Supported by Claude.",
    "World map": "Mapa świata",
    "Natural Earth data is in the public domain. world-atlas: ISC licence, Copyright 2013-2019 Michael Bostock.":
        "Dane Natural Earth są w domenie publicznej. world-atlas: licencja ISC, Copyright 2013-2019 Michael Bostock.",
    "KiwiSDR receivers are run by their owners. Respect each receiver's time limits and user limits. "
    "Linux Waves is not affiliated with KiwiSDR.":
        "Odbiorniki KiwiSDR prowadzą ich właściciele. Szanuj limity czasu i liczby użytkowników każdego "
        "odbiornika. Linux Waves nie jest powiązany z KiwiSDR.",
    # public receiver list (finder + map)
    "The receiver list is unexpectedly large": "Lista odbiorników jest podejrzanie duża",
    "The receiver list answered with HTTP error {code}": "Serwer listy odbiorników zwrócił błąd HTTP {code}",
    "Cannot download the receiver list: {reason}": "Nie można pobrać listy odbiorników: {reason}",
    "The receiver list could not be read": "Nie udało się odczytać listy odbiorników",
    "Zoom in": "Przybliż",
    "Zoom out": "Oddal",
    "Show the whole world": "Pokaż cały świat",
    "Centre on the selected station": "Wyśrodkuj na wybranej stacji",
    "Show public KiwiSDR receivers (downloads the list)": "Pokaż publiczne odbiorniki KiwiSDR (pobiera listę)",
    "PTT stations and links are examples. Amber diamonds are real public KiwiSDR receivers; click one to connect.":
        "Stacje PTT i połączenia są przykładowe. Bursztynowe romby to prawdziwe publiczne odbiorniki KiwiSDR; "
        "kliknij jeden, aby się połączyć.",
    "PTT: DEMO • {n} REAL KIWISDR": "PTT: DEMO • {n} PRAWDZIWYCH KIWISDR",
    "Address": "Adres",
    "Listeners": "Słuchacze",
    "Antenna": "Antena",
    "Public KiwiSDR receiver — real, run by its owner.": "Publiczny odbiornik KiwiSDR — prawdziwy, prowadzony przez właściciela.",
    "All places taken": "Wszystkie miejsca zajęte",
    "Connect and listen": "Połącz i słuchaj",
    "(listeners {n}/{m})": "(słuchacze {n}/{m})",
    "Nearest first": "Najbliższe",
    "Most free places": "Najwięcej wolnych miejsc",
    "Name": "Nazwa",
    "Distances unknown (time zone not recognised).": "Odległości nieznane (nie rozpoznano strefy czasowej).",
    "Find a KiwiSDR receiver": "Znajdź odbiornik KiwiSDR",
    "Download the list again": "Pobierz listę ponownie",
    "Search: name, city, country, antenna": "Szukaj: nazwa, miasto, kraj, antena",
    "Sort order": "Kolejność",
    "Only with free places": "Tylko z wolnymi miejscami",
    "The list is not available": "Lista jest niedostępna",
    "Try again": "Spróbuj ponownie",
    "Listeners now / places": "Słuchacze teraz / miejsca",
    "Downloading the public receiver list…": "Pobieram publiczną listę odbiorników…",
    "No receiver matches.": "Żaden odbiornik nie pasuje.",
    "Network access is not available": "Dostęp do sieci jest niedostępny",
    "Distances from your time zone ({tz}), approximate.": "Odległości liczone od Twojej strefy czasowej ({tz}), w przybliżeniu.",
    "{lo:.0f}–{hi:.0f} MHz": "{lo:.0f}–{hi:.0f} MHz",
    "Covers {khz:.0f} kHz": "Obejmuje {khz:.0f} kHz",
    "{n} shown": "Pokazano: {n}",
    "first {m} of {n}": "pierwsze {m} z {n}",
    "{km} km": "{km} km",
    "Find a public KiwiSDR receiver": "Znajdź publiczny odbiornik KiwiSDR",
    "Real audio from the receiver you choose: from the public list (downloaded only when you open it) or by "
    "typing its address. While Listen is open, a few nearby receivers are asked whether they have a free place.":
        "Prawdziwy dźwięk z wybranego przez Ciebie odbiornika: z publicznej listy (pobieranej dopiero po jej "
        "otwarciu) albo po wpisaniu adresu. Gdy otwarta jest strona Słuchaj, aplikacja pyta kilka pobliskich odbiorników o wolne miejsce.",
    # tab tooltips
    "Talk: connect to a voice server and talk with people around the world in its channels. Hold the TALK key "
    "or Space to speak – over the internet, not over a radio.":
        "Rozmawiaj: połącz się z serwerem rozmów i rozmawiaj na jego kanałach z ludźmi z całego świata. "
        "Przytrzymaj przycisk MÓW albo Spację, aby mówić – przez internet, nie przez radio.",
    "Listen: connect to a real KiwiSDR receiver somewhere in the world, pick a frequency and hear the radio "
    "live. Use the magnifier to find a receiver.":
        "Słuchaj: połącz się z prawdziwym odbiornikiem KiwiSDR gdzieś na świecie, wybierz częstotliwość "
        "i słuchaj radia na żywo. Lupa pomaga znaleźć odbiornik.",
    "See: the world map of stations and public receivers. The tower button shows real KiwiSDR receivers; "
    "click one to connect and listen.":
        "Zobacz: mapa świata ze stacjami i publicznymi odbiornikami. Przycisk z wieżą pokazuje prawdziwe "
        "odbiorniki KiwiSDR; kliknij jeden, aby się połączyć i słuchać.",
    # v0.0.3 – WORLD PTT over Mumble
    "server not reachable": "serwer nieosiągalny",
    "no answer from the server": "serwer nie odpowiada",
    "secure connection failed": "nie udało się nawiązać bezpiecznego połączenia",
    "server certificate changed – refused for your safety":
        "certyfikat serwera się zmienił – odrzucono dla Twojego bezpieczeństwa",
    "connection lost": "połączenie zerwane",
    "unexpected data from the server": "nieoczekiwane dane z serwera",
    "removed from the server": "usunięto Cię z serwera",
    "this server needs a password": "ten serwer wymaga hasła",
    "this name is registered – choose another": "ta nazwa jest zarejestrowana – wybierz inną",
    "this name is already in use – choose another": "ta nazwa jest już zajęta – wybierz inną",
    "the server does not accept this name": "serwer nie akceptuje tej nazwy",
    "the server is full": "serwer jest pełny",
    "the server needs a different Mumble version": "serwer wymaga innej wersji Mumble",
    "the server requires a registered certificate": "serwer wymaga zarejestrowanego certyfikatu",
    "not allowed on this server": "brak uprawnień na tym serwerze",
    "the server refused the connection": "serwer odrzucił połączenie",
    "connection failed": "połączenie nieudane",
    "Demo channels": "Kanały demo",
    "simulated, nothing is sent": "symulowane, nic nie jest wysyłane",
    "Choose a voice server and talk with real people": "Wybierz serwer rozmów i rozmawiaj z prawdziwymi ludźmi",
    "Leave the voice server": "Opuść serwer rozmów",
    "{n} online • you are {name}": "{n} online • jesteś {name}",
    "connecting…": "łączenie…",
    "Cancel": "Anuluj",
    "Stop connecting": "Przerwij łączenie",
    "radio amateurs": "krótkofalowcy",
    "open to everyone": "otwarty dla wszystkich",
    "community": "społeczność",
    "Open community server of the Disroot collective; many small rooms, anyone may join.":
        "Otwarty serwer społeczności Disroot; wiele małych pokoi, każdy może dołączyć.",
    "French radio amateurs. Use your callsign as the name; some rooms are linked to real transmitters.":
        "Francuscy krótkofalowcy. Jako nazwy użyj swojego znaku wywoławczego; niektóre pokoje są połączone "
        "z prawdziwymi nadajnikami.",
    "International walkie-talkie and radio gateway community; HAM-CB room.":
        "Międzynarodowa społeczność krótkofalówek i bramek radiowych; pokój HAM-CB.",
    "German community network Freifunk; regional rooms, mostly German.":
        "Niemiecka sieć społecznościowa Freifunk; pokoje regionalne, głównie po niemiecku.",
    "Debian project's server; often empty.": "Serwer projektu Debian; często pusty.",
    "Server of the EmacsConf conference; the Lobby room is for general chat.":
        "Serwer konferencji EmacsConf; pokój Lobby służy do swobodnych rozmów.",
    "Find a voice server": "Znajdź serwer rozmów",
    "Check the servers again": "Sprawdź serwery ponownie",
    "Your name on the server": "Twoja nazwa na serwerze",
    "callsign or nickname": "znak wywoławczy albo pseudonim",
    "Others see this name. Radio amateurs use their callsign.":
        "Inni widzą tę nazwę. Krótkofalowcy używają swojego znaku wywoławczego.",
    "Other server": "Inny serwer",
    "Address (host or host:port)": "Adres (host albo host:port)",
    "Server password (if it has one; not saved)": "Hasło serwera (jeśli ma; nie jest zapisywane)",
    "Add to my list": "Dodaj do mojej listy",
    "added by you": "dodany przez Ciebie",
    "Checking…": "Sprawdzanie…",
    "Talking goes over the internet to the chosen server, never over a radio transmitter. Each server has its "
    "own rules and people: be polite. Some rooms are linked to real radio transmitters: speak there only if you "
    "hold an amateur radio licence. The microphone is open only while you hold TALK.":
        "Rozmowa idzie przez internet do wybranego serwera, nigdy przez nadajnik radiowy. Każdy serwer ma "
        "własne zasady i ludzi: bądź uprzejmy. Niektóre pokoje są połączone z prawdziwymi nadajnikami – mów "
        "tam tylko, jeśli masz licencję krótkofalowca. Mikrofon jest otwarty tylko wtedy, gdy trzymasz MÓW.",
    "no answer": "brak odpowiedzi",
    "The server did not answer the ping (it may still accept connections).":
        "Serwer nie odpowiedział na ping (może mimo to przyjmować połączenia).",
    "Remove from my list": "Usuń z mojej listy",
    "Enter a server address, for example mumble.example.org or mumble.example.org:64738.":
        "Wpisz adres serwera, na przykład mumble.example.org albo mumble.example.org:64738.",
    "People online now / places • {ms} ms • Mumble {ver}": "Osoby online / miejsca • {ms} ms • Mumble {ver}",
    "READY • MUMBLE": "GOTOWY • MUMBLE",
    "RX • MUMBLE": "RX • MUMBLE",
    "TX • MUMBLE": "TX • MUMBLE",
    "No microphone available – check the sound settings.": "Brak dostępnego mikrofonu – sprawdź ustawienia dźwięku.",
    "The Opus voice codec (libopus0) is missing.": "Brakuje kodeka głosu Opus (libopus0).",
    "Not connected to a voice server.": "Brak połączenia z serwerem rozmów.",
    "Radio state. TALK is real when connected to a voice server (demo channels otherwise); WORLD SDR receives "
    "real audio.":
        "Stan radia. MÓW działa naprawdę po połączeniu z serwerem rozmów (inaczej kanały demo); WORLD SDR "
        "odbiera prawdziwy dźwięk.",
    "Voice servers are not available in this build.": "Serwery rozmów nie są dostępne w tej wersji.",
    "Mumble: {server} • {channel} • {n} online": "Mumble: {server} • {channel} • {n} online",
    "Voice server {name}: {problem}": "Serwer rozmów {name}: {problem}",
    "talking: {names}": "mówi: {names}",
    "Connecting to {server}…": "Łączenie z {server}…",
    "Linux Waves speaks the open Mumble protocol. Voice servers are run by their owners, each with its own rules. "
    "Linux Waves is not affiliated with the Mumble project. Opus codec: libopus (BSD licence).":
        "Linux Waves używa otwartego protokołu Mumble. Serwery rozmów prowadzą ich właściciele, każdy według "
        "własnych zasad. Linux Waves nie jest powiązany z projektem Mumble. Kodek Opus: libopus (licencja BSD).",
    "WORLD PTT (Mumble)": "WORLD PTT (Mumble)",
    "Real conversations on the voice server you choose, over the internet. The microphone is open only while you "
    "hold TALK.":
        "Prawdziwe rozmowy przez internet na wybranym przez Ciebie serwerze rozmów. Mikrofon jest otwarty tylko "
        "wtedy, gdy trzymasz MÓW.",
    "Channels before you connect, map stations and links, and the spectrum/waterfall are still demo data. Nothing "
    "is ever transmitted over radio.":
        "Kanały przed połączeniem, stacje i połączenia na mapie oraz widmo i wodospad to nadal dane demo. Nic nie "
        "jest nadawane przez radio.",
    "WORLD PTT talks with real people on a Mumble voice server you choose; WORLD SDR plays real audio from a "
    "KiwiSDR receiver you choose. Nothing is ever transmitted over radio.":
        "WORLD PTT pozwala rozmawiać z prawdziwymi ludźmi na wybranym serwerze Mumble; WORLD SDR odtwarza "
        "prawdziwy dźwięk z wybranego odbiornika KiwiSDR. Nic nie jest nadawane przez radio.",
    "or hold Space • your voice goes to the voice server": "albo przytrzymaj Spację • Twój głos idzie na serwer rozmów",
    "TX • TALKING": "TX • MÓWISZ",
    "Talk gain on voice servers (the system microphone level is not changed)":
        "Wzmocnienie głosu na serwerach rozmów (poziom mikrofonu w systemie się nie zmienia)",
    "Noise Gate and Echo Cancel act on your voice when you talk on a voice server. Quieter receiver hiss acts only "
    "on what you hear. System audio settings are never changed.":
        "Bramka szumów i usuwanie echa działają na Twój głos podczas rozmowy na serwerze. Ciszej szum odbiornika "
        "działa tylko na to, co słyszysz. Ustawienia dźwięku systemu nigdy nie są zmieniane.",
    "Quieter receiver hiss": "Ciszej szum odbiornika",
    "Between calls on a web receiver the hiss is played much quieter. A station that speaks is played at full volume. "
    "Only your playback changes: nothing is sent to the receiver.":
        "Między rozmowami szum z odbiornika internetowego gra dużo ciszej. Stacja, która mówi, gra pełną głośnością. "
        "Zmienia się tylko to, co Ty słyszysz: nic nie jest wysyłane do odbiornika.",
    "{label}: applied to your voice on voice servers": "{label}: działa na Twój głos na serwerach rozmów",
    # v0.0.4 – live map, more servers
    "Map": "Mapa",
    "Live data on the map": "Prawdziwe dane na mapie",
    "Real voice servers (people online) and public KiwiSDR receivers. At start-up Linux Waves pings the voice servers "
    "on its list and downloads the receiver list. Off: demo stations, no network. Applied after restarting.":
        "Prawdziwe serwery rozmów (ile osób jest online) i publiczne odbiorniki KiwiSDR. Przy starcie Linux Waves "
        "pinguje serwery ze swojej listy i pobiera listę odbiorników. Wyłączone: stacje demo, bez sieci. Zmiana po "
        "ponownym uruchomieniu.",
    "Favorites, saved receivers and voice servers": "Ulubione, zapisane odbiorniki i serwery rozmów",
    "Restart Linux Waves to change the map": "Uruchom ponownie Linux Waves, aby zmienić mapę",
    "Green: Mumble voice servers (approximate position, people online now). Amber: public KiwiSDR receivers. Click "
    "one to connect.":
        "Zielone: serwery rozmów Mumble (położenie przybliżone, osoby online teraz). Bursztynowe: publiczne "
        "odbiorniki KiwiSDR. Kliknij, aby się połączyć.",
    "Voice server (talk)": "Serwer rozmów (mów)",
    "KiwiSDR receiver (listen)": "Odbiornik KiwiSDR (słuchaj)",
    "Refresh: people on the voice servers and the receiver list": "Odśwież: osoby na serwerach i listę odbiorników",
    "VOICE SERVER": "SERWER ROZMÓW",
    "LIVE • {s} VOICE SERVERS • {n} KIWISDR": "NA ŻYWO • SERWERY: {s} • KIWISDR: {n}",
    "Online now": "Online teraz",
    "Connect and talk": "Połącz i rozmawiaj",
    "{place} (approximate)": "{place} (w przybliżeniu)",
    "unknown": "nieznane",
    "About": "O serwerze",
    "Mumble voice server — real people, run by its owner.": "Serwer rozmów Mumble — prawdziwi ludzie, prowadzi go jego właściciel.",
    "Polish community server (gamers); usually quiet.": "Polski serwer społeczności (gracze); zwykle cicho.",
    "FSF's server; the 'Free Space' room is open for everyone.":
        "Serwer FSF (Free Software Foundation); pokój „Free Space” jest otwarty dla wszystkich.",
    # v0.0.5 – Polish radio community, server catalogue
    "Polish CB, PMR and radio servers": "Polskie serwery CB, PMR i radiowe",
    "All Polish servers…": "Wszystkie polskie serwery…",
    "POLISH RADIO COMMUNITY": "POLSKA SPOŁECZNOŚĆ RADIOWA",
    "People online now": "Osoby online teraz",
    "FRN": "FRN",
    "Relayed to real radio gateways: what you say may go on air":
        "Przekazywane do prawdziwych bramek radiowych: to, co mówisz, może pójść w eter",
    "CB radio": "CB radio",
    "PMR446 walkie-talkies": "krótkofalówki PMR446",
    "CB": "CB",
    "PMR": "PMR",
    "HAM": "HAM",
    "Polish": "polski",
    "English": "angielski",
    "German": "niemiecki",
    "French": "francuski",
    "POLAND": "POLSKA",
    "EUROPE": "EUROPA",
    "WORLD": "ŚWIAT",
    "PRIVATE": "PRYWATNE",
    "POLISH CB RADIO": "POLSKIE CB RADIO",
    "POLISH RADIO CHAT": "POLSKI CZAT RADIOWY",
    "POLISH HAM RADIO": "POLSCY KRÓTKOFALOWCY",
    "POLISH DX": "POLSKI DX",
    "POLISH GENERAL": "POLSKIE OGÓLNE",
    "EUROPE CB": "EUROPA CB",
    "EUROPE DX": "EUROPA DX",
    "EUROPE RADIO CHAT": "EUROPEJSKI CZAT RADIOWY",
    "WORLD 01": "ŚWIAT 01",
    "WORLD DX": "ŚWIAT DX",
    "INTERNATIONAL RADIO CHAT": "MIĘDZYNARODOWY CZAT RADIOWY",
    "MY GROUP": "MOJA GRUPA",
    "FAMILY RADIO": "RADIO RODZINNE",
    "PRIVATE STATIONS": "STACJE PRYWATNE",
    "Polish Free Radio Network 'Siatka Cieni': PMR446 radio gateways across Poland. The Siatka_cieni room carries "
    "the network live; what you say there may be sent on air by the gateways. Rules: gridofshadows.pl/regulamin.htm.":
        "Polska sieć Free Radio Network „Siatka Cieni”: bramki radiowe PMR446 w całej Polsce. Pokój Siatka_cieni "
        "na żywo przenosi ruch z sieci; to, co tam powiesz, bramki mogą nadać w eter. Regulamin: "
        "gridofshadows.pl/regulamin.htm.",
    "The largest Polish internet CB network: dozens of CB and PMR radio gateways. It uses the FRN protocol, which "
    "needs the FRN client and a registration; Linux Waves cannot connect to it yet.":
        "Największa polska internetowa sieć CB: dziesiątki bramek CB i PMR. Działa w protokole FRN, który wymaga "
        "klienta FRN i rejestracji; Linux Waves nie umie się jeszcze z nią połączyć.",
    "Public and mine": "Publiczne i moje",
    "Public": "Publiczne",
    "Added by me": "Dodane przeze mnie",
    "The server did not answer (it may still accept connections).":
        "Serwer nie odpowiedział (może jednak przyjmować połączenia).",
    "online": "działa",
    "Country": "Kraj",
    "Language spoken there": "Język rozmów",
    "Kind of community: CB and PMR446 are licence-free, amateur radio (HAM) needs a licence to transmit":
        "Rodzaj społeczności: CB i PMR446 nie wymagają pozwolenia, krótkofalarstwo (HAM) wymaga licencji do nadawania",
    "Public catalogue or servers you added": "Katalog publiczny albo serwery dodane przez Ciebie",
    "Your own servers: add one below and choose this category.":
        "Twoje własne serwery: dodaj serwer poniżej i wybierz tę kategorię.",
    "No verified public server yet.": "Brak jeszcze sprawdzonego serwera publicznego.",
    "Any Mumble server works, also without the catalogue.": "Działa każdy serwer Mumble, także spoza katalogu.",
    "Category in my list": "Kategoria na mojej liście",
    "Show only Polish servers": "Pokaż tylko polskie serwery",
    "Answering": "Odpowiadają",
    "Only servers that answered": "Tylko serwery, które odpowiedziały",
    "With people": "Z ludźmi",
    "Only servers with someone online": "Tylko serwery, na których ktoś jest",
    "★ FAVOURITES": "★ ULUBIONE",
    "RECENTLY USED": "OSTATNIO UŻYWANE",
    "FRN protocol": "protokół FRN",
    "Favourite server": "Ulubiony serwer",
    "The FRN port answers • {ms} ms": "Port FRN odpowiada • {ms} ms",
    "Talking goes over the internet to the chosen server; Linux Waves never transmits on radio itself. Rooms marked "
    "with the antenna are relayed by their operators to real radio gateways: what you say there may go on air, so "
    "follow the rules of that service (CB and PMR446 are licence-free; amateur bands need a licence). The microphone "
    "is open only while you hold TALK.":
        "Rozmowa idzie przez internet do wybranego serwera; Linux Waves sam nigdy nie nadaje przez radio. Pokoje "
        "oznaczone anteną ich operatorzy przekazują do prawdziwych bramek radiowych: to, co tam mówisz, może pójść "
        "w eter, więc przestrzegaj zasad danej służby (CB i PMR446 nie wymagają pozwolenia; pasma amatorskie "
        "wymagają licencji). Mikrofon jest otwarty tylko, gdy trzymasz MÓW.",
    "All countries": "Wszystkie kraje",
    "All languages": "Wszystkie języki",
    "CB / PMR / HAM / General": "CB / PMR / HAM / ogólne",
    "No server matches the filters.": "Żaden serwer nie pasuje do filtrów.",
    "Not supported yet": "Jeszcze nieobsługiwany",
    "Linux Waves speaks Mumble; FRN needs its own client for now.":
        "Linux Waves obsługuje Mumble; do FRN potrzebny jest na razie osobny klient.",
    "Poland": "Polska",
    "Other server…": "Inny serwer…",
    "Source: {url}": "Źródło: {url}",
    # v0.0.5 – real spectrum
    "The receiver closed its spectrum channel.": "Odbiornik zamknął kanał widma.",
    "Analyser switched off": "Analizator wyłączony",
    "This receiver sends no spectrum (older firmware?).": "Ten odbiornik nie wysyła widma (starsze oprogramowanie?).",
    "No free spectrum channel on this receiver; audio keeps playing.":
        "Brak wolnego kanału widma na tym odbiorniku; dźwięk gra dalej.",
    "The spectrum channel needs a password.": "Kanał widma wymaga hasła.",
    "Spectrum connection lost: {reason}": "Utracono połączenie widma: {reason}",
    "This receiver did not open its spectrum channel ({reason}).":
        "Ten odbiornik nie otworzył kanału widma ({reason}).",
    "DEMO": "DEMO",
    "Simulated value: no receiver is connected.": "Wartość symulowana: żaden odbiornik nie jest połączony.",
    "REAL": "PRAWDZIWE",
    "Measured by the connected KiwiSDR receiver.": "Zmierzone przez połączony odbiornik KiwiSDR.",
    "Top (dBm)": "Góra (dBm)",
    "Bottom (dBm)": "Dół (dBm)",
    "Contrast": "Kontrast",
    "The analyser is switched off.": "Analizator jest wyłączony.",
    "Analyser off": "Analizator wyłączony",
    "Analyser on/off (off: no spectrum connection and no drawing)":
        "Analizator wł./wył. (wyłączony: bez połączenia widma i bez rysowania)",
    "dB range and waterfall contrast": "Zakres dB i kontrast wodospadu",
    "Default": "Domyślne",
    "REAL SPECTRUM · KIWISDR": "PRAWDZIWE WIDMO · KIWISDR",
    "REAL SPECTRUM · OPENWEBRX": "PRAWDZIWE WIDMO · OPENWEBRX",
    "Spectrum": "Widmo",
    "Waterfall": "Wodospad",
    "Top (dB)": "Góra (dB)",
    "Bottom (dB)": "Dół (dB)",
    "Levels are in dB relative to the receiver's full scale, not calibrated dBm.":
        "Poziomy są w dB względem pełnej skali odbiornika, a nie w skalibrowanych dBm.",
    "Click: {mhz}": "Kliknij: {mhz}",
    "Tuned to {mhz}.": "Ustawiono {mhz}.",
    "Only noise here now: you will hear something when somebody talks.":
        "Teraz jest tu tylko szum. Usłyszysz coś, gdy ktoś się odezwie.",
    "This signal never stops: it is usually interference, not a conversation.":
        "Ten sygnał trwa bez przerwy: to zwykle zakłócenie, a nie rozmowa.",
    "There is a signal here now.": "Jest tu teraz sygnał.",
    "Waiting for spectrum data…": "Czekam na dane widma…",
    "Display range (real data)": "Zakres wyświetlania (prawdziwe dane)",
    "ANALYSER OFF": "ANALIZATOR WYŁ.",
    "Switch the analyser on with the power button.": "Włącz analizator przyciskiem zasilania.",
    "Spectrum computed by the receiver {rx} and received live.":
        "Widmo obliczone przez odbiornik {rx} i odbierane na żywo.",
    "REAL · {rx}": "PRAWDZIWE · {rx}",
    "The receiver ended the session (no free channel or its time limit per user is reached). Try again later or "
    "choose another receiver.":
        "Odbiornik zakończył sesję (brak wolnego kanału albo wyczerpany limit czasu na użytkownika). Spróbuj "
        "później albo wybierz inny odbiornik.",
    "Real spectrum appears below once connected": "Po połączeniu poniżej pojawi się prawdziwe widmo",
    "Spectrum below: real, from this receiver": "Widmo poniżej: prawdziwe, z tego odbiornika",
    "Analyser is off": "Analizator jest wyłączony",
    "Spectrum below: demo ({why})": "Widmo poniżej: demo ({why})",
    # v0.0.5 – radio bridge safety
    "TX • ON AIR VIA RADIO GATEWAYS": "TX • W EFIRZE PRZEZ BRAMKI RADIOWE",
    "This server is linked to radio: while you hold TALK your voice can be retransmitted on the air.":
        "Ten serwer jest połączony z radiem: gdy trzymasz MÓW, Twój głos może zostać nadany w eterze.",
    "Do not talk": "Nie nadawaj",
    "I understand": "Rozumiem",
    "Network website": "Strona sieci",
    "This server is linked to radio": "Ten serwer jest połączony z radiem",
    "Hold TALK to speak. Your voice may go out over radio.":
        "Przytrzymaj MÓW, aby mówić. Twój głos może wyjść w eter.",
    "{name} is connected to radio gateways. What you say while holding TALK can be retransmitted on the air "
    "(CB / PMR / amateur radio) by stations in other places, and heard by anyone listening there.\n\nRead the "
    "rules of this network on its website first. Usual radio manners: speak politely, give your name or call "
    "sign, keep transmissions short, never interrupt an ongoing conversation, and no music or advertising."
    "\n\nLinux Waves never transmits on its own: only while you hold TALK.":
        "{name} jest połączony z bramkami radiowymi. To, co mówisz, trzymając MÓW, może zostać nadane w eterze "
        "(CB / PMR / krótkofalarstwo) przez stacje w innych miejscach i usłyszane przez każdego, kto tam "
        "słucha.\n\nNajpierw przeczytaj regulamin tej sieci na jej stronie. Zwykłe zasady radiowe: mów "
        "uprzejmie, podaj imię lub znak, nadawaj krótko, nie przerywaj trwającej rozmowy, bez muzyki i "
        "reklam.\n\nLinux Waves nigdy nie nadaje sam: tylko gdy trzymasz MÓW.",
    # v0.0.6 – FRN
    "FRN login refused: wrong e-mail or password, or no account on this server's system": 'Logowanie FRN odrzucone: zły e-mail lub hasło albo brak konta w systemie tego serwera',
    'you are blocked in this FRN net': 'masz blokadę w tej sieci FRN',
    'the FRN server refused the login': 'serwer FRN odrzucił logowanie',
    'FRN server not reachable': 'serwer FRN jest nieosiągalny',
    'no answer from the FRN server': 'brak odpowiedzi serwera FRN',
    'unexpected data from the FRN server': 'nieoczekiwane dane z serwera FRN',
    'the FRN server closed the connection': 'serwer FRN zamknął połączenie',
    'E-mail': 'E-mail',
    'Station type': 'Rodzaj stacji',
    'Description': 'Opis',
    'City (district optional)': 'Miasto (dzielnica opcjonalnie)',
    'Enter a valid e-mail address.': 'Wpisz poprawny adres e-mail.',
    'Enter the FRN password from the e-mail.': 'Wpisz hasło FRN z e-maila.',
    'Enter your name or call sign.': 'Wpisz imię lub znak.',
    'Enter your country.': 'Wpisz kraj.',
    'Enter your city, for example “Gdynia” or “Kraków - Nowa Huta”.': 'Wpisz miasto, np. „Gdynia” albo „Kraków - Nowa Huta”.',
    'Log in': 'Logowanie',
    'Register': 'Rejestracja',
    'Sending…': 'Wysyłam…',
    'FRN account': 'Konto FRN',
    'Your FRN account': 'Twoje konto FRN',
    'FRN password (from the e-mail)': 'Hasło FRN (z e-maila)',
    'Call sign (required for a new account)': 'Znak wywoławczy (wymagany przy nowym koncie)',
    'Remember the password': 'Zapamiętaj hasło',
    'Kept in the GNOME keyring, never in a file.': 'W bazie kluczy GNOME, nigdy w pliku.',
    'The keyring is not available: you will type the password each time.': 'Baza kluczy jest niedostępna: hasło wpiszesz za każdym razem.',
    'Log in and listen': 'Zaloguj i słuchaj',
    'New FRN account': 'Nowe konto FRN',
    "Fill in your details, then check below what will be sent. The FRN system manager e-mails you the password. Note: FRN servers belong to different account systems; if the login is refused, ask the server's operator where to register.": 'Wpisz swoje dane, potem sprawdź poniżej, co zostanie wysłane. System FRN wyśle Ci hasło e-mailem. Uwaga: serwery FRN należą do różnych systemów kont; jeśli logowanie zostanie odrzucone, zapytaj operatora serwera, gdzie się rejestrować.',
    'Send registration': 'Wyślij rejestrację',
    'Check your e-mail for the FRN password.': 'Sprawdź e-mail: przyjdzie hasło FRN.',
    'This name is already registered. If it is yours, use the password from the earlier e-mail; otherwise change the name.': 'Ta nazwa jest już zarejestrowana. Jeśli jest Twoja, użyj hasła z wcześniejszego e-maila; jeśli nie, zmień nazwę.',
    'FRN server {host}, net “{net}”. FRN is a network of radio gateways: what you say can go on air. You need a free FRN account (one per e-mail address).': 'Serwer FRN {host}, sieć „{net}”. FRN to sieć bramek radiowych: to, co mówisz, może wyjść w eter. Potrzebujesz darmowego konta FRN (jedno na adres e-mail).',
    'Will be sent to {host} (port {port})': 'Zostanie wysłane do {host} (port {port})',
    'Registration failed: {problem}': 'Rejestracja nieudana: {problem}',
    'Registered. The FRN password is on its way to {email}. Enter it on the login page.': 'Zarejestrowano. Hasło FRN jest w drodze na {email}. Wpisz je na stronie logowania.',
    "The largest Polish internet CB network: dozens of CB and PMR radio gateways (net 'C B'). FRN protocol: needs a free FRN account (registration by e-mail); what you say goes on air through the gateways.": 'Największa polska internetowa sieć CB: dziesiątki bramek CB i PMR (sieć „C B”). Protokół FRN: potrzebne darmowe konto FRN (rejestracja e-mailem); to, co mówisz, wychodzi w eter przez bramki.',
    "The FRN side of 'Siatka Cieni' (net 'Siatka cieni', about 30 PMR446 gateways). Needs a free FRN account; what you say goes on air. Rules: gridofshadows.pl/regulamin.htm.": 'Strona FRN „Siatki Cieni” (sieć „Siatka cieni”, około 30 bramek PMR446). Potrzebne darmowe konto FRN; to, co mówisz, wychodzi w eter. Regulamin: gridofshadows.pl/regulamin.htm.',
    'FRN login…': 'Logowanie FRN…',
    'Log in with your FRN account (or register one)': 'Zaloguj się kontem FRN (albo je załóż)',
    'The FRN net of this server is not known.': 'Sieć FRN tego serwera nie jest znana.',
    'net “{net}”': 'sieć „{net}”',
    'The GSM voice codec (libgsm1) is missing.': 'Brak kodeka głosu GSM (libgsm1).',
    'The FRN server did not give you the floor (someone may be talking, or this net allows only approved users to talk).': 'Serwer FRN nie dał Ci głosu (ktoś może mówić albo w tej sieci nadawać mogą tylko zatwierdzeni użytkownicy).',
    'The FRN server ended the connection.': 'Serwer FRN zakończył połączenie.',
    'FRN is not available in this build.': 'FRN jest niedostępny w tej wersji.',
    'not checked yet': 'jeszcze nie sprawdzono',
    'not reachable': 'nieosiągalny',
    'server reachable (FRN does not report people before login)': 'serwer odpowiada (FRN nie podaje liczby osób przed zalogowaniem)',
    '(status unknown)': '(stan nieznany)',
    '(not reachable)': '(nieosiągalny)',
    '(FRN • reachable)': '(FRN • odpowiada)',
    'Green: voice servers, Mumble or FRN (approximate position; people online now for Mumble). Amber: public KiwiSDR receivers. Click one to connect.': 'Zielone: serwery głosowe Mumble lub FRN (przybliżone położenie; liczba osób tylko dla Mumble). Bursztynowe: publiczne odbiorniki KiwiSDR. Kliknij, aby się połączyć.',
    'World map with demonstration radio stations': 'Mapa świata z przykładowymi stacjami radiowymi',
    'World map with real voice servers and KiwiSDR receivers': 'Mapa świata z prawdziwymi serwerami głosowymi i odbiornikami KiwiSDR',
    'Status': 'Stan',
    '{proto}: {server} • {channel} • {n} online': '{proto}: {server} • {channel} • {n} online',
    # v0.0.5 – FRN operator name rules (new accounts)
    'Operator name': 'Nazwa operatora',
    'A new FRN account needs a call sign in capital letters, at least two characters (for example SP2ABC; '
    'without a licence a nickname such as JAN).':
        'Nowe konto FRN wymaga znaku wywoławczego wielkimi literami, co najmniej dwa znaki (np. SP2ABC; '
        'bez licencji – pseudonim, np. JAN).',
    'Name: letters and digits only; each word starts with a capital letter and goes on in lower case (for '
    'example Jan).':
        'Imię: tylko litery i cyfry; każde słowo zaczyna się wielką literą, dalej małe (np. Jan).',
    'Suggestion: “{on}”.': 'Propozycja: „{on}”.',
    'The FRN system rejected the registration. It sends the reason to {email}; most often the operator name '
    'does not follow the rules (“CALLSIGN, Name”).':
        'System FRN odrzucił rejestrację. Powód wysyła na {email}; najczęściej nazwa operatora nie spełnia '
        'zasad („ZNAK, Imię”).',
    # v0.0.6: OpenWebRX receivers, receiverbook.de list
    'Enter the receiver address':
        'Wpisz adres odbiornika',
    'Only http:// and https:// receiver addresses are supported':
        'Obsługiwane są tylko adresy odbiorników http:// i https://',
    'Addresses with a user name or password are not supported':
        'Adresy z nazwą użytkownika lub hasłem nie są obsługiwane',
    'This address does not answer like an OpenWebRX receiver':
        'Pod tym adresem nie odpowiada odbiornik OpenWebRX',
    'This receiver has no such band':
        'Ten odbiornik nie ma takiego pasma',
    'Not a valid receiver address: {text}':
        'To nie jest poprawny adres odbiornika: {text}',
    'The receiver closed the connection (its session time limit or the owner)':
        'Odbiornik zamknął połączenie (limit czasu sesji albo właściciel)',
    'Not a valid port in {text}':
        'Niepoprawny port w {text}',
    '{mhz:.4f} MHz is outside the band this receiver is on now ({lo:.3f}–{hi:.3f} MHz). Choose another band of the receiver: that retunes it for every listener.':
        '{mhz:.4f} MHz jest poza pasmem, na którym ten odbiornik jest teraz ({lo:.3f}–{hi:.3f} MHz). Wybierz inne pasmo odbiornika: to przestraja go wszystkim słuchaczom.',
    'This receiver is full. Try again later.':
        'Ten odbiornik jest pełny. Spróbuj później.',
    'Another listener switched this receiver to another band.':
        'Inny słuchacz przełączył ten odbiornik na inne pasmo.',
    'Your frequency is outside the band this receiver is on; it starts where its owner set it.':
        'Twoja częstotliwość jest poza pasmem, na którym jest odbiornik; startuje tam, gdzie ustawił go właściciel.',
    'The receiver reports a problem with its radio: {reason}':
        'Odbiornik zgłasza problem ze swoim radiem: {reason}',
    'The receiver could not start this mode: {reason}':
        'Odbiornik nie mógł uruchomić tej emisji: {reason}',
    'All {n} places on this receiver are taken. Try again later.':
        'Wszystkie miejsca ({n}) na tym odbiorniku są zajęte. Spróbuj później.',
    'The receiver sent no settings (is it an OpenWebRX receiver?)':
        'Odbiornik nie przysłał ustawień (czy to odbiornik OpenWebRX?)',
    '(the other list is not available now)':
        '(druga lista jest teraz niedostępna)',
    'Measured by the connected receiver.':
        'Zmierzone przez połączony odbiornik.',
    'Green: voice servers, Mumble or FRN (approximate position; people online now for Mumble). Amber: public web receivers (diamond KiwiSDR, square OpenWebRX, hollow WebSDR). Click one to connect.':
        'Zielone: serwery głosowe, Mumble lub FRN (pozycja przybliżona; liczba osób na żywo dla Mumble). Bursztynowe: publiczne odbiorniki internetowe (romb KiwiSDR, kwadrat OpenWebRX, pusty romb WebSDR). Kliknij, aby się połączyć.',
    'Web SDR receiver (listen)':
        'Odbiornik internetowy SDR (słuchaj)',
    'Show public web receivers (downloads the lists)':
        'Pokaż publiczne odbiorniki internetowe (pobiera listy)',
    'World map with real voice servers and web SDR receivers':
        'Mapa świata z prawdziwymi serwerami głosowymi i odbiornikami SDR',
    'PTT stations and links are examples. Amber markers are real public web receivers (KiwiSDR, OpenWebRX, WebSDR); click one to connect.':
        'Stacje PTT i połączenia to przykłady. Bursztynowe znaczniki to prawdziwe publiczne odbiorniki internetowe (KiwiSDR, OpenWebRX, WebSDR); kliknij, aby się połączyć.',
    '(OpenWebRX, VHF/UHF)':
        '(OpenWebRX, VHF/UHF)',
    'LIVE • {s} VOICE SERVERS • {n} SDR RECEIVERS':
        'NA ŻYWO • {s} SERWERÓW GŁOSOWYCH • {n} ODBIORNIKÓW SDR',
    'Open in browser':
        'Otwórz w przeglądarce',
    '(WebSDR, opens in the browser)':
        '(WebSDR, otwiera się w przeglądarce)',
    'PTT: DEMO • {n} REAL SDR RECEIVERS':
        'PTT: DEMO • {n} PRAWDZIWYCH ODBIORNIKÓW SDR',
    'Public OpenWebRX receiver (often VHF/UHF) — real, run by its owner. Its tuner is shared by all listeners.':
        'Publiczny odbiornik OpenWebRX (często VHF/UHF) — prawdziwy, prowadzony przez właściciela. Jego tuner jest wspólny dla wszystkich słuchaczy.',
    'Public WebSDR receiver — real, run by its owner. It works only in a web browser.':
        'Publiczny odbiornik WebSDR — prawdziwy, prowadzony przez właściciela. Działa tylko w przeglądarce.',
    'All types':
        'Wszystkie typy',
    'KiwiSDR (0–30 MHz)':
        'KiwiSDR (0–30 MHz)',
    'OpenWebRX (VHF/UHF…)':
        'OpenWebRX (VHF/UHF…)',
    'WebSDR (browser only)':
        'WebSDR (tylko przeglądarka)',
    'Asking…':
        'Pytam…',
    'Find a receiver':
        'Znajdź odbiornik',
    'Receiver type':
        'Typ odbiornika',
    'bands: none listed':
        'pasma: brak na liście',
    'Bands':
        'Pasma',
    'Ask this one receiver which bands it has (one request)':
        'Zapytaj ten jeden odbiornik o jego pasma (jedno zapytanie)',
    'bands: press Bands to ask the receiver':
        'pasma: naciśnij Pasma, aby zapytać odbiornik',
    'bands: {names}':
        'pasma: {names}',
    'up to {n} listeners':
        'do {n} słuchaczy',
    'Switching the receiver band (for every listener)…':
        'Przełączam pasmo odbiornika (dla wszystkich słuchaczy)…',
    'WEB SDR RECEIVER':
        'ODBIORNIK INTERNETOWY SDR',
    'Receiver address, e.g. myradio.example.org:8073 or https://sdr.example.org/':
        'Adres odbiornika, np. myradio.example.org:8073 lub https://sdr.example.org/',
    'Type the address of one KiwiSDR or OpenWebRX receiver. Linux Waves never searches or scans receivers on its own.':
        'Wpisz adres jednego odbiornika KiwiSDR lub OpenWebRX. Linux Waves nigdy sam nie szuka ani nie skanuje odbiorników.',
    'Find a public receiver (KiwiSDR, OpenWebRX)':
        'Znajdź publiczny odbiornik (KiwiSDR, OpenWebRX)',
    'Frequency in kHz (KiwiSDR 0–30000; OpenWebRX: inside the band its tuner is on)':
        'Częstotliwość w kHz (KiwiSDR 0–30000; OpenWebRX: w paśmie, na którym jest jego tuner)',
    'Bands its owner set up. The tuner is on one band at a time.':
        'Pasma ustawione przez właściciela. Tuner jest na jednym paśmie naraz.',
    'Switch band':
        'Przełącz pasmo',
    'Retunes this receiver for every listener, not only for you':
        'Przestraja ten odbiornik wszystkim słuchaczom, nie tylko tobie',
    'Linux Waves cannot play this receiver; open it in a web browser.':
        'Linux Waves nie odtworzy tego odbiornika; otwórz go w przeglądarce.',
    'OPENWEBRX RECEIVER':
        'ODBIORNIK OPENWEBRX',
    'Listening is allowed, passing it on is not':
        'Słuchać wolno, przekazywać dalej nie',
    'VHF/UHF receivers let you hear air traffic control, ships, railway dispatchers, taxis and other services. Their messages are not meant for you.\n\nIn Poland (Prawo komunikacji elektronicznej, secrecy of communications) you may listen, but you must keep what you hear to yourself: do not record it, publish it, pass it on or use it. Other countries have similar rules.\n\nLinux Waves does not record anything. This is not legal advice.':
        'Odbiorniki VHF/UHF pozwalają słyszeć kontrolę ruchu lotniczego, statki, dyspozytorów kolejowych, taksówki i inne służby. Te komunikaty nie są przeznaczone dla ciebie.\n\nW Polsce (Prawo komunikacji elektronicznej, tajemnica komunikacji) możesz słuchać, ale to, co usłyszysz, zachowujesz dla siebie: nie nagrywaj, nie publikuj, nie przekazuj dalej i nie wykorzystuj. W innych krajach obowiązują podobne zasady.\n\nLinux Waves niczego nie nagrywa. To nie jest porada prawna.',
    'RECEIVER BAND':
        'PASMO ODBIORNIKA',
    'Now on: {name} ({lo:.3f}–{hi:.3f} MHz). The tuner is on one band at a time.':
        'Teraz: {name} ({lo:.3f}–{hi:.3f} MHz). Tuner jest na jednym paśmie naraz.',
    '{db:.0f} dB (relative)':
        '{db:.0f} dB (względnie)',
    'RX • OPENWEBRX':
        'RX • OPENWEBRX',
    'OpenWebRX: receiving from {name} — {mhz:.4f} MHz {mode}':
        'OpenWebRX: odbiór z {name} — {mhz:.4f} MHz {mode}',
    'Connected receiver — real audio, {khz:.2f} kHz {mode}':
        'Połączony odbiornik — prawdziwy dźwięk, {khz:.2f} kHz {mode}',
    'Channel values are demonstration data. The S-meter shows the real signal while a web receiver is connected.':
        'Wartości kanału są demonstracyjne. S-metr pokazuje prawdziwy sygnał, gdy połączony jest odbiornik internetowy.',
    'OpenWebRX receivers are run by their owners; one tuner is shared by all listeners. Receiver list: receiverbook.de. Linux Waves is not affiliated with OpenWebRX or receiverbook.de.':
        'Odbiorniki OpenWebRX prowadzą ich właściciele; jeden tuner jest wspólny dla wszystkich słuchaczy. Lista odbiorników: receiverbook.de. Linux Waves nie jest powiązany z OpenWebRX ani receiverbook.de.',
    'Real voice servers (people online) and public web receivers (KiwiSDR, OpenWebRX, WebSDR). At start-up Linux Waves pings the voice servers on its list and downloads the receiver list. Off: demo stations, no network. Applied after restarting.':
        'Prawdziwe serwery rozmów (ile osób jest online) i publiczne odbiorniki internetowe (KiwiSDR, OpenWebRX, WebSDR). Przy starcie Linux Waves pinguje serwery ze swojej listy i pobiera listy odbiorników. Wyłączone: stacje demo, bez sieci. Zmiana po ponownym uruchomieniu.',
    'WORLD SDR (KiwiSDR, OpenWebRX)':
        'WORLD SDR (KiwiSDR, OpenWebRX)',
    'WORLD PTT talks with real people on a Mumble voice server you choose; WORLD SDR plays real audio from a KiwiSDR or OpenWebRX receiver you choose. Nothing is ever transmitted over radio.':
        'WORLD PTT pozwala rozmawiać z prawdziwymi ludźmi na wybranym serwerze Mumble; WORLD SDR odtwarza prawdziwy dźwięk z wybranego odbiornika KiwiSDR lub OpenWebRX. Nic nigdy nie jest nadawane przez radio.',
    # v0.0.6: WHAT TO LISTEN TO
    'Airports':
        'Lotniska',
    'Ports':
        'Porty',
    'Railway':
        'Kolej',
    'Radio amateurs':
        'Krótkofalowcy',
    'PMR446':
        'PMR446',
    'Satellites':
        'Satelity',
    'Ships, port control and coast stations: marine VHF 156–162 MHz, FM. Channel 16 is the distress and calling channel. AIS (161.975 / 162.025 MHz) is ship data, not voice.':
        'Statki, kapitanaty portów i stacje brzegowe: morskie VHF 156–162 MHz, FM. Kanał 16 to kanał alarmowy i wywoławczy. AIS (161,975 / 162,025 MHz) to dane statków, nie głos.',
    'Train drivers and dispatchers: Polish railway radio around 150–154 MHz, FM (analogue, being replaced by digital GSM-R).':
        'Maszyniści i dyżurni ruchu: kolejowe radio w Polsce w okolicy 150–154 MHz, FM (analogowe, zastępowane cyfrowym GSM-R).',
    'Licensed radio amateurs: 2 m (144–146 MHz) and 70 cm (430–440 MHz) FM repeaters, and the short-wave bands that KiwiSDR receivers cover.':
        'Licencjonowani krótkofalowcy: przemienniki FM na 2 m (144–146 MHz) i 70 cm (430–440 MHz) oraz pasma krótkofalowe, które obejmują odbiorniki KiwiSDR.',
    'Licence-free walkie-talkies: 446.0–446.2 MHz, FM, 16 channels. Short range, so only a receiver close to you hears them.':
        'Krótkofalówki bez licencji: 446,0–446,2 MHz, FM, 16 kanałów. Mały zasięg, więc słychać je tylko na odbiorniku blisko Ciebie.',
    'Weather and amateur satellites: 137–138 MHz and the 2 m / 70 cm satellite segments. Heard only while a satellite passes over the receiver, for a few minutes.':
        'Satelity pogodowe i amatorskie: 137–138 MHz oraz satelitarne części pasm 2 m / 70 cm. Słychać je tylko podczas przelotu nad odbiornikiem, przez kilka minut.',
    '121.500 MHz – emergency (guard)':
        '121,500 MHz – częstotliwość alarmowa',
    'Channel 16 – distress, safety and calling':
        'Kanał 16 – alarmowy, bezpieczeństwa i wywoławczy',
    'Channel 13 – ship to ship (bridge to bridge)':
        'Kanał 13 – statek–statek (mostek–mostek)',
    '145.500 MHz – 2 m FM calling':
        '145,500 MHz – wywoławcza FM na 2 m',
    '433.500 MHz – 70 cm FM calling':
        '433,500 MHz – wywoławcza FM na 70 cm',
    '145.800 MHz – ISS voice and SSTV':
        '145,800 MHz – ISS: głos i SSTV',
    'The list does not say which bands a receiver has: Check asks that one receiver (one request each).':
        'Lista nie mówi, jakie pasma ma odbiornik: „Sprawdź” pyta ten jeden odbiornik (jedno zapytanie).',
    'Live tower audio (LiveATC)':
        'Wieże na żywo (LiveATC)',
    "LiveATC volunteers stream some towers. Opens LiveATC's own page in your browser.":
        'Wolontariusze LiveATC transmitują niektóre wieże. Otwiera stronę LiveATC w przeglądarce.',
    'Downloading…':
        'Pobieram…',
    'asking…':
        'pytam…',
    'Where you are (city or airport)':
        'Gdzie jesteś (miasto lub lotnisko)',
    'Place not found – try another spelling or an airport code (GDN, EPGD)':
        'Nie znaleziono miejsca – spróbuj innej pisowni albo kodu lotniska (GDN, EPGD)',
    'OpenWebRX receivers near {place}':
        'Odbiorniki OpenWebRX w pobliżu: {place}',
    'time zone {tz} (approximate)':
        'strefa czasowa {tz} (w przybliżeniu)',
    'You may listen. Do not record, publish or pass on what you hear in messages not meant for you.':
        'Słuchać wolno. Nie nagrywaj, nie publikuj i nie przekazuj dalej tego, co usłyszysz w komunikatach nieprzeznaczonych dla Ciebie.',
    'Connected receiver: {name}':
        'Połączony odbiornik: {name}',
    'you':
        'Ciebie',
    'The receiver list is not loaded yet':
        'Lista odbiorników nie jest jeszcze pobrana',
    'Download the list':
        'Pobierz listę',
    'bands not checked':
        'pasma niesprawdzone',
    'Check':
        'Sprawdź',
    'on air':
        'nadaje',
    'off air':
        'nie nadaje',
    'Distances from':
        'Odległości od',
    'This receiver has no band for this':
        'Ten odbiornik nie ma do tego pasma',
    'Pick one of the receivers below.':
        'Wybierz któryś z odbiorników poniżej.',
    'Short wave: any KiwiSDR receiver':
        'Fale krótkie: dowolny odbiornik KiwiSDR',
    'Use Find receiver and the KiwiSDR type.':
        'Użyj „Znajdź odbiornik” i typu KiwiSDR.',
    'no band for this':
        'brak pasma do tego',
    'tuned here':
        'tu jesteś',
    'Listen':
        'Słuchaj',
    'Check all {n}':
        'Sprawdź wszystkie ({n})',
    'Asks each of these {n} receivers once for its bands':
        'Pyta każdy z tych {n} odbiorników raz o jego pasma',
    '{status} on {date}':
        '{status} w dniu {date}',
    'fits: {bands}':
        'pasuje: {bands}',
    'LISTEN TO':
        'SŁUCHAJ',
    'Band “{band}” fits {category}. Press Switch band: it retunes this receiver for every listener.':
        'Pasmo „{band}” pasuje do: {category}. Naciśnij „Przełącz pasmo” – przestroi odbiornik wszystkim słuchaczom.',
    # v0.0.6: finder near a place
    'Search: name, call sign or a city (Gdańsk)':
        'Szukaj: nazwa, znak albo miasto (Gdańsk)',
    'your city or airport (Enter)':
        'Twoje miasto lub lotnisko (Enter)',
    'Receivers are sorted by distance from this place':
        'Odbiorniki są ułożone według odległości od tego miejsca',
    'not found – try a bigger city nearby or an airport code (GDN)':
        'nie znaleziono – wpisz większe miasto w pobliżu albo kod lotniska (GDN)',
    'Near:':
        'W pobliżu:',
    'Distances from {place}.':
        'Odległości od: {place}.',
    '{n} within {km} km of {place}':
        '{n} do {km} km od: {place}',
    # v0.0.6: simple WORLD SDR view
    'ships, channel 16':
        'statki, kanał 16',
    'drivers, dispatchers':
        'maszyniści, dyżurni',
    '2 m, 70 cm, short wave':
        '2 m, 70 cm, KF',
    'walkie-talkies':
        'krótkofalówki',
    'passes, ISS':
        'przeloty, ISS',
    'Not every town is known: a bigger city nearby works too.':
        'Wystarczy większe miasto w pobliżu: dla Gdyni czy Sopotu wpisz Gdańsk.',
    'Channels and more…':
        'Kanały i więcej…',
    'Quick channels, live tower audio, the band switch':
        'Szybkie kanały, wieże na żywo, przełączanie pasma',
    'set your place':
        'ustaw miejsce',
    'What do you want to listen to?':
        'Czego chcesz posłuchać?',
    '{category}: receivers nearest to {place}':
        '{category}: odbiorniki najbliżej – {place}',
    'Switch to {band}':
        'Przełącz na {band}',
    'Not playing. Pick what to listen to above.':
        'Nic nie gra. Wybierz wyżej, czego chcesz posłuchać.',
    'Now: {place}':
        'Teraz: {place}',
    'No receiver for this near you':
        'Brak odbiornika do tego w pobliżu',
    'Set a place, or try another category.':
        'Ustaw miejsce albo wybierz inną kategorię.',
    'connected':
        'połączony',
    'The list is not available: {error}':
        'Lista jest niedostępna: {error}',
    'Asks this receiver once which bands it has':
        'Pyta ten odbiornik raz, jakie ma pasma',
    'Advanced: address, frequency, mode, receiver band':
        'Zaawansowane: adres, częstotliwość, tryb, pasmo odbiornika',
    'Band “{band}” fits {category}. Switching retunes this receiver for every listener, so it is your choice.':
        'Pasmo „{band}” pasuje do: {category}. Przełączenie przestroi odbiornik wszystkim słuchaczom, więc decyzja należy do Ciebie.',
    # v0.0.6: tuning dial
    'Turn: drag up or down, or roll the mouse wheel':
        'Kręć: przeciągnij w górę lub w dół albo użyj kółka myszy',
    'Dial: the needle is where you listen. Click or drag to tune.':
        'Skala: igła pokazuje, czego słuchasz. Kliknij albo przeciągnij, żeby przestroić.',
    'How far one notch of the knob or the wheel moves':
        'O ile przesuwa jeden ząbek pokrętła lub kółka myszy',
    'No spectrum yet':
        'Brak widma',
    'TUNING':
        'STROJENIE',
    'STEP':
        'KROK',
    'you are listening':
        'słuchasz',
    'connected, other band':
        'połączony, inne pasmo',
    # v0.0.6: scan
    'Scan this band: tunes from signal to signal and stops on the first one it hears. Press again to go on to the next one; turning the knob stops the scan.':
        'Skanuj to pasmo: przeskakuje od sygnału do sygnału i zatrzymuje się na pierwszym, który usłyszy. Kliknij ponownie, żeby przejść do następnego; ruch pokrętła zatrzymuje skanowanie.',
    'SCAN':
        'SKANUJ',
    'Sensitivity: how far above the noise a signal must be (low 15 dB, medium 10 dB, high 6 dB)':
        'Czułość: o ile sygnał musi być ponad szumem (niska 15 dB, średnia 10 dB, wysoka 6 dB)',
    'SCANNING…':
        'SKANUJĘ…',
    'low':
        'niska',
    'medium':
        'średnia',
    'high':
        'wysoka',
    'Scan stopped: signal at {mhz} MHz':
        'Skanowanie zatrzymane: sygnał na {mhz} MHz',

    # v0.0.8: airfields
    'Air traffic control and pilots: airband 118–137 MHz, AM. Towers and approach controllers of civil and military airfields.':
        'Kontrola ruchu lotniczego i piloci: pasmo lotnicze 118–137 MHz, AM. Wieże i kontrolerzy zbliżania lotnisk cywilnych i wojskowych.',
    'civil and military':
        'cywilne i wojskowe',
    'Tower':
        'Wieża',
    'Approach':
        'Zbliżanie',
    'Ground':
        'Ruch naziemny (Ground)',
    'Delivery':
        'Zezwolenia (Delivery)',
    'ATIS (recorded weather)':
        'ATIS (nagrana pogoda)',
    'Information':
        'Informacja',
    'Airfield radio':
        'Radio lotniska',
    'Switch':
        'Przełącz',
    'military':
        'wojskowe',
    'Airfields near {place}':
        'Lotniska w pobliżu: {place}',
    'Frequencies: OurAirports, {date}. Volunteers keep the list, so some may be out of date.':
        'Częstotliwości: OurAirports, {date}. Listę prowadzą wolontariusze, więc niektóre mogą być nieaktualne.',
    'Switch the receiver for everyone?':
        'Ktoś jeszcze słucha tego odbiornika. Przełączyć?',
    "Saved by the receiver's owner":
        'Zapisane przez właściciela odbiornika',
    'No public receiver near {airfield} has {mhz:.3f} MHz.':
        'Żaden publiczny odbiornik w pobliżu ({airfield}) nie ma częstotliwości {mhz:.3f} MHz.',
    'talking now':
        'ktoś mówi',
    'No airfield near this place':
        'Brak lotniska w pobliżu tego miejsca',
    'Set a place under “Near:”.':
        'Ustaw miejsce w polu „W pobliżu:”.',
    'no receiver nearby':
        'brak odbiornika',
    '{name} has one tuner. To hear {mhz:.3f} MHz it must move to “{band}”, also for the other people listening now ({n}).':
        '{name} to jedno prawdziwe radio wspólne dla wszystkich słuchaczy. Żeby odebrać {mhz:.3f} MHz, musi przejść na „{band}”. Inne osoby, które teraz słuchają ({n}), też zostaną przełączone i stracą to, czego słuchały.',
    '{role} {mhz:.3f} MHz: finds a nearby receiver and tunes it. A receiver has one tuner for all its listeners.':
        '{role} {mhz:.3f} MHz: znajduje pobliski odbiornik i go stroi. Odbiornik ma jeden tuner dla wszystkich słuchaczy.',
    'Looking for a receiver near {airfield}: asking {name}…':
        'Szukam odbiornika w pobliżu: {airfield}. Pytam {name}…',
    'just heard':
        'przed chwilą',
    'heard {n} s ago':
        'słychać było {n} s temu',
    'Follow the voice':
        'Podążaj za głosem',
    'When your frequency is quiet, hops to another airfield frequency of this band where somebody is talking. ATIS is skipped.':
        'Gdy na Twojej częstotliwości jest cisza, przeskakuje na inną częstotliwość lotniskową w tym paśmie, na której ktoś mówi. ATIS jest pomijany.',
    'Harbour master':
        'Kapitanat portu',
    'Vessel traffic service (VTS)':
        'Służba ruchu statków (VTS)',
    'Distress and calling':
        'Alarmowy i wywoławczy',
    'Gulf of Gdańsk':
        'Zatoka Gdańska',
    'Sea rescue (SAR)':
        'Ratownictwo morskie (SAR)',
    'Harbour office':
        'Bosmanat portu',
    'Harbour master and lock':
        'Kapitanat i śluza',
    'Yachts':
        'Jachty',
    'Ports near {place}':
        'Porty w pobliżu: {place}',
    'When your channel is quiet, hops to another port channel of this band where somebody is talking.':
        'Gdy na Twoim kanale jest cisza, przeskakuje na inny kanał portowy w tym paśmie, na którym ktoś mówi.',
    'No public receiver within {km} km has a band with these frequencies.':
        'Żaden publiczny odbiornik w promieniu {km} km nie ma pasma z tymi częstotliwościami.',
    'ch. {n}':
        'kan. {n}',
    'train radio':
        'łączność pociągowa',
    'rescue':
        'ratunkowy',
    'digital GSM-R, cannot be heard':
        'cyfrowy GSM-R, nie da się słuchać',
    'All train channels R1–R7':
        'Wszystkie kanały pociągowe R1–R7',
    'may be digital by now':
        'może być już cyfrowa',
    'Railway near {place}':
        'Kolej w pobliżu: {place}',
    'When your channel is quiet, hops to another train channel of this band where somebody is talking.':
        'Gdy na Twoim kanale jest cisza, przeskakuje na inny kanał pociągowy w tym paśmie, na którym ktoś mówi.',
    # v0.0.11: FIND tab
    "{n} near {place}": "{place} i okolice: {n}",
    "Nothing matches. Clear the search, turn off “Only with free places” or choose all types.":
        "Nic nie pasuje. Wyczyść wyszukiwanie, odznacz „Tylko z wolnymi miejscami” albo wybierz wszystkie typy.",
    'FIND':
        'SZUKAJ',
    'Find: public receivers near you, and which of them really have airports, ports, railway and more.':
        'Szukaj: publiczne odbiorniki w Twojej okolicy i to, które z nich naprawdę mają lotniska, porty, kolej i inne.',
    'One short question to each of them: which bands do you have?':
        'Jedno krótkie pytanie do każdego z nich: jakie masz pasma?',
    'https://… or host:port':
        'https://… albo host:port',
    'A receiver that is not on the lists, for example your own':
        'Odbiornik, którego nie ma na listach, na przykład Twój własny',
    'Choose above what you want to hear: Linux Waves then checks which receivers near you really have it. Or search the whole list.':
        'Wybierz wyżej, czego chcesz słuchać, a Linux Waves sprawdzi, które odbiorniki w pobliżu naprawdę to mają. Możesz też przeszukać całą listę.',
    'your address':
        'Twój adres',
    'Find receivers':
        'Szukaj odbiorników',
    'Voice servers…':
        'Serwery rozmów…',
    'Servers where you can talk, not only listen':
        'Serwery, na których można mówić, a nie tylko słuchać',
    'Anything':
        'Wszystko',
    'Every public receiver':
        'Każdy publiczny odbiornik',
    'I know an address:':
        'Znam adres:',
    'Check the nearest {n}':
        'Sprawdź najbliższe ({n})',
    '{service}: {n} found. The nearest: {name}{km}.':
        '{service}: znaleziono {n}. Najbliższy: {name}{km}.',
    'There may be more: check the next ones.':
        'Może być ich więcej: sprawdź następne.',
    'Pick another one from the list.':
        'Wybierz inny z listy.',
    'You are listening. The frequency and the bands are in WORLD SDR.':
        'Słuchasz. Częstotliwość i pasma są w zakładce WORLD SDR.',
    'Asking {address}…':
        'Pytam {address}…',
    'It is first on the list.':
        'Jest pierwszy na liście.',
    '{n} public receivers • list from {source}, {time} • {home} Linux Waves contacts no receiver until you press Check, Bands or Connect.':
        'Publicznych odbiorników: {n} • lista z {source}, {time} • {home} Linux Waves nie łączy się z żadnym odbiornikiem, dopóki nie naciśniesz Sprawdź, Pasma lub Połącz.',
    'Asking the receivers: {done} of {total} answered…':
        'Pytam odbiorniki: odpowiedziało {done} z {total}…',
    '{service}: none of the {n} receivers asked has it.':
        '{service}: nie znaleziono. Zapytane odbiorniki: {n}.',
    'Check the next ones, they are further away.':
        'Sprawdź następne, są dalej.',
    'There are no more on the list. Try another place.':
        'Więcej na liście nie ma. Spróbuj innego miejsca.',
    'full at {time}':
        'pełny o {time}',
    'could not connect at {time}':
        'nie udało się połączyć o {time}',
    '{address} does not answer like a receiver: {error}':
        '{address} nie odpowiada jak odbiornik: {error}',
    '{n} nearest':
        'Najbliższych: {n}',
    'has {bands}':
        'ma: {bands}',
    'Without an answer: {n}.':
        'Bez odpowiedzi: {n}.',
    '{service}: the public list does not say which receivers have it. Check the nearest ones; each is asked once.':
        '{service}: publiczna lista nie mówi, które odbiorniki to mają. Sprawdź najbliższe, każdy zostanie zapytany raz.',
    '{service}: no receiver on the list matches. Clear the search or try another place.':
        '{service}: żaden odbiornik z listy nie pasuje. Wyczyść wyszukiwanie albo spróbuj innego miejsca.',
    'Has a band for {service}':
        'Ma pasmo: {service}',
    '{name} answered: it is a {kind} receiver.':
        '{name} odpowiada: to odbiornik {kind}.',
    # v0.0.9: now-playing card, readable map
    'The receiver did not change its band. Try again in a moment.': 'Odbiornik nie zmienił pasma. Spróbuj ponownie za chwilę.',
    'Voice server: you can talk here': 'Serwer rozmów: tu możesz też mówić',
    'Now playing': 'Teraz gra',
    'Voice server': 'Serwer rozmów',
    'Web receiver': 'Odbiornik internetowy',
    'Nothing is playing. Last time:': 'Nic nie gra. Ostatnio:',
    'Nothing is playing': 'Nic nie gra',
    'Pick what to listen to': 'Wybierz, czego chcesz posłuchać',
    'My area': 'Moja okolica',
    'The surroundings of your place': 'Okolice Twojej miejscowości',
    'The whole of Poland': 'Cała Polska',
    'World': 'Świat',
    'Blue: voice servers, Mumble or FRN (approximate position; people online now for Mumble). Amber: public web receivers; a number is a group, click it to come closer. Pale: full, or it works only in a web browser.': 'Niebieskie: serwery rozmów, Mumble lub FRN (położenie przybliżone; dla Mumble liczba osób online). Żółte: publiczne odbiorniki internetowe; liczba oznacza grupę, kliknij ją, aby przybliżyć. Blade: zajęte albo działające tylko w przeglądarce.',
    'SDR RECEIVERS': 'ODBIORNIKI SDR',
    'Playing now': 'Gra teraz',
    'Close': 'Zamknij',
    'Real people, run by its owner.': 'Prawdziwi ludzie, serwer prowadzi jego właściciel.',
    'LIVE • {s} SERVERS • {n} RECEIVERS': 'NA ŻYWO • {s} SERWERÓW • {n} ODBIORNIKÓW',
    '{n} receivers in one place': 'Odbiorniki w jednym miejscu: {n}',
    'Short wave, 0–30 MHz.': 'Fale krótkie, 0–30 MHz.',
    '{n} online': 'online: {n}',
    '{n} users': 'użytkownicy: {n}',
    'and {n} more': 'i jeszcze {n}',
    'listeners {n}/{m}': 'słuchacze {n}/{m}',
    'Often VHF/UHF: airports, ports, railway. Its tuner is shared by all listeners.': 'Często VHF/UHF: lotniska, porty, kolej. Tuner jest wspólny dla wszystkich słuchaczy.',
    'It works only in a web browser.': 'Działa tylko w przeglądarce.',
    'Stops what plays now: {name}.': 'Zatrzyma to, co gra teraz: {name}.',
    'Listen here': 'Słuchaj tutaj',
    'Connects again to what you listened to last': 'Łączy ponownie z ostatnio wybraną stacją',
    'Stops the sound and leaves the receiver or voice server': 'Zatrzymuje dźwięk i rozłącza odbiornik albo serwer rozmów',
    'Choose a station on the list or a receiver on the map.': 'Wybierz stację z listy albo odbiornik na mapie.',
    'Enlarge': 'Powiększ',
    'A taller or a lower spectrum': 'Wyższe albo niższe widmo',
    'Make smaller': 'Zmniejsz',
    # v0.0.12: Listen / Talk / Map
    "Railway, ports, airports and more near you, live from public radio receivers.":
        "Kolej, porty, lotniska i inne w Twojej okolicy, na żywo z publicznych odbiorników radiowych.",
    "Talk":
        "Rozmawiaj",
    "Join a voice server and talk with people over the internet, like with a walkie-talkie. Hold the TALK key or Space to speak.":
        "Dołącz do serwera i rozmawiaj z ludźmi przez internet, jak przez krótkofalówkę. Mówisz, gdy trzymasz przycisk MÓW albo Spację.",
    "Public receivers and voice servers on a map. Click one to see what it is, then connect.":
        "Publiczne odbiorniki i serwery rozmów na mapie. Kliknij punkt, aby zobaczyć, co to jest, a potem się połącz.",
    "Demonstration content":
        "Treści pokazowe (demo)",
    "Show made-up channels and spectrum":
        "Pokazuj zmyślone kanały i widmo",
    "The demo panel of the first versions: invented channels and people, labelled DEMO. Nothing in it is real. Applied after restarting.":
        "Panel demo z pierwszych wersji: wymyślone kanały i osoby, z oznaczeniem DEMO. Nic w nim nie jest prawdziwe. Działa po ponownym uruchomieniu.",
    "Listening (KiwiSDR, OpenWebRX)":
        "Słuchanie (KiwiSDR, OpenWebRX)",
    "Talking (Mumble, FRN)":
        "Rozmowy (Mumble, FRN)",
    "Made-up channels, people and a synthetic spectrum appear only when you switch them on under “Demonstration content”, made-up map stations only without live data.":
        "Zmyślone kanały, osoby i sztuczne widmo pojawiają się tylko po włączeniu w „Treści pokazowe (demo)”, a zmyślone stacje na mapie tylko bez danych na żywo.",
    "Restart Linux Waves to change the demonstration content":
        "Uruchom Linux Waves ponownie, aby zmienić treści pokazowe",
    "Listen plays real audio from a public receiver you choose; Talk connects you with real people on a voice server you choose. Linux Waves never keys a radio itself; servers linked to radio gateways are marked.":
        "Słuchaj odtwarza prawdziwy dźwięk z wybranego publicznego odbiornika, a Rozmawiaj łączy z prawdziwymi ludźmi na wybranym serwerze. Linux Waves sam nigdy nie włącza nadajnika; serwery połączone z bramkami radiowymi są oznaczone.",
    "Train drivers and dispatchers. Short calls with silence in between.":
        "Maszyniści i dyżurni ruchu. Krótkie rozmowy, a między nimi cisza.",
    "Ports and ships":
        "Porty i statki",
    "Harbour masters and ships. Quiet for minutes, then a short call.":
        "Kapitanaty portów i statki. Kilka minut ciszy, potem krótka rozmowa.",
    "Towers and pilots. You hear most when aircraft take off and land.":
        "Wieże i piloci. Najwięcej słychać, gdy samoloty startują i lądują.",
    "No list for this place yet. Receivers near you may still have it.":
        "Dla tego miejsca nie ma jeszcze listy. Odbiorniki w pobliżu mogą to jednak mieć.",
    "Search the public receivers by name or city, or type an address":
        "Szukaj publicznych odbiorników po nazwie lub mieście albo wpisz adres",
    "All channels and receivers…":
        "Wszystkie kanały i odbiorniki…",
    "Back to the start page":
        "Wróć na stronę startową",
    "Looking for a receiver…":
        "Szukam odbiornika…",
    "Play again":
        "Włącz ponownie",
    "Stop":
        "Zatrzymaj",
    "When your channel is quiet, moves to another one of the same kind where somebody is talking":
        "Gdy na Twoim kanale jest cisza, przechodzi na inny kanał tego samego rodzaju, na którym ktoś mówi",
    "Sound":
        "Dźwięk",
    "Volume":
        "Głośność",
    "then hold the key or Space and speak":
        "potem przytrzymaj przycisk albo Spację i mów",
    "NOT CONNECTED":
        "NIE POŁĄCZONO",
    "Join a server first":
        "Najpierw dołącz do serwera",
    "You are listening. The frequency and the bands are under “Show spectrum”.":
        "Słuchasz. Częstotliwość i pasma są pod przyciskiem „Pokaż widmo”.",
    "Somebody is talking now":
        "Ktoś teraz mówi",
    "Quiet. This line may be digital by now, and digital radio cannot be heard.":
        "Cisza. Ta linia może być już cyfrowa, a cyfrowego radia nie da się usłyszeć.",
    "Quiet on the channel. That is normal: calls are short.":
        "Cisza na kanale. To normalne: rozmowy są krótkie.",
    "{n} s ago":
        "{n} s temu",
    "{n} min ago":
        "{n} min temu",
    "Quiet on the channel. Last voice: {ago}.":
        "Cisza na kanale. Ostatni głos: {ago}.",
    "does not answer":
        "nie odpowiada",
    "needs a free FRN account":
        "wymaga darmowego konta FRN",
    "nobody there now":
        "teraz pusto",
    "The whole list, also outside Poland, with filters":
        "Cała lista, także spoza Polski, z filtrami",
    "linked to real radio":
        "połączony z prawdziwym radiem",
    "Who do you want to talk to?":
        "Z kim chcesz porozmawiać?",
    "Leave":
        "Rozłącz się",
    "Join":
        "Dołącz",
    "Spectrum, tuning, frequency, mode and band of the receiver":
        "Widmo, strojenie, częstotliwość, tryb i pasmo odbiornika",
    "Hide spectrum":
        "Ukryj widmo",
    "Show spectrum":
        "Pokaż widmo",
    "Nothing is connected":
        "Nic nie jest połączone",
    "No spectrum: {why}":
        "Brak widma: {why}",
    "Could not connect":
        "Nie udało się połączyć",
    "The receiver stands near {town}, {km} km away: you hear the trains there.":
        "Odbiornik stoi {km} km stąd (okolica: {town}). Słychać pociągi stamtąd, nie z Twojej okolicy.",
    "This receiver's tuner is locked: its band cannot be changed.":
        "Ten odbiornik ma zablokowaną zmianę pasma.",
    "Trains around {town}":
        "Pociągi w okolicy: {town}",
    # v0.0.12: cards with pictures and free places, the Talk page
    "in Gdynia":
        "w Gdyni",
    "from Gdynia":
        "z Gdyni",
    "near Warszawa":
        "pod Warszawą",
    "from near Warszawa":
        "spod Warszawy",
    "in Krosno":
        "w Krośnie",
    "from Krosno":
        "z Krosna",
    "near Gorlice":
        "pod Gorlicami",
    "from near Gorlice":
        "spod Gorlic",
    "near Poznań":
        "pod Poznaniem",
    "from near Poznań":
        "spod Poznania",
    "CB and PMR":
        "CB i PMR",
    "Drivers on CB (27 MHz, AM in Poland, channel 19) and licence-free PMR446 walkie-talkies (446.0–446.2 MHz, FM). Both have a short range: you hear what is near the receiver.":
        "Kierowcy na CB (27 MHz, w Polsce AM, kanał 19) i krótkofalówki PMR446 bez pozwolenia (446,0–446,2 MHz, FM). Mają mały zasięg: słychać to, co jest blisko odbiornika.",
    "drivers, walkie-talkies":
        "kierowcy, krótkofalówki",
    "CB channel 19 – drivers (27.180 MHz)":
        "CB kanał 19 – kierowcy (27,180 MHz)",
    "Rooms":
        "Pokoje",
    "Open to everyone":
        "Dla wszystkich",
    "Private":
        "Prywatne",
    "Favourites":
        "Ulubione",
    "free":
        "wolne",
    "taken":
        "zajęte",
    "All receivers":
        "Wszystkie odbiorniki",
    "Search by city or name":
        "Szukaj po mieście lub nazwie",
    "Wait for a place":
        "Czekaj na miejsce",
    "Asks the receivers near you once a minute and plays when one has a free place":
        "Co minutę pyta odbiorniki w okolicy i włącza dźwięk, gdy zwolni się miejsce",
    "waiting for a free place":
        "czekam na wolne miejsce",
    "Stop waiting":
        "Nie czekaj",
    "playing":
        "gra teraz",
    "Conversations in your area":
        "Rozmowy w okolicy",
    "Drivers and walkie-talkies":
        "Kierowcy i krótkofalówki",
    "World radio":
        "Radio świata",
    "Stations on short wave":
        "Stacje na krótkich falach",
    "Connects to the nearest short-wave receiver with a free place. Then click a bright line on the spectrum to hear that station.":
        "Łączy z najbliższym odbiornikiem fal krótkich, który ma wolne miejsce. Potem kliknij jasną linię na wykresie, żeby usłyszeć tę stację.",
    "No short-wave receiver has a free place now. Try again in a moment.":
        "Żaden odbiornik fal krótkich nie ma teraz wolnego miejsca. Spróbuj za chwilę.",
    "Asking once a minute. It will play as soon as somebody leaves.":
        "Sprawdzam co minutę. Włączę, gdy ktoś wyjdzie.",
    "Almost always works":
        "Prawie zawsze działa",
    "Satellites…":
        "Satelity…",
    "no receiver near you":
        "brak odbiornika w okolicy",
    "no receiver":
        "brak odbiornika",
    "Short wave, {band}. Click a bright line on the spectrum to hear that station.":
        "Fale krótkie, {band}. Kliknij jasną linię na wykresie, żeby usłyszeć tę stację.",
    "full":
        "pełny",
    "Elsewhere, free now ({n})":
        "Gdzie indziej, wolne teraz ({n})",
    "The receiver is {km} km away: you hear what is going on there.":
        "Odbiornik stoi {km} km stąd: słychać to, co dzieje się tam.",
    "Listen {from_where}":
        "Słuchaj {from_where}",
    "There is a free receiver {where}, {km} km away":
        "Wolny jest odbiornik {where}, {km} km stąd",
    "It is the only receiver near you":
        "To jedyny odbiornik w okolicy",
    "Check that your USB receiver is plugged in":
        "Sprawdź, czy Twój odbiornik USB jest podłączony",
    "The receiver may be switched off now":
        "Odbiornik może być teraz wyłączony",
    "All {n} receivers near you are taken":
        "Wszystkie odbiorniki w okolicy ({n}) są zajęte",
    "The only receiver near you; places: {n}":
        "Jedyny odbiornik w okolicy, liczba miejsc: {n}",
    "Checking where there is a free place…":
        "Sprawdzam, gdzie jest wolne miejsce…",
    "Pick who to talk to":
        "Wybierz, z kim chcesz rozmawiać",
    "you are talking":
        "mówisz",
    "listening":
        "słucha",
    "Who is here":
        "Kto tu jest",
    "{name} (you)":
        "{name} (Ty)",
    "Linked to real radio: what you say may go out on the air.":
        "Połączony z prawdziwym radiem: to, co powiesz, może pójść w eter.",
    "You can also hold Space. Your voice goes to the voice server.":
        "Możesz też przytrzymać Spację. Twój głos trafia na serwer rozmów.",
    "Now they hear you":
        "Teraz słychać Ciebie",
    "Hold and speak, let go to listen":
        "Przytrzymaj i mów, puść, żeby słuchać",
    "Noise, echo and more…":
        "Szumy, echo i więcej…",
    "in Polish":
        "po polsku",
    "in English":
        "po angielsku",
    "in German":
        "po niemiecku",
    "in French":
        "po francusku",
    "Conversations in Polish":
        "Rozmowy po polsku",
    "People with walkie-talkies and computers, all over Poland.":
        "Ludzie z krótkofalówkami i przy komputerach, z całej Polski.",
    "The internet network of Polish CB radio stations.":
        "Internetowa sieć polskich stacji CB.",
    "Servers in other countries, mostly in English.":
        "Serwery w innych krajach, najczęściej po angielsku.",
    "All servers":
        "Wszystkie serwery",
    "The whole list, with filters":
        "Cała lista z filtrami",
    "I have a server address":
        "Mam adres serwera",
    "Type the address from your friends":
        "Wpisz adres od znajomych",
    "Microphone and sound":
        "Mikrofon i dźwięk",
    "Volume, noise, echo":
        "Głośność, szumy, echo",
    "Create an account and join":
        "Załóż konto i dołącz",
    "Like a walkie-talkie, only over the internet: one person talks, the others listen.":
        "Jak krótkofalówka, tylko przez internet: jedna osoba mówi, reszta słucha.",
    "More":
        "Więcej",
    "Room: {room}":
        "Pokój: {room}",
    "TALKING":
        "MÓWISZ",
    "Updates":
        "Aktualizacje",
    "Tell me about new versions":
        "Informuj o nowych wersjach",
    "Asks GitHub once a day for the number of the latest release. Nothing is downloaded or installed by itself.":
        "Raz dziennie pyta GitHub o numer najnowszego wydania. Nic nie pobiera się ani nie instaluje samo.",
    "Installed version: {number}":
        "Zainstalowana wersja: {number}",
    "Check now":
        "Sprawdź teraz",
    "Asking GitHub…":
        "Pytam GitHub…",
    "GitHub did not answer. Try again later.":
        "GitHub nie odpowiedział. Spróbuj później.",
    "Version {number} is out":
        "Jest nowa wersja {number}",
    "Download":
        "Pobierz",
    "You have the latest version":
        "Masz najnowszą wersję",
    "New version {number}: download":
        "Nowa wersja {number}: pobierz",
    "Opens the download page in your browser":
        "Otwiera stronę pobierania w przeglądarce",
    # v0.0.13: world radio, a list of stations
    "Voice of Turkey":
        "Głos Turcji",
    "Radio Romania International":
        "Radio Rumunia",
    "China Radio International":
        "Chińskie Radio Międzynarodowe",
    "in Turkish":
        "po turecku",
    "in Romanian":
        "po rumuńsku",
    "in German and English":
        "po niemiecku i angielsku",
    "On the air now":
        "Teraz nadają",
    "Later":
        "Później",
    "until {time}":
        "do {time}",
    "from {time}":
        "od {time}",
    "Stations from far away: hiss and fading are normal. If one is silent, try another.":
        "To stacje z daleka: szum i falowanie głosu są normalne. Jeśli jednej nie słychać, spróbuj innej.",
    "Nothing from the list is on the air at this hour.":
        "O tej godzinie nic z listy nie nadaje.",
    "The station list was made for the winter of 2026/27 and is out of date. A newer version of the app may have a new one.":
        "Lista stacji była na zimę 2026/27 i jest już nieaktualna. Nowsza wersja aplikacji może mieć nową.",
    "Look for stations yourself":
        "Poszukaj stacji samodzielnie",
    "Opens the spectrum. Every bright line is a station: click it to hear it.":
        "Otwiera widmo. Każda jasna linia to stacja: kliknij ją, żeby posłuchać.",
    "{station}, {language}. Weak or silent? Try another station.":
        "{station}, {language}. Słabo słychać albo cisza? Spróbuj innej stacji.",
    "Stations from far away that are on the air now, played by the nearest short-wave receiver with a free place":
        "Stacje z daleka, które teraz nadają. Gra je najbliższy odbiornik fal krótkich z wolnym miejscem",
    "Channels: port regulations of the maritime offices in Gdynia (2024) and Szczecin (2023). Some ports share a channel, so a voice can come from another port or a ship. Elsewhere: the marine channels that are the same all over the world.":
        "Kanały: przepisy portowe urzędów morskich w Gdyni (2024) i Szczecinie (2023). Niektóre porty mają ten sam kanał, więc głos może pochodzić z innego portu albo ze statku. Poza Polską: kanały morskie takie same na całym świecie.",
    "Channels R1–R7 are the same in all of Poland. Which line uses which comes from a hobbyist list of 2011 and may be out of date. Lines with digital GSM-R cannot be heard. In the USA and Canada all railways share the channels 160.215–161.565 MHz.":
        "Kanały R1–R7 są takie same w całej Polsce. Przypisanie linii do kanałów pochodzi z listy hobbystów z 2011 roku i może być nieaktualne. Linii z cyfrowym GSM-R nie da się słuchać. W USA i Kanadzie cała kolej ma wspólne kanały 160,215–161,565 MHz.",
    "Ukrainian Radio":
        "Ukraińskie Radio",
    "in Ukrainian":
        "po ukraińsku",
    "Ships between themselves":
        "Statki między sobą",
    "Port and ships":
        "Port i statki",
    "Bridge to bridge":
        "Z mostka na mostek",
    "Listen: {place}":
        "Słuchaj: {place}",
    "Conversations in English":
        "Rozmowy po angielsku",
    "Open servers: anyone may join.":
        "Otwarte serwery, każdy może wejść.",
    "Radio people":
        "Ludzie od radia",
    "Radio amateurs and walkie-talkie fans.":
        "Krótkofalowcy i fani krótkofalówek.",
    "Other languages":
        "Inne języki",
    "Polish, German and other servers.":
        "Serwery polskie, niemieckie i inne.",
    "language: {name}":
        "język: {name}",
    "Schedule: {source}. Whether a station can be heard depends on the hour and the weather in space.":
        "Rozkład: {source}. To, czy stację słychać, zależy od pory dnia i pogody w kosmosie.",
    "The place whose radio you want to hear: your own, or any city in the world":
        "Miejsce, którego radia chcesz słuchać: Twoje albo dowolne miasto na świecie",
    "any city in the world (Enter)":
        "dowolne miasto na świecie (Enter)",
    "digital here, cannot be heard":
        "tu cyfrowa, nie da się jej słuchać",
    "no railway receiver known here":
        "nie znam tu odbiornika kolei",
    "Below: places in other countries where trains can be heard.":
        "Niżej: miejsca w innych krajach, gdzie słychać pociągi.",

    # the user's own USB receiver
    'Linux Waves: check of your own USB receiver. It only listens; nothing is recorded or sent.':
        'Linux Waves: sprawdzenie Twojego odbiornika USB. Program tylko słucha, niczego nie nagrywa ani nie wysyła.',
    'No RTL-SDR receiver is plugged in. Plug it straight into the computer, not through a hub.':
        'Nie widać odbiornika RTL-SDR. Włóż go prosto do komputera, nie przez rozdzielacz USB.',
    'The driver library is installed.':
        'Biblioteka sterownika jest zainstalowana.',
    'The Python library NumPy is missing (package python3-numpy).':
        'Brakuje biblioteki NumPy (pakiet python3-numpy).',
    'This computer is too slow for it.':
        'Ten komputer jest na to za wolny.',
    'The receiver answers, but something above needs attention.':
        'Odbiornik odpowiada, ale coś z powyższych wymaga poprawy.',
    'It works. Open Linux Waves and press Listen.':
        'Działa. Otwórz Linux Waves i naciśnij Słuchaj.',
    'Some are lost on the way: try another USB port, without a hub.':
        'Część ginie po drodze: spróbuj innego gniazda USB, bez rozdzielacza.',
    'That is little: check that the antenna is screwed on, and put it by a window.':
        'To mało: sprawdź, czy antena jest dokręcona, i postaw ją przy oknie.',
    'Plugged in: {model}, serial number {serial}, port {port}':
        'Podłączony: {model}, numer seryjny {serial}, gniazdo {port}',
    'Opened. Tuner {tuner}, {lo:.1f}–{hi:.0f} MHz':
        'Otwarty. Tuner {tuner}, {lo:.1f}–{hi:.0f} MHz',
    'Samples arrive at {share:.0f}% of the full speed':
        'Próbki docierają z {share:.0f}% pełnej prędkości',
    'FM broadcast: the strongest at {mhz:.1f} MHz, {db:.0f} dB above the noise':
        'Zwykłe radio FM: najsilniejsza stacja {mhz:.1f} MHz, {db:.0f} dB ponad szum',
    'The computer needs at most {load:.0f}% of one processor core for it.':
        'Komputer potrzebuje na to najwyżej {load:.0f}% jednego rdzenia procesora.',
    '{service}: something at {mhz:.3f} MHz, {db:.0f} dB above the noise':
        '{service}: coś słychać na {mhz:.3f} MHz, {db:.0f} dB ponad szum',
    '{service}: quiet now (noise {noise:.0f} dB). That is normal: calls are short.':
        '{service}: teraz cisza (szum {noise:.0f} dB). To normalne, rozmowy są krótkie.',
    'My antenna':
        'Moja antena',
    'my antenna':
        'moja antena',
    'MY ANTENNA':
        'MOJA ANTENA',
    'The USB receiver could not be started. Unplug it, plug it in again and try once more.':
        'Nie udało się uruchomić odbiornika USB. Wyjmij go, włóż ponownie i spróbuj jeszcze raz.',
    'The USB receiver is not plugged in.':
        'Odbiornik USB nie jest podłączony.',
    'Another program is using the USB receiver. Close it and try again.':
        'Odbiornika USB używa inny program. Zamknij go i spróbuj ponownie.',
    'The system does not let you use the USB receiver. Unplug it and plug it in again. If that does not help, your account must belong to the group plugdev.':
        'System nie pozwala użyć odbiornika USB. Wyjmij go i włóż ponownie. Jeśli to nie pomoże, Twoje konto musi należeć do grupy plugdev.',
    'The USB receiver answers, but its tuner is not recognised. Unplug it and plug it in again.':
        'Odbiornik USB odpowiada, ale nie udało się rozpoznać jego tunera. Wyjmij go i włóż ponownie.',
    'The USB receiver was unplugged or stopped answering. Plug it in again and press Listen.':
        'Odbiornik USB został wyjęty albo przestał odpowiadać. Włóż go ponownie i naciśnij Słuchaj.',
    'Starting your USB receiver…':
        'Uruchamiam Twój odbiornik USB…',
    'Your USB receiver cannot tune to {mhz:.3f} MHz. It covers {lo:.1f}–{hi:.0f} MHz.':
        'Twój odbiornik USB nie odbiera na {mhz:.3f} MHz. Jego zakres to {lo:.1f}–{hi:.0f} MHz.',
    'Receiving from your own antenna':
        'Odbiór z Twojej anteny',
    'The driver library of the USB receiver is missing. Install it in a terminal: {command}. Then unplug the receiver and plug it in again.':
        'Brakuje biblioteki sterownika odbiornika USB. Zainstaluj ją w terminalu: {command}. Potem wyjmij odbiornik i włóż go ponownie.',
    'Other place…':
        'Inne miejsce…',
    'On: listen with your own antenna. Off: receivers on the internet.':
        'Włączone: słuchasz z własnej anteny. Wyłączone: z odbiorników w internecie.',
    'Listen with my own antenna':
        'Słuchaj z własnej anteny',
    'Copy the command':
        'Skopiuj polecenie',
    'USB receiver found: {model}. Where does its antenna stand? It hears only its own surroundings.':
        'Jest odbiornik USB: {model}. Gdzie stoi jego antena? Słyszy tylko swoją okolicę.',
    'Here: {place}':
        'Tutaj: {place}',
    'Back to: {place}':
        'Wróć do: {place}',
    'The chosen place ({near}) is out of reach of my antenna ({place}). The cards use receivers on the internet.':
        'Wybrane miejsce ({near}) jest poza zasięgiem mojej anteny ({place}). Karty korzystają z odbiorników w internecie.',
    'My antenna: {place} • {model}. It needs no internet, and nobody can take it.':
        'Moja antena: {place} • {model}. Działa bez internetu i nikt jej nie zajmie.',
    'My antenna ({model}) is off. The cards use receivers on the internet.':
        'Moja antena ({model}) jest wyłączona. Karty korzystają z odbiorników w internecie.',
    'Frequency correction (ppm)':
        'Poprawka częstotliwości (ppm)',
    '0 for RTL-SDR Blog and Nooelec. Cheap receivers without a stable clock may need 20 to 80.':
        '0 dla RTL-SDR Blog i Nooelec. Tanie odbiorniki bez stabilnego zegara mogą wymagać od 20 do 80.',
    'My antenna (USB receiver)':
        'Moja antena (odbiornik USB)',
    'A small RTL-SDR receiver in a USB port of this computer. It plays railway, ports and airports around you without the internet. It only receives.':
        'Mały odbiornik RTL-SDR w gnieździe USB tego komputera. Odbiera kolej, porty i lotniska z Twojej okolicy bez internetu. Tylko odbiera, niczego nie nadaje.',
    'Where the antenna stands (city)':
        'Gdzie stoi antena (miasto)',
    'Gain':
        'Wzmocnienie',
    'Automatic is right for most antennas. Strong local stations in every channel: choose a lower one.':
        'Automatyczne pasuje do większości anten. Jeśli na każdym kanale słychać silne lokalne stacje, wybierz mniejsze.',
    'Real sound from your own USB receiver, computed on this computer. Nothing is sent or recorded.':
        'Prawdziwy dźwięk z Twojego odbiornika USB, liczony na tym komputerze. Nic nie jest wysyłane ani nagrywane.',
    'Receiver':
        'Odbiornik',
    'Automatic':
        'Automatyczne',
    'None is plugged in. The internet receivers need nothing.':
        'Żaden nie jest podłączony. Odbiorniki w internecie niczego nie wymagają.',
    'your USB receiver: no internet, no queue':
        'Twój odbiornik USB: bez internetu i bez kolejki',
    'Spectrum of what your own USB receiver hears now.':
        'Widmo tego, co teraz słyszy Twój odbiornik USB.',
    'REAL SPECTRUM · MY ANTENNA':
        'PRAWDZIWE WIDMO · MOJA ANTENA',
    'RX • MY ANTENNA':
        'RX • MOJA ANTENA',
    'My antenna: {mhz:.4f} MHz {mode}':
        'Moja antena: {mhz:.4f} MHz {mode}',
}
