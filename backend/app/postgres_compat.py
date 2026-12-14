"""Explicit SQL compatibility primitives for PostgreSQL."""

import re


class CompatibleRow:
    """Support named and positional access to database rows."""

    def __init__(self, names, values):
        self.names = tuple(names)
        self.values = tuple(values)

    def __getitem__(self, key):
        if isinstance(key, (int, slice)):
            return self.values[key]
        return self.values[self.names.index(key)] \
            if key in self.names else self._missing(key)

    @staticmethod
    def _missing(key):
        raise KeyError(key)

    def keys(self):
        return self.names

    def __iter__(self):
        return iter(self.values)

    def __len__(self):
        return len(self.names)


def translate_parameters(statement):
    """Convert placeholders outside SQL string literals."""
    output = []
    quote = None
    i = 0

    while i < len(statement):
        char = statement[i]

        if char == "%":
            output.append("%%")
            i += 1
            continue

        if quote:
            output.append(char)
            if char == quote:
                if i + 1 < len(statement) \
                        and statement[i + 1] == quote:
                    output.append(statement[i + 1])
                    i += 1
                else:
                    quote = None
        elif char in ("'", '"'):
            quote = char
            output.append(char)
        elif char == "?":
            output.append("%s")
        else:
            output.append(char)

        i += 1

    if quote:
        raise ValueError("Unterminated SQL literal.")

    return "".join(output)


def translate_statement(statement):
    statement = statement.strip().rstrip(";")

    if re.fullmatch(
        r"BEGIN\s+IMMEDIATE", statement, re.I
    ):
        return "SELECT pg_advisory_xact_lock(73482019)"

    if re.match(
        r"INSERT\s+OR\s+IGNORE\s+INTO\b",
        statement, re.I
    ):
        statement = re.sub(
            r"^INSERT\s+OR\s+IGNORE\s+INTO\b",
            "INSERT INTO",
            statement,
            count=1,
            flags=re.I
        )
        statement += " ON CONFLICT DO NOTHING"

    if re.match(
        r"PRAGMA\b|INSERT\s+OR\s+REPLACE\b",
        statement, re.I
    ):
        raise NotImplementedError(
            "SQL requires explicit PostgreSQL migration."
        )

    return translate_parameters(statement)
