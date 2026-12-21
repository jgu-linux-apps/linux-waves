"""City names on the map, so that a zoomed-in view can be read. Approximate city centres, local spelling.

rank 1: always, 2: when a continent fills the map, 3: when a country does, 4: a region."""
from __future__ import annotations

CITIES: tuple[tuple[str, float, float, int], ...] = (
    # Poland
    ("Warszawa", 52.23, 21.01, 2), ("Kraków", 50.06, 19.94, 3), ("Gdańsk", 54.35, 18.65, 3),
    ("Wrocław", 51.11, 17.03, 3), ("Poznań", 52.41, 16.93, 3), ("Łódź", 51.76, 19.46, 3),
    ("Szczecin", 53.43, 14.55, 3), ("Lublin", 51.25, 22.57, 3), ("Katowice", 50.26, 19.02, 3),
    ("Białystok", 53.13, 23.16, 3), ("Rzeszów", 50.04, 22.00, 3), ("Olsztyn", 53.78, 20.48, 3),
    ("Bydgoszcz", 53.12, 18.01, 3), ("Gdynia", 54.52, 18.53, 4), ("Toruń", 53.01, 18.60, 4),
    ("Koszalin", 54.19, 16.18, 4), ("Słupsk", 54.46, 17.03, 4), ("Elbląg", 54.16, 19.40, 4),
    ("Kielce", 50.87, 20.63, 4), ("Radom", 51.40, 21.15, 4), ("Częstochowa", 50.81, 19.12, 4),
    ("Opole", 50.67, 17.92, 4), ("Zielona Góra", 51.94, 15.51, 4), ("Suwałki", 54.10, 22.93, 4),
    ("Hel", 54.61, 18.80, 4), ("Kościerzyna", 54.12, 17.98, 4), ("Tczew", 54.09, 18.78, 4),
    # Europe
    ("London", 51.51, -0.13, 1), ("Paris", 48.86, 2.35, 1), ("Madrid", 40.42, -3.70, 1), ("Roma", 41.90, 12.50, 1),
    ("Berlin", 52.52, 13.40, 2), ("Wien", 48.21, 16.37, 2), ("Praha", 50.08, 14.44, 2), ("Budapest", 47.50, 19.04, 2),
    ("Stockholm", 59.33, 18.07, 2), ("Oslo", 59.91, 10.75, 2), ("Helsinki", 60.17, 24.94, 2),
    ("København", 55.68, 12.57, 2), ("Amsterdam", 52.37, 4.90, 2), ("Dublin", 53.35, -6.26, 2),
    ("Lisboa", 38.72, -9.14, 2), ("Athína", 37.98, 23.73, 2), ("Kyiv", 50.45, 30.52, 2), ("Moskva", 55.76, 37.62, 1),
    ("București", 44.43, 26.10, 2), ("Vilnius", 54.69, 25.28, 3), ("Rīga", 56.95, 24.11, 3), ("Tallinn", 59.44, 24.75, 3),
    ("Bratislava", 48.15, 17.11, 3), ("Hamburg", 53.55, 9.99, 3), ("München", 48.14, 11.58, 3), ("Köln", 50.94, 6.96, 3),
    ("Zürich", 47.38, 8.54, 3), ("Milano", 45.46, 9.19, 3), ("Barcelona", 41.39, 2.17, 3), ("Beograd", 44.79, 20.45, 3),
    ("Sofia", 42.70, 23.32, 3), ("Zagreb", 45.81, 15.98, 3), ("Lviv", 49.84, 24.03, 3), ("Minsk", 53.90, 27.57, 3),
    ("Kaliningrad", 54.71, 20.51, 3), ("Edinburgh", 55.95, -3.19, 3), ("Lyon", 45.76, 4.84, 3), ("Brno", 49.20, 16.61, 4),
    ("Dresden", 51.05, 13.74, 4), ("Malmö", 55.60, 13.00, 4), ("Göteborg", 57.71, 11.97, 4), ("Reykjavík", 64.15, -21.94, 2),
    # the rest of the world
    ("New York", 40.71, -74.01, 1), ("Los Angeles", 34.05, -118.24, 1), ("Chicago", 41.88, -87.63, 2),
    ("Miami", 25.76, -80.19, 2), ("Toronto", 43.65, -79.38, 2), ("Vancouver", 49.28, -123.12, 2),
    ("Denver", 39.74, -104.99, 2), ("Houston", 29.76, -95.37, 2), ("Seattle", 47.61, -122.33, 3),
    ("Boston", 42.36, -71.06, 3), ("Atlanta", 33.75, -84.39, 3), ("San Francisco", 37.77, -122.42, 3),
    ("Ciudad de México", 19.43, -99.13, 1), ("Bogotá", 4.71, -74.07, 2), ("Lima", -12.05, -77.04, 2),
    ("São Paulo", -23.55, -46.63, 1), ("Buenos Aires", -34.60, -58.38, 1), ("Santiago", -33.45, -70.67, 2),
    ("Cairo", 30.04, 31.24, 1), ("Lagos", 6.52, 3.38, 2), ("Nairobi", -1.29, 36.82, 1), ("Cape Town", -33.92, 18.42, 1),
    ("Istanbul", 41.01, 28.98, 2), ("Dubai", 25.20, 55.27, 1), ("Delhi", 28.61, 77.21, 1), ("Mumbai", 19.08, 72.88, 2),
    ("Bangkok", 13.76, 100.50, 1), ("Singapore", 1.35, 103.82, 2), ("Jakarta", -6.21, 106.85, 2),
    ("Beijing", 39.90, 116.41, 1), ("Shanghai", 31.23, 121.47, 2), ("Seoul", 37.57, 126.98, 2),
    ("Tokyo", 35.68, 139.65, 1), ("Sydney", -33.87, 151.21, 1), ("Perth", -31.95, 115.86, 2),
    ("Auckland", -36.85, 174.76, 1), ("Honolulu", 21.31, -157.86, 2), ("Anchorage", 61.22, -149.90, 2),
)


def visible_rank(scale: float) -> int:
    """Which cities to name at ``scale`` pixels per degree of longitude."""
    return 1 if scale < 6 else 2 if scale < 22 else 3 if scale < 75 else 4
