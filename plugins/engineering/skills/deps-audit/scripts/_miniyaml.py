"""A small YAML-subset parser for package manager lockfiles and config files.

Supports what pnpm, Yarn and similar tools emit: nested block mappings, block
sequences, one-line flow collections, quoted keys (including keys that contain
URLs), comments, block scalars, and multi-document files. Anchors, tags and
complex keys are not supported. Standard library only.
"""

import re

_INT = re.compile(r"^-?\d+$")


def _scalar(text):
    text = text.strip()
    if not text:
        return None
    if text[0] in "'\"":
        quote = text[0]
        end = text.find(quote, 1)
        while end != -1 and quote == "'" and text[end + 1 : end + 2] == "'":
            end = text.find(quote, end + 2)
        if end != -1:
            return text[1:end].replace("''", "'") if quote == "'" else text[1:end]
        return text[1:]
    comment = text.find(" #")
    if comment != -1:
        text = text[:comment].rstrip()
    if text in ("true", "True"):
        return True
    if text in ("false", "False"):
        return False
    if text in ("null", "~", ""):
        return None
    if _INT.match(text):
        return int(text)
    return text


def _flow(text):
    """Parse a one-line flow mapping or sequence such as {a: b, c: [d, e]}."""
    position = 0
    length = len(text)

    def skip_space():
        nonlocal position
        while position < length and text[position] in " \t":
            position += 1

    def read_token(stops):
        nonlocal position
        skip_space()
        if position < length and text[position] in "'\"":
            quote = text[position]
            end = text.find(quote, position + 1)
            end = length if end == -1 else end
            token = text[position + 1 : end]
            position = end + 1
            return token
        start = position
        while position < length:
            char = text[position]
            if char in stops:
                # A colon only ends a key when followed by a space or the end.
                if char != ":" or position + 1 >= length or text[position + 1] in " \t":
                    break
            position += 1
        return _scalar(text[start:position])

    def read_value():
        nonlocal position
        skip_space()
        if position < length and text[position] == "{":
            position += 1
            mapping = {}
            while True:
                skip_space()
                if position >= length or text[position] == "}":
                    position += 1
                    return mapping
                key = read_token(":,}")
                skip_space()
                if position < length and text[position] == ":":
                    position += 1
                    mapping[str(key)] = read_value()
                else:
                    mapping[str(key)] = None
                skip_space()
                if position < length and text[position] == ",":
                    position += 1
        if position < length and text[position] == "[":
            position += 1
            items = []
            while True:
                skip_space()
                if position >= length or text[position] == "]":
                    position += 1
                    return items
                items.append(read_value())
                skip_space()
                if position < length and text[position] == ",":
                    position += 1
        return read_token(",}]")

    return read_value()


def _split_key(line):
    """Split `key: value`. Keys may be quoted or contain colons, as URLs do."""
    if line[0] in "'\"":
        quote = line[0]
        end = line.find(quote, 1)
        while end != -1 and quote == "'" and line[end + 1 : end + 2] == "'":
            end = line.find(quote, end + 2)
        if end == -1:
            return None
        key = line[1:end].replace("''", "'") if quote == "'" else line[1:end]
        rest = line[end + 1 :]
        if not rest.startswith(":"):
            return None
        return key, rest[1:].strip()
    index = line.find(": ")
    if index != -1:
        return line[:index], line[index + 2 :].strip()
    if line.endswith(":"):
        return line[:-1], ""
    return None


def _is_item(text):
    return text == "-" or text.startswith("- ")


def _block(lines, index, indent):
    """Parse the block starting at lines[index]. Returns (value, next_index)."""
    if _is_item(lines[index][1]):
        items = []
        while index < len(lines) and lines[index][0] == indent and _is_item(lines[index][1]):
            body = lines[index][1][1:].strip()
            if not body:
                if index + 1 < len(lines) and lines[index + 1][0] > indent:
                    value, index = _block(lines, index + 1, lines[index + 1][0])
                else:
                    value, index = None, index + 1
                items.append(value)
            elif body[0] in "{[":
                items.append(_flow(body))
                index += 1
            elif _split_key(body) is not None and body[0] not in "'\"":
                # A mapping item: re-read the body as the first line of a nested map.
                nested_indent = indent + 2
                lines[index] = (nested_indent, body)
                value, index = _block(lines, index, nested_indent)
                items.append(value)
            else:
                items.append(_scalar(body))
                index += 1
                while index < len(lines) and lines[index][0] > indent:
                    index += 1
        return items, index

    mapping = {}
    while index < len(lines) and lines[index][0] >= indent:
        line_indent, text = lines[index]
        if line_indent > indent or _is_item(text):
            index += 1
            continue
        split = _split_key(text)
        index += 1
        if split is None:
            continue
        key, value = split
        if value == "":
            if index < len(lines) and lines[index][0] > indent:
                mapping[key], index = _block(lines, index, lines[index][0])
            elif index < len(lines) and lines[index][0] == indent and _is_item(lines[index][1]):
                mapping[key], index = _block(lines, index, indent)
            else:
                mapping[key] = None
        elif value in ("|", ">", "|-", ">-", "|+", ">+"):
            parts = []
            while index < len(lines) and lines[index][0] > indent:
                parts.append(lines[index][1])
                index += 1
            mapping[key] = (" " if value[0] == ">" else "\n").join(parts)
        elif value[0] in "{[":
            mapping[key] = _flow(value)
        else:
            scalar = _scalar(value)
            while index < len(lines) and lines[index][0] > indent:
                if isinstance(scalar, str):
                    scalar += " " + lines[index][1]
                index += 1
            mapping[key] = scalar
    return mapping, index


def load_all(text):
    """Parse every document in a YAML stream. Returns a list of values."""
    documents = []
    current = []

    def flush():
        if not current:
            return
        lines = list(current)
        current.clear()
        merged = None
        index = 0
        while index < len(lines):
            value, next_index = _block(lines, index, lines[index][0])
            index = max(next_index, index + 1)
            if merged is None:
                merged = value
            elif isinstance(merged, dict) and isinstance(value, dict):
                merged.update(value)
        if merged is not None:
            documents.append(merged)

    for raw in text.splitlines():
        stripped = raw.strip()
        if stripped == "---" or stripped.startswith("--- "):
            flush()
            continue
        if not stripped or stripped.startswith("#") or stripped.startswith("%"):
            continue
        indent = len(raw) - len(raw.lstrip(" "))
        current.append((indent, stripped))
    flush()
    return documents


def load(text):
    """Parse a single-document YAML text. Returns {} when it is empty."""
    documents = load_all(text)
    return documents[0] if documents else {}
