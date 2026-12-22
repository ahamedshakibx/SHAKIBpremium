# ZX Guest Generator integration note

Added `zx-guest-gen.py` as a local guest-account manager for SHAKIB PREMIUM.

## Run

```bash
python zx-guest-gen.py
```

It imports existing account records from `.txt` (`uid:password`) or `.json`, deduplicates by UID, validates required fields, and exports `guest_accounts.json` plus `guest_accounts.txt`. It is deliberately local-only: it does not create accounts against Garena endpoints or request access tokens.

The existing dashboard's Default/Premium generator paths remain unchanged. Live remote account registration from the supplied script was not wired into the dashboard.
