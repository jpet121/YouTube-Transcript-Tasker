/* Isolated DOM fixtures: this test does not open or query a browser. */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const source = fs.readFileSync(path.join(__dirname, '../.tasker/scripts/browser_capture.js'), 'utf8');

function fixture({last = '1:59', multipleLanguages = false, loaded = true} = {}) {
  const nodes = ['0:00', last].map((stamp, index) => ({
    querySelector(selector) {
      return {textContent: selector.includes('Timestamp') ? stamp : index ? 'Last words.' : 'First words.'};
    }
  }));
  const tracks = [{languageCode: 'en', kind: 'asr', name: {simpleText: 'English (auto-generated)'}}];
  if (multipleLanguages) tracks.push({languageCode: 'fr', name: {simpleText: 'French'}});
  const sandbox = {
    URL, Date, setTimeout: resolve => { resolve(); },
    location: {href: 'https://www.youtube.com/watch?v=video000001'},
    window: {ytInitialPlayerResponse: {
      videoDetails: {videoId: loaded ? 'video000001' : 'video000002', lengthSeconds: '120'},
      captions: {playerCaptionsTracklistRenderer: {captionTracks: tracks}}
    }},
    document: {querySelectorAll: () => nodes}
  };
  return vm.runInNewContext(source, sandbox);
}

(async () => {
  const result = await fixture()();
  assert.equal(result.video_id, 'video000001');
  assert.equal(result.segments.length, 2);
  assert.equal(result.segments[1].start, 119);
  assert.equal(result.segments[1].duration, 1);
  await assert.rejects(fixture({last: '0:09'})(), /truncated/);
  await assert.rejects(fixture({multipleLanguages: true})(), /language/);
  assert.equal((await fixture({multipleLanguages: true})({language_code: 'en'})).language_code, 'en');
  await assert.rejects(fixture({loaded: false})(), /loading/);
  console.log('Browser capture: 5 fixture cases passed; no browser or network used.');
})().catch(error => { console.error(error); process.exitCode = 1; });
