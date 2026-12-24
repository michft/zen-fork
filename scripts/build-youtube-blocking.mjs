import { existsSync, readFileSync, writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { RuleParser } from '@adguard/agtree/parser';
import { QuoteUtils } from '@adguard/agtree/utils';
import { scriptlets, SCRIPTLETS_VERSION } from '@adguard/scriptlets';

const sourceDirectory = new URL('../firefox-ios/Client/Frontend/UserContent/AdBlocking/', import.meta.url);
const supportedDomains = ['youtube.com', 'youtube-nocookie.com', 'youtubekids.com'];

function installFetchFilter(rules, parse, stringify) {
  if (!rules.length || typeof window.fetch !== 'function') return;
  function removeField(data, path) {
    let parent = data;
    for (let i = 0; i < path.length; i++) {
      const key = path[i];
      if (parent === null || typeof parent !== 'object' || !Object.hasOwn(parent, key)) return false;
      if (i === path.length - 1) return delete parent[key];
      parent = parent[key];
    }
    return false;
  }

  window.fetch = new Proxy(window.fetch, {
    apply(target, receiver, args) {
      const input = args[0];
      const url = input instanceof Request ? input.url : input instanceof URL ? input.href : input;
      const response = Reflect.apply(target, receiver, args);
      if (typeof url !== 'string') return response;
      const matching = rules.filter(rule => rule.pattern.test(url));
      if (!matching.length) return response;
      return response.then(async original => {
        try {
          const data = parse(await original.clone().text());
          let changed = false;
          for (const { paths } of matching) {
            for (const path of paths) {
              if (removeField(data, path)) changed = true;
            }
          }
          if (!changed) return original;
          const filtered = new Response(stringify(data), original);
          return Object.defineProperties(filtered, {
            url: { value: original.url },
            type: { value: original.type },
            redirected: { value: original.redirected },
          });
        } catch {
          return original;
        }
      });
    },
  });
}

export function compileYouTubeRules(text) {
  const rules = text.split('\n').map(line => line.trim()).filter(line => line && !line.startsWith('!'));
  const scriptletDefinitions = new Map();
  let hasFetchRules = false;
  const output = rules.map((line, index) => {
    const rule = RuleParser.parse(line);
    if (rule.exception || !['ScriptletInjectionRule', 'JsInjectionRule'].includes(rule.type)) {
      throw new Error(`Unsupported YouTube rule ${index + 1}`);
    }
    const domains = rule.domains.children.map(domain => {
      if (domain.exception || !supportedDomains.some(root => domain.value === root || domain.value.endsWith('.' + root))) {
        throw new Error(`Unexpected YouTube domain: ${domain.value}`);
      }
      return domain.value;
    });
    if (!domains.length) throw new Error('Unscoped YouTube rule');
    let condition = `${JSON.stringify(domains)}.some(matchesHost)`;
    for (const modifier of rule.modifiers?.children ?? []) {
      if (modifier.name.value !== 'path' || modifier.exception || modifier.value?.value !== '/tv') {
        throw new Error('Unsupported YouTube rule modifier');
      }
      condition += ' && location.pathname.includes("/tv")';
    }
    const code = rule.type === 'JsInjectionRule' ? rule.body.value : rule.body.children.map(parameters => {
      const [name, ...args] = parameters.children.map(parameter => QuoteUtils.removeQuotesAndUnescape(parameter.value));
      if (name === 'json-prune-fetch-response') {
        const [fields, required, matcher] = args;
        const fieldsList = fields?.split(' ');
        if (args.length !== 3 || required !== '' || !/^\/.+\/$/.test(matcher)
            || !fieldsList.every(path => /^\w+(?:\.\w+)*$/.test(path))) {
          throw new Error('Unsupported YouTube fetch rule');
        }
        hasFetchRules = true;
        const pattern = new RegExp(matcher.slice(1, -1));
        const paths = fieldsList.map(field => field.split('.'));
        return `fetchRules.push({ pattern: new RegExp(${JSON.stringify(pattern.source)}), paths: ${JSON.stringify(paths)} });`;
      }
      let definition = scriptletDefinitions.get(name);
      if (!definition) {
        const fn = scriptlets.getScriptletFunction(name);
        if (typeof fn !== 'function') {
          throw new Error(`Unsupported AdGuard scriptlet: ${name}`);
        }
        definition = { identifier: `ffoxScriptlet${scriptletDefinitions.size}`, code: fn.toString() };
        scriptletDefinitions.set(name, definition);
      }
      const source = {
        name,
        args,
        engine: 'extension',
        version: SCRIPTLETS_VERSION,
        verbose: false,
        uniqueId: 'ffox-youtube-' + index,
      };
      return `${definition.identifier}(${JSON.stringify(source)}, ${JSON.stringify(args)});`;
    }).join('\n');
    return `if (${condition}) { try { ${code}\n } catch (error) { console.warn("FFox YouTube rule ${index + 1} failed", error); } }`;
  });
  const definitions = Array.from(
    scriptletDefinitions.values(),
    ({ identifier, code }) => `const ${identifier} = ${code};`
  ).join('\n');
  return `(() => {
    if (location.protocol !== 'https:' && location.protocol !== 'http:') return;
    const host = location.hostname.toLowerCase();
    const matchesHost = domain => host === domain || host.endsWith('.' + domain);
    if (!${JSON.stringify(supportedDomains)}.some(matchesHost)) return;
    ${hasFetchRules ? 'const fetchRules = [], { parse, stringify } = JSON;' : ''}
    ${definitions}
    ${output.join('\n')}
    ${hasFetchRules ? `(${installFetchFilter})(fetchRules, parse, stringify);` : ''}
  })();`;
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const rules = readFileSync(new URL('youtube-filter-rules.txt', sourceDirectory), 'utf8');
  const license = readFileSync(new URL('LICENSE', sourceDirectory), 'utf8');
  const output = new URL('../firefox-ios/Client/Assets/YouTubeAdBlocking.js', import.meta.url);
  const content = `/*! AdGuard Scriptlets ${SCRIPTLETS_VERSION}, AdGuard YouTube filters, and uBlock Origin uAssets.\n${license}\n*/\n${compileYouTubeRules(rules)}`;
  if (!existsSync(output) || readFileSync(output, 'utf8') !== content) {
    writeFileSync(output, content);
    console.log(`Generated ${fileURLToPath(output)}`);
  }
}
