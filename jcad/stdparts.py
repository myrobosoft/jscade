"""ISO standard part tables (mm) and expansion of {"type":"std"} specs into primitives.
Values are the commonly published table values, typed in by hand: verify against the standard before manufacturing.
ISO4762 socket cap screw: size -> [head dia dk, head height k]; ISO4032 hex nut: [across flats s, thickness m];
ISO7089 washer: [id, od, thickness]; bearing (deep groove): designation -> [bore d, outer D, width B]."""
ISO4762 = {"M3": [5.5, 3], "M4": [7, 4], "M5": [8.5, 5], "M6": [10, 6], "M8": [13, 8], "M10": [16, 10], "M12": [18, 12]}
ISO4032 = {"M3": [5.5, 2.4], "M4": [7, 3.2], "M5": [8, 4.7], "M6": [10, 5.2], "M8": [13, 6.8], "M10": [16, 8.4], "M12": [18, 10.8]}
ISO7089 = {"M3": [3.2, 7, 0.5], "M4": [4.3, 9, 0.8], "M5": [5.3, 10, 1], "M6": [6.4, 12, 1.6], "M8": [8.4, 16, 1.6], "M10": [10.5, 20, 2], "M12": [13, 24, 2.5]}
BEARING = {"623": [3, 10, 4], "624": [4, 13, 5], "625": [5, 16, 5], "626": [6, 19, 6], "608": [8, 22, 7], "6000": [10, 26, 8], "6001": [12, 28, 8],
           "6200": [10, 30, 9], "6201": [12, 32, 10], "6202": [15, 35, 11], "6203": [17, 40, 12], "6204": [20, 47, 14], "6205": [25, 52, 15]}

def expand(p):
    if p.get("type") != "std": return p
    t, sz = p.get("std"), str(p.get("size"))
    try:
        if t == "ISO4762":
            if "length" not in p: raise ValueError("ISO4762 needs 'length'")
            dk, k = ISO4762[sz]; n = float(sz[1:]); L = p["length"]
            return {"type": "turned", "profile": [[-L, n / 2], [0, n / 2], [0, dk / 2], [k, dk / 2]]}
        if t == "ISO4032": s, m = ISO4032[sz]; return {"type": "hex_nut", "s": s, "h": m, "hole": float(sz[1:])}
        if t == "ISO7089": d1, d2, h = ISO7089[sz]; return {"type": "bearing", "id": d1, "od": d2, "w": h}
        if t == "bearing": d, D, B = BEARING[sz]; return {"type": "bearing", "id": d, "od": D, "w": B}
    except KeyError: raise ValueError(f"unknown size '{sz}' for {t}") from None
    raise ValueError(f"unknown standard '{t}' (ISO4762, ISO4032, ISO7089, bearing)")
