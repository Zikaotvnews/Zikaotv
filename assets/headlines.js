// The complete feed is rendered into index.html at publication time.
// JavaScript is only a progressive enhancement for the section filters.
const feed = document.querySelector('#headlines');
const nav = document.querySelector('nav[aria-label="News sections"]');
const labels = new Map([...nav.querySelectorAll('a')].map(a => [
  new URL(a.href).searchParams.get('section') || '', a
]));
const requested = new URL(location.href).searchParams.get('section') || '';
const active = labels.has(requested) ? requested : '';

for (const [key, a] of labels) {
  if (key === active) a.setAttribute('aria-current', 'true');
  else a.removeAttribute('aria-current');
}
if (active) {
  const label = labels.get(active).textContent;
  document.querySelector('#top').textContent = label + ' news';
  document.title = label + ' news | Zikao TV';
}

let visible = 0;
for (const card of feed.children) {
  card.hidden = !!active && card.dataset.section !== active;
  if (!card.hidden) visible++;
}
document.querySelector('#feed-empty').hidden = visible !== 0;
