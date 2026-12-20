# Security

- Never commit `config.json`, `.env`, credentials, personal memory, or logs.
- API keys must be environment variables or a protected local secret store.
- The desktop Settings UI stores cloud API keys using the current Windows user's Credential Manager through the Windows Vault keyring backend; keys are not serialized into the JSON settings.
- Destructive operations require confirmation.
- Terminal commands are restricted to a small allowlist.
- The dashboard listens only on `127.0.0.1`.
- Desktop microphone listening, launch-at-sign-in, tray background-on-close, and PC automation are separately disabled by default and require explicit user opt-in.
- Wake phrase processing is local. Google command transcription and Edge TTS remain optional, are disclosed in Settings, and do not run without selection.
- Startup registration is limited to the current user's `HKCU\Software\Microsoft\Windows\CurrentVersion\Run` key.
- Persistent memory rejects values containing credential markers.
- Activity for command approval and emergency stop is written to `data/activity.log`.
