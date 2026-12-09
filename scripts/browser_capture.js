/** Evaluate this function after opening the normal YouTube transcript panel.
 * With multiple caption languages, first select the intended language in the UI,
 * then pass {language_code: "en"}; the operator must confirm the displayed language.
 */
async (options = {}) => {
  const videoId = new URL(location.href).searchParams.get('v');
  if (!/^[A-Za-z0-9_-]{11}$/.test(videoId || '')) throw new Error('Open a YouTube watch page');
  const player = window.ytInitialPlayerResponse;
  if (player?.videoDetails?.videoId !== videoId) throw new Error('Wait until this video finishes loading');
  const tracks = player?.captions?.playerCaptionsTracklistRenderer?.captionTracks || [];
  const track = options.language_code
    ? tracks.find(t => t.languageCode === options.language_code)
    : tracks.length === 1 ? tracks[0] : null;
  if (!track) throw new Error('Confirm the transcript language in the UI and pass its language_code explicitly');
  const getNodes = () => [...document.querySelectorAll('transcript-segment-view-model, ytd-transcript-segment-renderer')];
  let previous = -1, stable = 0;
  const deadline = Date.now() + 12000;
  while (Date.now() < deadline && stable < 5) {
    const count = getNodes().length;
    stable = count > 0 && count === previous ? stable + 1 : 0;
    previous = count;
    await new Promise(resolve => setTimeout(resolve, 200));
  }
  const segments = getNodes().map(node => {
    const timestamp = node.querySelector('.ytwTranscriptSegmentViewModelTimestamp, .segment-timestamp')?.textContent?.trim();
    const text = node.querySelector('span[role="text"], .segment-text')?.textContent?.trim();
    if (!timestamp || !text || !/^\d+(?::\d{2}){1,2}$/.test(timestamp)) throw new Error('Transcript segment is missing text or timestamp');
    return {text, start: timestamp.split(':').reduce((seconds, part) => seconds * 60 + Number(part), 0)};
  });
  if (!segments.length) throw new Error('Open Show transcript before capturing');
  const duration = Number(player.videoDetails.lengthSeconds);
  if (!Number.isFinite(duration) || duration <= 0) throw new Error('Video duration is unavailable');
  segments.forEach((segment, index) => {
    const next = segments[index + 1]?.start ?? duration;
    if (next < segment.start) throw new Error('Transcript timestamps are not ordered');
    segment.duration = next - segment.start;
  });
  if (segments[0].start > 30 || segments.at(-1).start < duration - Math.min(180, duration * .2)) {
    throw new Error('Transcript may be truncated; inspect its beginning and end before importing');
  }
  return {
    video_id: videoId,
    language: track.name?.simpleText || track.name?.runs?.map(r => r.text).join('') || track.languageCode,
    language_code: track.languageCode,
    is_generated: track.kind === 'asr',
    source: 'YouTube transcript panel',
    segments
  };
}
