/* Evaluate after opening Show transcript and selecting its language. */
async (options = {}) => {
  const require = (condition, message) => { if (!condition) throw new Error(message); };
  function selectTrack(response, languageCode) {
    const tracks = response?.captions?.playerCaptionsTracklistRenderer?.captionTracks || [];
    const track = languageCode ? tracks.find(t => t.languageCode === languageCode) : tracks.length === 1 ? tracks[0] : null;
    require(track, 'Confirm the transcript language in the UI and pass its language_code explicitly');
    return {track, language: track.name?.simpleText || track.name?.runs?.map(r => r.text).join('') || track.languageCode};
  }
  const videoId = new URL(location.href).searchParams.get('v');
  require(/^[A-Za-z0-9_-]{11}$/.test(videoId || ''), 'Open a YouTube watch page');
  const player = window.ytInitialPlayerResponse;
  require(player?.videoDetails?.videoId === videoId, 'Wait until this video finishes loading');
  const {track, language} = selectTrack(player, options.language_code);
  const selector = 'transcript-segment-view-model, ytd-transcript-segment-renderer';
  let previous = -1, stable = 0;
  for (const deadline = Date.now() + 12000; Date.now() < deadline && stable < 5;) {
    const count = document.querySelectorAll(selector).length;
    stable = count > 0 && count === previous ? stable + 1 : 0;
    previous = count;
    await new Promise(resolve => setTimeout(resolve, 200));
  }
  const segments = [...document.querySelectorAll(selector)].map(node => {
    const timestamp = node.querySelector('.ytwTranscriptSegmentViewModelTimestamp, .segment-timestamp')?.textContent?.trim();
    const text = node.querySelector('span[role="text"], .segment-text')?.textContent?.trim();
    require(timestamp && text && /^\d+(?::\d{2}){1,2}$/.test(timestamp), 'Transcript segment is missing text or timestamp');
    return {text, start: timestamp.split(':').reduce((seconds, part) => seconds * 60 + Number(part), 0)};
  });
  require(segments.length, 'Open Show transcript before capturing');
  const duration = Number(player.videoDetails.lengthSeconds);
  require(Number.isFinite(duration) && duration > 0, 'Video duration is unavailable');
  segments.forEach((segment, index) => {
    const next = segments[index + 1]?.start ?? duration;
    require(next >= segment.start, 'Transcript timestamps are not ordered');
    segment.duration = next - segment.start;
  });
  require(!(segments[0].start > 30 || segments.at(-1).start < duration - Math.min(180, duration * .2)),
    'Transcript may be truncated; inspect its beginning and end before importing');
  return {video_id: videoId, language, language_code: track.languageCode,
    is_generated: track.kind === 'asr', source: 'YouTube transcript panel', segments};
}
