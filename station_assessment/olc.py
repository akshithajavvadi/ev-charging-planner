"""Minimal Open Location Code (Plus Code) decoder, written from the public specification."""
ALPHABET = "23456789CFGHJMPQRVWX"
def _decode_full(code):
    code = code.replace("+", "").upper()
    lat, lng = -90.0, -180.0
    res = 20.0
    pairs = code[:10]
    for i in range(0, len(pairs), 2):
        lat += ALPHABET.index(pairs[i]) * res
        lng += ALPHABET.index(pairs[i + 1]) * res
        if i < len(pairs) - 2: res /= 20.0
    lat_size = res; lng_size = res
    if len(code) > 10:                       # grid refinement digits (5x4 grid)
        la, lo = 0.0, 0.0
        latg, long_ = res, res
        for ch in code[10:]:
            latg /= 5.0; long_ /= 4.0
            idx = ALPHABET.index(ch)
            lat += (idx // 4) * latg; lng += (idx % 4) * long_
        lat_size, lng_size = latg, long_
    return lat + lat_size / 2, lng + lng_size / 2, lat_size, lng_size
def _encode_prefix(lat, lng):
    lat = min(max(lat, -90), 90) + 90; lng = ((lng + 180) % 360)
    out = ""; res = 20.0
    for _ in range(2):
        a = int(lat // res); lat -= a * res; b = int(lng // res); lng -= b * res
        out += ALPHABET[a] + ALPHABET[b]; res /= 20.0
    return out
def recover(short_code, ref_lat, ref_lng):
    """Expand a short code like 'P8P3+8P8' using a reference point near the place."""
    short = short_code.upper().split("+")[0]
    pad = 8 - len(short)
    prefix = _encode_prefix(ref_lat, ref_lng)[:pad]
    clat, clng, lsz, gsz = _decode_full(prefix + short_code.upper())
    # choose the neighbouring 'cell' closest to the reference point
    area = 20.0 ** (-(pad // 2 - 1)) if pad else 0
    half = (20.0 ** (2 - pad // 2)) / 2 if pad else 0
    if ref_lat + half < clat - 0 and False: pass
    if clat - ref_lat > half / 1.0 and half: clat -= 2 * half
    elif ref_lat - clat > half and half: clat += 2 * half
    if clng - ref_lng > half and half: clng -= 2 * half
    elif ref_lng - clng > half and half: clng += 2 * half
    return clat, clng
