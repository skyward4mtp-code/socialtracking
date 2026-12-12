# Reference collector

`sources.py` is the social collection module from [lehanrilee/SonTung-tracking](https://github.com/lehanrilee/SonTung-tracking/blob/10bf41b4a264325a10a5a1bd2ddea280e1de90da/tracker/social.py), commit `10bf41b4a264325a10a5a1bd2ddea280e1de90da`, by Lê Hân and repository contributors. Original copyright retained. The unrelated Apple Music collector is omitted. Chrome runs with its default sandbox enabled. No source sessions, private database or private keys are reused.

`collect.py` configures Skyward's five accounts, retains SQLite snapshots independently per platform, exports only public metrics and labels missing, rounded and stale values. No need for an external paid data service. Instagram exact counts/latest posts and X latest posts still need the user's own `IG_SESSION` / `X_SESSION`, as in the reference.
