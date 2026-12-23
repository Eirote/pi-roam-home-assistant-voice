# Pi Roam Voice

Development bridge for a dedicated Home Assistant voice session. The server and worker run in Pi Roam. No separate daemon or browser sign-in is needed. The Python integration in this branch still targets Hermes; do not install it as Pi Roam Voice yet.

## Isolated test

From the repository root with Node 26.15.1 or later and Pi Roam available, install development dependencies with `npm install --ignore-scripts`, then run `npm run check` and `npm test`. The test uses a temporary Pi Roam server, a session worker and a scripted model. It does not need a real provider or a Home Assistant instance.

## Development configuration

Load the repository root, not the plugin subfolder. The server reads `eirote.voice.json` from the Pi's own configuration directory. Without a readable configuration, requests are denied. Example shape (replace both placeholders):

```json
{"session":"DEDICATED_SESSION_ID","tokenHash":"SHA256_HEX_OF_TOKEN"}
```

Generate a fresh 32-byte random token encoded as unpadded base64url and store only the SHA-256 hex digest of that **encoded string** in the file. Keep the token itself in the client. Never commit either. Remove the configuration to revoke access. Revocation doesn't undo actions already submitted.

This credential allows prompts to the session, including use of its enabled tools. It does **not** authenticate the speaker. Use a dedicated test session with no sensitive tools or personal data, not an unrestricted agent. Use HTTPS on a trusted network outside loopback. Do not expose this prototype to the public internet.

## HTTP protocol v1

Both endpoints require `Authorization: Bearer <token>`.

- `GET /api/voice/v1/health` returns `{"version":1}` for valid credentials. It does not start the agent or check model readiness.
- `POST /api/voice/v1/conversation` accepts JSON such as `{"requestId":"turn-1","text":"Wie warm ist es?"}` and returns `{"requestId":"turn-1","speech":"20 Grad."}`. Only final text is returned. The client cannot choose a session. Use a new random UUID for each utterance and reuse it only for identical retries. Text is limited to 4096 characters.

Only one active HTTP turn is accepted at a time (409 when busy). A 502 indicates an unavailable or incomplete answer. A 504 after 60 seconds ends the wait, **not** the underlying work. Never automatically resubmit an ambiguous failure with a new ID: actions may already have run. This version has no streaming, announcement support or configuration UI.
