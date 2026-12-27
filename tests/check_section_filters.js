// Run the actual shipped browser script against the actual homepage card data.
// No browser or npm dependencies: exercise the DOM contract in a Node VM.
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const assert = require('node:assert/strict');
const {execFileSync} = require('node:child_process');
const root = path.resolve(__dirname, '..');
const python = process.env.PYTHON || 'python3';
const data = JSON.parse(execFileSync(python, ['-c', `
import json, sys
from pathlib import Path
root = Path(sys.argv[1])
sys.path.insert(0,str(root/'scripts'))
from render_homepage import Parser
doc = Parser((root/'index.html').read_text(encoding='utf-8')).root
feed = next(n for n in doc.walk('div') if n.attrs.get('id') == 'headlines')
nav = next(n for n in doc.walk('nav') if n.attrs.get('aria-label') == 'News sections')
print(json.dumps({'sections':[{'href':a.attrs['href'], 'text':a.text()} for a in nav.walk('a')],
 'cards':[{'section':c.attrs['data-section'], 'href':next(c.walk('a')).attrs['href']} for c in feed.walk('article')]}))
`, root], {encoding: 'utf8'}));
const script = fs.readFileSync(path.join(root, 'assets/headlines.js'), 'utf8');

function verify(requested, {empty = false} = {}) {
  const origin = 'https://zikaotv.com.ng';
  const links = data.sections.map(s => ({
    href: new URL(s.href, origin).href,
    textContent: s.text,
    attrs: {},
    setAttribute(k, v) { this.attrs[k] = v; },
    removeAttribute(k) { delete this.attrs[k]; }
  }));
  const cards = data.cards.map(c => ({dataset: {section: empty ? 'other' : c.section}, hidden: false}));
  const feed = {children: cards};
  const nav = {querySelectorAll: () => links};
  const heading = {textContent: 'All news'};
  const message = {hidden: true};
  const document = {
    title: 'Zikao TV | Nigeria, world, business and sports news',
    querySelector(s) {
      const known = {'#headlines': feed, 'nav[aria-label="News sections"]': nav,
        '#top': heading, '#feed-empty': message};
      assert.ok(known[s], 'Unexpected selector: ' + s);
      return known[s];
    }
  };
  // Any attempt to fetch /updates/ or reconstruct the DOM would fail here.
  vm.runInNewContext(script, {document, URL, location: {href: origin + requested}});
  const param = new URL(requested, origin).searchParams.get('section') || '';
  const matched = data.sections.find(s => (new URL(s.href, origin).searchParams.get('section') || '') === param);
  const active = matched ? param : '';
  assert.equal(links.filter(a => a.attrs['aria-current'] === 'true').length, 1);
  assert.equal(links.find(a => a.attrs['aria-current'] === 'true').href,
    new URL(matched ? matched.href : '/', origin).href);
  const expected = cards.filter(c => !active || c.dataset.section === active).length;
  assert.equal(cards.filter(c => !c.hidden).length, expected);
  for (const card of cards) assert.equal(card.hidden, !!active && card.dataset.section !== active);
  assert.equal(message.hidden, expected !== 0);
  if (active) {
    assert.equal(heading.textContent, matched.text + ' news');
    assert.equal(document.title, matched.text + ' news | Zikao TV');
  } else {
    assert.equal(heading.textContent, 'All news');
  }
  console.log(`PASS ${requested}${empty ? ' (empty fixture)' : ''}: ${expected} visible cards`);
}
for (const section of data.sections) verify(section.href);
verify('/?section=not-a-category');
verify('/?section=transport', {empty: true});
console.log('All filter DOM-contract scenarios passed; no runtime archive request.');
