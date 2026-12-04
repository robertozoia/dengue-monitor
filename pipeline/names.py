"""Name normalisation for joining sources that only give place names."""
from __future__ import annotations

import re
import unicodedata

# Known spelling differences between HDX/INEI names and CDC Sala names.
# Keys and values are already normalised (see `norm`).
ALIASES: dict[str, str] = {
    "AYAUCA": "ALLAUCA",  # Yauyos, ubigeo 151003: CDC Sala spelling vs INEI/HDX
}


def norm(name: str) -> str:
    """Uppercase, strip accents (keeping Ñ distinct is unnecessary for matching),
    collapse punctuation/whitespace. 'Breña' -> 'BRENA', 'Magdalena del Mar' -> 'MAGDALENA DEL MAR'."""
    s = unicodedata.normalize("NFKD", name or "")
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = re.sub(r"[^A-Za-z0-9]+", " ", s).strip().upper()
    s = re.sub(r"\s+", " ", s)
    return ALIASES.get(s, s)
