"""Build the static font files and shaping tables the Pygame UI needs.

The mockup uses Google Fonts' variable fonts. Pygame cannot pick variable axes, so this
script downloads the OFL sources from github.com/google/fonts, pins each axis to the value
Chrome uses (Figtree weight; Literata weight and optical size, which Chrome sets to the
font size in px) and subsets them to the characters the game shows.

Pygame's FreeType reads only the legacy kern table and applies no ligatures, while Chrome
shapes with HarfBuzz (GPOS kerning, GSUB liga). So each font also gets a JSON shaping table:
exact advances, flattened GPOS kerning pairs and ligature rules. Ligature glyphs are mapped to
private-use code points so FreeType can draw them by character.

    uvx --from fonttools python design/dachshund/tools/build_fonts.py
"""

import io
import json
import urllib.request
from pathlib import Path

from fontTools import subset
from fontTools.ttLib import TTFont
from fontTools.varLib import instancer

OUT = Path(__file__).resolve().parents[3] / "src" / "griductive" / "ui" / "fonts"
BASE = "https://raw.githubusercontent.com/google/fonts/main/ofl/"
SOURCES = {
    "YoungSerif": "youngserif/YoungSerif-Regular.ttf",
    "Literata": "literata/Literata-Italic%5Bopsz,wght%5D.ttf",
    "Figtree": "figtree/Figtree%5Bwght%5D.ttf",
}
LICENSES = {"YoungSerif": "youngserif", "Literata": "literata", "Figtree": "figtree"}
# (output name, family, axis values)
INSTANCES = [("YoungSerif-Regular", "YoungSerif", None)]
INSTANCES += [(f"Figtree-{w}", "Figtree", {"wght": w}) for w in (500, 600, 700)]
# Literata italic 400 at every size the design sets it (opsz follows font-size in px)
INSTANCES += [
    (f"Literata-Italic-opsz{str(s).replace('.', '_')}", "Literata", {"wght": 400, "opsz": s})
    for s in (12, 15, 15.5, 16, 18, 24)
]
UNICODES = [
    *range(0x20, 0x7F),
    *range(0xA0, 0x100),
    *range(0x2010, 0x2028),
    *range(0x2030, 0x205F),
    0x2116,
    *range(0x2200, 0x2270),
]


def fetch(path: str) -> bytes:
    with urllib.request.urlopen(BASE + path, timeout=60) as response:
        return response.read()


PUA = 0xE000
# Characters whose pairs are kerned; other code points keep their advance only.
KERNED = {chr(c) for c in range(0x20, 0x7F)} | set("’“”‘–—…·×≥≤≠№")


def _subtables(lookup):
    for table in lookup.SubTable:
        yield getattr(table, "ExtSubTable", table)


def _feature_lookups(table, tag):
    indices = []
    for record in table.FeatureList.FeatureRecord:
        if record.FeatureTag == tag:
            indices += [i for i in record.Feature.LookupListIndex if i not in indices]
    return [table.LookupList.Lookup[i] for i in indices]


def shaping_table(font: TTFont) -> dict:
    """Map ligatures to PUA code points and export advances, kerning and ligatures."""
    cmap = font.getBestCmap()
    by_glyph = {glyph: chr(code) for code, glyph in cmap.items()}
    ligatures = []
    if "GSUB" in font:
        for lookup in _feature_lookups(font["GSUB"].table, "liga"):
            for sub in _subtables(lookup):
                for first, rules in getattr(sub, "ligatures", {}).items():
                    for rule in rules:
                        parts = [first, *rule.Component]
                        if all(p in by_glyph for p in parts):
                            ligatures.append(("".join(by_glyph[p] for p in parts), rule.LigGlyph))
    pua = {}
    for _sequence, glyph in ligatures:
        if glyph not in pua and glyph not in by_glyph:
            pua[glyph] = chr(PUA + len(pua))
    for table in font["cmap"].tables:
        if table.isUnicode():
            for glyph, char in pua.items():
                table.cmap[ord(char)] = glyph
    by_glyph.update(pua)
    hmtx = font["hmtx"].metrics
    advance = {char: hmtx[glyph][0] for glyph, char in by_glyph.items()}
    kerned = [g for g, c in by_glyph.items() if c in KERNED or g in pua]
    kern = {}
    if "GPOS" in font:
        for lookup in _feature_lookups(font["GPOS"].table, "kern"):
            done = set()
            for sub in _subtables(lookup):
                if lookup.LookupType not in (2, 9) or not hasattr(sub, "Format"):
                    continue
                cover = set(sub.Coverage.glyphs)
                for left in kerned:
                    if left not in cover:
                        continue
                    for right in kerned:
                        if (left, right) in done:
                            continue
                        value = _pair_value(sub, left, right)
                        if value is None:
                            continue
                        done.add((left, right))
                        if value:
                            key = by_glyph[left] + by_glyph[right]
                            kern[key] = kern.get(key, 0) + value
    os2 = font["OS/2"]
    return {
        "upm": font["head"].unitsPerEm,
        "ascent": os2.sTypoAscender,
        "descent": -os2.sTypoDescender,
        "advance": advance,
        "kern": kern,
        "ligatures": sorted(
            ((text, by_glyph[glyph]) for text, glyph in ligatures), key=lambda x: -len(x[0])
        ),
    }


def _pair_value(sub, left, right):
    """XAdvance for (left, right) in one PairPos subtable, or None when it does not apply."""
    if sub.Format == 1:
        index = sub.Coverage.glyphs.index(left)
        for record in sub.PairSet[index].PairValueRecord:
            if record.SecondGlyph == right:
                return getattr(record.Value1, "XAdvance", 0) or 0
        return None
    first = sub.ClassDef1.classDefs.get(left, 0)
    second = sub.ClassDef2.classDefs.get(right, 0)
    value = sub.Class1Record[first].Class2Record[second].Value1
    return getattr(value, "XAdvance", 0) or 0 if value else 0


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    raw = {family: fetch(path) for family, path in SOURCES.items()}
    for name, family, axes in INSTANCES:
        font = TTFont(io.BytesIO(raw[family]))
        if axes:
            font = instancer.instantiateVariableFont(font, axes, updateFontNames=False)
        options = subset.Options()
        options.layout_features = ["kern", "liga", "calt", "ccmp", "locl", "mark", "mkmk"]
        options.name_IDs = ["*"]
        sub = subset.Subsetter(options)
        sub.populate(unicodes=UNICODES)
        sub.subset(font)
        table = shaping_table(font)
        font.save(OUT / f"{name}.ttf")
        (OUT / f"{name}.json").write_text(json.dumps(table, separators=(",", ":")))
        print(name, (OUT / f"{name}.ttf").stat().st_size, len(table["kern"]), "kern pairs")
    for family, folder in LICENSES.items():
        (OUT / f"{family}-OFL.txt").write_bytes(fetch(f"{folder}/OFL.txt"))


if __name__ == "__main__":
    main()
