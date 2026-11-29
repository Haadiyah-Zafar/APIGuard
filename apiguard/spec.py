"""Inventory HTTP operations and effective authentication from a local OpenAPI file."""
import json
import re
from pathlib import Path

import yaml


def read_document(path):
    with Path(path).open(encoding="utf-8-sig") as stream:
        document = json.load(stream) if Path(path).suffix.lower() == ".json" else yaml.safe_load(stream)
    if not isinstance(document, dict):
        raise ValueError("Expected a document containing an object")
    return document


def path_item(document, item):
    seen = set()
    while isinstance(item, dict) and "$ref" in item:
        ref = item["$ref"]
        if len(item) != 1:
            raise ValueError("Path items mixing a reference with sibling properties are unsupported")
        if not isinstance(ref, str) or not ref.startswith("#/") or ref in seen:
            raise ValueError("Path references must be distinct local JSON pointers")
        seen.add(ref)
        item = document
        for token in ref[2:].split("/"):
            key = token.replace("~1", "/").replace("~0", "~")
            if not isinstance(item, dict) or key not in item:
                raise ValueError(f"Unresolved path reference {ref}")
            item = item[key]
    if not isinstance(item, dict):
        raise ValueError("Each path item must be an object")
    return item


def auth_mode(requirements):
    if not isinstance(requirements, list):
        raise ValueError("OpenAPI security must be a list")
    for requirement in requirements:
        if not isinstance(requirement, dict) or any(
            not isinstance(scopes, list) or any(not isinstance(s, str) for s in scopes)
            for scopes in requirement.values()
        ):
            raise ValueError("Invalid OpenAPI security requirement")
    if not requirements:
        return "public"
    if {} in requirements:
        return "optional" if any(requirements) else "public"
    return "required"


def inventory(document):
    version = str(document.get("openapi", ""))
    if not re.fullmatch(r"3\.[012]\.\d+(?:[-+][\w.-]+)?", version):
        raise ValueError("Expected an OpenAPI 3.0, 3.1, or 3.2 document")
    paths = document.get("paths")
    if not isinstance(paths, dict):
        raise ValueError("The paths object is required for this review")
    root_security = document.get("security", [])
    auth_mode(root_security)
    methods = {"get", "post", "put", "patch", "delete", "options", "head", "trace"}
    if version.startswith("3.2."):
        methods.add("query")
    operations = {}
    for path, value in paths.items():
        if isinstance(path, str) and path.startswith("x-"):
            continue
        if not isinstance(path, str) or not path.startswith("/"):
            raise ValueError("OpenAPI paths must start with /")
        item = path_item(document, value)
        if "additionalOperations" in item:
            raise ValueError("Custom methods in additionalOperations are unsupported")
        for method in sorted(item.keys() & methods):
            op = item[method]
            if not isinstance(op, dict):
                raise ValueError(f"Invalid operation {method} {path}")
            key = f"{method.upper()} {path}"
            operations[key] = auth_mode(op.get("security", root_security))
    return operations
