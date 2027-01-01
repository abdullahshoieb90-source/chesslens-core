# ChessLens for Android

An installable APK of the whole app: CPython 3.11, Django, the analysis pipeline
and a real Stockfish binary, all inside the app. The server runs on the phone
and the WebView talks to it over loopback, so nothing has to be hosted anywhere.

```
MainActivity (Java)
  └── Chaquopy: AndroidPlatform + CPython
        └── chesslens_server.start(filesDir, nativeLibraryDir)   [pysrc/]
              ├── android_settings.py     ── Django settings for the phone
              ├── uvicorn (h11, asyncio)  ── serves ASGI on 127.0.0.1:<free port>
              └── vendor/                 ── pure-Python shims (anthropic, openai, yaml)
  └── WebView ──► http://127.0.0.1:<port>/  (the same UI as desktop)
```

## What is where

| Path | Purpose |
|---|---|
| `app/src/main/java/ai/chesslens/app/MainActivity.java` | Starts Python, shows a splash, then the WebView. |
| `pysrc/chesslens_server.py` | Boots Django (env, migrations, statics) and runs uvicorn in a thread. |
| `pysrc/android_settings.py` | Desktop settings + phone overrides (data dir, no daphne, loopback). |
| `pysrc/vendor/` | Shims for dependencies Android cannot install — see its README. |
| `scripts/fetch-stockfish.sh` | Pulls the official `stockfish-android-armv8` release into `jniLibs`. |
| `scripts/prepare-keystore.sh` | Stable release signing key, so APK updates install over older ones. |
| `scripts/make-icons.py` | Regenerates the launcher icons. |

## Building locally

```bash
# once per machine
export ANDROID_HOME=$HOME/Android/Sdk        # or wherever your SDK lives
printf 'sdk.dir=%s\n' "$ANDROID_HOME" > android/local.properties

bash android/scripts/prepare-keystore.sh
bash android/scripts/fetch-stockfish.sh android/app/src/main/jniLibs/arm64-v8a/libstockfish.so

cd android && gradle assembleRelease -PbuildPython="$(command -v python3)"
# -> android/app/build/outputs/apk/release/app-release.apk
```

Gradle copies the Django packages from the repository root into
`app/src/main/python` (via the `syncPythonSources` task) and installs the Python
dependencies through Chaquopy's pip.

## Signing

CI signs every build with the same key, so a new APK installs straight over the
previous one. The key is kept in the Actions cache (`chesslens-android-keystore-v1`);
if you ever clear that cache, or move the build to another fork, the key changes
and Android will refuse the update with *"App not installed"* — uninstall the old
copy first (that also clears the saved API key), or pin your own key once by
setting the `ANDROID_KEYSTORE_BASE64`, `ANDROID_KEYSTORE_PASSWORD`,
`ANDROID_KEY_ALIAS` and `ANDROID_KEY_PASSWORD` repository secrets.

## Notes and limits

- **~75 MB download.** CPython's standard library (`stdlib-*.imy`) dominates;
  the app therefore ships no stripped-down interpreter, just the real one.
- **Keep the app in the foreground** while a review runs: Android can pause a
  backgrounded process mid-analysis. Reviews are CPU-bound, so expect a phone to
  get warm and to take a few minutes per game.
- **arm64 only.** The bundled engine is `stockfish-android-armv8`; x86 phones and
  emulators need an extra binary and an `abiFilter` entry.
- **Android 7.0+** (`minSdk 24`).
- **First launch** runs the migrations and probes the engine, which takes a few
  seconds; later launches reuse the database in the app's files directory.
- **Cleartext HTTP** is allowed only for `127.0.0.1`/`localhost`
  (`res/xml/network_security_config.xml`).
- **API keys** stay on the device: the UI stores them in `localStorage` and sends
  them as `X-<provider>-Key` headers, exactly like the desktop app.
- **Internet is still needed** for the AI explanations and for the fonts/board
  assets the UI loads from CDNs.
