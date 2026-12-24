# Capture the ordinary transcript panel

Use this route when direct captions fail or the user chooses browser collection.
Use a browser-capable agent; operate the standalone launcher separately.

1. Read status and collect/report.json; use only missing IDs from the approved selection.json.
2. Open each watch URL, pause playback, expand the description, and choose Show transcript.
3. Inspect the displayed language and select the intended track.
4. Evaluate scripts/browser_capture.js with the DOM-capable browser tool; pass language_code when multiple tracks exist.
5. Save the returned JSON object verbatim to a temporary local file.
6. Import with tasker.py import-caption --run-id ID --file PATH.
7. Resume the saved run, then inspect verification and delivery.

Collect the full DOM transcript when the interface virtualizes content.
Avoid treating screenshots or partial accessibility trees as complete transcript evidence.
Record missing items when YouTube offers no transcript.
Preserve progress after rate limits; respect the saved direct-request cooldown.
Use ordinary browser navigation without hidden endpoints, bypasses, media downloads, or invented replacement text.
