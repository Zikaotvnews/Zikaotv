const feed = document.querySelector('#headlines');
const nav = document.querySelector('nav[aria-label="News sections"]');
const labels = new Map([...nav.querySelectorAll('a')].map(a => [ new URL(a.href).searchParams.get('section') || '', a ]));
const requested = new URL(location.href).searchParams.get('section') || '';
const active = labels.has(requested) ? requested : '';
function filterFeed() {
  let visible = 0;
  for (const card of feed.children) {
    card.hidden = !!active && card.dataset.section !== active;
    if (!card.hidden) visible++;
  }
  document.querySelector('#feed-empty').hidden = visible !== 0;
}
function setupSection() {
  for (const [key,a] of labels) {
    if (key === active) a.setAttribute('aria-current','true');
    else a.removeAttribute('aria-current');
  }
  if (active) {
    const label=labels.get(active).textContent;
    document.querySelector('#top').textContent=label+' news';
    document.title=label+' news | Zikao TV';
  }
}
function makeCard(s) {
  const a=s.querySelector('h2 a'), date=s.querySelector('time'), summary=s.querySelector('p');
  const href=a?.getAttribute('href'), value=date?.getAttribute('datetime');
  if (!href || !/^\/updates\/[a-z0-9-]+\/$/.test(href) || !/^\d{4}-\d{2}-\d{2}$/.test(value||'')) return null;
  const category=s.dataset.category || 'Nigeria';
  const kind=category.toLowerCase().split(/\s*·\s*/)[0].trim();
  const section=labels.has(kind)?kind:'nigeria';
  const card=document.createElement('article'), link=document.createElement('a'), copy=document.createElement('div');
  card.className='feed-card';
  card.dataset.date=value; card.dataset.section=section;
  link.href=href; copy.className='headline-copy';
  const cover=s.dataset.cover;
  if (cover && /^\/updates\/[a-z0-9-]+\/cover\.(?:svg|webp|jpe?g|png)$/.test(cover)) {
    const img=document.createElement('img');
    img.className='cover'; img.src=cover; img.alt=s.dataset.coverAlt || ''; img.width=1000; img.height=667;
    img.loading='lazy'; link.append(img);
    if (s.dataset.coverCredit) {
      const credit=document.createElement('span');
      credit.className='photo-credit'; credit.textContent=s.dataset.coverCredit; link.append(credit);
    }
  } else {
    card.classList.add('feed-text');
  }
  const tag=document.createElement('span'); tag.className='kicker'; tag.textContent=category;
  const title=document.createElement('h2'); title.textContent=a.textContent;
  const text=document.createElement('p'); text.textContent=summary?.textContent || '';
  const meta=document.createElement('div'); meta.className='meta'; meta.append(date.cloneNode(true));
  copy.append(tag,title,text,meta); link.append(copy); card.append(link);
  return card;
}
async function refreshFeed() {
  const res=await fetch('/updates/',{credentials:'same-origin'});
  if(!res.ok)return;
  const doc=new DOMParser().parseFromString(await res.text(),'text/html');
  const current=[...doc.querySelectorAll('#routine-stories article.entry')].map(makeCard).filter(Boolean);
  if (!current.length) return;
  const seen=new Set();
  const ordered=[...current,...feed.children].filter(card=>{
    const href=card.querySelector('a').getAttribute('href');
    if(seen.has(href))return false;
    seen.add(href);return true;
  }).sort((a,b)=>b.dataset.date.localeCompare(a.dataset.date));
  feed.replaceChildren(...ordered); filterFeed();
}
setupSection(); filterFeed();
refreshFeed().catch(()=>{});
