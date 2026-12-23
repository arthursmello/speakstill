# Security

Found a security problem? Please use **Report a vulnerability** in the [Security tab](https://github.com/arthursmello/speakstill/security) instead of a public issue. Never include API keys or anyone's recordings.

What to know:

- The official site counts visits through Vercel, without cookies: date, approximate place, type of device, browser, referring site and whether the icon was used. Anyone can turn it off in Settings. It never includes anything written or spoken.
- Phrases, history, recordings and the ElevenLabs key stay on the device, **without encryption**. Whoever unlocks the phone can read them.
- The web app is at `arthursmello.github.io`, and browsers treat every site at that address as one. Another page published there could read this app's data and its key. A separate address for SpeakStill is planned.
- Use an ElevenLabs key made only for this app, with access to Text to Speech and Voices only, and with a credit limit. If the phone is lost, delete that key on the ElevenLabs website.
- The backup file has everything, **including the history and the ElevenLabs key, without encryption**. Treat it like a password. To give phrases to someone, uncheck "Include history and ElevenLabs key" before saving. A key in a restored copy is used only after the person confirms.
- With ElevenLabs connected, the text to be spoken is sent to them.
- The Android test app is a debug version. Do not treat it as a final one.
