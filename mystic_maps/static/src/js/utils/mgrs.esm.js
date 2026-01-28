/** @odoo-module */

/**
 * MGRS (Military Grid Reference System) conversion utilities.
 * Converts between lat/lon and MGRS coordinates.
 */

const UTM_ZONE_WIDTH = 6; // Degrees

/**
 * Convert latitude/longitude to MGRS string.
 * @param {Number} lat - Latitude in degrees
 * @param {Number} lon - Longitude in degrees
 * @param {Number} precision - Number of digits (1-5, default 5 = 1m precision)
 * @returns {String} MGRS coordinate string
 */
export function toMGRS(lat, lon, precision = 5) {
    if (lat < -80 || lat > 84) {
        // UPS zones for polar regions - simplified
        return formatPolar(lat, lon, precision);
    }

    // Calculate UTM zone
    const zone = Math.floor((lon + 180) / UTM_ZONE_WIDTH) + 1;

    // Calculate zone letter (latitude band)
    const bandLetter = getLatitudeBand(lat);

    // Convert to UTM
    const utm = latLonToUTM(lat, lon, zone);

    // Get 100km grid square letters
    const gridLetters = get100kLetters(zone, utm.easting, utm.northing);

    // Get numeric portion
    const easting = Math.floor(utm.easting % 100000);
    const northing = Math.floor(utm.northing % 100000);

    // Format based on precision
    const divisor = Math.pow(10, 5 - precision);
    const e = String(Math.floor(easting / divisor)).padStart(precision, "0");
    const n = String(Math.floor(northing / divisor)).padStart(precision, "0");

    return `${zone}${bandLetter} ${gridLetters} ${e} ${n}`;
}

/**
 * Get latitude band letter.
 */
function getLatitudeBand(lat) {
    const bands = "CDEFGHJKLMNPQRSTUVWX";
    const index = Math.floor((lat + 80) / 8);
    return bands[Math.min(Math.max(index, 0), bands.length - 1)];
}

/**
 * Convert lat/lon to UTM coordinates.
 */
function latLonToUTM(lat, lon, zone) {
    const a = 6378137; // WGS84 semi-major axis
    const f = 1 / 298.257223563; // WGS84 flattening
    const k0 = 0.9996; // UTM scale factor

    const e2 = 2 * f - f * f;
    const e4 = e2 * e2;
    const e6 = e4 * e2;
    const ep2 = e2 / (1 - e2);

    const latRad = lat * Math.PI / 180;
    const lonRad = lon * Math.PI / 180;

    const lonOrigin = (zone - 1) * 6 - 180 + 3;
    const lonOriginRad = lonOrigin * Math.PI / 180;

    const N = a / Math.sqrt(1 - e2 * Math.sin(latRad) * Math.sin(latRad));
    const T = Math.tan(latRad) * Math.tan(latRad);
    const C = ep2 * Math.cos(latRad) * Math.cos(latRad);
    const A = Math.cos(latRad) * (lonRad - lonOriginRad);

    const M = a * ((1 - e2/4 - 3*e4/64 - 5*e6/256) * latRad
        - (3*e2/8 + 3*e4/32 + 45*e6/1024) * Math.sin(2*latRad)
        + (15*e4/256 + 45*e6/1024) * Math.sin(4*latRad)
        - (35*e6/3072) * Math.sin(6*latRad));

    const easting = k0 * N * (A + (1-T+C) * A*A*A/6
        + (5-18*T+T*T+72*C-58*ep2) * A*A*A*A*A/120) + 500000;

    let northing = k0 * (M + N * Math.tan(latRad) * (A*A/2
        + (5-T+9*C+4*C*C) * A*A*A*A/24
        + (61-58*T+T*T+600*C-330*ep2) * A*A*A*A*A*A/720));

    if (lat < 0) {
        northing += 10000000; // Southern hemisphere offset
    }

    return { easting, northing, zone };
}

/**
 * Get 100km grid square letters.
 */
function get100kLetters(zone, easting, northing) {
    const set = (zone - 1) % 6;

    // Column letter (easting)
    const colLetters = [
        "ABCDEFGH", "JKLMNPQR", "STUVWXYZ",
        "ABCDEFGH", "JKLMNPQR", "STUVWXYZ"
    ];
    const colIndex = Math.floor(easting / 100000) - 1;
    const col = colLetters[set][colIndex] || "A";

    // Row letter (northing)
    const rowLetters = (set % 2 === 0)
        ? "ABCDEFGHJKLMNPQRSTUV"
        : "FGHJKLMNPQRSTUVABCDE";
    const rowIndex = Math.floor(northing / 100000) % 20;
    const row = rowLetters[rowIndex] || "A";

    return col + row;
}

/**
 * Format polar coordinates (simplified).
 */
function formatPolar(lat, lon, precision) {
    const zone = lat >= 0 ? (lon < 0 ? "Y" : "Z") : (lon < 0 ? "A" : "B");
    return `${zone} ${lat.toFixed(precision)}° ${lon.toFixed(precision)}°`;
}

/**
 * Format lat/lon as degrees minutes seconds.
 */
export function toDMS(lat, lon) {
    const latDir = lat >= 0 ? "N" : "S";
    const lonDir = lon >= 0 ? "E" : "W";

    const formatDMS = (value) => {
        const abs = Math.abs(value);
        const d = Math.floor(abs);
        const m = Math.floor((abs - d) * 60);
        const s = ((abs - d) * 60 - m) * 60;
        return `${d}°${m}'${s.toFixed(1)}"`;
    };

    return `${formatDMS(lat)}${latDir} ${formatDMS(lon)}${lonDir}`;
}

/**
 * Format lat/lon as decimal degrees.
 */
export function toDecimal(lat, lon, decimals = 5) {
    return `${lat.toFixed(decimals)}°, ${lon.toFixed(decimals)}°`;
}
