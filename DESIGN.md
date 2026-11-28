---
version: alpha
name: Food Intelligence
description: Evidence-led packaged-food analysis with a warm, precise consumer decision-support interface.
colors:
  primary: "#163D2B"
  deep: "#0F2A1E"
  sage: "#A8B9A0"
  soft: "#E7EDE2"
  gold: "#C6A66B"
  ivory: "#F8F5EC"
  text: "#252A26"
  muted: "#5C625D"
  border: "#E7E3D8"
  warning: "#E9A65B"
  danger: "#D96B63"
typography:
  sans:
    fontFamily: "Inter, ui-sans-serif, system-ui, -apple-system, Segoe UI, sans-serif"
  display:
    fontFamily: "Manrope, Inter, ui-sans-serif, system-ui, sans-serif"
  data:
    fontFamily: "Inter, ui-sans-serif, system-ui, sans-serif"
rounded:
  control: "0.75rem"
  card: "1.25rem"
  pill: "9999px"
spacing:
  content-max: "80rem"
  section-gap: "1.5rem"
components:
  app-shell: { navigation: "deep forest sidebar on desktop; mobile bottom bar (Home, Scan, Compare, Profile, More) with a bottom-sheet menu" }
  card: { surface: "white on warm ivory", border: "subtle", radius: "card" }
  button: { primary: "forest fill", secondary: "white outline", focus: "visible forest ring" }
  field: { surface: "white", border: "line", focus: "visible forest ring" }
  evidence: { declared: "sage", derived: "blue", interpreted: "amber", verified: "green", unknown: "neutral" }
  chart: { palette: "forest, sage, amber, restrained semantic red" }
---

# Food Intelligence Design System

## Overview

### Creative North Star

The interface should feel like a food-label inspection desk: warm paper, clear type, structured evidence, and calm analytical instruments. The distinctive signature is the evidence trail attached to product details: a value is always shown with its source state and missing information stays visibly missing.

### Product context and register

- **Audience and primary job:** People comparing Indian packaged-food labels who need to understand product identity, ingredients, nutrition, claims, and available prices.
- **Target market(s) and evidence:** India is the product's stated context and the supported product categories, INR pricing, Open Food Facts usage, FSSAI references, and English India locale appear in repository documentation and API behavior.
- **Locale(s) and language policy:** English (`en-IN`) currently. Use Indian number and currency conventions where applicable; do not imply localization beyond the implemented language.
- **Usage scene:** Desktop and mobile browser use while checking a package, saved product page, or analysis report.
- **Register:** Hybrid. The public home page is editorial and explanatory; application routes are task-oriented product UI.
- **Memorable signature:** Field-level evidence labels and an explicit provenance trail.
- **Restraint:** Reports, forms, comparisons, and analytics favor legibility and trustworthy data over decoration.
- **Anti-references:** Generic admin templates, retailer storefronts, fabricated product imagery, and medical-looking diagnostic interfaces.
- **Token ownership/runtime mapping:** Runtime CSS tokens in `web/src/app/globals.css` are canonical. This document mirrors them; update both when changing shared visual decisions.

## Colors

Forest `#163D2B` anchors actions and the brand, deep forest `#0F2A1E` anchors navigation, and warm ivory `#F8F5EC` is the canvas, with `#FFFDF8` card surfaces. Sage `#A8B9A0` is the secondary accent and light sage tints (`#EEF2EA`, `#DFE7D9`) mark supportive evidence surfaces. Text is charcoal `#252A26`; muted text `#5C625D` keeps 4.5:1 on ivory; borders use `#E7E3D8`. Muted gold `#C6A66B` is a sparing highlight (logo point, AI explanation accent, step numbers) and never a status colour. Amber signals a recoverable caution and red an error or potential inconsistency. Colour alone never carries a status: labels and icons accompany it.

### Source trust labels

Product sources carry one restrained label from `web/src/lib/labels.ts` (`sourceTrust`): Label verified, Source verified, Retailer listing, Open Food Facts, Search-grounded estimate, User submitted, Unverified, or Synthetic demo. "Label verified" is only shown when the API records a check against the printed pack. Prices and observations also show freshness ("Seen 12 days ago"); a shop is named cheapest only with two or more comparable prices from the last 30 days. Price rows carry an identity class (Same product, Different variant, Pack size not stated) and alternatives are always marked "Alternative product", following `src/normalise/match_class.py`.

### Logo

A geometric leaf on a forest tile whose vein is a check mark, with a small gold point (`LogoMark` in `web/src/components/Brand.tsx`, `web/src/app/icon.svg`). It is drawn on a 32×32 grid so it stays legible as a favicon and extension icon.

## Typography

Inter is the body and data face; Manrope is reserved for headings. Use tabular numerals for scores, nutrient amounts, timestamps, and prices. Preserve natural sentence case in labels and actions. System UI fallbacks keep the interface readable when remote font loading is unavailable.

## Layout

Application screens use a centered content area up to 80rem inside a responsive shell. Desktop uses a collapsible deep-forest sidebar; below 1024px a slim top bar and a fixed bottom navigation bar (Home, Scan, Compare, Profile, More) replace it, and More opens the full menu as a bottom sheet. Cards and section gaps follow the existing 18px card radius and 24px rhythm. Dense comparisons scroll horizontally inside their own region rather than widening the page. Reserve space for async states and product imagery.

## Elevation & Depth

Hierarchy comes primarily from paper-like white surfaces, subtle borders, and restrained shadows. Use blur only for sticky navigation surfaces. Avoid glass effects and stacked shadows on analytical content.

## Shapes

Controls use 12px corners, cards use 18px corners, and status badges use pill shapes. The icon family is the repository's custom, consistent outline SVG set in `web/src/components/icons.tsx`; keep icon-only actions named for assistive technology.

## Components

### Foundational visual states

Controls need clear hover, focus-visible, selected, disabled, busy, warning, and error states. Loading surfaces use stable skeleton geometry or a labeled spinner. Respect `prefers-reduced-motion`.

### Buttons and actions

Use solid forest for the primary action, white bordered buttons for secondary actions, and text links for low-emphasis navigation. A busy action keeps its original footprint and has a perceivable status.

### Navigation and data display

The landing page header and application sidebar are deliberate register variants. Product lists, comparison tables, charts, evidence badges, and score indicators reuse shared primitives. Charts need titles, units or meaningful descriptions, and a text fallback when data is unavailable.

### Forms and overlays

Inputs use shared field styling and explicit labels. URL, saved-page, image, and manual-entry flows remain separate and honest about persistence and verification. Uploads explain accepted file types and size limits. Mobile navigation behaves as an accessible modal drawer. Errors stay inline with a next step.

### Iconography

Use the local outline SVG icon set. Keep icons small and optically aligned; text labels remain on primary actions.

### Motion

Use short transitions for hover and state changes only. Disable nonessential motion for reduced-motion users. Do not animate analytical charts to imply significance.

### Content and data visualization

Use plain, non-clinical language. Distinguish total pack price from normalized unit price. Label demo records as synthetic. Never imply ML, verification, image validation, retailer authorization, or healthier outcomes beyond current evidence. Keep missing values unknown.

## Do's and Don'ts

- **Do:** Show provenance and evidence state beside a claim or value.
- **Do:** Use API data for product counts and distributions; show an honest empty or unavailable state when data is absent.
- **Don't:** Add stock product imagery or fabricated real-product statistics.
- **Don't:** Present deterministic scores as medical assessments or trained-model predictions.
