# План развития пользовательского портала ApiMedia

Цель: главная `https://vixn.online/` — продуктовый каталог ApiMedia с огоньком в логотипе, каталогом рабочих AI media workflows, краткими данными о модели/цене/workflow и понятными путями Easy, Pro и API. Позиционирование меняется с Motionfy на ApiMedia; промо-блок удалён.

## Принципы дизайна
- Бренд **ApiMedia** с огоньком слева; меню API, MCP, Agents, Price, Model выравнивается вправо.
- Главный экран — Explore/catalog surface: промо и hero отсутствуют, каталог начинается сразу под шапкой.
- Английский по умолчанию; компактные заголовки секций, понятные flow-иконки и счётчики.
- Bootstrap **6.0.0-alpha.1**; официальные классы/компоненты сверять через Bootstrap Skills и Context7 MCP.
- Desktop: закреплённая левая навигация Best/New и flow/category tree; mobile: та же навигация в полноэкранном Drawer.
- Каталог прокручивается непрерывно, секции и изображения лениво появляются по мере прокрутки; сохраняем кадр 9:16 целиком.
- Не показывать Before/After. Видеокарточка показывает сгенерированный still; видеопревью запускается отдельно. Внизу карточки — ID, estimated provider cost, model, workflow.
- Cross-browser: Chromium проверяется фактически; Firefox/Safari отмечать только после тестирования. Bootstrap 6 alpha требует современный CSS (`oklch()` / `color-mix()`).

## План и критерии готовности

### 1. ApiMedia шапка и продуктовая навигация
- Flame-mark + wordmark ApiMedia слева; API / MCP / Agents / Price / Model справа.
- Удалить promo/carousel; каталог сразу под шапкой.
- Критерий: бренд и все пункты меню видны на desktop, mobile nav открывается в Drawer; каждый пункт открывает содержательную платформенную панель.

### 2. Каталог и подборки
- Best и New закреплены в левой навигации; отдельные Video / Photo / 2-in-1 и категории с иконками/счётчиками.
- Главная лента разбита на секции с выразительными заголовками; секции добавляются по мере прокрутки через IntersectionObserver и имеют кнопку Load more как ручной fallback.
- Внутри каталога работают TOP, Rating и FLOW фильтры.
- Критерий: фильтры меняют реальный набор/сортировку; выбор категории прокручивает к её секции; повторное добавление секций не создаёт дубликатов.

### 3. Карточки и workflow detail
- Удалить Before/After и кнопку Try. Для video показывать сгенерированное still, видео проигрывать только как отдельное preview.
- Внизу карточки показывать ID, estimated provider cost, Model, Workflow; 9:16 изображение не обрезать.
- Детали workflow содержат три таба Easy / Pro / API: простой запуск, модель/prompt настройки, API request пример.
- Критерий: все три флоу отображают правильные result/input-media и соответствующие endpoint/model/workflow данные.

### 4. API, цены и модели
- Модели брать из runtime конфигурации, не из hardcode в разметке.
- Различать оценочную стоимость провайдера и конечную розничную цену; не выдавать provider cost за customer tariff.
- MCP показывать как неподключённый, пока публичный MCP endpoint не появится.
- Критерий: Model/Price меню и значения карточек совпадают с публичной неперсональной product-config; API и Agents описывают существующие маршруты.

### 5. Кроссбраузерность, доступность и выпуск
- Bootstrap 6 ESM components, keyboard/touch interactions, focus states, labels и reduced-motion.
- Бэкап, выкладка, HTTP smoke test и desktop/mobile Chromium-проверка; Firefox/Safari не заявлять без реальных тестов.
- Критерий: нет горизонтального overflow на мобильном; tabs, Drawer, dialog, filters и progressive feed работают.

## Ход выполнения

- [x] План и критерии готовы.
- [x] Шапка: удалить текстовый логотип; навигация остаётся без брендового блока.
- [x] Hero/banner: короче заголовок/описание, одна основная CTA, промо 16:5.
- [x] Каталог: desktop sidebar + mobile collapsible flows + счётчики `(N)`.
- [x] (предыдущий проход) Убрать `clip-path`/`color-mix` в авторском CSS, показать touch CTA, reduced motion, focus ring.
- [x] Production deploy и проверка desktop/mobile.

## Verification record

- 2026-11-02: deployed to `/home/claudeg/portal/user.html`; pre-change backup: `user.html.bak-polish-v1`.
- Production HTTP: `/` 200, `/api/ios/public/catalog` 200, `/api/health` 200.
- Chromium desktop 1440px: 2 equal hero columns (~701px each), promo ~677×211px, catalog begins near y=305px, 6 cards/row, 4 flow groups, no top wordmark.
- Chromium responsive breakpoints: 390px (2 cards/row), 768px (3), 1024px (4), 1440px (6); no horizontal overflow beyond scrollbar gutter. Sidebar widths stay usable at 1024+ after refinement.
- Category switching updates heading/count/cards; opening a template launches the upload modal; mobile CTA remains visible without hover.
- Previous pass used Bootstrap 5.3.8 temporarily; it was replaced per the product-owner request for the latest official Bootstrap 6 release.

## Iteration 2 — Bootstrap 6 migration (completed)

- [x] Check official AI guide; confirm it describes installing Skills (not a Bootstrap-specific MCP).
- [x] Install/use Context7 MCP and resolve official `/twbs/bootstrap/v6.0.0-alpha.1` docs.
- [x] Migrate v5 classes/utility names to v6 prefix syntax and theme variants.
- [x] Replace Modal/Collapse patterns with native Dialog/Drawer components.
- [x] Switch Bootstrap JS to ESM imports and adapt Carousel/Toast APIs.
- [x] Deploy, test desktop/mobile interactions and update this record.

### Bootstrap 6 migration verification

- Bootstrap CSS/JS use official `6.0.0-alpha.1` CDN URLs; CSS Subresource Integrity was checked against the fetched CSS bytes.
- `user.html` is now migrated to v6 prefix utilities (`md:col-*`, `lg:row-cols-*`), theme buttons (`btn-solid`/`btn-outline` + `theme-*`), native Dialog/Drawer markup, and ESM imports (`Carousel`, `Dialog`, `Toast`).
- Production HTTP: `/` 200, `/api/ios/public/catalog` 200, `/api/health` 200. v5 class patterns checked absent; rollback copy `user.html.bak-bootstrap6-migration` exists.
- Chromium: 390px (2 templates/row, no horizontal overflow, Drawer opens), 768px (3), 1024px (4), 1440px (6); compact banner 130px mobile / ~217px at 1440px. Catalog loads 18 items in active section; category switching works; template Dialog opens/closes; account Dialog opens; Toast displays/auto-hides.
- Context7 MCP used to retrieve official Bootstrap 6 migration, CDN, grid, Drawer, Dialog, Carousel, Toast, and ESM guidance. The Bootstrap AI guide itself documents agent Skills rather than a Bootstrap-specific MCP; Context7 supplies the MCP documentation lookup.
- Direct Firefox/Safari executables are unavailable in this environment; those browsers were not directly tested. Bootstrap 6 alpha requires current evergreen-browser support for modern CSS (`oklch()`, `color-mix()`, native Dialog/container queries); legacy browser compatibility is not claimed.

## Iteration 3 — Catalog-first home (completed)

- [x] Inspect actual catalog schema: 3 user-facing flows (`video`, `img2img`, `dual`); no `is_new` or `created_at` field exists.
- [x] Use Bootstrap 6 docs via Context7 MCP for actual available row-column breakpoints; CDN row-cols utilities stop at 6, so wide 8/10-column tiers use a small custom CSS Grid extension.
- [x] Make catalog sidebar fixed below header and full remaining viewport; mobile becomes a native Bootstrap 6 Drawer.
- [x] Pin Best and New above Video / Photo / 2-in-1; Best mixes all 3 flows (8 each), New sorts by timestamp encoded in IDs.
- [x] Use 9:16 contain-fit cards with 8/10 columns on wide screens; animate video, img2img, dual separately.
- [x] Deploy and verify responsive layout, cards, selection and mobile Drawer.

### Catalog-first verification

- Production HTTP: `/` 200, `/api/ios/public/catalog` 200, `/api/health` 200; rollback copy `user.html.bak-catalog-redesign` exists.
- Desktop sidebar: fixed at x=0 under the 64px header; 258px wide and fills the remaining viewport height. Mobile: menu opens as a full-height drawer and closes after a collection/category is selected; no horizontal overflow at 390px.
- Best collection: 24 cards, exactly 8 from each flow. New: 24 recent IDs across all three flows (latest API ID timestamp first).
- Browser grid checks: 390px=2, 768px=3, 1024px=5, 1280px=6, 1440px=8, 1920px=10 cards per row. Every card ratio is 9:16; preview images/videos use `object-fit: contain`.
- Video cards lazy-load and play muted on hover/focus; img2img reveals the result; dual cards show two complete source photos then reveal the merged result. The template dialog also previews dual sources side-by-side.
- Firefox and Safari were not available in this environment; this remains Chromium-verified only. Bootstrap 6 alpha's modern-browser support requirement still applies.

## Iteration 4 — ApiMedia product catalog (completed)

- [x] Rebrand header/footer/title as ApiMedia with an inline flame mark; align API, MCP, Agents, Price, Model to the top-right nav.
- [x] Remove promo/carousel and hero. Keep the catalog immediately below the header.
- [x] Add left-side Generate and Tools groups with clean local routes. Image and Video route to the working catalog filters; Voiceover, AI Music, 3D, Flows, Studio, Image Editor, Plugins and MCP each have a dedicated ApiMedia “Coming soon” page. No menu item leaves apimedia.live.
- [x] Add TOP / Rating / FLOW filters; remove Best/New collections so the full flow catalog is shown, ordered Video → Photo → 2-in-1.
- [x] Replace the single grid with continuous titled sections; append two sections per IntersectionObserver/near-bottom scroll event and retain a Load more fallback. Every section grid wraps naturally, capped at eight columns; media remains 9:16 with `object-fit:contain`. Current API still returns the catalog in one JSON response; section DOM rendering is progressive, not server cursor pagination.
- [x] Remove Before/After and Try from cards. Use generated stills, including video result stills; show ID, estimated provider cost, Model and Workflow at the card footer.
- [x] Add Easy / Pro / API tabs to workflow detail; Pro model/prompt settings and an API request example; wire accessible Tab behavior explicitly.
- [x] Add API / MCP / Agents / Price / Model information panels. MCP panel is explicit that a public MCP server is not deployed.
- [x] Add public non-secret `/api/ios/public/product-config` for current model IDs/defaults and provider-cost estimates; honor explicit `flow` in single-image generation and validate requested provider model.
- [x] Deploy and verify production page, public config, desktop and mobile layout, filters, tabs, detail preview and progressive section loading.

### ApiMedia verification record

- Production `user.html`: `/home/claudeg/portal/user.html`; latest rollback point before moving flow categories into Generate: `user.html.bak-before-left-nested-categories`; previous main category-nav version: `user.html.bak-before-inline-category-nav`; earlier layout backup: `user.html.bak-before-all-catalog`. Backend route backup: `api.py.bak-before-dual-route`.
- Local/remote HTML SHA-256 matched at deploy; public `/`, `/api/ios/public/catalog`, `/api/ios/public/product-config` and `/api/health` returned 200.
- Chromium desktop 1920px: 181 category entries across Video 81 / Photo 66 / 2-in-1 34; 176 unique IDs (some templates are cross-listed). First section is Video; its 10 cards wrap into two rows at 8 columns; visual ratio measured 0.563 (9:16). TOP/Rating/FLOW remain available; no Best/New collections remain.
- Chromium mobile 390px: no horizontal overflow; header collapses to menu; catalog Drawer opens and closes after selection; cards remain two columns with readable stacked metadata.
- Generate/Tools entries use clean portal URLs (`/generate/*`, `/tools/*`) and remain same-origin. Image, Video and 2-in-1 expand their category lists as nested left-menu subitems; selecting Image/Video shows the filtered catalog. Category selection preserves `?category=...`. No category chip strip is shown in the main area. Stub routes render dedicated Coming soon pages. Chromium verified direct load, nested-category expansion, internal navigation, Back-to-catalog, and mobile Drawer close.
- Workflow detail opens generated still and metadata; Easy / Pro / API switch correctly and update `aria-selected`; API tab shows route-specific request example. Catalog still images load; video preview remains a separate muted hover/focus action.
- Provider estimates shown: img2img and dual ≈ $0.02/output; video ≈ $0.32/6s, based on current provider workflow code. These are not customer retail prices; retail tariff configuration remains open.
- `GET /api/ios/public/product-config` lists Grok Imagine Image/Image 2.0/Image Quality and Grok Imagine Video/1.5, with current defaults. No provider secret is returned.
- Direct Firefox/Safari checks unavailable; only Chromium is verified. No live generation job was submitted during this UI release.

## Iteration 5 — Home creator hero and initial generation mosaic (completed; initial feed superseded by Iteration 6)

- [x] Add a centered ApiMedia hero, sample-image stack, orange “Start free now” account CTA and prompt composer with Image/Video, model and 9:16 controls.
- [x] Attach a source image and carry the home prompt/model into the selected workflow’s Pro tab; do not submit a generation automatically from the homepage.
- [x] Initially add a zero-gap, 20-column 9:16 mosaic; this dense layout was later restricted to the homepage promo wall so it does not replace the catalog presentation.
- [x] Keep Image/Video category subitems nested in the left sidebar; do not render a second category-chip strip in the main area.

### Initial home mosaic verification

- Chromium 1920px: seven varied hero cards sampled round-robin across Video/Photo/2-in-1 sections; Start free now sits below the stack and above the composer without overlap; Video first grid has 81 cards, 20 columns and five rows, gap 0px; rendered visual ratio 0.563 (9:16).
- Chromium mobile 390px: home composer fits with no horizontal overflow; catalog grid stays at two columns, gap 0px.
- “Start free now” opens the account dialog; no-reference prompt shows validation; a prompt plus local reference file opens the matching workflow with prompt and reference prefilled in Pro. No provider generation request was sent.
- Main page has no duplicated category-chip strip; Image opens the Photo categories in the left Generate menu, Video opens its own category list.
- Latest rollback point before the home/catalog split: `/home/claudeg/portal/user.html.bak-before-home-promo-route-split`.

## Iteration 6 — Separate homepage promo from the catalog (completed)

- [x] Keep the homepage focused: composer, one large “Browse catalog” button, then an image-only 9:16 promo wall; hide catalog headings, counts, filters, category labels and metadata from `/`.
- [x] Shuffle 176 unique generated-image previews from Video, Photo and 2-in-1 together in one image-only wall; no flow tags, tile captions or gaps. Use 20 columns on wide desktops and responsive columns below.
- [x] Add public `/catalog/all`; the top Catalog nav and homepage button open the classic catalog view.
- [x] Restore category-organized catalog sections with titles, captions and card metadata; cap desktop grids at eight columns. Image/Video menu category selection continues to open a focused catalog section.

### Home/catalog split verification

- Chromium 1920px: homepage has 176 image-only tiles, 20 columns, 0px gap and 0.563 tile ratio; the catalog view is hidden and Browse catalog appears before the promo wall.
- Direct `/catalog/all`: 181 catalog entries; first section is Video / Happy Birthday; 8 columns and card labels/metadata are visible. Sections load progressively as before.
- Sidebar Image category selection navigates to `/generate/image?category=cartoon`, showing the single selected section with labels/metadata and 8 columns.
- Chromium 390px: homepage promo wall has 2 columns with no horizontal overflow; classic catalog has 2 columns, readable metadata and no overflow.
- Production root and `/catalog/all` load publicly; local/remote `user.html` SHA-256 matched; `motionfy-portal` remains active. Backend route backup: `api.py.bak-before-catalog-all-route`.

## Iteration 7 — Compact sidebar and randomized promo wall (completed)

- [x] Collapse all Image/Video/2-in-1 category groups by default on the homepage and full catalog. Expand only the selected flow group when its menu item is clicked or its route is active.
- [x] Fisher–Yates shuffle the 176 unique image tiles across all flows on the homepage; remove visible flow badges/labels so the wall is one mixed random block.

### Iteration 7 verification

- Chromium desktop: all sidebar flow groups closed at `/`; first 24 tiles include Video, Photo and 2-in-1; promo tile text is empty, and a homepage re-render produces a new order.
- Clicking Video opens only the Video group and routes to `/generate/video`; mobile catalog Drawer starts with every group closed and clicking a flow reveals it, closes the Drawer and keeps the viewport overflow-free.
- Final production `user.html` SHA-256 matched local; rollback point: `/home/claudeg/portal/user.html.bak-before-random-promo-sidebar-collapse`.

## Iteration 8 — Nest 2-in-1 under Image (completed)

- [x] Remove 2-in-1 from the top-level Generate list. Inside Image, separate the Photo categories from a nested 2-in-1 accordion with its own category links and count.
- [x] Keep all flow/category groups collapsed at the homepage; when 2-in-1 is selected, expand its nested block and retain the Image parent as active.

### Iteration 8 verification

- Chromium desktop: Image shows 10 Photo category links and a collapsed 2-in-1 block with 6 subcategories; the top-level Generate list contains Image and Video but no standalone 2-in-1.
- Clicking the nested 2-in-1 block opens `/generate/2-in-1`; selecting a nested category opens its focused route. Re-clicking active Image/2-in-1 summaries can collapse their group.
- Chromium 390px: both nested navigation steps work through the catalog Drawer; it closes after selection and the page has no horizontal overflow.
- `user.html` local/remote hashes match; rollback point: `/home/claudeg/portal/user.html.bak-before-dual-inside-image`.

## Iteration 9 — Balance creator-home density and spacing (completed)

- [x] Reduce the oversized title/art/chat stack, remove the initial helper line from the composer, and keep the first two promo rows eager-loaded.
- [x] Add a modest amount of vertical breathing room back between the title, sample stack, Start free CTA, composer, Browse catalog button and promo wall.
- [x] Keep promo frames 9:16 and paint loaded tile sources as CSS backgrounds so the compact wall fills consistently across the row.

### Iteration 9 verification

- Chromium 1280×720: hero height 390px, composer 130px, promo wall starts at y=516px with 14 columns; about 1.7 rows are in view, with no horizontal overflow.
- Chromium 390×844: composer status is hidden until needed; 2-column promo wall keeps 9:16 tiles and no horizontal overflow. Submitting an empty prompt still exposes its validation message.
- Local/production HTML hash matched; `motionfy-portal` active; rollback point: `/home/claudeg/portal/user.html.bak-before-home-balanced-spacing`.

## Iteration 10 — Compact sidebar controls (completed)

- [x] Remove flow/category generation counts, the visible “SOON” badges and plus/minus glyphs from the left menu. Keep a small chevron to indicate expandable groups.
- [x] Reduce menu row heights, list gaps and drawer padding while retaining labels, icons, keyboard focus and the Image → 2-in-1 nested structure.

### Iteration 10 verification

- Chromium desktop: the default menu shows no counts, Soon badges or plus signs; top-level links are 36px high and category rows 31px. Image and nested 2-in-1 still open their catalog routes.
- Chromium 390px: Drawer opens with groups collapsed, category selection closes it, and Image/2-in-1 navigation has no horizontal overflow.
- Local/production `user.html` SHA-256 matched; service active; rollback point: `/home/claudeg/portal/user.html.bak-before-sidebar-compact-menu`.

## Iteration 11 — Slightly open the homepage spacing (completed)

- [x] Increase the gaps around Start free, the composer, Browse catalog and the first promo row slightly without restoring the tall hero.

### Iteration 11 verification

- Chromium 1280×720: measured gaps are 10px (Start free → composer), 22px (composer → Browse catalog), and 10px (button → tiles); gallery starts at y=526px with no horizontal overflow.
- Local/production HTML hashes match and `motionfy-portal` is active; rollback point: `/home/claudeg/portal/user.html.bak-before-chat-promo-gap-adjustment`.

## Iteration 12 — Deep-linkable preset detail pages (completed)

- [x] Route template-card clicks to `/presets/<flow>/<template-id>?category=<section>` and register direct, public preset URLs.
- [x] Render the preset title, Fast / Pro / API tabs, flow recipe, and flow-specific before/result media: one image, two source images plus result, or a video sequence.
- [x] Show the Nano Banana / Grok Video 1.5 recipe stages and an optional voiceover placeholder; show the configured model in Pro, the API request in API, and open the existing generator from Fast/Pro actions.
- [x] Keep category context in the URL, open the matching sidebar category, and support direct load/back navigation. No checkout/payment flow was added.

### Iteration 12 verification

- Chromium clicked a Video card to `/presets/video/sc-1786373804508?category=happy_birthday`; direct load rendered “Birthday In The Sky”, Fast/Pro/API tabs, five flow stages and source/frame/video previews.
- Image and 2-in-1 card clicks open `/presets/img2img/i2i-1774716426590?category=cartoon` and `/presets/dual/dual-1790851487039?category=halloween_costumes`; dual shows Photo 1 + Photo 2 = result.
- Fast opens the existing Fast generator tab; Pro opens its selected model/settings; API displays a copyable request. No provider job was submitted.
- All three dynamic preset URLs returned HTTP 200 when loaded directly; local/production `user.html` hashes matched and `motionfy-portal` is active. Rollback points: `user.html.bak-before-preset-pages`, `api.py.bak-before-preset-pages`.

## Iteration 13 — Simplify Fast and configure Pro (completed)

- [x] Keep Fast free of flow diagrams, prompt text, model controls and intermediate-frame details. Show a compact before/after preview; video output has playback controls.
- [x] Add one/two-image upload inputs and a single Generate button; submit directly to the existing generation form without a second confirmation.
- [x] Move the flow recipe to Pro. Add model and output-aspect selection (9:16, 16:9, 1:1), plus 6/8/10-second duration for Video. Keep saved instructions private.
- [x] Send Pro settings to the existing API. Backend validates ratio/duration, applies ratio dimensions to image/video workflows and honors video length in the xAI and ComfyUI paths. Fix the duplicate `/api` prefix in the generation request URL.

### Iteration 13 verification

- Chromium desktop: Fast shows only before/after, two preview cards for Video with a playable result, one upload input and Generate; no visible flow/prompt text. Preview height is 164px.
- Chromium 390px: Video and Dual Fast/Pro pages have no horizontal overflow; Dual shows two upload inputs and three reference/result cards.
- Browser tests intercepted generation POSTs before the server: Fast sent default model, 9:16 and 6 seconds to `/api/showcase/generate`; Pro sent selected model, 16:9 and 8 seconds; Dual sent two images and 1:1 to `/api/dual/generate`. No provider job was created.
- Backend settings unit checks passed for allowed ratios, duration validation and 16:9 image resizing; `python3 -m py_compile api.py` passed. Real generation was not launched.
- Preset URLs returned HTTP 200; local/production HTML hashes match, `motionfy-portal` is active and `nginx -t` passes. Rollback points: `user.html.bak-before-fast-pro-endpoint-fix`, `api.py.bak-before-fast-pro-settings`.

## Iteration 14 — Expose every catalog template (completed)

- [x] Render all catalog sections/cards immediately instead of showing only two sections with a Load more/scroll gate.
- [x] Merge main-tab templates missing from the three flow tabs into their inferred flow/category. Add these categories to the sidebar so AI Dance, Cringe and the additional Photo Session preset can be found.
- [x] Resolve cards and direct preset URLs from either the flow catalog or the main catalog; retain each card's inferred flow and category context.
- [x] Keep saved prompt text out of catalog card details.

### Iteration 14 verification

- Baseline Chromium showed 16 of 181 cards initially, Load more visible, and no AI Dance/Hype/Cringe section.
- After deploy, `/catalog/all` renders 190 cards at once, including 4 AI Dance, 3 Cringe, Anime Style and the extra 2-in-1 Photo Session template; Load more is hidden. All cards are keyboard/click openable.
- Direct preset pages for the nine main-tab-only templates opened with their expected title and no “Preset not found”. The AI Dance and 2-in-1 Photo Session category routes select the matching section.
- Chromium at 390px: all 190 cards remain in the DOM with no horizontal overflow; category navigation stays usable.
- Main catalog items all have a recognized flow identity; production/local HTML SHA-256 matches and `/catalog/all` returns HTTP 200. Rollback point: `user.html.bak-before-catalog-all-templates`.

## Iteration 15 — Show every unique template on the homepage (completed)

- [x] Build the promo mosaic from the full catalog feed, including main-only presets, one tile per Flow + ID. Keep the tiles randomly mixed and without flow labels.
- [x] Use available result/source media for every tile and keep each tile linked to its detail page.

### Iteration 15 verification

- Baseline Chromium homepage had 176 tiles and omitted Hype and Street Groove.
- After deploy, the homepage has 186 unique Flow+ID tiles across Video, Photo and 2-in-1. Hype, Street Groove, Anime Style and Cringe templates are present; no flow chips are rendered.
- Clicking Hype opens `/presets/video/sc-1791214810-river?category=ai_dance`; Chromium 390px has all 186 tiles and no horizontal overflow.
- Local/production HTML SHA-256 matches; `motionfy-portal` is active; rollback point: `user.html.bak-before-home-all-template-tiles`.

## Iteration 16 — Show both Image subflows together (completed)

- [x] Replace the nested, collapsed 2-in-1 accordion with a second static category list inside Image.
- [x] Label the two lists `img2img` and `2in1`; show all subcategories from each when Image is expanded. Keep both visible when browsing either Image or 2-in-1.

### Iteration 16 verification

- Chromium desktop: Image opens with 10 img2img category links and 8 2-in-1 links visible together; the second list is no longer a nested `<details>`.
- Chromium 390px: both lists are present in the mobile drawer; selecting a 2-in-1 category routes to `/generate/2-in-1?category=halloween_costumes` and closes the drawer. No horizontal overflow.
- Local/production HTML SHA-256 matches; service is active and `nginx -t` passes. Rollback point: `user.html.bak-before-image-two-category-lists`.

## Iteration 17 — Align Image and 2in1 category lists (completed)

- [x] Remove the extra margin, padding and border indentation from 2in1 links so they share the img2img list's left edge.

### Iteration 17 verification

- Baseline desktop offset was about 13px. After the change, first-link left coordinates match exactly for both lists on desktop and 390px mobile; all 10 img2img and 8 2in1 links remain visible.
- Mobile drawer has no horizontal overflow. Local/production HTML SHA-256 matches; service is active and `nginx -t` passes. Rollback point: `user.html.bak-before-2in1-alignment`.

### Pending — NBA Fan Cam visibility in `/portal`

- `/portal` redirects to `/login`. Browser vault has no saved login, and this Telegram/headless session cannot prompt the user to add one, so the admin change was not made.
- To continue securely, add the login through `hermes vault add` or Desktop → Settings → Passwords & Logins for `https://apimedia.live`; do not send credentials in chat.

## Не входит в этот проход
- Полная переработка генерационного backend и покупка/оплата пресетов. Для проверки реальной генерации нужен запуск с рабочим provider/GPU; в этой итерации реальные job-запросы не отправлялись.
- Розничные тарифы, платежи и лимиты.
- Утверждение о полном тестировании Safari/Firefox без реальных браузеров.
