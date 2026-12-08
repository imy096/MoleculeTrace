"""
MoleculeTrace v0.5 — source-linked experimental procedure extraction.

This is a deterministic, evidence-first extraction layer. It identifies candidate
procedure sections and extracts rule-based evidence; it does not infer reaction
success, safety, reproducibility, or chemical identity beyond the configured
alias dictionary. Every extracted item retains a source quote and location.
"""
from __future__ import annotations

import hashlib
import re
import unicodedata
from collections import Counter
from typing import Any

ENGINE_VERSION = "0.6.5"
MIN_PROCEDURE_LENGTH = 90
MAX_PROCEDURE_LENGTH = 30000

HEADING_RE = re.compile(
    r"""^\s*
    (?:(?P<section>\d+(?:\.\d+)*[.)]?)\s+)?
    (?P<title>
        general\s+(?:(?:experimental|synthesis)\s+)?procedures?
        |representative\s+(?:experimental\s+)?procedures?
        |typical\s+(?:experimental\s+)?procedures?
        |experimental\s+procedures?
        |experimental
        |synthetic\s+procedures?
        |procedure\s+(?:for|of|a|b|c)\b
        |synthesis\s+of\b
        |preparation\s+of\b
        |gram[\s-]?scale\s+synthesis\b
        |large[\s-]?scale\s+synthesis\b
        |synthesis\s+and\s+characterization\s+of\b
    )
    (?P<rest>.*)$
    """,
    re.IGNORECASE | re.VERBOSE,
)

STOP_HEADING_RE = re.compile(
    r"""^\s*(?:(?:\d+(?:\.\d+)*[.)]?)\s+)?
    (?:conclusions?|references(?:\s+and\s+notes)?|bibliography|acknowledg(?:e)?ments|
    author\s+contributions|conflicts?\s+of\s+interest|supporting\s+information\s+contents|
    table\s+of\s+contents|contents|nmr\s+spectra|mass\s+spectra|ir\s+spectra|
    spectral\s+data|characterization\s+data(?:\s+of\s+(?:the\s+)?products?)?|
    product\s+characterization|compound\s+characterization|
    computational\s+(?:details?|methods?|studies?|analysis)|
    crystallographic\s+(?:data|details|analysis)|
    mechanistic\s+(?:studies?|investigation|analysis)|
    uv\s*/\s*vis(?:ible)?(?:\s+(?:spectroscopic|spectroscopy|absorption))?\s+(?:studies|spectroscopy|analysis)|
    spectroscopic\s+studies|photophysical\s+studies|electrochemical\s+studies|
    (?:single[- ]crystal\s+)?x[- ]ray\s+(?:diffraction|crystallography|analysis))\b""",
    re.IGNORECASE | re.VERBOSE,
)
# A numbered section at the same or a higher hierarchy level ends the current
# procedure even when its title is not in the explicit stop-heading vocabulary.
NUMBERED_SECTION_RE = re.compile(
    r"^\s*(?P<number>\d+(?:\.\d+)*)(?:[.)])?\s+(?P<title>[A-Za-z][^\n]{2,})\s*$"
)

# PDF text extraction can wrap a decimal reagent amount onto a new line. Such
# lines must not be mistaken for numbered section headings (for example,
# "2.50 equiv.) at room temperature..." or "3 mL of solvent...").
NUMERIC_VALUE_CONTINUATION_RE = re.compile(
    r"""^\s*\d+(?:[.,]\d+)?\s*(?:
    equiv(?:alent)?s?|eq\.?|mmol|mol|[μµu]mol|mg|g|kg|mL|ml|[μµu]L|uL|L|
    seconds?|secs?|minutes?|mins?|hours?|hrs?|h|hr|min|s|d|
    °\s*[CFK]|º\s*[CFK]|bar|bars|atm|atmospheres?|kPa|MPa|Pa|psi|mbar|mmHg
    )\b""",
    re.IGNORECASE | re.VERBOSE,
)

# A line break can also leave the final digit of a compound number at the
# beginning of the next line: "compound\n6. The reaction mixture...".
# This is prose continuation, not a new section.
NUMBERED_SENTENCE_CONTINUATION_RE = re.compile(
    r"""^\s*\d+(?:\.\d+)*[.)]?\s+
    (?:(?:the|a|an|this|these|those|it|after|when|while|upon|following|during)
    \s+.{0,120}?
    \b(?:was|were|is|are|has|have|had|can|could|will|would|should)\b)""",
    re.IGNORECASE | re.VERBOSE,
)


TOC_TITLE_RE = re.compile(
    r"^\s*(?:table\s+of\s+contents|contents|supporting\s+information\s+contents)\s*$",
    re.IGNORECASE,
)
TOC_LEADER_RE = re.compile(r"(?:\.{2,}|…{1,}|·{2,}|_{3,})\s*\d{1,4}\s*$")
TOC_TRAILING_PAGE_RE = re.compile(r".{12,}\s{2,}\d{1,3}\s*$")

# Product-specific characterization often follows the general procedure on the
# same page. Keep it, but separate it from the operational procedure text.
CHARACTERIZATION_START_RE = re.compile(
    r"""(?im)(?:^|[.!?]\s+|\n\s*)
    (?P<start>
        the\s+(?:structure|identity)\s+of\s+(?:the\s+)?(?:product|compound)
            \s+(?:was|were)\s+determined\s+by\b
        |the\s+(?:product|compound)\s+(?:was|were)\s+characteri[sz]ed\s+by\b
        |characteri[sz]ation\s+data\s+for\b
        |spectral\s+data\s+for\b
        |the\s+(?:cyclic\s+carbonate|product|compound)\s+\S+.{0,120}?
            (?:known\s+compound|characteri[sz]ation\s+data)
        |[A-Z][^\n]{5,150}\(\s*\d+[a-z]?\s*\)\.\d+\s+
            (?:the\s+ratio|[\d.]+\s*%\s+yield|colorless|colourless|white\s+solid|
             yellow\s+solid|1H\s*NMR|13C\s*NMR)
        |(?:compound|complex)\s+[A-Z]?\d+[A-Za-z]?\s+(?:is|was|were)\s+
            (?:an?\s+)?(?:extremely\s+)?(?:air[- ]sensitive|
            (?:amorphous|crystalline|yellow|white|colorless|colourless|orange|red|brown|beige|
             purple|pale\s+yellow|pale\s+orange|green|blue)\s+
            (?:solid|powder|oil|liquid|crystals?))
    )""",
    re.IGNORECASE | re.MULTILINE | re.VERBOSE,
)

GENERAL_METHODS_START_RE = re.compile(
    r"^\s*(?:(?:\d+(?:\.\d+)*[.)]?)\s+)?General"
    r"(?:\s+(?:experimental\s+)?(?:methods?|details|information))?\b.*$",
    re.IGNORECASE,
)
GENERAL_INFORMATION_HEADING_RE = re.compile(
    r"^\s*(?P<section>\d+(?:\.\d+)*[.)]?)\s+"
    r"General\s+(?:experimental\s+)?(?:information|methods?|details)\b.*$",
    re.IGNORECASE,
)

FIELD_PATTERNS = {
    "temperature_or_heating": re.compile(
        r"(?<![\w])[+\-\u2212\u2013]?\d{1,3}(?:[.,]\d+)?\s*(?:°\s*[CFK]|º\s*[CFK])"
        r"|\b(?:room|ambient)\s+temperature\b|\bice[- ]bath\b"
        r"|\breflux(?:ed|ing)?\b|\bheated\s+to\b",
        re.IGNORECASE,
    ),
    # Whitespace is mandatory before short units, preventing 1H/13C NMR
    # notation and compound identifiers such as 1h or 2c being read as time.
    "duration": re.compile(
        r"(?<![\w])\d+(?:[.,]\d+)?\s+"
        r"(?:seconds?|secs?|minutes?|mins?|hours?|hrs?|days?|h|hr|min|s|d)\b"
        r"(?!\s*[-\u2212\u2013]\s*\d)|\bovernight\b",
        re.IGNORECASE,
    ),
    "light_conditions": re.compile(
        r"\b(?:(?:white|blue|green|red|visible|UV|ultraviolet)\s+)?"
        r"(?:LED(?:\s+(?:tube|lamp|light))?|light[- ]emitting\s+diode|"
        r"light\s+source|irradiat(?:ed|ion))\b"
        r"|(?<![\w])\d+(?:[.,]\d+)?\s*W\b",
        re.IGNORECASE,
    ),
    "yield": re.compile(
        r"\b(?:isolated\s+)?yield(?:ed)?\s*(?:of|:|=)?\s*"
        r"(?:>|≥)?\s*\d+(?:[.,]\d+)?\s*%?"
        r"|\b\d+(?:[.,]\d+)?\s*%\s*(?:isolated\s+)?yield(?:ed)?\b",
        re.IGNORECASE,
    ),
    "quantities": re.compile(
        r"(?<![\w])\d+(?:[.,]\d+)?\s*"
        r"(?:mmol|mol|[μµu]mol|mg|g|kg|mL|ml|[μµu]L|uL|L|"
        r"equiv(?:alent)?s?|eq\.?)\b"
        r"(?!\s*(?:/\s*mol\b|\s+mol\s*[-\u2212]?\s*1\b))",
        re.IGNORECASE,
    ),
    "pressure": re.compile(
        r"(?:(?:pressur(?:e|ed|ized|ised|ization|isation)|"
        r"(?:CO2|carbon\s+dioxide)\s+pressure)\s*(?:to|at|of|=)?\s*)"
        r"\d+(?:[.,]\d+)?\s*(?:bar|bars|atm|atmospheres?|kPa|MPa|Pa|psi|mbar|mmHg)\b"
        r"|(?<![\w])\d+(?:[.,]\d+)?\s*(?:bar|bars|atm|atmospheres?|kPa|MPa|psi|mbar|mmHg)"
        r"\s*(?:CO2|carbon\s+dioxide)?\s+pressure\b"
        r"|\b(?:under\s+)?reduced\s+pressure\b",
        re.IGNORECASE,
    ),
    "atmosphere": re.compile(
        r"\b(?:in\s+air|under\s+(?:an?\s+)?(?:nitrogen|argon|air|inert\s+atmosphere)"
        r"|(?:nitrogen|argon|inert)\s+atmosphere"
        r"|(?:argon|nitrogen|carbon\s+dioxide|CO2)\s+(?:gas\s+)?atmosphere"
        r"|purged\s+with\s+(?:argon|nitrogen|carbon\s+dioxide|CO2)"
        r"|purges?\s+with\s+(?:argon|nitrogen|carbon\s+dioxide|CO2))\b",
        re.IGNORECASE,
    ),
    "gas_handling": re.compile(
        r"\b(?:purged|flushed|rinsed|charged|bubbled|pressurized|pressurised)"
        r"\s+(?:with|under|to)\s+(?:an?\s+)?"
        r"(?:argon(?:\s+gas)?|nitrogen(?:\s+gas)?|N2|carbon\s+dioxide|CO2|"
        r"air|oxygen|O2|hydrogen|H2|vacuum)"
        r"(?:\s+(?:gas|atmosphere))?(?:\s+\w+\s+times?)?"
        r"|\b(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten)\s+purges?\s+with\s+(?:argon|nitrogen|carbon\s+dioxide|CO2)\b"
        r"|\b(?:\d+|one|two|three|four|five|six|seven|eight|nine|ten)\s+vacuum\s*/\s*argon\s+cycles?\b"
        r"|\bvacuum\s*/\s*argon\s+cycles?\b",
        re.IGNORECASE,
    ),
    "solvent_condition": re.compile(
        r"\b(?:solvent[- ]free|neat conditions?|without solvent)\b",
        re.IGNORECASE,
    ),
    # Legacy combined field retained for v0.4 exports and tests.
    "solvent_or_reagent_mentions": re.compile(
        r"\b(?:petroleum\s+ether|petrol\s+ether|ethyl\s+acetate|EtOAc|diethyl\s+ether|Et2O|"
        r"tetrahydrofuran|THF|dichloromethane|DCM|acetonitrile|MeCN|methanol|MeOH|"
        r"ethanol|EtOH|toluene|benzene|n-pentane|pentane|1,4-dioxane|dioxane|cyclohexane|hexane|heptane|acetone|chloroform|water|CDCl3|D2O|CD3OD|DMSO-d6|DMF|DMSO|"
        r"VCHO|HBO2|TBAB|TBPB|TBAI|TEAB|CO2|carbon\s+dioxide|H3BO3|B2O3)\b",
        re.IGNORECASE,
    ),
    "solvent_mentions": re.compile(
        r"\b(?:petroleum\s+ether|petrol\s+ether|ethyl\s+acetate|EtOAc|diethyl\s+ether|Et2O|"
        r"tetrahydrofuran|THF|dichloromethane|DCM|methylene\s+chloride|"
        r"1,2-dichloroethane|DCE|acetonitrile|MeCN|methanol|MeOH|ethanol|EtOH|"
        r"toluene|benzene|n-pentane|pentane|1,4-dioxane|dioxane|cyclohexane|hexane|heptane|acetone|chloroform|water|CDCl3|D2O|CD3OD|DMSO-d6|DMF|DMSO|NMP|"
        r"acetic\s+acid|formic\s+acid)\b",
        re.IGNORECASE,
    ),
    "purification": re.compile(
        r"\b(?:column\s+chromatography|flash\s+chromatography|"
        r"silica(?:\s+gel)?\s+chromatography|recrystalli[sz]ation|crystalli[sz]ation|"
        r"preparative\s+HPLC|HPLC\s+purification|distillation|trituration|"
        r"chromatographic\s+purification|purification\s+by\s+(?:column|silica)|"
        r"purified\s+by|purified\s+using|purified\s+through)\b",
        re.IGNORECASE,
    ),
    "monitoring": re.compile(
        r"\b(?:TLC|thin[- ]layer\s+chromatography|LC[- ]MS\s+monitoring|"
        r"GC[- ]MS\s+monitoring|reaction\s+progress\s+was\s+monitored|"
        r"monitored\s+by\s+(?:HPLC|LC[- ]MS|GC[- ]MS|TLC|NMR)|"
        r"(?:analysis|analysed|analyzed)\s+of\s+(?:an?\s+)?aliquot\b[\s\S]{0,120}?"
        r"\b(?:NMR|HPLC|LC[- ]MS|GC[- ]MS|TLC)\b)",
        re.IGNORECASE,
    ),
    "solvent_preparation": re.compile(
        r"\b(?:solvent\s+purification\s+system|freeze[- ]pump[- ]thaw|"
        r"degassed?|dried\s+over\s+(?:molecular\s+sieves?|sodium|CaH2)|"
        r"distilled\s+(?:under|from|over)|stored\s+over\s+(?:molecular\s+sieves?|sodium))\b",
        re.IGNORECASE,
    ),
    "characterization": re.compile(
        r"\b(?:1H\s*NMR|13C\s*NMR|19F\s*NMR|31P\s*NMR|NMR\s+spectroscopy|"
        r"IR\s+spectroscopy|infrared\s+spectroscopy|MS\s+spectroscopy|"
        r"mass\s+spectrometry|HRMS|high[- ]resolution\s+mass\s+spectrometry|"
        r"elemental\s+analysis|melting\s+point)\b",
        re.IGNORECASE,
    ),
    "equipment": re.compile(
        r"\b(?:(?:\d+(?:[.,]\d+)?\s*(?:mL|ml|L)\s+)?"
        r"(?:high[- ]pressure\s+)?(?:reactor|autoclave|reaction\s+vessel|test\s+tube|"
        r"round[- ]bottom\s+flask|flask|Schlenk\s+tube|vial)|"
        r"oil\s+bath|water\s+bath|ice\s+bath|heating\s+mantle|"
        r"magnetic\s+stirrer)\b",
        re.IGNORECASE,
    ),
    "workup": re.compile(
        r"\b(?:cooled\s+to|release\s+of\s+(?:the\s+)?pressure|"
        r"pressure\s+was\s+released|filtered|concentrated|extracted|"
        r"washed|dried|separated|evaporated|quenched|brine\s+wash)\b",
        re.IGNORECASE,
    ),
}

# A deliberately explicit alias list. Unknown formulas are not guessed or
# converted to names. Expand this dictionary only with verified aliases.
CHEMICAL_ALIASES = {
    # Curated, explicit aliases. This is intentionally not advertised as
    # universal chemical named-entity recognition.
    "4-vinylcyclohexene oxide": "4-vinylcyclohexene oxide",
    "VCHO": "4-vinylcyclohexene oxide",
    "HBO2": "metaboric acid",
    "TBAB": "tetrabutylammonium bromide",
    "TBPB": "tetrabutylphosphonium bromide",
    "TBAI": "tetrabutylammonium iodide",
    "TEAB": "tetraethylammonium bromide",
    "H3BO3": "boric acid",
    "B2O3": "boron trioxide",
    "CO2": "carbon dioxide",
    "carbon dioxide": "carbon dioxide",
    # Verified names and abbreviations present in the current SI benchmark.
    "Sb2Tbb2": "distibine Sb2Tbb2 (source-defined abbreviation)",
    "Bi2Tbb2": "dibismuthine Bi2Tbb2 (source-defined abbreviation)",
    "tosyl azide": "p-toluenesulfonyl azide (tosyl azide)",
    "trimethylsilyl azide": "trimethylsilyl azide",
    "phenyl azide": "phenyl azide",
    "adamantyl azide": "adamantyl azide",
    "GeBr2": "germanium(II) bromide",
    "IMe4": "IMe4 N-heterocyclic carbene (source-defined abbreviation)",
    # Additional common synthetic-chemistry entities and source-defined names.
    "potassium trifluoro(organo)borates": "potassium trifluoro(organo)borates (source-defined reagent class)",
    "potassium trifluoro(organo)borate": "potassium trifluoro(organo)borate (source-defined reagent class)",
    "N-thionylaniline": "N-thionylaniline (source-defined sulfinylamine)",
    "Mes-Acr+": "Mes-Acr+ (source-defined photocatalyst abbreviation)",
    "1,2-dichloroethane": "1,2-dichloroethane",
    "petrol ether": "petroleum ether (source term: petrol ether)",
    "petroleum ether": "petroleum ether",
    "EtOAc": "ethyl acetate",
    "ethyl acetate": "ethyl acetate",
    "DCDMH": "DCDMH (source-defined oxidant abbreviation)",
    "NCS": "N-chlorosuccinimide (NCS)",
}
CHEMICAL_ROLE_HINTS = {
    "potassium trifluoro(organo)borates": "organoborate reagent (source-defined class; role requires review)",
    "potassium trifluoro(organo)borate": "organoborate reagent (source-defined class; role requires review)",
    "n-thionylaniline": "sulfinylamine reactant (source-defined name)",
    "mes-acr+": "photocatalyst (source-defined abbreviation)",
    "1,2-dichloroethane": "solvent (source-defined chemical name)",
    "petrol ether": "chromatography eluent component (contextual)",
    "petroleum ether": "chromatography eluent component (contextual)",
    "etoac": "chromatography eluent component (contextual)",
    "ethyl acetate": "chromatography eluent component (contextual)",
}
def _chemical_alias_pattern(alias: str) -> str:
    # Match line-wrapped multiword names while retaining the exact source span.
    return r"\s+".join(re.escape(part) for part in re.split(r"\s+", alias.strip()) if part)


CHEMICAL_ALIAS_RE = re.compile(
    r"(?<![A-Za-z0-9])(?:"
    + "|".join(
        _chemical_alias_pattern(key)
        for key in sorted(CHEMICAL_ALIASES, key=len, reverse=True)
    )
    + r")(?![A-Za-z0-9])",
    re.IGNORECASE,
)

REACTION_CUE_RE = re.compile(
    r"\b(?:to\s+a\s+solution|a\s+solution\s+of|a\s+mixture\s+of|was\s+added|"
    r"were\s+added|addition\s+of|was\s+stirred|were\s+stirred|stirred\s+for|"
    r"heated|cooled|allowed\s+to\s+warm|filtered|concentrated|extracted|"
    r"washed|dried|purified|the\s+crude\s+(?:product|residue)|afford(?:ed|ing)|"
    r"yielded|was\s+obtained|was\s+isolated|the\s+reaction\s+mixture|"
    r"purged|pressurized|pressurised)\b",
    re.IGNORECASE,
)
NON_PROCEDURE_RE = re.compile(
    r"\b(?:table\s+of\s+contents|references|author\s+information|"
    r"nmr\s+spectra|mass\s+spectra|supporting\s+information)\b",
    re.IGNORECASE,
)


def _clean_text(text: str) -> str:
    return (
        (text or "")
        .replace("\x00", " ")
        .replace("\u00a0", " ")
        .replace("\u00ad", "")
        .replace("\r\n", "\n")
        .replace("\r", "\n")
    )


def _is_toc_page(text: str) -> tuple[bool, dict[str, Any]]:
    lines = [line.strip() for line in _clean_text(text).splitlines() if line.strip()]
    if not lines:
        return False, {"reason": "empty_page", "toc_line_ratio": 0.0}
    title_present = any(TOC_TITLE_RE.match(line) for line in lines[:15])
    leader_count = sum(bool(TOC_LEADER_RE.search(line)) for line in lines)
    trailing_count = sum(bool(TOC_TRAILING_PAGE_RE.match(line)) for line in lines)
    ratio = (leader_count + trailing_count) / max(len(lines), 1)
    is_toc = title_present or (len(lines) >= 5 and leader_count >= 3 and ratio >= 0.12)
    reason = "explicit_contents_heading" if title_present else (
        "repeated_toc_leaders" if is_toc else "not_toc"
    )
    return is_toc, {
        "reason": reason,
        "toc_line_ratio": round(ratio, 3),
        "leader_lines": leader_count,
        "line_count": len(lines),
    }


def _heading_label(line: str) -> str:
    # NFKC normalizes PDF ligatures such as the "ﬂ" in "Conﬂicts".
    match = HEADING_RE.match(unicodedata.normalize("NFKC", line.strip()))
    if not match:
        return line.strip()[:240]
    parts = []
    if match.group("section"):
        parts.append(match.group("section").rstrip(".)"))
    parts.append(match.group("title").strip())
    tail = (match.group("rest") or "").strip()
    # Keep short heading qualifiers ("A", "for compound 2a"), but do not
    # absorb the first sentence of an inline heading/body line.
    if tail and tail[0] not in ".:;–—-" and len(tail) <= 90:
        first_clause = re.split(r"(?<=[.!?])\s+", tail, maxsplit=1)[0].strip()
        if first_clause and not re.match(
            r"^(?:the\s+reaction|the\s+mixture|to\s+a\s+solution|a\s+solution|"
            r"vcho\s*\(|hbo2\s*\(|tbab\s*\()", first_clause, re.IGNORECASE
        ):
            parts.append(first_clause.rstrip(".:;"))
    return " ".join(parts)[:240]


def _line_heading(line: str) -> bool:
    clean = unicodedata.normalize("NFKC", line.strip())
    if not clean or TOC_LEADER_RE.search(clean):
        return False
    if STOP_HEADING_RE.match(clean):
        return False
    # "Experimental Section" is often a parent heading in an SI contents page,
    # not an individual procedure. Only accept the standalone section label.
    if re.match(r"^(?:\d+(?:\.\d+)*[.)]?\s+)?experimental\b", clean, re.I):
        return bool(re.fullmatch(
            r"(?:\d+(?:\.\d+)*[.)]?\s+)?experimental\s*:?",
            clean, re.I
        ))
    return bool(HEADING_RE.match(clean))


def _global_lines(text: str) -> list[tuple[int, str]]:
    result, offset = [], 0
    for line in text.splitlines(keepends=True):
        result.append((offset, line.rstrip("\n")))
        offset += len(line)
    return result


def _find_heading_starts(text: str) -> list[tuple[int, str]]:
    return [
        (offset, _heading_label(line))
        for offset, line in _global_lines(text)
        if _line_heading(line)
    ]


_FRONT_MATTER_MARKERS = (
    re.compile(r"\babstract\b", re.IGNORECASE),
    re.compile(r"\bkeywords?\b", re.IGNORECASE),
    re.compile(r"\b(?:supporting|supplementary)\s+information\b", re.IGNORECASE),
    re.compile(r"\btable\s+of\s+contents\b", re.IGNORECASE),
    re.compile(r"\bdoi\s*[: ]", re.IGNORECASE),
    re.compile(r"\bcorresponding\s+author\b", re.IGNORECASE),
    re.compile(r"\b(?:department|school|faculty|university|institute)\s+of\b", re.IGNORECASE),
    re.compile(r"\b(?:received|accepted|published)\b", re.IGNORECASE),
    re.compile(r"\bintroduction\b", re.IGNORECASE),
    re.compile(r"\bresults\s+and\s+discussion\b", re.IGNORECASE),
)


def _is_front_matter_title_candidate(
    text: str,
    start: int,
    page_ranges: list[tuple],
) -> bool:
    """Reject an unnumbered article/SI title mistaken for a synthesis heading.

    This guard is intentionally limited to title-like headings near the start
    of the first document page. Numbered experimental headings and later
    compound-specific synthesis headings remain eligible.
    """
    if start > 1800:
        return False
    page = _page_for_offset(start, page_ranges)
    first_page = page_ranges[0][2] if page_ranges else None
    if page is None or page != first_page:
        return False

    line = next((line for offset, line in _global_lines(text) if offset == start), "")
    match = HEADING_RE.match(line.strip())
    if not match or match.group("section"):
        return False

    heading_kind = (match.group("title") or "").strip().lower()
    if not heading_kind.startswith(("synthesis of", "preparation of", "synthesis and characterization of")):
        return False

    # Inspect only the opening portion, not the entire article. Several
    # independent front-matter signals are required to avoid suppressing a
    # genuine unnumbered procedure in a short document.
    opening = text[:min(len(text), 6500)]
    marker_count = sum(bool(pattern.search(opening)) for pattern in _FRONT_MATTER_MARKERS)
    immediate_context = text[start + len(line):min(len(text), start + 1600)]
    long_title_without_procedure = (
        len(line.strip()) >= 60 and not REACTION_CUE_RE.search(immediate_context)
    )
    return marker_count >= 2 or long_title_without_procedure


def _segment_for_offset(offset: int, ranges: list[tuple]) -> tuple[Any, str | None]:
    for start, end, page, location in ranges:
        if start <= offset < end:
            return page, location
    if ranges:
        return ranges[-1][2], ranges[-1][3]
    return None, None


def _page_for_offset(offset: int, page_ranges: list[tuple]) -> Any:
    return _segment_for_offset(offset, page_ranges)[0]


def _pages_for_span(start: int, end: int, page_ranges: list[tuple]) -> list[Any]:
    result = []
    for pstart, pend, page, _location in page_ranges:
        if pend > start and pstart < end and page is not None and page not in result:
            result.append(page)
    return result


def _locations_for_span(start: int, end: int, page_ranges: list[tuple]) -> list[str]:
    result = []
    for pstart, pend, _page, location in page_ranges:
        if pend > start and pstart < end and location and location not in result:
            result.append(location)
    return result


def _infer_chemical_role(text: str, start: int, end: int) -> str:
    context = text[max(0, start - 90):min(len(text), end + 90)]
    if re.search(r"\bco[- ]?catalyst\b", context, re.I):
        return "co-catalyst (contextual)"
    if re.search(r"\bcatalyst\b", context, re.I):
        return "catalyst (contextual)"
    if re.search(r"\b(?:substrate|starting material|epoxide|reactant)\b", context, re.I):
        return "substrate/reactant (contextual)"
    if re.search(r"\bsolvent\b", context, re.I):
        return "solvent (contextual)"
    if re.search(r"\b(?:was|were)\s+added\b|\badded\s+to\b", context, re.I):
        return "added component (role not resolved)"
    return "unclassified mention"


def _field_matches(
    text: str,
    page_ranges: list[tuple],
    base_offset: int = 0,
    source_section: str = "procedure",
) -> list[dict]:
    evidence = []
    for field_name, pattern in FIELD_PATTERNS.items():
        for match in pattern.finditer(text):
            # A vessel size is equipment capacity, not a reagent amount.
            if field_name == "quantities" and re.fullmatch(
                r"\s*\d+(?:[.,]\d+)?\s*(?:mL|ml|L)\s*",
                match.group(0),
                re.I,
            ):
                following = text[match.end():match.end() + 35]
                if re.match(
                    r"\s*(?:high[- ]pressure\s+)?(?:reactor|autoclave|flask|vial|reaction\s+vessel)\b",
                    following,
                    re.I,
                ):
                    continue

            absolute = base_offset + match.start()
            page, location = _segment_for_offset(absolute, page_ranges)
            quote, quote_truncated = _source_quote_excerpt(
                text, match.start(), match.end(), before=110, after=180
            )
            resolved_field = field_name
            if field_name == "temperature_or_heating":
                preceding = text[max(0, match.start() - 40):match.start()]
                if re.search(r"\bcooled\s+to\s*$", preceding, re.IGNORECASE):
                    resolved_field = "workup_temperature"
            if field_name == "solvent_mentions" and source_section == "product_characterization":
                resolved_field = "analytical_solvent_mentions"
            item = {
                "field": resolved_field,
                "matched_text": match.group(0),
                "quote": quote,
                "quote_truncated": quote_truncated,
                "start_offset": absolute,
                "end_offset": base_offset + match.end(),
                "source_page": page,
                "source_location": location,
                "source_section": source_section,
            }
            if field_name == "pressure":
                unit_match = re.search(
                    r"(bar|bars|atm|atmospheres?|kPa|MPa|Pa|psi|mbar|mmHg)$",
                    match.group(0),
                    re.I,
                )
                item["unit"] = unit_match.group(1) if unit_match else None
            if field_name == "chemical_mentions":
                item["canonical_name"] = CHEMICAL_ALIASES.get(
                    match.group(0), CHEMICAL_ALIASES.get(match.group(0).upper(), match.group(0))
                )
                item["contextual_role"] = _infer_chemical_role(
                    text, match.start(), match.end()
                )
            evidence.append(item)

    for match in CHEMICAL_ALIAS_RE.finditer(text):
        absolute = base_offset + match.start()
        page, location = _segment_for_offset(absolute, page_ranges)
        quote, quote_truncated = _source_quote_excerpt(
            text, match.start(), match.end(), before=110, after=180
        )
        alias = match.group(0)
        normalized_alias = re.sub(r"\s+", " ", alias).strip().lower()
        canonical = next(
            (v for k, v in CHEMICAL_ALIASES.items() if k.lower() == normalized_alias),
            alias,
        )
        evidence.append({
            "field": "chemical_mentions",
            "matched_text": alias,
            "canonical_name": canonical,
            "contextual_role": (
                CHEMICAL_ROLE_HINTS.get(normalized_alias)
                or _infer_chemical_role(text, match.start(), match.end())
            ),
            "quote": quote,
            "quote_truncated": quote_truncated,
            "start_offset": absolute,
            "end_offset": base_offset + match.end(),
            "source_page": page,
            "source_location": location,
            "source_section": source_section,
        })

    evidence.sort(key=lambda item: (item["start_offset"], item["field"]))
    # Deduplicate same field and same character span.
    deduped, seen = [], set()
    for item in evidence:
        key = (item["field"], item["start_offset"], item["end_offset"])
        if key not in seen:
            seen.add(key)
            deduped.append(item)

    # The legacy combined solvent/reagent field overlaps the newer, more
    # specific solvent and chemical-mention fields. Keep unmatched legacy
    # reagent mentions, but do not emit duplicate evidence for the same span.
    canonical_spans = {
        (item["start_offset"], item["end_offset"])
        for item in deduped
        if item["field"] in {"solvent_mentions", "chemical_mentions"}
    }
    deduped = [
        item for item in deduped
        if not (
            item["field"] == "solvent_or_reagent_mentions"
            and (item["start_offset"], item["end_offset"]) in canonical_spans
        )
    ]

    equipment_items = [item for item in deduped if item["field"] == "equipment"]
    specific_equipment = [
        item for item in equipment_items
        if len(item["matched_text"].split()) > 1
    ]
    if specific_equipment:
        specific_terms = [item["matched_text"].lower() for item in specific_equipment]
        deduped = [
            item for item in deduped
            if item["field"] != "equipment"
            or len(item["matched_text"].split()) > 1
            or not any(item["matched_text"].lower() in term for term in specific_terms)
        ]
    else:
        unique_equipment, kept = set(), []
        for item in deduped:
            if item["field"] == "equipment":
                key = item["matched_text"].lower()
                if key in unique_equipment:
                    continue
                unique_equipment.add(key)
            kept.append(item)
        deduped = kept
    return deduped


def _field_status(evidence: list[dict]) -> list[dict]:
    labels = {
        "temperature_or_heating": "Temperature / heating condition",
        "workup_temperature": "Work-up temperature",
        "duration": "Duration mentions",
        "light_conditions": "Light / irradiation conditions",
        "yield": "Reported yield",
        "quantities": "Chemical quantities",
        "pressure": "Pressure",
        "atmosphere": "Atmosphere",
        "gas_handling": "Gas handling / purging",
        "chemical_mentions": "Recognized chemical mentions",
        "solvent_condition": "Solvent condition",
        "solvent_mentions": "Solvent mentions",
        "analytical_solvent_mentions": "Analytical solvent mentions",
        "solvent_or_reagent_mentions": "Legacy solvent / reagent mentions",
        "purification": "Purification",
        "monitoring": "Reaction monitoring",
        "solvent_preparation": "Solvent preparation / drying",
        "characterization": "Analytical characterization",
        "equipment": "Equipment",
        "workup": "Work-up operations",
    }
    counts = Counter(item["field"] for item in evidence)
    # Backward-compatible status alias. Evidence uses canonical fields to
    # avoid duplicate solvent/reagent rows, but older consumers may still
    # inspect this legacy aggregate field.
    if not counts["solvent_or_reagent_mentions"]:
        counts["solvent_or_reagent_mentions"] = (
            counts["solvent_mentions"] + counts["chemical_mentions"]
        )
    return [
        {
            "field": field,
            "label": label,
            "status": "detected" if counts[field] else "not_detected",
            "evidence_count": counts[field],
        }
        for field, label in labels.items()
    ]


def _procedure_quality(text: str, evidence: list[dict]):
    cues = len(REACTION_CUE_RE.findall(text))
    fields = len({item["field"] for item in evidence})
    reasons, score = [], 0
    if len(text.strip()) >= 250:
        score += 20
        reasons.append("substantial_text")
    elif len(text.strip()) >= MIN_PROCEDURE_LENGTH:
        score += 10
        reasons.append("minimum_text_length")
    score += min(cues, 5) * 9
    if cues:
        reasons.append(f"{cues}_reaction_language_cues")
    score += min(fields, 7) * 6
    if fields:
        reasons.append(f"{fields}_experimental_field_types")
    if re.search(r"\b(?:product|compound)\s+[A-Z]?\d+[A-Za-z]?\b", text, re.I):
        score += 5
        reasons.append("compound_identifier")
    return min(score, 100), reasons, cues


def _split_characterization(block: str) -> tuple[str, str, int | None]:
    match = CHARACTERIZATION_START_RE.search(block)
    if not match:
        return block.strip(), "", None
    split_at = match.start("start")
    return block[:split_at].rstrip(), block[split_at:].strip(), split_at


def _source_for_offset(offset: int, page_ranges: list[tuple]) -> dict[str, Any]:
    page, location = _segment_for_offset(offset, page_ranges)
    return {"source_page": page, "source_location": location}


def _source_quote_excerpt(
    text: str,
    start: int,
    end: int,
    *,
    before: int = 110,
    after: int = 180,
    max_chars: int = 420,
) -> tuple[str, bool]:
    """Return a useful source excerpt without cutting ordinary short sentences.

    The previous implementation used fixed 25–70 character windows, which often
    ended in the middle of a word or sentence. This helper first tries to retain
    nearby sentence boundaries, then applies a clearly marked length cap for very
    long passages. The returned text is still source-derived; whitespace is only
    normalized for display.
    """
    start = max(0, min(len(text), int(start)))
    end = max(start, min(len(text), int(end)))
    left = max(0, start - max(0, before))
    right = min(len(text), end + max(0, after))

    prefix = text[left:start]
    prior_boundaries = list(re.finditer(r"[.!?][\"')\]]*\s+(?=[A-Z0-9(])", prefix))
    if prior_boundaries:
        left += prior_boundaries[-1].end()
    elif left > 0 and left < start and not text[left - 1].isspace():
        next_space = text.find(" ", left, min(start, left + 28))
        if next_space >= 0:
            left = next_space + 1

    suffix = text[end:right]
    next_boundary = re.search(r"[.!?][\"')\]]*(?=\s+[A-Z0-9(]|$)", suffix)
    if next_boundary:
        right = end + next_boundary.end()
    elif right < len(text) and right > end:
        previous_space = text.rfind(" ", end, right)
        if previous_space > end:
            right = previous_space

    raw = text[left:right]
    excerpt = re.sub(r"\s+", " ", raw).strip()
    truncated = False
    if len(excerpt) > max_chars:
        span = max(0, end - start)
        available = max(0, max_chars - span)
        left_budget = min(max(0, before), available // 2)
        right_budget = max(0, available - left_budget)
        clipped_left = max(0, start - left_budget)
        clipped_right = min(len(text), end + right_budget)
        excerpt = re.sub(r"\s+", " ", text[clipped_left:clipped_right]).strip()
        if clipped_left > 0:
            excerpt = "…" + excerpt
        if clipped_right < len(text):
            excerpt += "…"
        truncated = True
    return excerpt, truncated


def _structured_experiment(text: str, page_ranges: list[tuple], base_offset: int = 0) -> dict[str, Any]:
    """Build conservative, source-linked relationships from explicit local syntax.

    This layer does not infer missing amounts or chemical identities. A quantity is
    associated with a named entity only when it appears in an immediately following
    parenthetical group before the next recognized entity.
    """
    entities = list(CHEMICAL_ALIAS_RE.finditer(text))
    reagents: list[dict[str, Any]] = []
    linked_quantity_spans: set[tuple[int, int]] = set()
    quantity_re = FIELD_PATTERNS["quantities"]

    for index, match in enumerate(entities):
        next_start = entities[index + 1].start() if index + 1 < len(entities) else min(len(text), match.end() + 140)
        tail_end = min(next_start, match.end() + 140)
        tail = text[match.end():tail_end]
        # A compound label such as "borate 1 (0.2 mmol, 1 equiv.)" is allowed.
        paren = re.match(r"\s*(?:\d+[A-Za-z]?\s*)?\(([^)]{1,120})\)", tail)
        quantities = []
        if paren:
            group_start = match.end() + paren.start(1)
            group_text = paren.group(1)
            for qmatch in quantity_re.finditer(group_text):
                raw = qmatch.group(0).strip()
                parsed = re.match(r"(?P<value>\d+(?:[.,]\d+)?)\s*(?P<unit>mmol|mol|[μµu]mol|mg|g|kg|mL|ml|[μµu]L|uL|L|equiv(?:alent)?s?|eq\.?)\b", raw, re.I)
                if not parsed:
                    continue
                unit = parsed.group("unit")
                kind = "equivalents" if unit.lower().startswith(("equiv", "eq")) else (
                    "volume" if unit.lower() in {"ml", "ml", "l", "ul", "μl", "µl"} else "amount_or_mass"
                )
                qstart = group_start + qmatch.start()
                qend = group_start + qmatch.end()
                linked_quantity_spans.add((qstart, qend))
                quantities.append({
                    "value": parsed.group("value").replace(",", "."),
                    "unit": unit,
                    "kind": kind,
                    "source_quote": group_text,
                    **_source_for_offset(base_offset + qstart, page_ranges),
                })
        alias = re.sub(r"\s+", " ", match.group(0)).strip()
        normalized = alias.lower()
        canonical = next((v for k, v in CHEMICAL_ALIASES.items() if k.lower() == normalized), alias)
        role = CHEMICAL_ROLE_HINTS.get(normalized) or _infer_chemical_role(text, match.start(), match.end())
        component_quote, component_quote_truncated = _source_quote_excerpt(
            text, match.start(), match.end(), before=110, after=190
        )
        reagents.append({
            "mention": alias,
            "canonical_name": canonical,
            "contextual_role": role,
            "quantities": quantities,
            "association_method": "immediate_parenthetical_before_next_recognized_chemical" if quantities else "no_unambiguous_adjacent_quantity",
            "evidence_quote": component_quote,
            "evidence_quote_truncated": component_quote_truncated,
            **_source_for_offset(base_offset + match.start(), page_ranges),
        })

    light = None
    light_match = re.search(
        r"\b(?P<verb>irradiat\w*)\b.{0,100}?\b(?P<power>\d+(?:[.,]\d+)?)\s*W\s+(?P<source>(?:(?:white|blue|green|red|visible|UV|ultraviolet)\s+)?LED(?:\s+(?:tube|lamp|light))?)\b",
        text, re.I | re.S,
    )
    if light_match:
        light_quote, light_quote_truncated = _source_quote_excerpt(
            text, light_match.start(), light_match.end(), before=100, after=190
        )
        light = {
            "operation": light_match.group("verb"),
            "power_w": light_match.group("power").replace(",", "."),
            "source": re.sub(r"\s+", " ", light_match.group("source")),
            "source_quote": light_quote,
            "source_quote_truncated": light_quote_truncated,
            **_source_for_offset(base_offset + light_match.start(), page_ranges),
        }

    purification = []
    for match in re.finditer(
        r"\b(?P<method>(?:column|flash)\s+chromatography)\s*\((?P<eluent>[^)]{1,180})\)",
        text, re.I,
    ):
        eluent = re.sub(r"\s+", " ", match.group("eluent")).strip()
        ratio_match = re.search(r"=\s*(\d+(?:[.,]\d+)?)\s*:\s*(\d+(?:[.,]\d+)?)", eluent)
        mixture = eluent.split("=")[0].strip() if "=" in eluent else eluent
        components = [re.sub(r"\s+", " ", x).strip() for x in re.split(r"\s*/\s*", mixture) if x.strip()]
        purification_quote, purification_quote_truncated = _source_quote_excerpt(
            text, match.start(), match.end(), before=120, after=160
        )
        purification.append({
            "method": match.group("method"),
            "eluent_text": eluent,
            "eluent_components": components,
            "ratio": [ratio_match.group(1), ratio_match.group(2)] if ratio_match else None,
            "ratio_basis": "source-reported order; no normalization applied" if ratio_match else None,
            "source_quote": purification_quote,
            "source_quote_truncated": purification_quote_truncated,
            **_source_for_offset(base_offset + match.start(), page_ranges),
        })

    sequence_patterns = [
        ("initial_atmosphere", re.compile(r"\bin\s+(air|argon|nitrogen|an inert atmosphere)\b", re.I)),
        ("vessel_sealed", re.compile(r"\b(?:the\s+)?(?:tube|vessel|flask|reactor)\s+was\s+sealed\b", re.I)),
        ("gas_exchange", re.compile(r"\b(?:three|four|five|two|one|\d+)\s+vacuum\s*/\s*(?:argon|nitrogen)\s+cycles?\b|\bvacuum\s*/\s*(?:argon|nitrogen)\s+cycles?\b", re.I)),
    ]
    sequence = []
    for event_type, pattern in sequence_patterns:
        for match in pattern.finditer(text):
            event_quote, event_quote_truncated = _source_quote_excerpt(
                text, match.start(), match.end(), before=380, after=180
            )
            sequence.append({
                "event": event_type,
                "matched_text": re.sub(r"\s+", " ", match.group(0)).strip(),
                "source_quote": event_quote,
                "source_quote_truncated": event_quote_truncated,
                "_local_offset": match.start(),
                **_source_for_offset(base_offset + match.start(), page_ranges),
            })
    sequence.sort(key=lambda item: item["_local_offset"])
    for item in sequence:
        item.pop("_local_offset", None)

    workup = []
    for pattern in (
        re.compile(r"\b(?:reaction\s+mixture|mixture|residue)\s+(?:was\s+)?concentrated\s+under\s+vacuum\b", re.I),
    ):
        for match in pattern.finditer(text):
            workup_quote, workup_quote_truncated = _source_quote_excerpt(
                text, match.start(), match.end(), before=130, after=220
            )
            workup.append({
                "operation": re.sub(r"\s+", " ", match.group(0)).strip(),
                "source_quote": workup_quote,
                "source_quote_truncated": workup_quote_truncated,
                **_source_for_offset(base_offset + match.start(), page_ranges),
            })

    unlinked = []
    for match in quantity_re.finditer(text):
        if (match.start(), match.end()) in linked_quantity_spans:
            continue
        quantity_quote, quantity_quote_truncated = _source_quote_excerpt(
            text, match.start(), match.end(), before=110, after=160
        )
        unlinked.append({
            "matched_text": match.group(0),
            "source_quote": quantity_quote,
            "source_quote_truncated": quantity_quote_truncated,
            **_source_for_offset(base_offset + match.start(), page_ranges),
        })

    return {
        "schema_version": "1.0",
        "status": "candidate_structuring_requires_human_review",
        "reagents_and_components": reagents,
        "unlinked_quantities": unlinked,
        "light_conditions": light,
        "reaction_sequence": sequence,
        "purification": purification,
        "workup_operations": workup,
        "interpretation_rules": [
            "Only immediate parenthetical quantities are linked to a chemical mention.",
            "Unlinked quantities remain visible and are not assigned by guesswork.",
            "Atmosphere and gas-handling events are shown in source order; no final atmosphere is inferred.",
            "Chemical roles are contextual hints, not verified identities.",
        ],
    }


def _make_record(
    heading: str,
    text: str,
    characterization_text: str,
    method: str,
    source_pages: list[Any],
    source_locations: list[str],
    page_ranges: list[tuple],
    index: int,
    base_offset: int = 0,
    characterization_offset: int | None = None,
) -> dict:
    clean = text.strip()
    truncated = len(clean) > MAX_PROCEDURE_LENGTH
    stored = clean[:MAX_PROCEDURE_LENGTH]
    characterization_stored = characterization_text[:MAX_PROCEDURE_LENGTH]
    evidence = _field_matches(stored, page_ranges, base_offset, "procedure")
    if characterization_stored and characterization_offset is not None:
        evidence.extend(
            _field_matches(
                characterization_stored,
                page_ranges,
                base_offset + characterization_offset,
                "product_characterization",
            )
        )
    evidence.sort(key=lambda item: (item["start_offset"], item["field"]))

    # Product-characterization text can mention storage/stability temperatures,
    # exposure durations and analytical quantities. Keep those source-linked
    # findings, but do not count them as operational reaction conditions.
    procedure_only_fields = {
        "temperature_or_heating", "workup_temperature", "duration", "light_conditions", "quantities",
        "pressure", "atmosphere", "gas_handling", "solvent_condition",
        "solvent_mentions", "purification", "monitoring", "solvent_preparation", "equipment", "workup",
    }
    status_evidence = [
        item for item in evidence
        if item.get("source_section") == "procedure"
        or item["field"] not in procedure_only_fields
    ]
    status = _field_status(status_evidence)
    characterization_status = _field_status([
        item for item in evidence
        if item.get("source_section") == "product_characterization"
    ])
    score, reasons, cues = _procedure_quality(stored, evidence)
    first_page = source_pages[0] if source_pages else None
    digest = hashlib.sha1(
        f"{first_page}|{index}|{heading}|{stored[:500]}".encode("utf-8", errors="replace")
    ).hexdigest()[:10].upper()

    chemical_entities = []
    entity_seen = set()
    for item in evidence:
        if item["field"] != "chemical_mentions":
            continue
        key = (item.get("canonical_name", item["matched_text"]).lower(), item["matched_text"].lower())
        if key in entity_seen:
            continue
        entity_seen.add(key)
        chemical_entities.append({
            "mention": re.sub(r"\s+", " ", item["matched_text"]).strip(),
            "canonical_name": item.get("canonical_name", item["matched_text"]),
            "contextual_role": item.get("contextual_role", "unclassified mention"),
            "source_page": item.get("source_page"),
            "source_location": item.get("source_location"),
            "source_section": item.get("source_section"),
            "evidence_quote": item["quote"],
        })

    return {
        "procedure_id": f"PROC-{digest}",
        "source_page": first_page,
        "source_pages": source_pages,
        "source_locations": source_locations,
        "source_start_offset": base_offset,
        "source_end_offset": base_offset + len(stored) + (
            len(characterization_stored) if characterization_stored else 0
        ),
        "heading": heading[:240] if heading else "Unlabelled candidate procedure",
        "detection_method": method,
        "procedure_text": stored,
        "characterization_text": characterization_stored,
        "truncated": truncated,
        "field_status": status,
        "characterization_field_status": characterization_status,
        "evidence": evidence,
        "chemical_entities": chemical_entities,
        "structured_experiment": _structured_experiment(stored, page_ranges, base_offset),
        "candidate_signal_score": score,
        "score_semantics": (
            "Heuristic candidate-ranking signal only; not a probability, "
            "scientific accuracy score, or reproducibility assessment."
        ),
        # Retained for compatibility with older exports; explicitly not accuracy.
        "quality_score": score,
        "quality_score_semantics": "Legacy alias of candidate_signal_score; not accuracy.",
        "quality_reasons": reasons,
        "reaction_language_cue_count": cues,
        "review_status": "pending_human_review",
        "warnings": ["procedure_text_truncated_for_display"] if truncated else [],
    }


def _collect_pages(page_segments: list[dict]):
    chunks, ranges, included, toc_pages, locations = [], [], [], [], []
    cursor = 0
    for index, segment in enumerate(page_segments, start=1):
        if not isinstance(segment, dict):
            continue
        page = segment.get("page")
        text = _clean_text(segment.get("text") or "")
        if not text.strip():
            continue
        is_toc, info = _is_toc_page(text)
        if is_toc:
            toc_pages.append({"page": page, **info})
            continue
        if chunks:
            chunks.append("\n\n")
            cursor += 2
        start = cursor
        chunks.append(text)
        cursor += len(text)
        location = segment.get("location") or (
            f"PDF page {page}" if page is not None else f"Document segment {index}"
        )
        ranges.append((start, cursor, page, location))
        if page is not None and page not in included:
            included.append(page)
        if location not in locations:
            locations.append(location)
    return "".join(chunks), ranges, included, toc_pages, locations


def _section_parts(value: str | None) -> tuple[int, ...] | None:
    if not value:
        return None
    clean = value.strip().rstrip(".)")
    if not re.fullmatch(r"\d+(?:\.\d+)*", clean):
        return None
    try:
        return tuple(int(part) for part in clean.split("."))
    except ValueError:
        return None


def _truncate_at_stop_heading(
    text: str,
    current_section: str | None = None,
) -> str:
    current_parts = _section_parts(current_section)
    for offset, line in _global_lines(text):
        if not offset:
            continue
        clean = unicodedata.normalize("NFKC", line.strip())
        if STOP_HEADING_RE.match(clean):
            return text[:offset].rstrip()

        next_heading = NUMBERED_SECTION_RE.match(clean)
        if current_parts and next_heading:
            # Ignore decimal quantities and durations that happen to begin a
            # wrapped PDF line, as well as prose whose leading digit belongs to
            # a compound identifier split across lines.
            if (
                NUMERIC_VALUE_CONTINUATION_RE.match(clean)
                or NUMBERED_SENTENCE_CONTINUATION_RE.match(clean)
            ):
                continue
            next_parts = _section_parts(next_heading.group("number"))
            if (
                next_parts
                and len(next_parts) <= len(current_parts)
                and next_parts != current_parts
            ):
                return text[:offset].rstrip()
    return text


def _extract_heading_candidates(text: str, page_ranges):
    headings = _find_heading_starts(text)
    candidates = []
    source_lines = dict(_global_lines(text))
    for idx, (start, heading) in enumerate(headings):
        if _is_front_matter_title_candidate(text, start, page_ranges):
            continue
        end = headings[idx + 1][0] if idx + 1 < len(headings) else len(text)
        heading_line = source_lines.get(start, "")
        section_match = NUMBERED_SECTION_RE.match(heading_line.strip())
        current_section = section_match.group("number") if section_match else None
        block = _truncate_at_stop_heading(text[start:end], current_section)
        if len(block.strip()) < MIN_PROCEDURE_LENGTH:
            continue
        procedure_text, characterization_text, char_relative_offset = _split_characterization(block)
        if len(procedure_text.strip()) < MIN_PROCEDURE_LENGTH:
            continue
        evidence = _field_matches(procedure_text, page_ranges, start, "procedure")
        if characterization_text and char_relative_offset is not None:
            evidence.extend(
                _field_matches(
                    characterization_text,
                    page_ranges,
                    start + char_relative_offset,
                    "product_characterization",
                )
            )
        score, reasons, cues = _procedure_quality(procedure_text, evidence)
        distinct_fields = len({item["field"] for item in evidence})
        if not (cues >= 2 or (cues >= 1 and distinct_fields >= 1) or distinct_fields >= 3):
            continue
        span_end = start + len(block)
        record = _make_record(
            heading,
            procedure_text,
            characterization_text,
            "heading_contextual",
            _pages_for_span(start, span_end, page_ranges),
            _locations_for_span(start, span_end, page_ranges),
            page_ranges,
            idx,
            base_offset=start,
            characterization_offset=char_relative_offset,
        )
        record["candidate_signal_score"], record["quality_score"] = score, score
        record["quality_reasons"] = reasons
        record["reaction_language_cue_count"] = cues
        candidates.append(record)
    return candidates


def _extract_fallback_candidates(text: str, page_ranges):
    candidates, search_cursor = [], 0
    paragraphs = re.split(r"\n\s*\n", text)
    for idx, paragraph in enumerate(paragraphs):
        clean = paragraph.strip()
        if len(clean) < MIN_PROCEDURE_LENGTH or NON_PROCEDURE_RE.search(clean[:250]):
            search_cursor += len(paragraph) + 2
            continue
        start = text.find(paragraph, search_cursor)
        if start < 0:
            start = search_cursor
        end = start + len(paragraph)
        search_cursor = end + 1
        procedure_text, characterization_text, char_relative_offset = _split_characterization(clean)
        evidence = _field_matches(procedure_text, page_ranges, start, "procedure")
        if characterization_text and char_relative_offset is not None:
            evidence.extend(
                _field_matches(
                    characterization_text,
                    page_ranges,
                    start + char_relative_offset,
                    "product_characterization",
                )
            )
        score, reasons, cues = _procedure_quality(procedure_text, evidence)
        fields = len({item["field"] for item in evidence})
        if cues >= 3 and fields >= 2:
            record = _make_record(
                "Unlabelled candidate procedure",
                procedure_text,
                characterization_text,
                "contextual_paragraph_fallback",
                _pages_for_span(start, end, page_ranges),
                _locations_for_span(start, end, page_ranges),
                page_ranges,
                idx,
                base_offset=start,
                characterization_offset=char_relative_offset,
            )
            record["candidate_signal_score"], record["quality_score"] = score, score
            record["quality_reasons"] = reasons
            record["reaction_language_cue_count"] = cues
            candidates.append(record)
    return candidates



def _related_general_methods_context(
    text: str,
    page_ranges: list[tuple],
    candidate_start: int,
    candidate_page: Any,
) -> list[dict]:
    """Collect clearly labelled document-level general-method context.

    General information commonly appears on a preceding page (e.g. glovebox
    atmosphere, solvent drying and purification conventions). It is useful
    context, but must never be silently merged into procedure-specific fields.
    Every returned item therefore retains its original page and an explicit
    ``document_general_methods`` scope.
    """
    lines = _global_lines(text)
    headings = []
    for offset, line in lines:
        if offset >= candidate_start:
            break
        if GENERAL_INFORMATION_HEADING_RE.match(line.strip()):
            headings.append((offset, line.strip(), "document_general_methods"))
        elif GENERAL_METHODS_START_RE.match(line.strip()):
            headings.append((offset, line.strip(), "general_methods_context"))

    if not headings:
        return []

    # Prefer the nearest explicitly labelled general-information/methods block.
    context_start, heading_text, scope = headings[-1]
    heading_match = NUMBERED_SECTION_RE.match(heading_text)
    section_tuple = _section_parts(heading_match.group("number")) if heading_match else None
    context_end = candidate_start

    # A numbered section at the same or higher hierarchy ends the context.
    for offset, line in lines:
        if offset <= context_start or offset >= candidate_start:
            continue
        match = NUMBERED_SECTION_RE.match(line.strip())
        if not match:
            continue
        next_tuple = _section_parts(match.group("number"))
        if section_tuple is None or (next_tuple is not None and len(next_tuple) <= len(section_tuple)):
            context_end = offset
            break

    context = text[context_start:context_end].strip()
    if not context or len(context) > 16000:
        return []

    evidence = _field_matches(context, page_ranges, context_start, scope)
    allowed = {
        "temperature_or_heating", "duration", "light_conditions", "pressure", "atmosphere",
        "gas_handling", "solvent_condition", "solvent_mentions",
        "solvent_or_reagent_mentions", "purification", "equipment",
        "workup", "monitoring", "solvent_preparation", "chemical_mentions",
    }
    results = []
    for item in evidence:
        if item["field"] not in allowed:
            continue
        item["context_scope"] = "document_general_methods"
        item["attribution_warning"] = (
            "Document-level general-method context; not confirmed as a condition "
            "used in this individual procedure."
        )
        results.append(item)
    return results

def extract_procedures(page_segments: list[dict]) -> list[dict]:
    """Extract candidate procedures from source segments with page/location metadata."""
    if not isinstance(page_segments, list):
        raise TypeError("page_segments must be a list of dictionaries")
    text, page_ranges, included_pages, toc_pages, locations = _collect_pages(page_segments)
    if not text.strip():
        return []
    candidates = _extract_heading_candidates(text, page_ranges)
    if not candidates:
        candidates = _extract_fallback_candidates(text, page_ranges)

    for item in candidates:
        item["document_pages_considered"] = included_pages
        item["document_locations_considered"] = locations
        item["excluded_toc_pages"] = toc_pages
        item["extraction_engine_version"] = ENGINE_VERSION
        item["related_document_context"] = _related_general_methods_context(
            text,
            page_ranges,
            item.get("source_start_offset", 0),
            item.get("source_page"),
        )

    deduped, seen = [], set()
    for item in candidates:
        fingerprint = re.sub(r"\W+", "", item["procedure_text"].lower())[:500]
        if fingerprint in seen:
            continue
        seen.add(fingerprint)
        deduped.append(item)
    return deduped
