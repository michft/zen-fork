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
    "youtube.com#%#//scriptlet('json-prune-fetch-response', 'items.[].ads', '', '/player/')",
    "youtube.com#%#//scriptlet('json-prune-fetch-response', 'ads', 'required', '/player/')",
    "youtube.com#%#//scriptlet('json-prune-fetch-response', 'ads', '', 'method:POST')",
  ]) assert.throws(() => compileYouTubeRules(rule), rule);
});

test('complete pinned snapshot compiles and leaves unrelated pages untouched', () => {
  const rules = readFileSync(new URL('../firefox-ios/Client/Frontend/UserContent/AdBlocking/youtube-filter-rules.txt', import.meta.url), 'utf8');
  runInNewContext(compileYouTubeRules(rules), { location: new URL('https://example.org/') });
});

test('compiled YouTube blocker defines each unique scriptlet once', () => {
  const rules = readFileSync(new URL('../firefox-ios/Client/Frontend/UserContent/AdBlocking/youtube-filter-rules.txt', import.meta.url), 'utf8');
  const script = compileYouTubeRules(rules);
  assert.equal((script.match(/const ffoxScriptlet\d+ = /g) ?? []).length, 5);
  assert.equal((script.match(/function setConstant\(source, args\)/g) ?? []).length, 1);
  assert.equal((script.match(/function installFetchFilter\(/g) ?? []).length, 1);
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
      location, Request, Response: class extends Response {}, URL,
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

test('one fetch hook per eligible frame keeps player and prefetch rules separate', async () => {
  const rules = readFileSync(new URL('../firefox-ios/Client/Frontend/UserContent/AdBlocking/youtube-filter-rules.txt', import.meta.url), 'utf8');
  const script = compileYouTubeRules(rules);
  const player = { playerAds: [1], adSlots: [2], adPlacements: [3], videoDetails: { title: 'fixture' } };
  const clean = { videoDetails: player.videoDetails };
  for (const [host, regular, prefetch] of [
    ['www.youtube.com', true, true],
    ['m.youtube.com', true, true],
    ['music.youtube.com', true, false],
    ['www.youtube-nocookie.com', false, true],
    ['youtubekids.com', false, false],
    ['example.org', false, false],
  ]) {
    let calls = 0;
    const context = {
      location: new URL('https://' + host + '/watch'), Request, Response: class extends Response {}, URL,
      fetch: async () => {
        calls++;
        return Response.json({
          ...player, playerResponse: player,
          endpoint: { watchEndpoint: { unserializedPrefetchData: { playerResponse: player } } },
        }, { status: 201, headers: { 'x-fixture': 'kept' } });
      },
    };
    runInNewContext(`
      globalThis.window = globalThis;
      globalThis.Window = class Window {};
      globalThis.wraps = 0;
      globalThis.Proxy = new Proxy(Proxy, {
        construct(target, args) {
          if (args[0] === window.fetch) wraps++;
          return Reflect.construct(target, args);
        }
      });
      ${script}
    `, context);
    assert.equal(context.wraps, Number(regular || prefetch), host);
    for (const path of ['player?key=a', 'playlist?list=b', 'watch?v=c', 'watch?t=1', 'resolve_url?key=d', 'other']) {
      const url = new URL(path, context.location);
      const isPrefetch = path.startsWith('resolve_url');
      const expected = regular && !isPrefetch && path !== 'other' ? clean : player;
      for (const input of [url.href, url, new Request(url)]) {
        const response = await context.fetch(input);
        assert.equal(response.status, 201);
        assert.equal(response.headers.get('x-fixture'), 'kept');
        const { endpoint, playerResponse, ...root } = JSON.parse(await response.text());
        assert.deepEqual(root, expected, url.href);
        assert.deepEqual(playerResponse, expected, url.href);
        assert.deepEqual(endpoint.watchEndpoint.unserializedPrefetchData.playerResponse,
          prefetch && isPrefetch ? clean : player, url.href);
      }
    }
    assert.equal(calls, 18);
  }
});

test('fetch keeps unmatched data, non-JSON bodies and network failures intact without retrying', async () => {
  const script = compileYouTubeRules("youtube.com#%#//scriptlet('json-prune-fetch-response', 'ads', '', '/player/')");
  const failure = new Error('offline');
  const responses = [new Response('not JSON'), Response.json({ video: 1 }), Response.json({ ads: [1] })];
  let calls = 0;
  const context = {
    location: new URL('https://www.youtube.com/'), Request, Response, URL,
    fetch: async () => {
      const response = responses[calls++];
      if (!response) throw failure;
      return response;
    },
  };
  runInNewContext('globalThis.window = globalThis; ' + script, context);
  assert.equal(await context.fetch('/player'), responses[0]);
  assert.equal(await responses[0].text(), 'not JSON');
  assert.equal(await context.fetch('/player'), responses[1]);
  assert.equal(await context.fetch('/other'), responses[2]);
  await assert.rejects(context.fetch('/player'), failure);
  assert.equal(calls, 4);
});
