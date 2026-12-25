"""Loads and cleans reports that a visitor adds."""
import io
import re

import pandas as pd

TEXT_COLUMNS = ("report_text", "report", "text")
MAX_LETTERS = 4000


def no_spaces(text):
    return "".join(text.split())


def read_csv(data):
    """Returns one text per row. Needs a report_text column, or findings and impression."""
    for encoding in ("utf-8-sig", "latin-1"):
        try:
            table = pd.read_csv(io.BytesIO(data), dtype=str, keep_default_na=False, encoding=encoding)
            break
        except UnicodeDecodeError:
            continue
        except (pd.errors.ParserError, pd.errors.EmptyDataError):
            raise ValueError("This file could not be read as a CSV.") from None
    table.columns = [str(c).strip().lower() for c in table.columns]
    for name in TEXT_COLUMNS:
        if name in table.columns:
            return table[name].tolist()
    parts = [c for c in ("findings", "impression") if c in table.columns]
    if parts:
        return table[parts].agg(" ".join, axis=1).tolist()
    raise ValueError("The CSV needs a column called report_text, or columns called findings and impression. "
                     f"This file has: {', '.join(table.columns[:10])}.")


def clean(texts):
    """Removes extra spaces, empty reports and repeats. Stops if any words were changed."""
    kept, seen, empty, repeated = [], set(), 0, 0
    for original in texts:
        text = re.sub(r"\s+", " ", original).strip()
        if no_spaces(text) != no_spaces(original):
            raise ValueError("Cleaning changed the words in a report.")
        if not text:
            empty += 1
        elif text.lower() in seen:
            repeated += 1
        else:
            seen.add(text.lower())
            kept.append(text)
    too_long = [t for t in kept if len(t) > MAX_LETTERS]
    kept = [t for t in kept if len(t) <= MAX_LETTERS]
    return kept, {"loaded": len(texts), "empty": empty, "repeated": repeated, "too long": len(too_long), "ready": len(kept)}
