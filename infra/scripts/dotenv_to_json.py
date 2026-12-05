#!/usr/bin/env python3
""" Toma un archivo .env y lo convierte a JSON """
import json
import sys
from pathlib import Path


def parse(path):
    data = {}

    for raw in path.read_text().splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue

        if line.startswith("export "):
            line = line[7:].lstrip()

        key, sep, value = line.partition("=")
        if not sep:
            raise ValueError(f"Linea inválida: {raw!r}")

        key = key.strip()
        if not key:
            raise ValueError(f"Clave vacía: {raw!r}")

        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]

        data[key] = value

    return data


if __name__ == "__main__":
    print(json.dumps(parse(Path(sys.argv[1]))))
