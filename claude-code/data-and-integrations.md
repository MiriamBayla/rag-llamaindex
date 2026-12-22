# Data and integrations: Holy Bagel RBS website

## Database

The website has no database. There are no tables, fields, schemas or migrations. No database change was made, in the last month or at any other time, as far as the source shows.

## Where data is kept

| Data | Location | Kept until |
|---|---|---|
| Business details and hours | `CONFIG` in `index.html` | The file is edited |
| Flavors, spreads, catering items, prices | `DATA` in `index.html` | The file is edited |
| Interface text | `I18N` in `index.html` | The file is edited |
| Chosen language | Browser `localStorage`, key `hb-lang` | The visitor clears it |
| Catering cart | Browser `localStorage`, key `hb-cart` | The order is sent or cleared |
| Orders and messages | Email only | Managed in the mailbox |

## Structure of DATA

- `flavors` and `spreads`: pairs of English and Hebrew names
- `combos`: objects with `en`, `he` and price `p`
- `groups`: a name in each language, an optional note, and `items`
- Each group item is a list: English name, Hebrew name, English detail, Hebrew detail, price

## Contents of a catering order email

Name, phone, pickup date and time, event type, guests if given, heating and cutting choices if there are hot dishes, the item list with prices, the estimated total, and comments. The email is written in the language the customer was using.

## Outside services

| Service | Used for |
|---|---|
| External ordering site (`tbit.be` link) | Café menu, café prices and regular orders |
| EmailJS | Sending catering orders and messages |
| Gmail compose link | Backup way to send a form |
| Google Fonts | Secular One and Assistant |
| Waze and Google Maps | Directions |
| Instagram and Facebook | Café updates |
| Café's PDF on `holybagelrbs.com` | Printable catering order form |

## Environment variables

There are none. All settings are in `CONFIG`.

## Dependencies

There are no installed packages. The site loads fonts from Google and calls the EmailJS web address directly, without the EmailJS library.
