# SpeakStill for Android

The app shows the same files as the website, copied during the build, and `native.js` connects them to the phone. There is no second version of the interface to maintain.

| File | What it has |
|---|---|
| `MainActivity.java` | the screen, files and sharing |
| `Speech.java` | the phone's voice, spoken or saved to a file |
| `AlarmService.java` | the call button |
| `test.py` | the test that runs on an emulator |

Every push to `main` builds the app on GitHub, tests it on an emulator and updates the [test version](https://github.com/arthursmello/speakstill/releases/tag/android-test).

## Build on your computer

With JDK 17, Gradle 8.11 and the Android SDK: `gradle -p android assembleDebug`

## Test version and final version

The test version is signed with a temporary key that changes in every build. Android therefore refuses to install one over another: save a backup, uninstall the old one and install the new one.

A final version needs one permanent key, kept by the owner of the project and **never** committed. The build reads it from `KEYSTORE_FILE`, `KEYSTORE_PASSWORD` and `KEY_ALIAS`, then `gradle -p android assembleRelease`. Whoever loses that key can no longer update the app on people's phones.

## Known limits

- "Do not disturb" can mute the call button if it does not allow alarms.
- Some brands close apps in the background to save battery. If the call stops by itself, remove the battery restriction of the app.
