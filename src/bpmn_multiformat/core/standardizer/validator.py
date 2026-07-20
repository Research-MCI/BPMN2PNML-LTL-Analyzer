from jsonschema import validate, ValidationError
import json
import os

SCHEMA_PATH = os.path.join(os.path.dirname(__file__), 'standard_schema.json')

_schema_cache = None

def load_schema() -> dict:
    global _schema_cache
    if _schema_cache is None:
        with open(SCHEMA_PATH, 'r') as f:
            _schema_cache = json.load(f)
    return _schema_cache

def validate_standard_json(data: dict):
    """
    Validasi JSON hasil standarisasi terhadap skema yang telah ditentukan.
    Akan melempar ValueError jika struktur tidak sesuai.
    """
    schema = load_schema()
    try:
        validate(instance=data, schema=schema)
    except ValidationError as e:
        raise ValueError(f"JSON output tidak valid: {e.message}\nLokasi: {list(e.path)}")
