# Pi Roam Voice for Home Assistant

Connect Home Assistant Assist to a persistent Pi Roam session. Home Assistant handles wake words, speech recognition and speech output. The Pi Roam plugin receives text and returns the final answer. No separate bridge service is required.

**Install through HACS as a custom repository.** This repository contains two independently installed components. HACS installs only the Home Assistant integration, not the Pi Roam plugin.

## 1. Prepare Pi Roam

Install the repository root as a Pi Roam plugin source. Follow the [bridge setup](pi-plugin/README.md) to bind a voice token to a dedicated session. Give that session short spoken-answer instructions and restrict its tools. Start with no device, shell, file or other agent access.

**Everyone using this agent shares the same transcript**, across rooms, devices, users and new Assist conversations. The token authenticates Home Assistant, not the speaker. Do not use a privileged session or store private information there. The integration sends the recognized utterance and a random request ID; it does not send audio, usernames or an inventory of entities. The configured Pi Roam model provider may receive the text and prior context.

## 2. Install the Home Assistant component

Requires Home Assistant Core 2025.9.4 or later. Back up your configuration first.

- **Manual installation:** Copy `custom_components/pi_roam/` to `/config/custom_components/pi_roam/`, including translations and brand assets. Do not copy the repository root. Restart Home Assistant when convenient.
- **HACS:** Add `https://github.com/Eirote/pi-roam-home-assistant-voice` as a custom **Integration** repository. Verify that HACS shows **Pi Roam Voice**, not Hermes, before installing. Restart Home Assistant after installation.

In **Settings → Devices & services → Add integration**, select **Pi Roam Voice**. Enter the Pi Roam server origin (e.g. `https://pi.example.org`, no path) and the dedicated voice token. The certificate must be trusted by Home Assistant. HTTP is accepted only for loopback testing; `localhost` refers to Home Assistant's own network namespace, not another host or container. Redirects are rejected. Use **Reconfigure** to rotate the token.

## 3. Test before assigning a voice device

Create a separate assistant in **Settings → Voice assistants** and select Pi Roam Voice as the conversation agent. Keep your existing assistant as the default until testing is finished. Try text first. Then select your speech recognition and TTS engines and assign the test assistant to a satellite. Use Home Assistant's local intent handling for device control where available. Pi Roam Voice does not itself enable Home Assistant tools.

**Configure** controls follow-up listening: never, automatically after a final question (default), or always after a successful answer. Automatic follow-up depends on satellite support. Only complete answers are spoken; no token streaming. A timeout does not mean that backend work stopped. The integration never retries a failed POST automatically.

The device exposes authenticated connection status, API probe latency, last successful connection transition, processing state, active requests, last duration and result. The `pi_roam_conversation_activity` event carries request metadata, not prompt or answer text. API connectivity is checked every minute and does not guarantee model readiness.

## Development

Run `python -m pytest` from the repository root in an isolated environment with `requirements-test-ha.txt` (Python 3.13) or `requirements-test-ha-modern.txt` (Python 3.14). Tests run Home Assistant against a local simulated bridge. See [plugin tests](pi-plugin/README.md) for the other direction. No live credentials are needed.

Home Assistant integration derived from [Wolfram Ravenwolf's Hermes HA integration](https://github.com/WolframRavenwolf/hermes-ha-integration), particularly its speech processing, activity tracking and diagnostics. See [MIT license](LICENSE).
