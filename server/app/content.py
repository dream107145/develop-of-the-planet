"""Reads the design catalogs from disk. The domain package itself does no I/O."""

import json
from functools import lru_cache
from pathlib import Path

from app.domain.catalog import Catalog, parse_catalog

CATALOG_DIR = Path(__file__).parents[2] / "design" / "Develop_of_the_Planet_Docs_V3" / "catalogs"


@lru_cache
def load_catalog(directory: Path = CATALOG_DIR) -> Catalog:
    def read(name: str):
        return json.loads((directory / name).read_text(encoding="utf-8"))

    return parse_catalog(read("resources.json"), read("buildings.json"))
