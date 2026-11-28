# Emergency guides

`sustech_survival.emergency` provides packaged, offline guidance for SUSTech in Shenzhen,
mainland China. Categories are first aid, fire, police and natural disasters. Each situation has
three short steps, phone contacts, source records and optional AED/first-aid map resources.
The module performs no authentication, network requests, calls or location lookup.

The additional reading graph covers29 situations and19 handbook topics, including distinct snake
sighting/bite and dorm/facility paths. `emergency.reading("snake_bite", language="en")` returns pages
and exact decision destinations; `emergency.speech("snake_bite", "ambulance", place="Building A")`
returns a speakable report. Unknown location remains explicitly unknown. The CLI exposes the
actual flow with `sustech emergency show snake_bite --reading -l en`. New pages are Chinese/English;
missing Russian prose falls back to English. Graph validation checks edges, roles, resources,
speech placeholders and coverage references. Dorm scenarios cross-list urgent fire/medical paths;
campus/property coordination never replaces urgent120/119/110 dispatch.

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

The graph has88 reading pages. `calls` supplies condition-labelled handoffs, and `choices` requires
explicit confirmation of changed outcomes. `advance(target, previous=visit, decision=choice)` resolves
the next report context, preserving the cause and supplied details when someone deteriorates. Keep
prior visits for exact Back. Pass `page="shelter"` or `observation=visit["incident"]` to `speech` for
observed reports. Every120/119/110 named on a page must have a reachable action. Campus coordination
is delegated to a bystander on another phone while the emergency service remains primary.

`map_html("aed")` renders the original offline image with validated masks over obsolete printed
phone blocks. The JPEG/hash and attribution stay unchanged; clients expose one-thumb zoom and
retain historical equipment status.
