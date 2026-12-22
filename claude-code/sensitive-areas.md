# Sensitive areas: Holy Bagel RBS website

These areas need extra care. The severity is an assessment made while reading the source, not a rating written by the café.

## WARN-01: Order email address (high)

`CONFIG.orderEmail` is the address passed to EmailJS for catering orders and messages. After any change to it or to the EmailJS template, send a test order and check that it arrives.

## WARN-02: Opening hours and Shabbat (high)

`CONFIG.hours` controls the "Open now" sign, the hours tables and the pickup times. Shabbat must stay `null`, which means closed. The footer shows Sunday's hours for all of Sunday to Thursday, so different weekday hours also need a footer change.

## WARN-03: Kashrut wording (high)

The site names the certification: Badatz Mehadrin, Rav Avraham Rubin. Do not edit, translate again or shorten this text without the café's approval. The name appears in `CONFIG.kashrutAgency`, in several `I18N` texts, in the round seal drawing and in the stamp image. All must match.

## WARN-04: Order of catering items (high)

Cart items are identified by their position in `DATA`, for example `c0` or `g3i3`. Moving, inserting or deleting an item can turn a customer's saved cart into different products. Two rules also depend on position: the 4-liter soup minimum is tied to group 3, item 3 (counting from 0), and "hot dishes" is tied to group 0. Add new items at the end of a group, or first give items permanent IDs.

## WARN-05: Prices (medium)

Prices are written in `DATA` and also appear in the café's printable PDF order form, which is a separate file. Update both when prices change.

## WARN-06: Text in two languages (medium)

Changing only English leaves the Hebrew version with old information. This matters most for hours, prices, the cancellation policy and kashrut.

## Recurring technical limits

- **No server:** there is no backend and no database. Never put a private key or password in `index.html`.
- **Email only:** orders and messages are kept in the mailbox, not on the site.
- **One large file:** all code and images share `index.html`, so check the whole site after every change.
