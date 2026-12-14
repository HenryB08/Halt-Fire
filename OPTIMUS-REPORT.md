# Operation OPTIMUS — maintenance report (December 2026)

Baseline: production at `d34bd70`. Delivered in PR #88 (merge `e6c6f8e`) plus a follow-up PR.
Rollback: revert the merge commit(s), or reset to `d34bd70`.

## Measured results — Lighthouse 12.8 lab data, live site

These are lab runs (simulated throttling: "mobile" = Moto G-class device on slow 4G; "desktop" = desktop preset), run from a cloud sandbox through a proxy, one run per page.
They are **not** real-user Core Web Vitals (field data). Field data appears in Search Console after about 28 days.

| Page | Perf mobile (before → after) | LCP mobile | Perf desktop | Accessibility | Page weight (desktop) |
|---|---|---|---|---|---|
| Home | 69 → 95 | 10.6 s → 2.8 s | 86 → 100 | 95 → 97* | 8.6 MB → 1.3 MB |
| Fire Dept | 71 → 99 | 6.3 → 2.1 s | 80 → 100 | 89 → 100 | 3.7 MB → 0.35 MB |
| Consumer | 81 → 96 | 4.5 → 2.6 s | 84 → 100 | 96 → 100 | 5.9 MB → 0.64 MB |
| Industrial | 72 → 99 | 6.3 → 1.8 s | 88 → 100 | 88 → 100 | 6.8 MB → 0.58 MB |
| Professional | 71 → 98 | 7.5 → 2.1 s | 83 → 100 | 91 → 100 | 3.5 MB → 0.38 MB |
| SDS | 74 → 99 | 14.1 → 1.5 s | 85 → 100 | 88 → 100 | 2.5 MB → 0.21 MB |
| Science | 92 → 99 | 3.2 → 1.7 s | 85 → 100 | 96 → 100 | 2.7 MB → 0.33 MB |
| About | 83 → 98 | 4.6 → 2.4 s | 82 → 100 | 96 → 100 | 2.9 MB → 0.48 MB |
| Retailers | 69 → 97 | 17.1 → 2.1 s | 76 → 100 | 91 → 100 | 8.4 MB → 0.73 MB |
| Contact | 73 → 100 | 5.9 → 1.8 s | 98 → 100 | 93 → 100 | 3.3 MB → 0.61 MB |

Best Practices and SEO were 100 before and after on all pages. CLS stayed at or below 0.016 and is now 0 everywhere.

\* Home 97 came from the slider dots' tap size. The follow-up PR fixes it, and it scores 100 in a local run.

Other checks:
- 13 pages × 3 viewports in Chromium: 0 JavaScript errors, 0 horizontal overflow, 0 duplicate IDs, 0 broken local images.
- Every sitemap URL and local asset returns 200.
- Content-Security-Policy: 0 violations.
- Only Chromium was tested; WebKit and Firefox were not available.

## What was done

- **Legacy dependencies removed.** 89 images and icons, 10 PDFs and all fonts that loaded from gogreenfire.com (Virtual Webster WordPress), Mailchimp and Webflow CDNs are now in this repo. PDFs are byte-identical; images are visually identical, as WebP. Image payload went from about 20 MB to 3 MB. The site keeps working if the legacy hosting is switched off.
- **Performance.**
  - Each page preloads its own hero image (the homepage was preloading the wrong slide).
  - Inactive slider backgrounds load after the page.
  - Images are sized to their display, with width/height set.
  - Fonts are self-hosted with no render-blocking Google Fonts CSS.
  - The scroll handler is throttled.
- **Bugs fixed.**
  - FAQ items now open, and long answers are no longer cut off.
  - Mobile-menu links are real links.
  - Duplicate dead certificate-modal code removed.
- **Accessibility.**
  - Certificate modal behaves as a dialog: focus moves in, Escape closes, focus returns.
  - FAQ works from the keyboard.
  - Form labels are linked to their fields, and a visible keyboard focus outline is added.
  - Heading order corrected, and the comparison table has header cells.
  - Tap targets are at least 24px.
  - Carousels pause for visitors who prefer reduced motion.
  - Small visible adjustments: one 10px label colour (#EA0029 → #ff3b4f), underlines on 4 inline text links, and slider dot spacing.
- **Security.** Meta Content-Security-Policy on every page, and a honeypot field on forms against spam bots. No secrets or unsafe DOM writes were found.
- **SEO and structured data.**
  - Branded 404 page and `/favicon.ico`.
  - Sitemap dates refreshed.
  - Product schema gains on-page images and a manufacturer link to the Organization.
  - The earlier `aggregateRating` (4.9 / 2,500) had already been removed in PR #84. No source for those figures could be verified, so no rating, review, price or offer markup is published.
- **Maintenance.** `scripts/health_check.py` and the *Site health* GitHub Action: static checks on every push and PR, plus a live check monthly. Conventions are in `MAINTENANCE.md`.

## Open items needing action outside this repo

1. **Legacy GreenFire redirects (Cloudflare / WordPress).**
   - Seven gogreenfire.com pages still serve old content instead of redirecting: `/greenfire-sds-sheets/`, `/greenfire-product-cut-sheets/`, `/greenfire-pro-defense/`, `/greenfire-product-order-form/`, `/greenfire-request-a-quote/`, `/greenfire-events-2024/`, `/greenfire-uk-pricing/`.
   - A few redirects take two hops.
   - The WordPress sitemap still lists URLs that redirect.
   - About 74 `/newsroom/` posts are still served by WordPress on Virtual Webster hosting. That was intentional, but it is the remaining dependency on that host.
   - Needs: whoever controls the gogreenfire.com Cloudflare and WordPress accounts.
2. **Utility Contractor info sheet.** The original PDF URL now redirects to a web page, and the file was not found anywhere except inside the 479 MB media backup (which the Drive connector cannot download). The site currently offers it on request by email. Needs: the PDF, to restore a direct download.
3. **Analytics.** No analytics is installed, so there is no traffic or conversion baseline. Adding it needs your choice of tool and measurement ID (and a CSP update; see MAINTENANCE.md).
4. **Search Console** was not accessed (no credentials in this environment). Product results will still show the "offers, review or aggregateRating" warning. That is expected: those fields belong on the Shopify store (`get.haltfire.com`), where real prices live.
5. **Shopify store** `get.haltfire.com` was unreachable from the test environment. The purchase links were checked as unchanged, but checkout was not exercised.
6. **Security headers** (clickjacking protection `frame-ancestors`, Permissions-Policy) can't be set on GitHub Pages. They would need Cloudflare or another proxy in front of haltfire.com.
7. **Documents.** The consumer-product SDS gap and the MCFWA pH discrepancy flagged in `SDS-LINK-AUDIT.md` still need R&D. No technical documents were changed.
