# Security

- Never commit `config.json`, `.env`, credentials, personal memory, or logs.
- API keys must be environment variables or a protected local secret store.
- Destructive operations require confirmation.
- Terminal commands are restricted to a small allowlist.
- The dashboard listens only on `127.0.0.1`.
- Persistent memory rejects values containing credential markers.
- Activity for command approval and emergency stop is written to `data/activity.log`.
