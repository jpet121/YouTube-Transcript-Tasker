# Artifact contracts

Catalog JSON contains `channel`, `captured_utc`, `videos`, and `streams`.
Each entry has an 11-character YouTube `id`, nonempty `title`, optional canonical `url`,
optional duration in seconds, and optional live_status. Videos are newest first.
A custom catalog is an explicit snapshot, and its channel must match run scope.

Selection JSON contains `entries` in exact delivery order and `excluded_streams`.
An explicit `video_ids` request selects only those IDs, in request order. Each ID
must be in the saved channel catalog; named replays require Live opt-in and must be complete.
Otherwise Videos run newest through the unique exact title match, inclusive, or all Videos
when explicitly requested. Completed Live replays follow. Shorts are excluded.
Live/upcoming streams are listed as excluded with their reason. IDs are unique.

Caption JSON contains `video_id`, `language`, `language_code`, `is_generated`,
optional `source`, and nonempty `segments` of {text, start, duration}. Times are
finite nonnegative seconds with nondecreasing starts. Source text stays intact.
Coverage checks flag a late beginning or an unexpectedly early ending; they
detect obvious truncation and cannot prove every spoken word was captioned.

Each stage stores receipt.json: input hashes, output hashes, completion time.
Resume checks receipts in dependency order. A changed input or generated output
makes downstream work stale and prevents an unchecked complete status.

Delivery includes combined text, collection CSV, verification JSON, provenance
JSON, and SHA256SUMS.txt. Verification checks the exact approved selection,
original caption hashes, every rendered transcript, overrides, and ordering.
