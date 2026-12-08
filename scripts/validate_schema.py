#!/usr/bin/env python3
"""
Validate parts JSON files against schema-v1.json
"""

import json
import jsonschema
from pathlib import Path

SCHEMA_PATH = Path(__file__).parent.parent / "schema-v1.json"
PARTS_DIR = Path(__file__).parent.parent / "parts"

def validate_file(filepath: Path, schema: dict, definition_name: str):
    with open(filepath) as f:
        data = json.load(f)
    
    # Validate each item against the specific definition
    # Validate every item against its own definition. The root schema is a oneOf over
    # all definitions, so validating the whole file against it always fails.
    if definition_name == "metaObject":
        # meta-v3.json is a single object of named lists (blades, ratchets, bits, ...).
        item_schema = {
            "$schema": schema.get("$schema"),
            "definitions": schema["definitions"],
            "type": "object",
            "properties": {
                "blades": {"type": "array", "items": {"$ref": "#/definitions/metaBlade"}},
                "ratchets": {"type": "array", "items": {"$ref": "#/definitions/metaRatchet"}},
                "bits": {"type": "array", "items": {"$ref": "#/definitions/metaBit"}},
                "assistBlades": {"type": "array"},
                "lockChips": {"type": "array"},
                "overBlades": {"type": "array"},
            },
        }
    else:
        item_schema = {
            "$schema": schema.get("$schema"),
            "definitions": schema["definitions"],
            "type": "array",
            "items": {"$ref": f"#/definitions/{definition_name}"},
        }
    validator = jsonschema.Draft7Validator(item_schema)
    errors = list(validator.iter_errors(data))
    if errors:
        print(f"❌ {filepath.name}: {len(errors)} validation errors")
        for error in errors[:5]:
            print(f"  - {error.message}")
        return False
    else:
        print(f"✅ {filepath.name}: Valid ({len(data)} items)")
        return True

def main():
    with open(SCHEMA_PATH) as f:
        schema = json.load(f)
    
    files_to_validate = [
        ("parts/blades-v2.json", "blade"),
        ("parts/ratchets-v2.json", "ratchet"),
        ("parts/bits-v2.json", "bit"),
        ("parts/accessories-v1.json", "accessory"),
        ("parts/meta/meta-v3.json", "metaObject"),
        ("parts/meta/bit-code-map-v1.json", "bitCodeMap"),
    ]
    
    all_valid = True
    for filepath, definition in files_to_validate:
        full_path = Path(__file__).parent.parent / filepath
        if full_path.exists():
            if not validate_file(full_path, schema, definition):
                all_valid = False
        else:
            print(f"⚠️  {filepath}: File not found")
    
    if all_valid:
        print("\n✅ All files validated successfully!")
        exit(0)
    else:
        print("\n❌ Validation failed!")
        exit(1)

if __name__ == "__main__":
    main()