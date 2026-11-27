"""Read selected columns from a large R data frame without loading all of it.

The raw dataset is one R data frame (560,486 rows x 972 columns) saved as a
gzip-compressed .rdata file. Loading the whole frame takes several GB of RAM,
but this project only needs a few dozen columns.

R stores a data frame column by column, so we can decompress the file as a
stream, keep the columns we want, and discard the rest as they pass by. Peak
memory stays close to the size of the columns we keep.

Only the plain vector types found in this file are supported, and the file is
parsed as data: nothing in it is ever evaluated.
"""

from __future__ import annotations

import gzip
import struct
from dataclasses import dataclass, field
from typing import Iterator

import numpy as np
import pandas as pd

# R's internal type codes (see "Serialization Formats" in R Internals).
NILVALUE = 254
SYMSXP = 1
LISTSXP = 2
REFSXP = 255
CHARSXP = 9
LGLSXP = 10
INTSXP = 13
REALSXP = 14
STRSXP = 16
VECSXP = 19

NA_INT = -2147483648
_RTYPE_NAMES = {LGLSXP: "logical", INTSXP: "integer", REALSXP: "double", STRSXP: "string"}


@dataclass
class RawColumn:
    """One column as stored in the file, before conversion to pandas."""

    index: int
    rtype: str
    values: np.ndarray | None  # None when the column was skipped
    attrs: dict = field(default_factory=dict)

    @property
    def levels(self) -> list[str] | None:
        return self.attrs.get("levels")

    @property
    def rclass(self) -> str:
        rclass = self.attrs.get("class")
        return rclass[0] if rclass else self.rtype


class _Reader:
    """Minimal parser for R's XDR serialization format."""

    def __init__(self, stream):
        self.stream = stream
        self.symbols: list[str] = []

    def _read(self, n: int) -> bytes:
        data = self.stream.read(n)
        if len(data) != n:
            raise EOFError(f"Expected {n} bytes, got {len(data)}")
        return data

    def _skip(self, n: int) -> None:
        chunk = 1 << 20
        while n > 0:
            n -= len(self._read(min(n, chunk)))

    def int(self) -> int:
        return struct.unpack(">i", self._read(4))[0]

    def flags(self) -> tuple[int, bool, bool, bool, int]:
        raw = self.int()
        return raw & 0xFF, bool(raw & (1 << 8)), bool(raw & (1 << 9)), bool(raw & (1 << 10)), raw

    def header(self) -> None:
        if self._read(5) != b"RDX2\n" or self._read(2) != b"X\n":
            raise ValueError("Expected an RDX2 file in XDR format")
        self._skip(12)  # format version, writer version, minimum reader version

    def charsxp(self) -> str | None:
        rtype, *_ = self.flags()
        if rtype != CHARSXP:
            raise ValueError(f"Expected a string element, got type {rtype}")
        length = self.int()
        return None if length == -1 else self._read(length).decode("utf-8", "replace")

    def symbol(self) -> str:
        rtype, _, _, _, raw = self.flags()
        if rtype == SYMSXP:
            name = self.charsxp()
            self.symbols.append(name)
            return name
        if rtype == REFSXP:
            ref = raw >> 8 or self.int()
            return self.symbols[ref - 1]
        raise ValueError(f"Expected a symbol, got type {rtype}")

    def attributes(self) -> dict:
        """Read a pairlist of attributes, for example a factor's levels."""
        attrs: dict = {}
        while True:
            rtype, _, has_attr, has_tag, _ = self.flags()
            if rtype == NILVALUE:
                return attrs
            if rtype != LISTSXP:
                raise ValueError(f"Expected a pairlist, got type {rtype}")
            if has_attr:
                self.attributes()
            tag = self.symbol() if has_tag else None
            attrs[tag] = self.value()

    def value(self):
        """Read a small value in full (used for attributes)."""
        rtype, _, has_attr, _, _ = self.flags()
        if rtype == NILVALUE:
            return None
        length = self.int() if rtype in (LGLSXP, INTSXP, REALSXP, STRSXP) else None
        if rtype == STRSXP:
            result = [self.charsxp() for _ in range(length)]
        elif rtype in (LGLSXP, INTSXP):
            result = np.frombuffer(self._read(4 * length), dtype=">i4").astype("int32")
        elif rtype == REALSXP:
            result = np.frombuffer(self._read(8 * length), dtype=">f8").astype("float64")
        else:
            raise ValueError(f"Unsupported attribute type {rtype}")
        if has_attr:
            self.attributes()
        return result

    def column(self, index: int, keep: bool) -> RawColumn:
        rtype, _, has_attr, _, _ = self.flags()
        if rtype not in _RTYPE_NAMES:
            raise ValueError(f"Column {index} has unsupported type {rtype}")
        length = self.int()
        values = None
        if rtype == STRSXP:
            items = [self.charsxp() for _ in range(length)]
            values = np.array(items, dtype=object) if keep else None
        else:
            width, dtype = (8, ">f8") if rtype == REALSXP else (4, ">i4")
            if keep:
                values = np.frombuffer(self._read(width * length), dtype=dtype)
                values = values.astype("float64" if rtype == REALSXP else "int32")
            else:
                self._skip(width * length)
        attrs = self.attributes() if has_attr else {}
        return RawColumn(index, _RTYPE_NAMES[rtype], values, attrs)


def iter_raw_columns(path, keep=lambda index: True) -> Iterator[RawColumn | list[str]]:
    """Yield each column in file order, then finally the list of column names.

    R writes a data frame's column names after its columns, so they are only
    known at the end of the file. ``keep(index)`` decides which columns to
    retain; the others are skipped without being stored.
    """
    with gzip.open(path, "rb") as stream:
        reader = _Reader(stream)
        reader.header()
        rtype, _, _, has_tag, _ = reader.flags()
        if rtype != LISTSXP or not has_tag:
            raise ValueError("Expected a named object at the top of the file")
        reader.symbol()  # the object's name in R ("df")
        rtype, _, has_attr, _, _ = reader.flags()
        if rtype != VECSXP:
            raise ValueError("Expected a data frame")
        n_columns = reader.int()
        for index in range(n_columns):
            yield reader.column(index, keep(index))
        attrs = reader.attributes() if has_attr else {}
        yield attrs["names"]


def to_series(column: RawColumn, name: str) -> pd.Series:
    """Convert a raw column to pandas, turning R's NA markers into missing."""
    values = column.values
    if column.levels is not None:
        codes = np.where(values == NA_INT, -1, values - 1)
        return pd.Series(pd.Categorical.from_codes(codes, categories=column.levels), name=name)
    if column.rtype == "double":
        return pd.Series(values, name=name)
    if column.rtype in ("integer", "logical"):
        return pd.Series(pd.arrays.IntegerArray(values, values == NA_INT), name=name)
    return pd.Series(values, name=name, dtype="object")


def read_column_names(path) -> list[str]:
    """Return all column names. This has to scan the whole file."""
    names = None
    for item in iter_raw_columns(path, keep=lambda index: False):
        if isinstance(item, list):
            names = item
    return names


def read_columns(path, wanted, all_names=None) -> pd.DataFrame:
    """Return only the ``wanted`` columns as a DataFrame, in the order given."""
    all_names = all_names or read_column_names(path)
    missing = [name for name in wanted if name not in all_names]
    if missing:
        raise KeyError(f"Columns not in file: {missing}")
    wanted_set = set(wanted)
    keep = {i for i, name in enumerate(all_names) if name in wanted_set}
    series = {}
    for item in iter_raw_columns(path, keep=lambda index: index in keep):
        if isinstance(item, RawColumn) and item.values is not None:
            series[all_names[item.index]] = to_series(item, all_names[item.index])
    return pd.DataFrame(series)[list(wanted)]


def row_hashes(path) -> np.ndarray:
    """Return one hash per row, built from every column in the file.

    Two rows with the same hash are duplicates across all columns, not just the
    ones we keep. This needs almost no memory because nothing is stored per column.
    """
    combined = None
    multiplier = np.uint64(1099511628211)
    for item in iter_raw_columns(path):
        if isinstance(item, list):
            continue
        filled = np.nan_to_num(item.values.astype("float64"), nan=-9.99e300)
        column_hash = pd.util.hash_array(filled, categorize=False)
        combined = column_hash if combined is None else combined * multiplier + column_hash
    return combined


def profile_columns(path) -> pd.DataFrame:
    """Summarise every column one at a time, keeping only the summary."""
    rows = []
    names = None
    for item in iter_raw_columns(path):
        if isinstance(item, list):
            names = item
            continue
        values = item.values
        if item.rtype == "double":
            missing_mask = np.isnan(values)
        elif item.rtype in ("integer", "logical"):
            missing_mask = values == NA_INT
        else:
            missing_mask = np.array([v is None for v in values])
        present = values[~missing_mask]
        row = {
            "position": item.index,
            "r_type": item.rtype,
            "r_class": item.rclass,
            "n_missing": int(missing_mask.sum()),
            "pct_missing": round(100 * float(missing_mask.mean()), 3),
            "n_unique": int(pd.unique(present).size),
            "min": np.nan,
            "max": np.nan,
            "mean": np.nan,
            "levels": "",
        }
        if item.levels is not None:
            row["levels"] = " | ".join(str(level) for level in item.levels[:30])
            row["n_levels"] = len(item.levels)
        elif item.rtype != "string" and present.size:
            row.update(min=float(present.min()), max=float(present.max()), mean=float(present.mean()))
        rows.append(row)
    profile = pd.DataFrame(rows)
    profile.insert(0, "column", names)
    return profile
