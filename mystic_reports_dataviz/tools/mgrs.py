"""MGRS (Military Grid Reference System) to WGS84 coordinate conversion.

MGRS format: "37U EQ 39257 16986"
  - 37U: Grid Zone Designator (zone 37, band U)
  - EQ: 100km square identifier
  - 39257 16986: Easting and Northing within the square
"""

import math
import re

# WGS84 ellipsoid constants
WGS84_A = 6378137.0  # Semi-major axis (m)
WGS84_F = 1 / 298.257223563  # Flattening
WGS84_E2 = 2 * WGS84_F - WGS84_F**2  # First eccentricity squared

# UTM projection constants
UTM_K0 = 0.9996  # Scale factor
UTM_E0 = 500000  # False easting (m)

# MGRS square letter sets (I and O omitted to avoid confusion with 1 and 0)
MGRS_COL_LETTERS = "ABCDEFGHJKLMNPQRSTUVWXYZ"
MGRS_ROW_LETTERS_ODD = "ABCDEFGHJKLMNPQRSTUV"  # Zone sets 1, 3, 5
MGRS_ROW_LETTERS_EVEN = "FGHJKLMNPQRSTUVABCDE"  # Zone sets 2, 4, 6


def parse_mgrs(mgrs_string):
    """Parse MGRS string into components. Returns dict or None if invalid."""
    if not mgrs_string:
        return None

    mgrs_clean = mgrs_string.replace(" ", "").upper()
    # Zone(1-60) + Band(C-X) + Column letter + Row letter + Easting/Northing digits
    match = re.match(
        r"^(\d{1,2})([C-HJ-NP-X])([A-HJ-NP-Z])([A-HJ-NP-V])(\d+)$", mgrs_clean
    )

    if not match or len(match.group(5)) % 2 != 0:
        return None

    digits = match.group(5)
    precision = len(digits) // 2
    scale = 10 ** (5 - precision)  # 5-digit=1m, 4-digit=10m, etc.

    return {
        "zone": int(match.group(1)),
        "band": match.group(2),
        "col_letter": match.group(3),
        "row_letter": match.group(4),
        "easting": int(digits[:precision]) * scale,
        "northing": int(digits[precision:]) * scale,
    }


def mgrs_to_utm(parsed):
    """Convert parsed MGRS to UTM coordinates (zone, hemisphere, easting, northing)."""
    zone, band = parsed["zone"], parsed["band"]

    # Bands C-M = southern hemisphere, N-X = northern
    hemisphere = "N" if band >= "N" else "S"

    # Column letters cycle based on zone set (6-zone repeating pattern)
    set_number = ((zone - 1) % 6) + 1
    col_origin = ((set_number - 1) % 3) * 8
    col_index = MGRS_COL_LETTERS.index(parsed["col_letter"])
    col_100km = col_index - col_origin
    if col_100km < 0:
        col_100km += 24

    # Row letters alternate between odd/even zone sets
    row_letters = MGRS_ROW_LETTERS_ODD if set_number % 2 == 1 else MGRS_ROW_LETTERS_EVEN
    row_index = row_letters.index(parsed["row_letter"])

    utm_easting = col_100km * 100000 + parsed["easting"] + UTM_E0

    # Northing cycles every 2,000,000m; find correct cycle for this band
    min_northing = _band_min_northing(band, hemisphere)
    utm_northing = row_index * 100000 + parsed["northing"]
    while utm_northing < min_northing:
        utm_northing += 2000000
    while utm_northing > min_northing + 2000000:
        utm_northing -= 2000000

    return {
        "zone": zone,
        "hemisphere": hemisphere,
        "easting": utm_easting,
        "northing": utm_northing,
    }


def _band_min_northing(band, hemisphere):
    """Approximate minimum UTM northing for a latitude band (each band ~8 degrees)."""
    band_idx = "CDEFGHJKLMNPQRSTUVWX".index(band)
    lat_start = -80 + band_idx * 8  # Band C starts at -80 degrees
    base = lat_start * 110574  # Approx meters per degree
    return 10000000 + base if hemisphere == "S" else base


def utm_to_latlon(utm):
    """Convert UTM to WGS84 (lat, lon) using Redfearn's formulas."""
    easting, northing = utm["easting"], utm["northing"]
    if utm["hemisphere"] == "S":
        northing -= 10000000  # Remove southern hemisphere false northing

    # Central meridian for this zone
    lon0_rad = math.radians((utm["zone"] - 1) * 6 - 180 + 3)

    x = easting - UTM_E0
    y = northing / UTM_K0

    # Footprint latitude (iterative series expansion)
    mu = y / (WGS84_A * (1 - WGS84_E2 / 4 - 3 * WGS84_E2**2 / 64))
    e1 = (1 - math.sqrt(1 - WGS84_E2)) / (1 + math.sqrt(1 - WGS84_E2))

    phi1 = mu + (3 * e1 / 2 - 27 * e1**3 / 32) * math.sin(2 * mu)
    phi1 += (21 * e1**2 / 16 - 55 * e1**4 / 32) * math.sin(4 * mu)
    phi1 += (151 * e1**3 / 96) * math.sin(6 * mu)

    # Auxiliary values
    n = WGS84_A / math.sqrt(1 - WGS84_E2 * math.sin(phi1) ** 2)
    t = math.tan(phi1) ** 2
    c = WGS84_E2 * math.cos(phi1) ** 2 / (1 - WGS84_E2)
    r = WGS84_A * (1 - WGS84_E2) / (1 - WGS84_E2 * math.sin(phi1) ** 2) ** 1.5
    d = x / (n * UTM_K0)

    # Final lat/lon from series expansion
    lat = phi1 - (n * math.tan(phi1) / r) * (
        d**2 / 2
        - (5 + 3 * t + 10 * c - 4 * c**2 - 9 * WGS84_E2 / (1 - WGS84_E2))
        * d**4
        / 24
        + (
            61
            + 90 * t
            + 298 * c
            + 45 * t**2
            - 252 * WGS84_E2 / (1 - WGS84_E2)
            - 3 * c**2
        )
        * d**6
        / 720
    )

    lon = lon0_rad + (
        d
        - (1 + 2 * t + c) * d**3 / 6
        + (
            5
            - 2 * c
            + 28 * t
            - 3 * c**2
            + 8 * WGS84_E2 / (1 - WGS84_E2)
            + 24 * t**2
        )
        * d**5
        / 120
    ) / math.cos(phi1)

    return (math.degrees(lat), math.degrees(lon))


def mgrs_to_latlon(mgrs_string):
    """Convert MGRS string to (lat, lon) tuple, or None if invalid."""
    parsed = parse_mgrs(mgrs_string)
    if not parsed:
        return None
    return utm_to_latlon(mgrs_to_utm(parsed))
