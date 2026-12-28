## Why

A tablet or a phone is where many musicians read from, and PopEx runs on their computer. The README says that `--host 0.0.0.0` opens it to them, but the address of the computer has to be found by other means, and the page itself says nothing. It also says nothing about the other side of it: PopEx has no login, so everyone in the network can then delete recordings, and the page still read "Runs on this computer", even on the tablet.

## What Changes

- The page says when PopEx is open to the network, names the address to open on another device, and says what others can do.
- While only one computer can open it, "How it works" says how to open it to a tablet and what that means.
- `GET /api/network` gives the address, or null.

How PopEx is started stays as it is: for one computer, unless chosen otherwise.

## Capabilities

### Modified Capabilities

- `recording-intake`: the page says who can open PopEx.

## Impact

`app/network_address.py`, one endpoint, the home page, tests, README. PopEx asks its own port under its own address. Nothing leaves the computer for that.
