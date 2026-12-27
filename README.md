# Zikao TV publishing

The website is a static GitHub Pages site. The live homepage, article permalinks, archive, sitemap, and existing category navigation remain unchanged in structure.

## Adding a routine story

1. Create the approved article at `updates/<slug>/index.html` and its credited cover (if applicable). Keep the exact canonical URL in the article. The cover's `img` includes real width, height and descriptive alt text.
2. Add an entry **at the start** of `#routine-stories` in `updates/index.html`. Each entry includes its direct link, title, summary, `time datetime="YYYY-MM-DD"`, category, and the cover path, alt and credit when an image exists. The archive is the source of truth; preserve its newest-first order for entries published on the same day.
3. Add the article to `sitemap.xml`.
4. From the checkout root, regenerate and check the homepage before committing:

   ```sh
   python3 scripts/render_homepage.py
   python3 scripts/render_homepage.py --check
   python3 -m unittest discover -s tests -v
   python3 tests/check_static_http.py
   node tests/check_section_filters.js
   ```

5. Stage the new article, cover if applicable, archive, sitemap **and generated `index.html` together** in the same publication commit. Confirm the base branch has not advanced; if it has, rebase/re-run against the newest archive before publishing. Do not publish an archive update alone or edit generated cards by hand. The generator fails before writing if links, sitemap, dates, or required cover metadata are invalid.

The generator requires only Python 3. It preserves old archive cards exactly, merges all cards in reverse date order (stable same-day archive order), and uses the existing card classes, cover alt text and credits. The two latest update covers load eagerly; older covers are lazy-loaded. Stories without a cover remain text-only. Category query links use JavaScript only to hide/show cards; no archive fetch or DOM reconstruction is required. Without JavaScript the full chronological feed is visible.

## Automated publishers

The site currently receives routine stories through the existing publishing automation. After the homepage change is approved and merged, update that process to run the generator and its check on the **same staged working tree** as each future article. Include and verify the resulting homepage in the same Git commit as the article, cover, archive and sitemap, before fast-forwarding the production branch. This avoids a second deploy, delayed Actions writes and stale generated links. If generation or validation fails, stop the publication and retain the previous live site.

## UI regression checks

The Node test uses the actual generated homepage data and the shipped JavaScript in a DOM-contract test; it does not require npm packages or a browser. The optional visual browser test uses Python Playwright and Chromium; it serves the local checkout on loopback. It tests all category filters, desktop/mobile, JavaScript disabled, direct story navigation and the absence of any runtime archive request. Install Playwright and Chromium if not already available. Set `CHROMIUM_PATH` to a local Chromium executable to use it instead of the bundled browser.

```sh
python3 tests/check_homepage_browser.py
```

A crawlable static HTML link makes discovery less dependent on JavaScript rendering; it does not guarantee Google indexing or rankings.
