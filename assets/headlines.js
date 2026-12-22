async function refreshHeadlines() {
  const wrap = document.querySelector('#headlines');
  const res = await fetch('/updates/', { credentials: 'same-origin' });
  if (!res.ok) return;
  const doc = new DOMParser().parseFromString(await res.text(), 'text/html');
  const stories = Array.from(doc.querySelectorAll('#routine-stories article.entry')).slice(0, 2);
  const cards = [];
  for (const s of stories) {
    const a = s.querySelector('h2 a'), date = s.querySelector('time'), summary = s.querySelector('p');
    const href = a?.getAttribute('href');
    if (!href || !/^\/updates\/[a-z0-9-]+\/$/.test(href)) continue;
    const card = document.createElement('article'), link = document.createElement('a'), copy = document.createElement('div');
    link.href = href; copy.className = 'headline-copy';
    const cover = s.dataset.cover;
    if (cover && /^\/updates\/[a-z0-9-]+\/cover\.(?:svg|webp|jpe?g|png)$/.test(cover)) {
      const img = document.createElement('img');
      img.className = 'cover'; img.src = cover; img.alt = s.dataset.coverAlt || ''; img.width = 1000; img.height = 667;
      link.append(img);
      if (s.dataset.coverCredit) {
        const credit = document.createElement('span');
        credit.className = 'photo-credit'; credit.textContent = s.dataset.coverCredit;
        link.append(credit);
      }
    }
    const tag = document.createElement('span'); tag.className = 'kicker'; tag.textContent = s.dataset.category || 'Latest';
    const title = document.createElement('h2'); title.textContent = a.textContent;
    const body = document.createElement('p'); body.textContent = summary?.textContent || '';
    const meta = document.createElement('div'); meta.className = 'meta';
    if (date) meta.append(date.cloneNode(true));
    copy.append(tag, title, body, meta); link.append(copy); card.append(link); cards.push(card);
  }
  if (cards.length) wrap.replaceChildren(...cards);
}
refreshHeadlines().catch(() => {});
