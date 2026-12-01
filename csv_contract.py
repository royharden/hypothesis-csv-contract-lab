"""In-memory UTF-8 CSV contract; no I/O or third-party runtime dependency."""

import csv
import io
from collections.abc import Iterable, Mapping


class ContractError(ValueError):
    """The whole input is invalid; no partial records are returned."""


def _text(value: str) -> str:
    if not isinstance(value, str):
        raise ContractError("IDs and values must be text")
    try:
        value.encode("utf-8", errors="strict")
    except UnicodeError as exc:
        raise ContractError("text must contain UTF-8 encodable Unicode scalars") from exc
    return value


def _validated(rows: Iterable[Mapping[str, str]]) -> list[dict[str, str]]:
    result = []
    seen = set()
    for row in rows:
        if not isinstance(row, Mapping) or set(row) != {"id", "value"}:
            raise ContractError("records must have exactly id and value fields")
        identifier, value = _text(row["id"]), _text(row["value"])
        if not identifier:
            raise ContractError("ID must not be empty")
        if identifier in seen:
            raise ContractError("duplicate ID")
        seen.add(identifier)
        result.append({"id": identifier, "value": value})
    return sorted(result, key=lambda row: row["id"])


def encode(rows: Iterable[Mapping[str, str]]) -> bytes:
    """Validate everything, then emit canonical UTF-8 bytes sorted by ID."""
    valid = _validated(rows)
    output = io.StringIO(newline="")
    writer = csv.writer(output, delimiter=",", quotechar='"', doublequote=True,
                        escapechar=None, quoting=csv.QUOTE_MINIMAL,
                        lineterminator="\r\n", strict=True)
    writer.writerow(["id", "value"])
    writer.writerows((row["id"], row["value"]) for row in valid)
    return output.getvalue().encode("utf-8")


def _parse(data: str) -> list[list[str]]:
    """Explicit grammar avoids csv.reader accepting quotes inside bare fields.

    Outside quotes only CRLF ends a record; EOF may end the last record.
    Inside quotes CR and LF are ordinary characters, and doubled quotes escape.
    """
    rows, fields, chars = [], [], []
    state = "start"
    index = 0
    pending = False
    while index < len(data):
        char = data[index]
        pending = True
        if state == "quoted":
            if char == '"':
                state = "closed"
            else:
                chars.append(char)
        elif state == "closed" and char == '"':
            chars.append('"')
            state = "quoted"
        elif char == ",":
            fields.append("".join(chars))
            chars = []
            state = "start"
        elif char in "\r\n":
            if data[index:index + 2] != "\r\n":
                raise ContractError("record endings must be CRLF")
            fields.append("".join(chars))
            rows.append(fields)
            fields, chars = [], []
            state, pending = "start", False
            index += 1
        elif char == '"' and state == "start":
            state = "quoted"
        elif state == "closed" or char == '"':
            raise ContractError("malformed quoting")
        else:
            chars.append(char)
            state = "plain"
        index += 1
    if state == "quoted":
        raise ContractError("malformed quoting: unterminated quoted field")
    if pending:
        rows.append([*fields, "".join(chars)])
    return rows


def decode(source: str | bytes | bytearray | memoryview) -> list[dict[str, str]]:
    """Parse the exact header and dialect, validate all rows, and sort by ID."""
    if isinstance(source, (bytes, bytearray, memoryview)):
        try:
            source = bytes(source).decode("utf-8", errors="strict")
        except UnicodeError as exc:
            raise ContractError("invalid UTF-8") from exc
    source = _text(source)
    if source == "id,value":
        return []
    if not source.startswith("id,value\r\n"):
        raise ContractError("expected exact id,value header and CRLF ending")
    parsed = _parse(source[len("id,value\r\n"):])
    if any(len(row) != 2 for row in parsed):
        raise ContractError("each record must contain exactly two columns")
    return _validated({"id": row[0], "value": row[1]} for row in parsed)
