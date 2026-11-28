# Food Decision Intelligence browser extension (v0.1.0)

A Manifest V3 extension for Chrome and Edge. You click it while viewing a packaged-food product page.
You check the product details, then send them to this project's API. The popup then shows the grade,
the price per 100 g/ml, the price records from other shops and better alternatives.

It is not a scraper. It runs only when you click it, only on the tab you are looking at. It sends
only the fields you approved.

## How it behaves on each site

The backend decides the mode for each site (`GET /api/extension/site-policy`, from
`config/extension_sites.json`). This means a change of policy does not need a new extension release.

| Mode | Sites (v1) | What happens |
| --- | --- | --- |
| `auto_fill` | Open Food Facts | On click, the extension reads the visible product name, brand, pack size, price, image and nutrition table, and pre-fills the form |
| `user_entry` | Blinkit, Zepto, Swiggy Instamart, BigBasket, JioMart, Amazon, Flipkart, and **every site not listed** | The page is not read. The form opens with the page address only, and you type what you see |
| `blocked` | none yet | The extension stops |

The retailer terms in `reports/SOURCE_AUTHORIZATION_AND_COMPLIANCE_REGISTER.md` forbid collecting
listings or prices with automated tools. That is why those sites are `user_entry`. To allow auto-fill
on a brand's own site, read its terms first. Then add it to `config/extension_sites.json` with
`"mode": "auto_fill"`.

## Privacy

- **Permissions:** it asks only for `activeTab`, `scripting` and `storage`, plus access to the
  local API. It has no content scripts, no background worker, and no access to `cookies`, `history`
  or `webRequest`.
- **What it reads:** `extract.js` reads schema.org JSON-LD, `og:` meta tags, the page heading and a
  visible nutrition table. It never reads cookies, web storage, form fields, passwords or account
  data. A unit test checks the source files for these.
- **What it sends:** requests use `credentials: "omit"`. No retailer cookies or session data are
  sent. The API rejects any field outside the product fields (`extra="forbid"`).
- **When it sends:** nothing is sent until you tick "I checked these values" and press Send.
- **Price records:** every price is stored with the shop, the cleaned page URL, the time you saw it
  and the evidence kind "captured by browser extension".
- **Keys:** the extension holds no API keys. Gemini and other keys stay on the backend.

## Install (development)

1. Start the API: `./run.sh api` (http://localhost:8000).
2. Optional: set `WEB_APP_URL=http://localhost:3000` in `.env` so the popup links to the full report.
3. In Chrome, open `chrome://extensions`, turn on Developer mode, click **Load unpacked**, and choose
   this `extension/` folder.
4. Open a product page and click the extension icon.

To use a deployed API, open the extension's **Settings** and enter its https address. Chrome asks
you once to allow that one host.

## Files

| File | Role |
| --- | --- |
| `manifest.json` | Permissions and entry points |
| `popup.html`, `popup.js`, `popup.css` | Review form and result panel |
| `extract.js` | Injected on click, only on `auto_fill` sites |
| `lib/parse.js` | Pure parsers for price, pack size, JSON-LD and nutrition rows |
| `lib/policy.js` | Site-policy lookup; falls back to typing only if the policy cannot be loaded |
| `lib/request.js` | Builds the request body from the reviewed form |
| `lib/api.js` | Calls to the project API |
| `options.html`, `options.js` | API address and PIN/city |

## Tests

```bash
cd extension && npm test     # node --test, no dependencies
```

The backend side is tested in `tests/test_extension_api.py`.
