# WordPress E‑Commerce Build Without Pre-Made Themes

This guide outlines how to stand up a production-ready WooCommerce shop while avoiding third-party or pre-packaged themes. The goal is to keep the visual layer entirely custom (block-based or headless) while still leveraging WordPress and WooCommerce for content, catalog, and order management.

---

## 0. Kickoff Checklist

Follow this order when starting from a clean workstation:

1. **Install prerequisites**
   - PHP 8.3, Composer 2, Node.js 20+, npm, WP-CLI.
   - Docker Desktop (for wp-env/DDEV) or local MariaDB.
2. **Clone scaffolding repo**
   - `git clone <new-wp-monorepo>` (create if not existing yet).
   - Create `.env.example` with database credentials and salts.
3. **Bootstrap WordPress via Composer**
   - `composer create-project roots/bedrock app`
   - Update `.env` with local DB name/password.
4. **Install+activate baseline plugins**
   - `wp plugin install woocommerce --activate`
   - Optional: ACF Pro, WPGraphQL, Query Monitor (dev only).
5. **Scaffold theme + plugin**
   - `wp scaffold theme vms-blockshell --theme_name="VMS Blockshell"`
   - `wp scaffold plugin vms-shop`
6. **Set rewrite structure & permalinks**
   - `wp option update permalink_structure "/%postname%/"`
7. **Create starter pages**
   - `wp post create --post_type=page --post_title="Home" --post_status=publish`
   - Repeat for Shop, Cart, Checkout, Account.
8. **Assign WooCommerce pages**
   - Run WooCommerce setup wizard or `wp option update` commands per docs.

Once these are in place, continue with the sections below.

---

## 1. Environment & Tooling

- **Local stack**: Use wp-env, Lando, or DDEV for repeatable WordPress + MariaDB environments. Commit configuration so teammates can `lando start` (or equivalent) and begin building immediately.
- **Version control**: Treat WordPress core as a dependency. Use Composer + Bedrock (or wp-env) to keep `wp-content/` as the only mutable code.
- **Build tooling**: Vite (preferred) or Webpack to compile JS/TS, SCSS, and block assets. Ship compiled files into a custom plugin or mu-plugin.

---

## 2. Core Architecture

| Layer | Responsibility | Implementation Notes |
| --- | --- | --- |
| WordPress Core | Auth, admin UI, REST API, plugin system | Managed via Composer or wp-env images |
| WooCommerce | Catalog, cart/checkout, orders, payments | Install via Composer; keep data in DB |
| Custom Plugin (`wp-content/plugins/vms-shop`) | Blocks, shortcodes, CPTs, REST endpoints, integrations | Acts as the “theme” replacement |
| Front-End Rendering | Block templates or headless SPA | Choose based on delivery preference |

---

## 3. Theme-Less Strategy

1. **Disable default themes**: Keep Twenty Twenty-Four only for fallback; never activate.
2. **Create a bare-bones block theme**:
   - Directory: `wp-content/themes/vms-blockshell`
   - Files: `theme.json`, `functions.php`, `templates/index.html`, `templates/single.html`
   - Purpose: Provide template scaffolding, enqueue nothing else.
3. **Move all layout + styles into the custom plugin**:
   - Register global styles via `theme.json` exposed settings.
   - Enqueue main CSS/JS from plugin hook `wp_enqueue_scripts`.
4. **Register Gutenberg blocks & block patterns**:
   - Product grid, hero, CTA, checkout steps, etc.
   - Use `@wordpress/scripts` or Vite for block build pipeline.
5. **Override WooCommerce templates programmatically**:
   - Use WooCommerce hooks (`woocommerce_before_main_content`, etc.) inside plugin.
   - Provide React/Vue components mounted via `data-*` attributes if richer UX is needed.

---

## 4. Development Phases

1. **Foundation (Week 1)**
   - Set up Bedrock or wp-env project structure.
   - Install WooCommerce, Advanced Custom Fields (if needed), WPGraphQL (optional headless).
   - Scaffold `vms-blockshell` theme + `vms-shop` plugin.
2. **Catalog & Data Modeling (Week 2)**
   - Configure WooCommerce tax, shipping, payment gateways.
   - Define product attributes, variations, custom meta (e.g., vendor codes) via ACF or custom tables.
   - Seed demo catalog via WP-CLI (`wp wc product create ...`).
3. **Front-End Blocks & Templates (Week 3)**
   - Build reusable blocks (hero, product slider, testimonial, FAQ).
   - Create page templates entirely in block editor using custom patterns (Home, Shop, Product, Cart, Checkout, Account).
   - Enforce design system via `theme.json` (colors, typography, spacing scale).
4. **Transactions & UX (Week 4)**
   - Customize cart/checkout flows with WooCommerce hooks and custom React components (address validation, delivery slots, etc.).
   - Integrate payment providers (Stripe, Razorpay, PayPal) in sandbox mode.
   - Add email templates via WooCommerce email overrides in plugin.
5. **Launch Hardening (Week 5)**
   - Performance: enable page caching (LiteSpeed/NGINX FastCGI), object cache (Redis), optimize images via Sharp/Imagick pipeline.
   - Security: enforce HTTPS, configure WAF (Cloudflare), set up 2FA for wp-admin, disable XML-RPC, configure backups.
   - QA: Lighthouse audits, cross-browser checks, responsive snapshots.

---

## 5. Key Plugin Features (`vms-shop`)

- **Custom Post Types / Taxonomies**: If catalog needs extras (e.g., brands, lookbooks).
- **Dynamic Blocks**: Server-rendered blocks for price, stock badges, cart minicount.
- **Checkout Enhancements**: Validation, field reordering, multi-step UI, saved carts.
- **Integrations**: Webhooks to ERP/CRM, REST endpoints for mobile app, background jobs via Action Scheduler.
- **Analytics**: Event tracking hooks emitting dataLayer pushes for GTM.

---

## 6. Deployment & Operations

- **Environments**: Dev (auto deploy on push), Staging (content sync + QA), Production.
- **Deploy flow**:
  1. Build assets (`npm run build`).
  2. Composer install with `--no-dev`.
  3. Sync to server via Deployer or GitHub Actions SSH/FTP.
- **Content sync**: Use WP Migrate or Mergebot/Built-in WP Sync for DB + uploads.
- **Monitoring**: Enable server metrics, WooCommerce order failure alerts, cron health checks.

---

## 7. Next Steps Checklist

- [ ] Decide between native block front-end vs headless (Next.js, Astro, etc.).
- [ ] Provision local dev stack and commit bootstrap scripts.
- [ ] Scaffold `vms-blockshell` theme + `vms-shop` plugin.
- [ ] Define design system tokens in `theme.json`.
- [ ] Implement MVP product catalog + checkout flow.
- [ ] Harden performance/security before go-live.

Use this document as the baseline roadmap. Update it as requirements clarify (catalog complexity, ERP integrations, marketing automations, etc.).

