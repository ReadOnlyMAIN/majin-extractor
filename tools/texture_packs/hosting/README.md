# Map 513 distribution

The Free Worker serves one opaque path per approved PCK. No R2 subscription,
custom domain, public index or storage credentials are required. The Free plan
allows 100,000 Worker requests per day across the account. A fresh download
uses one GET request per voice pack or 11 or 25 GET requests per texture pack plus any preflight or retry requests. Quota exhaustion
can interrupt service. Keep the account on Workers Free if a hard stop matters.

## Deployment

Run from the extractor root. Use Node 22, Python 3 and both texture packs.
Build the eight [voice packs](../../../godot/cutscenes/README.md#voice-downloads)
first. The staging script reads output/language-packs and output/texture-packs.
The generated output/pack-host/identity.json keeps the Worker name and route
prefix stable. Back it up privately. Never place account tokens in the game.

1. Run `python tools/texture_packs/hosting/prepare.py` and install the Wrangler
   CLI with `npm install --prefix output/pack-host wrangler@4.92.0`.
2. From output/pack-host run `npx wrangler dev --local --ip 127.0.0.1 --port 8793`.
   From the extractor root run `python tools/texture_packs/hosting/check_host.py http://127.0.0.1:8793`
   and `python tools/texture_packs/hosting/test_client.py --local`.
3. From output/pack-host review `npx wrangler deploy --dry-run`, authenticate
   with Wrangler and deploy with `npx wrangler deploy`. Only the assets directory
   is served through the Worker. Keep run_worker_first enabled.
4. From the extractor root run `python tools/texture_packs/hosting/prepare.py --origin https://WORKER.ACCOUNT.workers.dev`
   using the actual deployment origin. Copy output/pack-host/pack_catalog.gd
   into majin-godot/texture_packs and run `python tools/texture_packs/hosting/test_client.py`.
   Use --voices-only to skip texture downloads. The test uses an isolated Linux user data directory. It never writes to the
   player's settings or installation.

## Client contract

Add an instance of pack_downloader.gd to the scene tree and connect progress
and completed before calling download(2) or download(4). Handle the immediate
Error first. Successful starts complete asynchronously. Progress counts verified
bytes. Cancellation emits ERR_SKIP and keeps verified blocks for the next try.
After OK, refresh available_qualities(). Selecting a texture quality remains a
separate action. A mounted pack cannot be replaced within its current process.

Requests require an exact aligned Range and X-Majin-Pack header. Ordinary
browser navigation, raw block paths and directory listing are rejected.
This discourages indexing and casual linking. Anyone with a copy of the game
can reproduce the requests. Cross-origin browser clients are allowed so Web
exports can work without a fixed distribution origin. Block and final SHA-256
pins protect integrity independently of the host. A new pack release needs
matching client pins and a new deployment. Retain old versions if older game
clients must keep downloading them.
