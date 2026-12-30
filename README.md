# My-Librarium

A responsive household book-library frontend with a visual map of physical bookcases. The current source is a separate client for the existing Librarium API, not a replacement backend.

## Current source status

The main branch includes the live-account frontend, through [98fc09f](https://github.com/adamrfreeman644/My-Librarium/commit/98fc09fd03daaeaeff285e8b61b18f24a0006a62) (shelf positions and full-shelf end-book movement). The index loads `session.js` and `account-live.js` for authentication, API-backed catalogue records, shared library/shelf actions and series work. A current Librarium API must be reachable at same-origin `/api/v1`; a static-only test server does not provide that API. Do not confuse earlier localStorage demo behaviour with the current live catalogue. No numeric release is declared here, and this source commit is not proof that a particular Docker deployment has been updated.

## Features

- Separate Safi, Adam and Caleb collections.
- Book grid, search and recently added.
- Add/edit/delete books, duplicate warnings, deletion undo, local cover upload.
- Add Book dialog with ISBN lookup, title/author search and manual-entry modes.
- Move books between collections and physical shelf locations.
- Horizontally swipeable A–I bookcases, with a shared bottom baseline.
- Physical paint colours, category colours, shelf labels and approximate capacities.
- Per-bookcase top enclosure selector: no top, no top/sides, fully enclosed.
- Varied decorative book spines (reshuffle on refresh; they do not represent actual inventory).
- Series with ordered entered volumes, owned/missing indicators, reading progress, arcs and manual linking.
- Compact phone/tablet navigation and responsive dialogs.

Layout: left A–E, right F–I, with A and F nearest the headboard. Default capacity is approximately 17 books per shelf. Sample series volume lists are partial examples, not authoritative catalogues.

## Run locally

The frontend has no npm build requirement. To inspect static assets without the Librarium backend:

```sh
python3 -m http.server 8080 --directory dist
```

Open http://localhost:8080. A live sign-in/catalogue requires the same-origin API integration.

## Run with Docker

```sh
docker compose up -d --build
```

The checked-in Compose example defaults to host port 3001; change the host port if occupied. The static nginx container must be paired with the existing same-origin Librarium API route (for example, via the deployment's reverse proxy). The Librarium backend authenticates requests and stores catalogue records; the static image alone does not provide backend storage or access control. Preserve HTTPS and private network boundaries when configuring access.

## Source

- `dist/index.html` — HTML/CSS base and application UI.
- `dist/session.js` and `dist/account-live.js` — current session handling and live API-backed workflow.
- `Dockerfile`, `nginx.conf`, `compose.yaml` — optional static hosting.
- No Sites identity, credentials, production data or hosted access tokens are included.

The UI currently requests fonts from Google Fonts and falls back to local fonts when unavailable.

## Edition measurements and shelf optimisation

The live-account UI now includes a global ISBN/title scan and width entry workflow, optional sprayed-edge support measurements, the combined move checklist, and a preview/apply width optimiser. The sidecar stores measurements independently from the main catalogue and verifies every library/edition request with the signed-in user's existing Librarium token. Back up the `edition-widths` volume alongside catalogue data.

Set `LIBRARIUM_API_BASE` to the internal API base URL and attach the measurement service to the same trusted Docker network as the API (an external network override may be required). The compose example does not publish the measurement-service port; nginx routes same-origin `/width-api/`. Retain your existing same-origin `/api/v1` proxy. Keep the API and width service off the public network.

The optimiser uses a 570 mm width limit and defaults to 17 books per shelf. A deployment-specific `move-config.js` can be mounted read-only over the empty example in `dist/`. To preserve a local custom shelf rule, set the map using the relevant library ID and shelf code. For example, with synthetic identifiers:

```js
window.MY_LIBRARY_SHELF_OVERRIDES = {
  "example-library-id": { "B6": { limit: 34, labels: ["Personal collection"] } }
};
```

Custom labels are allowed only on the configured shelf. Set the exact local label and library ID privately; never publish those values or local catalogue records. The 570 mm limit still applies. The running deployment's configuration is not modified by this source update.

## Next integration work

Verify authentication, book/series edits and shelf ordering against the actual installed Librarium API before treating a deployment as current. Keep the upstream backend independent; the frontend cannot provide catalogue services by itself.

Upstream projects:
- https://github.com/FireBall1725/librarium-web
- https://github.com/FireBall1725/librarium-api

Upstream Librarium is AGPL-3.0-only. Its backend and client source are not bundled here; preserve applicable licences if upstream code is incorporated.
