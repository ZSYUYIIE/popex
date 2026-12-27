# Design

- **Before anything else.** One piece of ASGI middleware sees every request, also those for static files, and passes the answers of the app through untouched, so that long downloads and audio still stream.
- **The name, against DNS rebinding.** The attack needs a name that the attacker controls in the public DNS. Numbers, names without a dot and endings such as `.local` are not in it, so they stay open without any setting. A list of allowed names alone would have broken `http://my-pc:8000`.
- **`Sec-Fetch-Site` first, `Origin` second.** Browsers set the first themselves, and it is right behind a reverse proxy too, where `Origin` and `Host` differ. It is missing on plain `http` to another computer, where `Origin` decides.
- **Neither header: allowed.** That is curl, a script or the smoke test. They run with the rights of the person who starts them.
- **`same-site` is refused.** Another program on another port of this computer counts as the same site, and is not PopEx.
- **No login.** It would not help against either attack while the person is logged in, and PopEx is for one person.
