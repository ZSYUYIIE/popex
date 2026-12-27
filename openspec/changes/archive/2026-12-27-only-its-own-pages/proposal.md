# Only its own pages

## Why

PopEx has no login, and private recordings are to stay private. Tried in a browser while PopEx was running:

- A page of another website added a recording to PopEx. It could also have started drafts.
- A website whose name was pointed at this computer read the list of recordings, and could have read, changed and deleted all of them. PopEx answered under any name.
- `docker compose up` opened port 8000 on every network of the computer. Everyone on the same Wi-Fi could use PopEx. The other ways to start it open it to the computer only.

## What changes

- PopEx answers under addresses in numbers, names without a dot, names of local networks, and names set in `POPEX_SERVER_NAMES`. No other site can have one of those.
- What changes something is refused when the browser says that it comes from a page that is not PopEx's own.
- Docker opens the port to this computer only. The README says how to open it to a network and what that means.
