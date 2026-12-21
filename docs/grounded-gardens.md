# Grounded Gardens site

The v1 build of https://groundedgardens.us in Site Builder: the steps, the settings and all page content. Copy this file to plan v2, then edit the content in the copy.

- **v1 site:** http://localhost:4321/s/grounded-gardens
- **Index:** Grounded Gardens (`f10537bfd9fe`), 187 products from the public Shopify storefront
- **Console:** http://localhost:3001 · **Site Builder:** http://localhost:4321/sites

## Before you start v2

- **v2 needs new page addresses.** Page slugs are unique across all sites, so `shop` and `events` are taken by v1. This guide adds `-v2` to each slug.
- **v2 can reuse the index.** Import the catalog again only if you want a separate copy. Changes to the index's fields affect v1 too.
- **The Santa event (December 19) is over.** Replace it in the announcement bar, the Home hero button, the first Home feature card and both event lists.
- **v1 has one unfinished section.** The Visit section on the v1 Home page still has its sample text, so it doesn't appear on the live site. The intended content is under [Home, section 7](#7-image-and-text-visit).

Create the v2 file with the site and page addresses already changed:

```sh
sed -E -e 's#/s/grounded-gardens/([a-z0-9-]+)#/s/grounded-gardens-v2/\1-v2#g' \
  docs/grounded-gardens.md > docs/grounded-gardens.v2.md
```

| Page | v1 slug | v2 slug |
|---|---|---|
| Home | `grounded-gardens-home` | `grounded-gardens-v2-home` |
| Shop | `shop` | `shop-v2` |
| Events | `events` | `events-v2` |
| Club 727 | `club-727` | `club-727-v2` |
| The Art of Kokedama | `kokedama` | `kokedama-v2` |
| Café | `cafe` | `cafe-v2` |
| Visit | `visit` | `visit-v2` |

## Steps

Follow this order. The header's search needs a Shop page first, and the header and footer are built on Home before they are shared.

### 1. Index the products (skip if you reuse the index)

1. In the console, click **Add source** and name it.
2. Choose **Shopify** and enter `https://groundedgardens.us`. No token is needed.
3. Keep the default extensions and embedding model, then import.

### 2. Set up filters and chat fields

On the index, open **Configure → Fields**:

1. Turn on the facet for each field shoppers should filter by, such as `product_type` and `size`.
2. Add `product_type`, `tags`, `price`, `size` and `in_stock` to the chat context.
3. Set the **Price** field to `price`.

### 3. Create the site

1. In Site Builder → **Sites**, click **Start from "Home"** and name it `Grounded Gardens v2`. This creates the site and its Home page.
2. Under **Apply a theme to every page**, choose **Garden**.
3. Set **Default source for product rails** to the Grounded Gardens index.
4. Save.

### 4. Build the Shop page

1. Create a new page and choose the index under **What this page searches**.
2. Select the product grid, then set **Sidebar facets**, **Desktop: 4** cards per row, and **Enable chat**.
3. In page settings, set the title and slug, and paste the Custom CSS from [Shop](#shop-shop).
4. Choose **Search page** and select the v2 site.
5. Click **Customise sections**. Remove any header, footer and announcement bar, and edit the hero.
6. Publish.
7. In **Sites**, set the v2 site's **Search page** to the new Shop page and save.

If you reopen this page later, click **Edit blocks** to get back to the product grid. If the facet list is empty, select the index again.

### 5. Build the Home page

1. Open the v2 Home page and set **Site** to **None (stand-alone)**. A page inside a site can't have its own header or footer.
2. Add the announcement bar, header and footer.
3. Fill in the sections, remove **News**, and add the ones the starter doesn't have: the product rail, Club 727, Whatnot and the closing text. Move the rail above Visit.
4. Publish.

### 6. Share the header and footer

1. In **Sites**, set **Use the header, footer and announcement of** to the v2 Home page.
2. Set **Home page** to **First page** and save.
3. Open Home, remove its announcement bar, header and footer, set **Site** to the v2 site, and publish.

### 7. Build the other pages

For Events, Club 727, Kokedama and Café:

1. Create a new page and set the title and slug.
2. Choose **Content page** and select the v2 site.
3. Click **Customise sections**, clear the default sections, and add the ones listed below.
4. Publish.

For Visit, do the first two steps, apply the **About / Visit** template under **Page templates**, check that the title and slug are still right, then edit its sections and publish.

### 8. Finish and check

1. In **Sites**, set **Home page** to the v2 Home page and save.
2. Open http://localhost:4321/s/grounded-gardens-v2 and check:
   - every header, footer and button link opens a v2 page
   - no template text is left
   - Shop filters, search and chat work
   - the pages look right at phone width

## Known limits

- Template sections are marked "Sample: not live yet" and stay off the live page until you edit them or click **Use this text**.
- The site theme overrides a page's width setting. The Shop page uses Custom CSS to go full width.
- An `in_stock` filter shows "true" and "false" as its labels.
- Chat can leave out matching products, and it gave a wrong pet-safety answer in testing. Check its answers before you demo it.
- If publishing fails with "Custom CSS: undefined", look for a duplicate header or footer, or a header search with no Search page set.
- Images load from the groundedgardens.us theme and break if those files are removed there.

## Content

Links are shown as `label → address`.

### Shared on every page

#### Announcement bar

- **Layout:** rotating
- **Messages:**
  - Photos with Santa · Dec 19 · 11 AM–3 PM
  - The Art of Kokedama · Jan 16 & 17 · Reserve your spot
  - Club 727 · Join by the 10th for that month
  - Visit us · 727 W Francis Ave · Tue–Sun 8–4

#### Header

- **Layout:** logo-left
- **Store name:** Grounded Gardens
- **Logo image URL:** https://groundedgardens.us/cdn/shop/t/90/assets/gg-logo-mark.png
- **Links:**
  - Shop → /s/grounded-gardens/shop
  - Events → /s/grounded-gardens/events
  - Club 727 → /s/grounded-gardens/club-727
  - Kokedama → /s/grounded-gardens/kokedama
  - Café → /s/grounded-gardens/cafe
  - Visit → /s/grounded-gardens/visit
- **Cart link:** https://groundedgardens.us/cart
- **Search:** icon

#### Footer

- **Layout:** columns
- **Text:** © 2026 Grounded Gardens
- **Columns:**
  1. **Grounded Gardens**
     - **Text:** Plants, coffee, community, and growth — rooted in Spokane.
  2. **Visit**
     - **Text:** 727 W Francis Ave, Spokane, WA 99205 · Tuesday–Sunday 8 AM–4 PM, Monday closed · (509) 241-3189 · info@groundedgardens.us
  3. **Explore**
     - **Links:**
       - Shop plants → /s/grounded-gardens/shop
       - Café menu → /s/grounded-gardens/cafe
       - Club 727 → /s/grounded-gardens/club-727
       - Workshops & events → /s/grounded-gardens/events
       - Live auctions → https://www.whatnot.com/user/groundedgardens
- **Social links:**
  - Instagram → https://www.instagram.com/groundedgardensspokanewa/
  - Facebook → https://www.facebook.com/groundedgardenswa
  - Whatnot → https://www.whatnot.com/user/groundedgardens
- **Legal links:**
  - Privacy policy → https://groundedgardens.us/policies/privacy-policy
  - Refund policy → https://groundedgardens.us/policies/refund-policy
  - Shipping policy → https://groundedgardens.us/policies/shipping-policy
  - Terms of service → https://groundedgardens.us/policies/terms-of-service

### Home (`grounded-gardens-home`)

Sections in page order. The News section from the starter was removed.

#### 1. Hero

- **Eyebrow:** Grounded Gardens · Spokane
- **Title:** Plants. Coffee. Community. Growth.
- **Subtitle:** A neighborhood plant shop and café, with creative workshops, seasonal gatherings and community at our roots.
- **Image URL:** https://groundedgardens.us/cdn/shop/t/90/assets/gg-photo-hero-store.jpg
- **Buttons:**
  - Shop plants → /s/grounded-gardens/shop
  - Photos with Santa → /s/grounded-gardens/events
- **Small print:** 727 W Francis Ave · Spokane, WA 99205
- **Background:** plain
- **Title size:** xl

#### 2. Info strip

- **Items:**
  1. **Visit**
     - **Icon (emoji):** 📍
     - **Value:** 727 W Francis Ave · Spokane, WA 99205
     - **Link:** https://www.google.com/maps/search/?api=1&query=727+W+Francis+Ave+Spokane+WA+99205
  2. **Store hours**
     - **Icon (emoji):** 🕗
     - **Value:** Tuesday–Sunday · 8 AM–4 PM · Closed Monday
  3. **Café**
     - **Icon (emoji):** ☕
     - **Value:** Espresso, matcha, tea and grab-and-go
     - **Link:** /s/grounded-gardens/cafe
  4. **Call**
     - **Icon (emoji):** ☎
     - **Value:** (509) 241-3189
     - **Link:** tel:+15092413189

#### 3. Feature cards

- **Title:** Happening at Grounded Gardens
- **Cards:**
  1. **A little holiday magic.**
     - **Image URL:** https://groundedgardens.us/cdn/shop/t/90/assets/gg-santa-toys-for-tots.png
     - **Eyebrow:** Saturday · December 19
     - **Text:** Free photos with Santa, 11 AM–3 PM. We are collecting Toys for Tots donations through December 19. No purchase or donation required for photos.
     - **Link:** /s/grounded-gardens/events
     - **Button label:** See upcoming events
  2. **Art Without a Pot.**
     - **Image URL:** https://groundedgardens.us/cdn/shop/files/3da48073-cb09-4ccb-9496-a62b6835e293.png
     - **Eyebrow:** January 16 & 17, 2027 · 12–2 PM
     - **Text:** Create two pieces of living art — one tabletop and one hanging. All materials and a café beverage included. $49.99 per person.
     - **Link:** /s/grounded-gardens/kokedama
     - **Button label:** Reserve your spot
  3. **For Those Who Grow Differently.**
     - **Image URL:** https://groundedgardens.us/cdn/shop/t/90/assets/gg-club-727-luxe-hero.jpg
     - **Eyebrow:** Club 727 · Membership
     - **Text:** A monthly plant and coordinating pot, a café drink at pickup, 10% member pricing and early access. $34.99 / month.
     - **Link:** /s/grounded-gardens/club-727
     - **Button label:** Explore Club 727
- **Image shape:** square

#### 4. Event list

- **Title:** Something special is growing.
- **Events:**
  1. **Photos with Santa & Toys for Tots**
     - **Date:** Saturday, December 19 · 11 AM–3 PM
     - **Text:** Free Santa photos. Toys for Tots donations accepted through December 19.
     - **Link:** /s/grounded-gardens/events
  2. **The Art of Kokedama**
     - **Date:** January 16 & 17, 2027 · 12–2 PM
     - **Text:** Two pieces of living art, all materials and a café beverage included. 12 seats per session.
     - **Link:** /s/grounded-gardens/kokedama
  3. **Pot / Decoration Painting**
     - **Date:** While supplies last · In the shop
     - **Text:** Buy a pot and paint it for free, or paint a seasonal decoration. No reservation needed.
     - **Link:** /s/grounded-gardens/events
- **View all link:** View all events → /s/grounded-gardens/events

#### 5. Feature cards (paths)

- **Layout:** grid-4
- **Title:** A plant shop built for more.
- **Cards:**
  1. **Find your next plant.**
     - **Image URL:** https://groundedgardens.us/cdn/shop/t/90/assets/gg-photo-path-shop.jpg
     - **Text:** Fresh plants, uncommon finds and everyday favorites.
     - **Link:** /s/grounded-gardens/shop
  2. **Come spend time somewhere green.**
     - **Image URL:** https://groundedgardens.us/cdn/shop/t/90/assets/gg-photo-path-visit.jpg
     - **Text:** Browse the shop, grab a coffee, or stay awhile.
     - **Link:** /s/grounded-gardens/visit
  3. **For those who grow differently.**
     - **Image URL:** https://groundedgardens.us/cdn/shop/t/90/assets/gg-photo-path-club.jpg
     - **Text:** A monthly plant, coordinating pot and member pricing.
     - **Link:** /s/grounded-gardens/club-727
  4. **Plants move fast around here.**
     - **Image URL:** https://groundedgardens.us/cdn/shop/t/90/assets/gg-photo-path-whatnot.jpg
     - **Text:** Weekly live auctions, fresh inventory and giveaways.
     - **Link:** https://www.whatnot.com/user/groundedgardens
- **Image shape:** portrait

#### 6. Product rail

- **Title:** New plants, ready to grow.
- **Products from:** Grounded Gardens
- **Search for:** houseplant
- **Filters:** product_type: Plant ; in_stock: true
- **Products:** 8
- **"Shop all" label:** Shop all plants

#### 7. Image and text: visit

- **Image URL:** https://groundedgardens.us/cdn/shop/t/90/assets/gg-photo-visit-cafe.jpg
- **Eyebrow:** Visit the shop
- **Title:** More than a plant shop.
- **Text:**

  ```markdown
  Browse plants and pottery, grab a coffee, ask questions, attend a workshop, or just spend some time somewhere green.

  - ☕ Coffee and espresso drinks
  - ✦ Plants, pottery, and plant-care supplies
  - ◷ Tuesday–Sunday · 8 AM–4 PM · Closed Monday
  ```

- **Buttons:**
  - Get directions → https://www.google.com/maps/search/?api=1&query=727+W+Francis+Ave+Spokane+WA+99205
  - View the café menu → /s/grounded-gardens/cafe

#### 8. Image and text: Club 727

- **Layout:** image-right
- **Image URL:** https://groundedgardens.us/cdn/shop/t/90/assets/gg-photo-club-bonsai.jpg
- **Eyebrow:** Club 727 · Enrollment open
- **Title:** Your next month of growing starts here.
- **Text:**

  ```markdown
  Join our monthly plant club for a curated plant, coordinating pot, potting mix, café drink with pickup, ongoing member pricing, and first access to what’s next.

  - 🌿 Curated plant + coordinating pot + potting mix
  - ✦ 10% active-member pricing on eligible purchases
  - ☻ Rare-drop access, events, Dispatch + café drink with pickup
  ```

- **Buttons:**
  - Join Club 727 → https://groundedgardens.us/products/club-727-monthly-membership
  - See membership details → /s/grounded-gardens/club-727

#### 9. Image and text: Whatnot

- **Image URL:** https://groundedgardens.us/cdn/shop/t/90/assets/gg-photo-whatnot-plants.jpg
- **Eyebrow:** Live on Whatnot
- **Title:** Fresh plants. Live energy.
- **Text:**

  ```markdown
  Join Grounded Gardens live for weekly auctions, new inventory, giveaways, and the occasional beautiful chaos.

  - ⚡ Weekly live plant auctions
  - ✦ Fresh inventory and giveaways
  - ☻ A fast-moving plant community
  ```

- **Buttons:**
  - Watch Grounded Gardens live → https://www.whatnot.com/user/groundedgardens
  - Shop online → /s/grounded-gardens/shop

#### 10. Text: closing message

- **Text:**

  ```markdown
  ## Stay grounded. Grow differently.

  Grounded Gardens was built around the idea that plants can do more than fill a shelf. They transform spaces, create connection, and give us something worth caring for.
  ```

- **Width:** narrow
- **Align:** center

### Shop (`shop`)

- **Searches:** Grounded Gardens index
- **Cards per row:** 4 on desktop, 2 on tablet, 1 on phone; 12 products per page
- **Sidebar facets (live now):** `product_type`, `size`, `price`, `popularity`, `tags`, `style`, `pet_safety_label`, `plant_family`, `price_tier`, `growth_style`. The video shows only `product_type` and `size`; the rest were added later.
- **Chat title:** Ask the plant shop
- **Chat placeholder:** Ask about plants, pots or care…
- **Hero title:** Shop plants, pots & goods
- **Hero subtitle:** Uncommon finds, everyday favorites, and fresh inventory ready for its next home.
- **Custom CSS:**

  ```css
  /* Shop: products use the full page width */
  * { --content-max: 100%; }
  ```

### Events (`events`)

#### 1. Hero

- **Layout:** media-left
- **Eyebrow:** Grounded Gardens Events
- **Title:** Events, workshops & gatherings.
- **Subtitle:** What’s coming up, what’s happening all month, and a growing archive of the events we’ve shared together.
- **Image URL:** https://groundedgardens.us/cdn/shop/t/90/assets/gg-photo-events-window.jpg
- **Buttons:**
  - Reserve kokedama → /s/grounded-gardens/kokedama
- **Background:** plain
- **Search box:** off

#### 2. Event list

- **Title:** On the calendar now — and what’s next.
- **Events:**
  1. **Photos with Santa & Toys for Tots**
     - **Date:** Saturday, December 19 · 11 AM–3 PM
     - **Text:** Free Santa photos. Toys for Tots donations accepted through December 19.
     - **Link:** /s/grounded-gardens/events
  2. **The Art of Kokedama**
     - **Date:** January 16 & 17, 2027 · 12–2 PM
     - **Text:** Two pieces of living art, all materials and a café beverage included. 12 seats per session.
     - **Link:** /s/grounded-gardens/kokedama
  3. **Pot / Decoration Painting**
     - **Date:** While supplies last · In the shop
     - **Text:** Buy a pot and paint it for free, or paint a seasonal decoration. No reservation needed.
     - **Link:** /s/grounded-gardens/events

#### 3. Feature cards

- **Layout:** grid-3
- **Title:** Past events
- **Cards:**
  1. **Holiday Wreath Building Weekend**
     - **Image URL:** https://groundedgardens.us/cdn/shop/t/90/assets/gg-wreath-recap-01.webp
     - **Eyebrow:** December 5 & 6 · Completed
     - **Text:** Four festive workshops, fresh evergreens and one-of-a-kind wreaths.
     - **Link:** https://groundedgardens.us/pages/holiday-wreath-workshop
     - **Button label:** View the recap
  2. **Growing Together — Community Food Drive**
     - **Image URL:** https://groundedgardens.us/cdn/shop/t/90/assets/gg-growing-together-food-drive-nov21.png
     - **Eyebrow:** November 21 · Completed
     - **Text:** Together we collected 1,180 pounds of food for Second Harvest.
     - **Link:** https://groundedgardens.us/pages/growing-together-food-drive
     - **Button label:** Read the recap
  3. **Little Worlds — Living Holiday Centerpieces**
     - **Image URL:** https://groundedgardens.us/cdn/shop/t/90/assets/gg-little-worlds-flyer.jpg
     - **Eyebrow:** November 7 & 14 · Completed
     - **Text:** Guests created miniature living woodlands beneath glass.
     - **Link:** https://groundedgardens.us/pages/little-worlds
     - **Button label:** Look back
  4. **Something Wicked**
     - **Image URL:** https://groundedgardens.us/cdn/shop/t/90/assets/gg-event-something-wicked-oct3.png
     - **Eyebrow:** October 3 · Past event
     - **Text:** Plants, pumpkins, games, café specials, kids’ activities, goats and plenty of Halloween fun.
     - **Link:** https://groundedgardens.us/pages/something-wicked
     - **Button label:** View the recap
  5. **Bonsai Workshop with Mr. Kenneth Lee**
     - **Image URL:** https://groundedgardens.us/cdn/shop/t/90/assets/gg-event-bonsai-workshop-sold-out.png
     - **Eyebrow:** September 12 · Past event
     - **Text:** A sold-out afternoon of learning, shaping and growing.
     - **Link:** https://groundedgardens.us/pages/bonsai-workshop-recap
     - **Button label:** View the recap
- **Image shape:** square

### Club 727 (`club-727`)

#### 1. Hero

- **Layout:** media-right
- **Eyebrow:** Exclusive. Curated. Grounded.
- **Title:** Club 727 is open.
- **Subtitle:** One membership. Plants, Community & Growth. $34.99 / month + applicable tax.
- **Image URL:** https://groundedgardens.us/cdn/shop/t/90/assets/gg-club-727-luxe-hero.jpg
- **Buttons:**
  - Join Club 727 now → https://groundedgardens.us/products/club-727-monthly-membership
- **Small print:** Pickup begins on the 15th. We’ll email you when your package is ready.
- **Background:** plain
- **Search box:** off

#### 2. Info strip

- **Layout:** cards
- **Items:**
  1. **Curated monthly**
     - **Icon (emoji):** 🌿
     - **Value:** Plant + coordinating pot + potting mix
  2. **Café drink**
     - **Icon (emoji):** ☕
     - **Value:** Up to $8 with pickup
  3. **10% member pricing**
     - **Icon (emoji):** %
     - **Value:** Eligible plants, pots, merch & café
  4. **Priority access**
     - **Icon (emoji):** ★
     - **Value:** Rare drops, workshops & select events
  5. **Club 727 Dispatch**
     - **Icon (emoji):** ✉
     - **Value:** Monthly care, guidance & member updates
  6. **Local pickup**
     - **Icon (emoji):** ▣
     - **Value:** Begins on the 15th after your ready email

#### 3. Feature cards

- **Layout:** grid-3
- **Title:** Plants. Community. Growth.
- **Cards:**
  1. **Plant · Pot · Soil**
     - **Eyebrow:** Plants
     - **Text:** Every benefit month includes one curated plant, one coordinating decorative pot, and the appropriate potting mix.
  2. **Priority access**
     - **Eyebrow:** Community
     - **Text:** First access to rare and limited drops, early access to select workshops and events, and Club 727 experiences.
  3. **Learn · Save · Collect**
     - **Eyebrow:** Growth
     - **Text:** The Club 727 Dispatch brings care guidance, repotting help and previews. Members get 10% on eligible purchases.

#### 4. Event list

- **Title:** Simple monthly rhythm
- **Events:**
  1. **Renew**
     - **Date:** 1st
     - **Text:** Monthly renewals are charged on the first of each benefit month.
  2. **Current month cutoff**
     - **Date:** 10th
     - **Text:** Enroll through the 10th to receive the current month’s benefits.
  3. **Next month**
     - **Date:** 11th+
     - **Text:** Enroll after the 10th and your payment prepays the following benefit month.
  4. **Pickup begins**
     - **Date:** 15th
     - **Text:** Monthly pickup begins on the 15th after we send your pickup-ready notice.

#### 5. Text

- **Text:**

  ```markdown
  ## Questions? We got you.

  **When will I be charged?** Your enrollment payment is collected when you join. Recurring charges are anchored to the 1st.

  **Can I cancel anytime?** Yes. Cancel future renewals through the subscription-management link before your next scheduled charge.

  **Is the plant already potted?** No. You receive the plant in its nursery pot, a coordinating decorative pot and potting mix to repot at home.

  **Do unused benefits roll over?** No. Monthly plant, pot, potting mix and unused pickup-drink value do not roll over.

  [Full subscription terms](https://groundedgardens.us/pages/club-727)
  ```

#### 6. Banner

- **Layout:** text
- **Text:** Grow differently. Club 727 · $34.99 / month — Join now
- **Link:** https://groundedgardens.us/products/club-727-monthly-membership

### The Art of Kokedama (`kokedama`)

#### 1. Hero

- **Layout:** media-right
- **Eyebrow:** Grounded Gardens · January workshop
- **Title:** The Art of Kokedama
- **Subtitle:** Art Without a Pot. Two plants. Two creations. One experience. Discover the traditional Japanese art of wrapping plant roots in moss.
- **Image URL:** https://groundedgardens.us/cdn/shop/files/3da48073-cb09-4ccb-9496-a62b6835e293.png
- **Buttons:**
  - Reserve your spot → https://groundedgardens.us/pages/art-of-kokedama
- **Small print:** January 16 & 17, 2027 · 12–2 PM · Limited seating
- **Background:** plain
- **Search box:** off

#### 2. Info strip

- **Layout:** cards
- **Items:**
  1. **Saturday Jan 16**
     - **Icon (emoji):** 📅
     - **Value:** 12 PM to 2 PM · $49.99 per person
     - **Link:** https://groundedgardens.us/pages/art-of-kokedama
  2. **Sunday Jan 17**
     - **Icon (emoji):** 📅
     - **Value:** 12 PM to 2 PM · $49.99 per person
     - **Link:** https://groundedgardens.us/pages/art-of-kokedama
  3. **12 seats per session**
     - **Icon (emoji):** 🪴
     - **Value:** Beginner friendly · two creations and a café beverage

#### 3. Columns

- **Gap:** l

Column 1 (Text):

- **Text:**

  ```markdown
  ## Make two pieces of living art.

  Choose two suitable houseplants from our curated selection. We’ll guide you through shaping, wrapping and binding each moss ball, including a traditional hanging loop.

  All plants, moss, substrate, twine, a display dish, tools and instruction are included, along with a complimentary café beverage and care guide. **No experience necessary.**
  ```

Column 2 (Text):

- **Text:**

  ```markdown
  ## Everything is ready for you.

  - **When:** Saturday, January 16 or Sunday, January 17, 2027 · 12–2 PM
  - **Where:** Grounded Gardens · 727 W. Francis Avenue, Spokane, WA 99205
  - **Arrival:** please arrive about 10 minutes early and wear something you don’t mind getting a little soil on.

  One ticket per participant. Your order confirmation is your proof of purchase.
  ```

#### 4. Banner

- **Layout:** text
- **Text:** Explore more Grounded Gardens events
- **Link:** /s/grounded-gardens/events

### Café (`cafe`)

#### 1. Hero

- **Layout:** media-left
- **Eyebrow:** The café at Grounded Gardens
- **Title:** Coffee tastes better around plants.
- **Subtitle:** Espresso, coffee, matcha, tea, specialty drinks, and a rotating grab-and-go selection.
- **Image URL:** https://groundedgardens.us/cdn/shop/t/90/assets/gg-photo-menu-cafe.jpg
- **Buttons:**
  - Plan your visit → /s/grounded-gardens/visit
- **Background:** plain
- **Search box:** off

#### 2. Image and text

- **Layout:** image-right
- **Image URL:** https://groundedgardens.us/cdn/shop/files/grounded_gardens_menu.jpg
- **Eyebrow:** The menu
- **Title:** Something good to sip while you browse.
- **Text:**

  ```markdown
  Our café is built for the same reason as the shop: to make it easy to slow down, look around, and enjoy the space.

  *Menu items, availability, and pricing may change. Visit the shop for the most current selection.*
  ```

- **Buttons:**
  - Get directions → https://www.google.com/maps/search/?api=1&query=727+W+Francis+Ave+Spokane+WA+99205
- **Image shape:** portrait

#### 3. Feature cards

- **Layout:** grid-3
- **Cards:**
  1. **Espresso & coffee**
     - **Eyebrow:** ☕
     - **Text:** Classic drinks, flavored lattes, mochas, drip coffee, and iced coffee.
  2. **Matcha, tea & more**
     - **Eyebrow:** 🍵
     - **Text:** Matcha, Smith tea, hot chocolate, Italian sodas, and rotating specialty drinks.
  3. **Grab-and-go**
     - **Eyebrow:** 🥐
     - **Text:** Pastries and café case selections rotate based on availability.

### Visit (`visit`)

Built from the "About / Visit" template, then edited.

#### 1. Hero

- **Title:** Come spend some time somewhere green.
- **Subtitle:** A neighborhood plant shop, café, and gathering place at 727 W Francis Ave in Spokane.
- **Background:** plain

#### 2. Image and text

- **Image URL:** https://groundedgardens.us/cdn/shop/t/90/assets/gg-photo-visit-storefront.jpg
- **Eyebrow:** Plan your visit
- **Title:** Plants, coffee, and room to stay awhile.
- **Text:**

  ```markdown
  Come browse the greenhouse, ask questions, grab a drink, or find a new favorite corner of the shop.

  Houseplants, pottery, plant-care supplies, gifts, coffee, workshops, Club 727, and people happy to help.
  ```

- **Buttons:**
  - Get directions → https://www.google.com/maps/search/?api=1&query=727+W+Francis+Ave+Spokane+WA+99205
  - See the café menu → /s/grounded-gardens/cafe

#### 3. Info strip

- **Items:**
  1. **Find us**
     - **Icon (emoji):** 📍
     - **Value:** 727 W Francis Ave, Spokane, WA 99205
     - **Link:** https://www.google.com/maps/search/?api=1&query=727+W+Francis+Ave+Spokane+WA+99205
  2. **Store hours**
     - **Icon (emoji):** 🕗
     - **Value:** Tuesday–Sunday: 8 AM–4 PM · Monday: closed
  3. **Parking & access**
     - **Icon (emoji):** 🅿
     - **Value:** Front parking, an accessible space and a single-level customer area
  4. **Talk to the shop**
     - **Icon (emoji):** ✉
     - **Value:** info@groundedgardens.us · (509) 241-3189
     - **Link:** mailto:info@groundedgardens.us

#### 4. Columns

Column 1 (Text):

- **Text:**

  ```markdown
  ## Questions before you visit?

  Send us a message about plants, orders, workshops, café questions, or Club 727.

  - [info@groundedgardens.us](mailto:info@groundedgardens.us)
  - [(509) 241-3189](tel:5092413189)
  ```

Column 2 (Text):

- **Text:**

  ```markdown
  ## Good to know

  - Holiday and special-event hours may vary.
  - Live plants ship Monday–Wednesday.
  - Local pickup is available in the shop.
  ```

