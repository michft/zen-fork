import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { registerHooks } from 'node:module';
import test from 'node:test';
import { runInNewContext } from 'node:vm';

const parserImport = registerHooks({
  resolve(specifier, context, nextResolve) {
    assert.ok(specifier !== 'zod' && !specifier.startsWith('zod/'), 'YouTube build must not load Zod');
    return nextResolve(specifier, context);
  },
});
const { compileYouTubeRules } = await import('./build-youtube-blocking.mjs');
parserImport.deregister();

test('rules run only on matching YouTube hosts and paths', () => {
  const script = compileYouTubeRules('[$path=/tv]youtube.com#%#globalThis.filtered = true;');
  for (const [url, expected] of [
    ['https://www.youtube.com/tv', true],
    ['https://youtube.com/tv', true],
    ['https://www.youtube.com/watch', false],
    ['https://youtube.com.example.org/tv', false],
    ['https://notyoutube.com/tv', false],
    ['https://example.org/tv', false],
    ['file:///tv', false],
  ]) {
    const context = { location: new URL(url) };
    runInNewContext(script, context);
    assert.equal(context.filtered === true, expected, url);
  }
});

test('unscoped, unrelated, exception and unsupported rules fail the build', () => {
  for (const rule of [
    '#%#console.log(1)',
    'example.org#%#console.log(1)',
    'youtube.com.example.org#%#console.log(1)',
    'youtube.com#@%#console.log(1)',
    'youtube.com##.ad',
    '[$path=/other]youtube.com#%#console.log(1)',
    "youtube.com#%#//scriptlet('unknown-scriptlet')",
  ]) assert.throws(() => compileYouTubeRules(rule), rule);
});

test('complete pinned snapshot compiles and leaves unrelated pages untouched', () => {
  const rules = readFileSync(new URL('../firefox-ios/Client/Frontend/UserContent/AdBlocking/youtube-filter-rules.txt', import.meta.url), 'utf8');
  runInNewContext(compileYouTubeRules(rules), { location: new URL('https://example.org/') });
});

test('compiled YouTube blocker defines each unique scriptlet once', () => {
  const rules = readFileSync(new URL('../firefox-ios/Client/Frontend/UserContent/AdBlocking/youtube-filter-rules.txt', import.meta.url), 'utf8');
  const script = compileYouTubeRules(rules);
  assert.equal((script.match(/const ffoxScriptlet\d+ = /g) ?? []).length, 6);
  assert.equal((script.match(/function setConstant\(source, args\)/g) ?? []).length, 1);
  assert.equal((script.match(/function jsonPruneFetchResponse\(source, args\)/g) ?? []).length, 1);
});

test('YouTube resolve_url prefetch removes ad fields and preserves video data', async () => {
  const rules = readFileSync(new URL('../firefox-ios/Client/Frontend/UserContent/AdBlocking/youtube-filter-rules.txt', import.meta.url), 'utf8');
  const script = compileYouTubeRules(rules);
  const video = { streamingData: { formats: [1] }, videoDetails: { title: 'fixture' } };
  const response = { ...video, playerAds: [1], adPlacements: [2], adSlots: [3] };
  const fixture = { endpoint: { watchEndpoint: { unserializedPrefetchData: { playerResponse: response } } } };

  for (const [host, path, expected] of [
    ['www.youtube.com', '/youtubei/v1/navigation/resolve_url?key=fixture', video],
    ['m.youtube.com', '/youtubei/v1/navigation/resolve_url?key=fixture', video],
    ['www.youtube-nocookie.com', '/youtubei/v1/navigation/resolve_url?key=fixture', video],
    ['www.youtube.com', '/youtubei/v1/navigation/resolve_url_other?key=fixture', response],
    ['music.youtube.com', '/youtubei/v1/navigation/resolve_url?key=fixture', response],
    ['example.org', '/youtubei/v1/navigation/resolve_url?key=fixture', response],
  ]) {
    const location = new URL(`https://${host}/watch`);
    const context = {
      location, Request, Response, URL,
      fetch: async () => new Response(JSON.stringify(fixture)),
    };
    runInNewContext(`globalThis.window = globalThis; globalThis.Window = class Window {}; ${script}`, context);
    const url = new URL(path, location).href;
    for (const input of [url, new Request(url)]) {
      const result = await context.fetch(input).then(value => value.json());
      assert.deepEqual(
        result.endpoint.watchEndpoint.unserializedPrefetchData.playerResponse,
        expected,
        `${host}${path} (${input instanceof Request ? 'Request' : 'string'})`
      );
    }
  }
});
