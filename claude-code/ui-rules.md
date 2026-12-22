# UI rules: Holy Bagel RBS website

## Main colors

The main color of the design is yellow, `#F7B71D` (variable `--yolk`). It fills the header and page headings, and it is the browser theme color. The main action color is red, `#B3242A` (variable `--red`).

| Variable | Color | Use |
|---|---|---|
| `--yolk` | `#F7B71D` | Main brand color: header, page headings, combo cards |
| `--yolk-soft` | `#FFE6A0` | Soft highlights and notices |
| `--red` | `#B3242A` | Action buttons, header border, catering section |
| `--red-deep` | `#861A1F` | Button hover and shadow |
| `--mustard` | `#CFB015` | Delivery section |
| `--sky` | `#1F8FC4` | Keyboard focus outline |
| `--ink` | `#3B2314` | Main text, dark brown |
| `--bg` | `#FFF8EA` | Page background, cream |

## Text on yellow

Never put white text on yellow. White on `#F7B71D` has a contrast of only 1.8 to 1. Use dark brown `--ink-fixed`, which gives 8.2 to 1. White text on red is fine at 6.6 to 1.

## Dark mode

The site follows the device's dark mode. The background becomes `#22150D` and the text `#FBEBD0`. Sections that stay yellow or cream must use the `-fixed` text colors, because `--ink` turns light in dark mode.

## Fonts

- Headings: Secular One
- Body text: Assistant

## Languages

The interface is available in two languages: English and Hebrew. English is the default. No other language exists in the source.

- Never write visible text only in the HTML. Add a key to both `en` and `he` in `I18N`.
- Connect text with `data-i18n`, and attributes such as `alt` and `aria-label` with `data-i18n-attr`.
- The printable catering order form is in English only, and the Hebrew button says so.

## RTL rules

There is one consistent RTL rule: Hebrew is always right-to-left and English is always left-to-right. `applyI18n` sets `dir` on the whole page.

- Use logical CSS properties, such as `margin-inline-start` and `inset-inline-end`, instead of left and right.
- Gradients and sideways animations do not flip by themselves. Add a `[dir="rtl"]` version, as the hero shade and the food ribbon do.
- Keep phone numbers, hours and the Instagram name left-to-right with `dir="ltr"`, inside `<bdi>` where needed.
- The delivery car stays left-to-right in both languages.
- In Hebrew the shekel sign comes after the number (`140 ₪`). In English it comes before (`₪140`).
- Hours use the 24-hour clock in Hebrew and am/pm in English.

## Phone layout

- At 900 px and below, the menu closes into a menu button.
- At 760 px and below, a fixed bar with Order, Call and Directions appears at the bottom.
- The catering total bar must sit above that fixed bar.
- Standard buttons are at least 48 px high.

## Accessibility

- Keep the "Skip to content" link and the visible focus outline.
- Changing view moves the keyboard focus to the new page heading.
- Form errors appear next to the field and set `aria-invalid`.
- Decorative images have an empty `alt`. Meaningful images have translated `alt` text.

## Motion

All decorative motion must stop when the visitor prefers reduced motion. This covers the slideshow, food ribbon, spinning bagels and delivery car.
