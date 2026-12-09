# Collect through the normal transcript panel

Use this branch when direct caption requests are blocked, captions are unavailable
through the library, or the user specifically chooses the browser. A browser-capable
AI operates this branch; the standalone Python launcher does not control a browser.

1. Run status and read the collect stage's report.json. Use only missing IDs from
   the approved selection.json. Preserve the run's channel and range.
2. Open the normal watch URL with the available browser tool. Pause playback.
   Expand the description and choose Show transcript. Inspect the displayed text.
3. For a DOM-capable browser, scripts/browser_capture.js exports a function that
   reads the loaded transcript. Pass its source to that tool's evaluate-script
   capability. It supports the current transcript view and the older renderer.
   The function returns JSON; save that returned object verbatim to a temporary
   local JSON file. It does not submit requests to a hidden endpoint or navigate.
4. Import it with `tasker.py import-caption --run-id ID --file PATH`. The importer
   verifies ID, selection membership, language, timestamps, content, and coverage.
   A short, partial, wrong-language, or wrong-video capture is rejected. If the UI
   virtualizes content, use a DOM-capable browser to collect the full transcript;
   a screenshot or partial accessibility tree is not proof of complete text.
5. Resume the run. Repeat only for still-missing selected videos. Verification and
   delivery remain necessary after imports.

If no transcript is offered, record the missing item and report an incomplete run.
Preserve progress after a rate limit. Resume direct requests only after the saved
cooldown. A normal browser transcript may still be available; use its ordinary UI.
This workflow provides no proxy rotation, CAPTCHA handling, authentication bypass,
media download, or invented replacement text.
