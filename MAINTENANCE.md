# haltfire.com — maintenance guide

Static site on GitHub Pages (custom domain via `CNAME`, served through Fastly).
`main` is production: a push to `main` is live within a few minutes.

## Layout

| Path | Contents |
|---|---|
| `*.html` | One self-contained page each (inline CSS + JS). No build step. |
| `img/` | All site imagery, self-hosted. WebP sized to display need; small icons kept as PNG/SVG. `halt-fire-social-share.jpg` is the Open Graph image, `halt-fire-logo.png` the JSON-LD logo. |
| `docs/` | Brochures and SDS PDFs (original files, original names). `MFWA-SDS-2026.pdf` and `SJFD-MCWA-Training-2026.pdf` stay at the root because external links point there. |
| `fonts/` | Self-hosted variable WOFF2 (Fugaz One, Montserrat 400–700, Raleway 500–800). `@font-face` is inlined at the top of each page's first `<style>`. |
| `404.html` | Branded not-found page (noindex). Uses root-absolute paths because it is served at any URL. |
| `scripts/health_check.py` | Site health check (below). |
| `.github/workflows/site-health.yml` | Runs the check on every push/PR, plus a monthly live check. |
| `_config.yml` | Keeps internal docs (`*.md` reports, `scripts/`) off the public website. Add new internal files to its `exclude` list. |

Nothing on the site loads from gogreenfire.com, Mailchimp or Webflow any more.
The only third-party origins are `get.haltfire.com` (Shopify store links and two
review images) and `formspree.io` (form submissions).

## Monthly health check

```
python3 scripts/health_check.py          # static: links, anchors, assets, metadata, JSON-LD, sitemap, secrets
python3 scripts/health_check.py --live   # also checks every sitemap URL and asset on https://haltfire.com
```

The GitHub Action runs the same thing automatically: static on every push and
pull request, live on the 1st of each month (or via *Actions → Site health → Run
workflow*). It only reports; it never changes the site.

For a deeper monthly review, also run Lighthouse (mobile) on `/`, `/consumer.html`,
`/industrial.html` and `/firedept.html`, and check Search Console's Pages, Core
Web Vitals and Enhancements reports.

## Rules that keep the site healthy

- **Content Security Policy.** Every page has a `<meta http-equiv="Content-Security-Policy">`.
  Adding a new third-party script, font, image host, iframe (e.g. YouTube embed) or
  form endpoint requires adding that origin to the policy on the affected pages,
  or the browser will block it. Adding analytics (e.g. Google Analytics) means
  adding its script and `connect-src` origins.
- **No hard-coded prices, ratings or review counts** in markup or JSON-LD. Prices
  live in Shopify (`get.haltfire.com`), which is where Offer markup belongs. Add
  `aggregateRating`/`review` only with a verifiable source that is also visible on
  the page. The health check warns if these fields appear.
- **Images.** Put new images in `img/`, convert to WebP at no more than 2× their
  largest displayed width, and give every `<img>` `width`/`height` (natural size)
  and `alt` (`alt=""` if decorative). Below-the-fold images get `loading="lazy"`.
  The rule `:where(img[width][height]){width:auto;height:auto}` keeps CSS sizing
  in charge, so the attributes only reserve space.
- **Hero images** are preloaded per page (`<link rel="preload" as="image" … fetchpriority="high">`).
  If a page's hero image changes, update its preload.
- **Headings.** One `<h1>` per page; don't skip levels.
- **Forms** post to Formspree via `submitForm()`. Each field needs a `<label for>`
  matching its `id`; keep the hidden `_gotcha` honeypot field.
- **Sitemap.** Update `<lastmod>` in `sitemap.xml` when a page changes materially.
- **Motion.** Sliders and auto-advancing carousels stop when the visitor prefers
  reduced motion or the tab is hidden; keep that behaviour on new animations.

## Things outside this repository

- Legacy GreenFire redirects (gogreenfire.com → haltfire.com) live in Cloudflare
  and the GreenFire WordPress install; see `OPTIMUS-REPORT.md` for the open items.
- HTTP response headers (HSTS, caching) are set by GitHub Pages and can't be
  changed from here. `frame-ancestors` (clickjacking protection) needs a header,
  so it would require putting a CDN/proxy such as Cloudflare in front of the site.
