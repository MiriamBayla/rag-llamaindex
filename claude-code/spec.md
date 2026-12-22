# Specification: Holy Bagel RBS website

## Goals

- Show that the café is kosher, where it is, and whether it is open now.
- Lead visitors to online ordering from every page.
- Let customers build and send a catering order without a phone call first.
- Serve English and Hebrew speakers equally.

## Pages

The site is a single page with four views, chosen by the address hash.

| View | Hash | Content |
|---|---|---|
| Home | `#home` | Slideshow, open status, kashrut bar, facts, flavors, hours, catering teaser, delivery, Instagram |
| Menu | `#menu` | Bagel flavors and spreads, café categories, link to the full menu |
| Catering | `#catering` | Combos, trays, order steps, cancellation policy, order form |
| Contact | `#contact` | Address, phone, email, hours, kashrut details, message form |

An unknown hash shows Home.

## Café ordering

Regular café orders are not handled by this site. Every "Order online" button opens the external ordering site at the address in `CONFIG.orderUrl`. The full café menu and its current prices are also there, not on this site.

## Opening hours

| Day | Hours (Israel time) |
|---|---|
| Sunday to Thursday | 7:30 am to 7:30 pm |
| Friday | 8:00 am to 1:00 pm |
| Shabbat | Closed |

The "Open now" sign is recalculated every 60 seconds. From Friday closing time until the end of Saturday it shows "Shabbat shalom! We reopen Sunday at 7:30 am".

## Bagel flavors and spreads

There are eight flavors: plain, everything, sesame, onion, poppy seed, garlic, salt, and cinnamon raisin. Every flavor comes in white or whole wheat. Visitors can switch between the two and the drawings change color.

There are eight spreads: cream cheese, garlic and dill cream cheese, olive cream cheese, vegetable cream cheese, smoked salmon cream cheese, tuna salad, light tuna salad, and egg salad.

## Catering combos and prices

| Combo | Price |
|---|---|
| 12 bagels with 500 g cream cheese | ₪140 |
| 12 bagels with 250 g cream cheese and 250 g tuna or egg salad | ₪145 |
| 12 bagels with 500 g tuna or egg salad | ₪150 |
| Small vegetable platter, 10 bagels, 250 g cream cheese and 250 g tuna or egg salad | ₪195 |
| Sandwich platter: 10 sandwiches, cut in half | ₪320 |

## Catering trays and prices

| Group | Items |
|---|---|
| Hot dishes (9×13 pans) | Lasagna ₪195, quiche ₪190, creamed potatoes ₪170, baked ziti ₪170, fettuccine Alfredo ₪170 |
| Salads (2 liters each) | Caesar ₪110, Greek ₪110, pasta ₪110, Israeli ₪105 |
| Fish and cheese | Salmon fillet ₪290, smoked salmon platter ₪200, mini quiche platter ₪200, hard cheese platter ₪150 |
| Bagels, spreads and sweets | Dozen bagels ₪88, cream cheese ₪60, tuna or egg salad ₪70, soup ₪40 per liter, mini muffin platter ₪115, round cheesecake ₪290 |

## Catering cart rules

- The quantity of an item is between 0 and 99.
- Soup has a minimum of 4 liters. The first tap on + adds 4, and going below 4 removes the soup.
- The total is an estimate. The café confirms the final total by phone.
- "Heat" and "Cut" checkboxes appear only when the cart contains a hot dish.
- The cart is saved in the visitor's browser and is emptied after an order is sent successfully.

## Pickup date and time rules

- The list offers up to 75 open days and skips closed days, so Shabbat is never offered.
- Today is offered only until one hour before closing.
- Times are in 30-minute steps. The last one is 30 minutes before closing.
- For today, the first time is at least one hour from now.

## Catering form fields

Required: name, phone, pickup date, pickup time, type of event, and at least one item in the cart. Optional: number of guests, heating and cutting, comments.

Types of event: bris, kiddush or simcha, office or meeting, family gathering, something else.

## Contact form fields

Required: name and message. Optional: phone. If a phone number is entered, it must look valid.

## Cancellation policy

Cancelling within 48 hours of pickup costs 50% of the order. Orders cannot be cancelled within 24 hours of pickup. This is text only. The site does not process payments or cancellations.

## Out of scope

The source contains no user accounts, online payment, admin screen, database or order history.
