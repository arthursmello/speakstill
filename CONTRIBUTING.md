# Contributing

Thank you. People depend on this app to talk, so the first rule is: **a change must never leave someone without a voice.**

You can write issues in English, Portuguese or Spanish.

## Without coding

- Test on a real phone and tell us the model, the browser and what happened.
- Review a translation.
- Tell us what is hard to use. Reports from people who use AAC, families and speech therapists are the most valuable.

Please do not post health information or recordings of anyone in issues.

## Add a language

1. In `i18n.js`, copy the `en` block, translate it and use the two-letter language code.
2. Add words of your language to `HINTS`, which picks the icon and tag of a phrase.
3. Open the app, choose the language in Settings and check every screen.

## Code

Plain HTML, CSS and JavaScript. No build step and no dependencies.

    python3 -m http.server 8000

Then open <http://localhost:8000>.

| File | What it has |
|---|---|
| `index.html` | the screen |
| `app.js` | how it works |
| `i18n.js` | all the texts |
| `style.css` | the look |
| `sw.js` | offline use |
| `native.js` | connects the same pages to the Android app |
| `android/` | the Android app |

To run the tests: `pip install -r tests/requirements.txt`, `python3 -m playwright install chromium webkit`, `python3 tests/web.py` and, for the engine of iPhones, `python3 tests/web.py webkit`. They also run by themselves in every pull request, together with a check that points out sensitive changes.

Before opening a pull request:

- Keep large buttons, strong contrast and use without precise touch.
- Check that speech works offline and when ElevenLabs fails.
- Do not lose data already saved on phones. Changes in the database need a migration.
- Do not add ads, libraries loaded from other sites or any tracking besides the visit count that already exists. It must never see phrases, texts, recordings, voices or keys.
- Raise the number of `CACHE` in `sw.js`, or phones will keep the old version.
- Never include API keys.
- Do not loosen the Content-Security-Policy in `index.html`, and do not build HTML from text (`innerHTML`).

By contributing, you agree that your work is published under GPL-3.0.
