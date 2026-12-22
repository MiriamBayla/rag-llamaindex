# CLAUDE.md: Holy Bagel RBS website

Guidance for Claude Code when working on the Holy Bagel RBS website.

## About these notes

These notes were written on 2026-12-22 by reading the finished website source (version `1793968504-bd07`). They were not recorded during development. There is no change log, so the dates of individual decisions are unknown. Where a reason is an inference and not stated in the source, the text says "Inferred".

## Project overview

Holy Bagel RBS is a kosher bagel café in Park Center, Ramat Beit Shemesh A. The website presents the café in English and Hebrew, sends café orders to an external ordering site, and takes catering orders through its own form.

## Tech stack

- One file, `index.html`, holds all the HTML, CSS and JavaScript (1,461 lines, about 1.2 MB, mostly embedded images).
- Plain JavaScript. There is no framework, package manager, build step or automated test suite in the source.
- Google Fonts: Secular One for headings and Assistant for body text.
- EmailJS sends the forms. There is no backend and no database.

## Where things are in index.html

| Part | Location | Purpose |
|---|---|---|
| `CONFIG` | line 791 | Phone, email, links, opening hours, email sending |
| `DATA` | line 820 | Flavors, spreads, catering items and prices |
| `I18N` | line 854 | All interface text in `en` and `he` |
| `HB` | line 958 | All behavior: status, cart, router, forms, slideshow |

## Working rules

- Change business details in `CONFIG`, and catering items and prices in `DATA`. Do not hard-code them in the HTML.
- Every new interface text needs both an `en` and a `he` entry in `I18N`.
- Check every visual change in English (LTR) and Hebrew (RTL), and on phone and desktop widths.
- Calculate opening hours in Israel time (`Asia/Jerusalem`), never in the visitor's time zone.
- Read `sensitive-areas.md` before changing hours, kashrut text, form sending or the order of catering items.

## How to check a change

Open `index.html` in a browser. Visit `#home`, `#menu`, `#catering` and `#contact`, switch the language, add a catering item, and check the total. Submitting a form sends a real email through EmailJS, so do that on purpose only.

## Other notes

- `spec.md`: what the site does
- `tasks.md`: finished work
- `decisions.md`: technical and design decisions
- `ui-rules.md`: colors, languages, RTL, accessibility
- `sensitive-areas.md`: what to be careful with
- `data-and-integrations.md`: data structure, storage and outside services
