# WS exchange programmes

Run `sustech ws filters` for current IDs. Repeat `--filter KEY ID` to combine source, year, exchange period, type, nature, department, region and registration status. Preserve leading zeros. Use `--appliable-only` to check personal eligibility separately.

## CLI

```bash
sustech ws list
sustech ws filters
sustech ws search "MIT"
sustech ws search "" --filter YearCode 2026 --filter RegionCode 0114
sustech ws show 123
```

## Python API

```python
from sustech_survival import ws

options = ws.filter_options()
results = ws.search_programs("", official_filters={"YearCode": "2026", "RegionCode": "0114"})
if results["programs"]:
    detail = ws.get_program_detail(results["programs"][0]["ID"])
```
