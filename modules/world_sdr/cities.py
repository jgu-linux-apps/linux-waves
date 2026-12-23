"""City names the airport list does not know (v0.0.11).

listen.search_places() works on an airport list with English (or suburb) names: "Warszawa", "Praga", "Gdynia" or
"Kielce" found nothing and Kraków was shown as Balice. Polish cities are listed here with the city's own position
(two decimals, about 1 km: enough for distances to receivers); cities abroad are other names for an airport code."""

POLISH: dict[str, tuple[float, float]] = {
    "Warszawa": (52.23, 21.01), "Kraków": (50.06, 19.94), "Rzeszów": (50.04, 22.00), "Szczecin": (53.43, 14.55),
    "Olsztyn": (53.78, 20.48), "Zielona Góra": (51.94, 15.51), "Gdynia": (54.52, 18.53), "Sopot": (54.44, 18.56),
    "Toruń": (53.01, 18.60), "Białystok": (53.13, 23.16), "Kielce": (50.87, 20.63), "Koszalin": (54.19, 16.18),
    "Częstochowa": (50.81, 19.12), "Opole": (50.67, 17.92), "Gorzów Wielkopolski": (52.73, 15.24),
    "Słupsk": (54.46, 17.03), "Elbląg": (54.16, 19.40), "Płock": (52.55, 19.70), "Gliwice": (50.29, 18.67),
    "Bielsko-Biała": (49.82, 19.04), "Tarnów": (50.01, 20.99), "Kalisz": (51.76, 18.09), "Wejherowo": (54.60, 18.24),
    "Zakopane": (49.30, 19.95), "Nowy Sącz": (49.62, 20.69), "Grudziądz": (53.48, 18.75), "Włocławek": (52.65, 19.07),
    "Siedlce": (52.17, 22.29), "Suwałki": (54.10, 22.93), "Łomża": (53.18, 22.07), "Legnica": (51.21, 16.16),
    "Wałbrzych": (50.77, 16.28), "Jelenia Góra": (50.90, 15.73), "Świnoujście": (53.91, 14.25),
    "Kołobrzeg": (54.18, 15.58), "Przemyśl": (49.78, 22.77), "Zamość": (50.72, 23.25), "Hel": (54.61, 18.80),
    "Tczew": (54.09, 18.78), "Rybnik": (50.10, 18.54), "Sosnowiec": (50.29, 19.10), "Piła": (53.15, 16.74),
    "Leszno": (51.84, 16.57), "Konin": (52.22, 18.25), "Ostrołęka": (53.09, 21.57), "Ełk": (53.83, 22.36),
    "Puck": (54.72, 18.41),
}
# English name of a Polish city, where it differs by more than accents: receivers are often named in English
ENGLISH = {"Warszawa": "Warsaw", "Kraków": "Cracow"}

# airport code: the city's names (Polish and English)
ABROAD: dict[str, tuple[str, ...]] = {
    "PRG": ("Praga", "Prague", "Praha"), "VIE": ("Wiedeń", "Vienna", "Wien"), "FCO": ("Rzym", "Rome", "Roma"), "CDG": ("Paryż", "Paris"),
    "LHR": ("Londyn", "London"), "SVO": ("Moskwa", "Moscow"), "MUC": ("Monachium", "Munich", "München"),
    "CGN": ("Kolonia", "Cologne", "Köln"), "CPH": ("Kopenhaga", "Copenhagen", "København"), "LIS": ("Lizbona", "Lisbon"),
    "ATH": ("Ateny", "Athens"), "BRU": ("Bruksela", "Brussels"), "BUD": ("Budapeszt", "Budapest"),
    "OTP": ("Bukareszt", "Bucharest"), "BEG": ("Belgrad", "Belgrade"),
    "VNO": ("Wilno", "Vilnius"), "KUN": ("Kowno", "Kaunas"), "RIX": ("Ryga", "Riga"),
    "TLL": ("Tallin", "Tallinn"), "HEL": ("Helsinki",), "ARN": ("Sztokholm", "Stockholm"),
    "GOT": ("Göteborg", "Gothenburg"), "OSL": ("Oslo",), "DRS": ("Drezno", "Dresden"), "LEJ": ("Lipsk", "Leipzig"),
    "NUE": ("Norymberga", "Nuremberg"), "FRA": ("Frankfurt",), "HAJ": ("Hanower", "Hanover"),
    "ZRH": ("Zurych", "Zurich"), "GVA": ("Genewa", "Geneva"), "BSL": ("Bazylea", "Basel"),
    "MXP": ("Mediolan", "Milan"), "VCE": ("Wenecja", "Venice"), "FLR": ("Florencja", "Florence"),
    "NAP": ("Neapol", "Naples"), "TRN": ("Turyn", "Turin"), "GOA": ("Genua", "Genoa"), "BLQ": ("Bolonia", "Bologna"),
    "VRN": ("Werona", "Verona"), "SVQ": ("Sewilla", "Seville"), "MAD": ("Madryt", "Madrid"),
    "NCE": ("Nicea", "Nice"), "MRS": ("Marsylia", "Marseille"), "LYS": ("Lyon",),
    "SXB": ("Strasburg", "Strasbourg"), "ANR": ("Antwerpia", "Antwerp"), "LUX": ("Luksemburg", "Luxembourg"),
    "EDI": ("Edynburg", "Edinburgh"), "IST": ("Stambuł", "Istanbul"), "CAI": ("Kair", "Cairo"),
    "TLV": ("Tel Awiw", "Tel Aviv"), "PEK": ("Pekin", "Beijing"), "PVG": ("Szanghaj", "Shanghai"),
    "HND": ("Tokio", "Tokyo"), "ICN": ("Seul", "Seoul"), "SIN": ("Singapur", "Singapore"),
    "JFK": ("Nowy Jork", "New York"), "MEX": ("Meksyk", "Mexico City"), "HAV": ("Hawana", "Havana"),
    "KEF": ("Reykjavik",), "MSQ": ("Mińsk", "Minsk"), "ZAG": ("Zagrzeb", "Zagreb"), "LJU": ("Lublana", "Ljubljana"),
    "BTS": ("Bratysława", "Bratislava"), "KSC": ("Koszyce", "Kosice"), "OSR": ("Ostrawa", "Ostrava"),
    "SOF": ("Sofia",), "SKP": ("Skopje",), "SJJ": ("Sarajewo", "Sarajevo"), "TIA": ("Tirana",),
    "RMO": ("Kiszyniów", "Chisinau"),
    "LED": ("Petersburg", "Saint Petersburg"), "KGD": ("Kaliningrad", "Królewiec"), "EVN": ("Erywań", "Yerevan"),
    "DEL": ("Delhi",), "DXB": ("Dubaj", "Dubai"), "SKG": ("Saloniki", "Thessaloniki"),
    "HKG": ("Hongkong", "Hong Kong"), "PMI": ("Majorka", "Mallorca"),
}

# cities with their own position (the airport list lacks them, or knows only an airport far outside): country code, names
WORLD: tuple[tuple[str, float, float, tuple[str, ...]], ...] = (
    ("UA", 50.45, 30.52, ("Kijów", "Kyiv", "Kiev", "Київ")), ("UA", 49.84, 24.03, ("Lwów", "Lviv", "Львів")),
    ("UA", 46.48, 30.73, ("Odessa", "Odesa", "Одеса")), ("UA", 49.99, 36.23, ("Charków", "Kharkiv", "Харків")),
    ("UA", 48.46, 35.04, ("Dniepr", "Dnipro", "Дніпро")), ("UA", 47.84, 35.14, ("Zaporoże", "Zaporizhzhia", "Запоріжжя")),
    ("UA", 49.23, 28.47, ("Winnica", "Vinnytsia", "Вінниця")), ("UA", 51.49, 31.29, ("Czernihów", "Chernihiv", "Чернігів")),
    ("UA", 50.91, 34.80, ("Sumy", "Суми")), ("UA", 49.55, 25.59, ("Tarnopol", "Ternopil", "Тернопіль")),
    ("UA", 50.75, 25.33, ("Łuck", "Lutsk", "Луцьк")), ("UA", 50.62, 26.25, ("Równe", "Rivne", "Рівне")),
    ("UA", 48.92, 24.71, ("Iwano-Frankiwsk", "Ivano-Frankivsk", "Івано-Франківськ")),
    ("UA", 48.29, 25.94, ("Czerniowce", "Chernivtsi", "Чернівці")), ("UA", 48.62, 22.29, ("Użhorod", "Uzhhorod", "Ужгород")),
    ("UA", 49.42, 26.99, ("Chmielnicki", "Khmelnytskyi", "Хмельницький")), ("UA", 50.25, 28.66, ("Żytomierz", "Zhytomyr", "Житомир")),
    ("UA", 49.44, 32.06, ("Czerkasy", "Cherkasy", "Черкаси")), ("UA", 49.59, 34.55, ("Połtawa", "Poltava", "Полтава")),
    ("UA", 48.51, 32.26, ("Kropywnycki", "Kropyvnytskyi", "Кропивницький")),
    ("UA", 46.97, 32.00, ("Mikołajów", "Mykolaiv", "Миколаїв")), ("UA", 46.64, 32.61, ("Chersoń", "Kherson", "Херсон")),
    ("UA", 48.00, 37.80, ("Donieck", "Donetsk", "Донецьк")),
    ("GB", 53.80, -1.55, ("Leeds",)), ("JP", 35.01, 135.77, ("Kioto", "Kyoto", "京都")),
    ("IN", 12.97, 77.59, ("Bengaluru", "Bangalore")), ("PH", 14.60, 120.98, ("Manila",)),
    ("VN", 21.03, 105.85, ("Hanoi", "Hà Nội")),
)
