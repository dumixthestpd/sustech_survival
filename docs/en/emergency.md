# Emergency guides

`sustech_survival.emergency` provides packaged, offline guidance for SUSTech in Shenzhen,
mainland China. Categories are first aid, fire, police and natural disasters. Each situation has
three short steps, phone contacts, source records and optional AED/first-aid map resources.
The module performs no authentication, network requests, calls or location lookup.

```python
from sustech_survival import emergency

emergency.guides(category="disaster", language="en")
emergency.guide("collapse", language="zh")
emergency.catalog()  # Full portable data with provenance and translations
emergency.asset_bytes("aed-map.jpg")
```

```console
sustech emergency list --category disaster --language en
sustech emergency show medical --language zh
sustech emergency show earthquake --json
```

Unknown case IDs fail explicitly. Language variants use their base language and fall back to
English. Returned records are independent mutable copies. `validate_catalog` checks all four
categories, translations, references, phone/HTTPS handoffs and three-step completeness.

The baseline is [SUSTech Online](https://sustech.online/emergency/), whose emergency page records
a 2022 update, plus the university's official contacts and government/health-authority guidance.
The dataset records each source and its known publication date separately from the collection
check date. Serious medical cases lead with 120; contacting campus staff must not delay that call.
Unverified personal mobile numbers and obsolete CCTV monetary thresholds are not reproduced.

The two rescue-team maps are unmodified historical images from SUSTech Online. They do not prove
current device locations, accessibility or supplies. Source revision and SHA256 are in the catalog.
The dataset/maps are CC BY-SA 4.0, attributed in `resources/emergency/NOTICE.md`; application code
keeps its own license. Native clients should preserve this metadata and keep instructions available
offline. Device actions and location permission/state belong to the native platform, not this module.
