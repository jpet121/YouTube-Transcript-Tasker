# Artifact contracts

Require catalog fields `channel`, `captured_utc`, `videos`, and `streams`.
Require each entry's 11-character YouTube `id`, nonempty `title`, and canonical `url`.
Accept optional duration in seconds and live_status. Preserve newest-first Videos order.
Treat custom catalogs as explicit snapshots; match their channel to run scope.
Require explicit UTC captured_utc; reject boolean, negative, or nonfinite durations.
Use https://www.youtube.com/watch?v=ID or /shorts/ID for the same ID.
Recognize optional is_short booleans; avoid identifying Shorts from duration alone.
Require both videos and streams arrays.

Require selection fields `entries` in delivery order and `excluded_streams`.
Resolve exactly one named, bounded-range, newest-through, or all-Videos mode; follow docs/RUNNING.md for command syntax.
Reject reversed, missing, or ambiguous endpoints and unknown or duplicate named IDs.
Append opted-in completed Live replays for range/all scope; exclude Shorts.
For exact lists, include only named items; require --include-live for explicitly named completed replays.
List excluded live/upcoming streams with reasons. Require unique IDs.

Retain through_title/all_videos/include_live and optional from_title or video_ids in requests.
Use scope_label_version=2 for new requests to identify supplied-catalog scope accurately.
Preserve original wording and receipt identities for historical requests lacking that field.

Require caption fields `video_id`, `language`, `language_code`, `is_generated`, and nonempty `segments` of {text, start, duration}.
Accept optional `source`; require finite nonnegative times with nondecreasing starts.
Preserve source wording.
Treat late beginnings and unexpectedly early endings as truncation warnings, rather than proof of spoken-word completeness.

Require each stage's receipt.json to bind input hashes, output hashes, and completion time.
Check receipts in dependency order; require explicit owning-stage reruns after integrity changes.

Include combined text, collection CSV, verification JSON, provenance JSON, and SHA256SUMS.txt in delivery.
Verify approved selection, original caption hashes, every rendered transcript, overrides, and ordering.
