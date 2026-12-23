package io.github.arthursmello.speakstill;

import android.Manifest;
import android.app.Activity;
import android.content.*;
import android.content.pm.PackageManager;
import android.graphics.Color;
import android.media.AudioManager;
import android.net.Uri;
import android.os.*;
import android.provider.MediaStore;
import android.view.*;
import android.webkit.*;
import android.widget.FrameLayout;
import androidx.core.content.FileProvider;
import androidx.core.graphics.Insets;
import androidx.core.view.*;
import java.io.*;
import java.util.*;

/** Shows the same pages as the website, from inside the app, and gives them what a website cannot do. */
public class MainActivity extends Activity {
    private static final String HOST = "appassets.androidplatform.net"; // reserved by Google for local files
    private static final int PICK = 1, SAVE = 2;

    private WebView web;
    private FrameLayout root;
    private Speech speech;
    private ValueCallback<Uri[]> picking;
    private File saving;
    private boolean keyboard = false;

    @Override protected void onCreate(Bundle state) {
        super.onCreate(state);
        setVolumeControlStream(AudioManager.STREAM_MUSIC);
        WindowCompat.setDecorFitsSystemWindows(getWindow(), false);
        web = new WebView(this);
        root = new FrameLayout(this);
        root.addView(web);
        setContentView(root);
        ViewCompat.setOnApplyWindowInsetsListener(root, (v, all) -> {
            Insets i = all.getInsets(WindowInsetsCompat.Type.systemBars() | WindowInsetsCompat.Type.displayCutout() | WindowInsetsCompat.Type.ime());
            v.setPadding(i.left, i.top, i.right, i.bottom);
            boolean typing = all.isVisible(WindowInsetsCompat.Type.ime());
            if (typing != keyboard) { keyboard = typing; tell("keyboard", typing ? "1" : ""); }
            return WindowInsetsCompat.CONSUMED;
        });

        if ((getApplicationInfo().flags & android.content.pm.ApplicationInfo.FLAG_DEBUGGABLE) != 0) WebView.setWebContentsDebuggingEnabled(true);
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setMediaPlaybackRequiresUserGesture(false);
        s.setAllowFileAccess(false);
        s.setAllowContentAccess(false);
        s.setTextZoom(100); // the app has its own text size
        web.setBackgroundColor(Color.TRANSPARENT);
        web.setWebViewClient(new Pages());
        web.setWebChromeClient(new WebChromeClient() {
            @Override public boolean onShowFileChooser(WebView v, ValueCallback<Uri[]> done, FileChooserParams p) { return pick(done, p); }
        });
        speech = new Speech(this, this::tell);
        web.addJavascriptInterface(new Bridge(), "SpeakStillAndroid");
        AlarmService.onStopped = () -> runOnUiThread(() -> { keepScreenOn(false); tell("alarmStopped", ""); });
        web.loadUrl("https://" + HOST + "/index.html");

        /* Asked once, when the app opens, and never in the middle of a call for help */
        SharedPreferences prefs = getPreferences(MODE_PRIVATE);
        if (Build.VERSION.SDK_INT >= 33 && !prefs.getBoolean("asked", false) && checkSelfPermission(Manifest.permission.POST_NOTIFICATIONS) != PackageManager.PERMISSION_GRANTED) {
            prefs.edit().putBoolean("asked", true).apply();
            requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS}, 0);
        }
    }

    @Override protected void onDestroy() {
        AlarmService.onStopped = null;
        speech.shutdown();
        root.removeAllViews();
        web.destroy();
        super.onDestroy();
    }

    @Override public void onBackPressed() {
        web.evaluateJavascript("!!(window.onNativeBack && onNativeBack())", r -> { if (!"true".equals(r)) moveTaskToBack(true); });
    }

    private void tell(String event, String id) {
        String js = "window.onNative && onNative(" + org.json.JSONObject.quote(event) + "," + org.json.JSONObject.quote(id) + ")";
        runOnUiThread(() -> web.evaluateJavascript(js, null));
    }

    private void keepScreenOn(boolean on) {
        if (on) getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        else getWindow().clearFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
    }

    /* ---------- Pages ---------- */
    private class Pages extends WebViewClient {
        @Override public WebResourceResponse shouldInterceptRequest(WebView v, WebResourceRequest r) {
            Uri u = r.getUrl();
            if (!HOST.equals(u.getHost())) return null;
            String path = u.getPath() == null || u.getPath().equals("/") ? "index.html" : u.getPath().substring(1);
            try {
                InputStream in = path.startsWith("out/") ? new FileInputStream(new File(speech.folder(), new File(path).getName())) : getAssets().open(path);
                return new WebResourceResponse(mime(path), "utf-8", in);
            } catch (IOException e) {
                return new WebResourceResponse("text/plain", "utf-8", 404, "Not found", new HashMap<>(), new ByteArrayInputStream(new byte[0]));
            }
        }
        @Override public boolean shouldOverrideUrlLoading(WebView v, WebResourceRequest r) {
            if (HOST.equals(r.getUrl().getHost())) return false;
            try { startActivity(new Intent(Intent.ACTION_VIEW, r.getUrl())); } catch (ActivityNotFoundException ignored) {}
            return true;
        }
    }

    private static String mime(String p) {
        if (p.endsWith(".html")) return "text/html";
        if (p.endsWith(".css")) return "text/css";
        if (p.endsWith(".js")) return "text/javascript";
        if (p.endsWith(".png")) return "image/png";
        if (p.endsWith(".wav")) return "audio/wav";
        return "application/octet-stream";
    }

    /* ---------- Files ---------- */
    private boolean pick(ValueCallback<Uri[]> done, WebChromeClient.FileChooserParams p) {
        if (picking != null) picking.onReceiveValue(null);
        picking = done;
        boolean audio = String.join(",", p.getAcceptTypes()).contains("audio");
        Intent i = new Intent(Intent.ACTION_GET_CONTENT).addCategory(Intent.CATEGORY_OPENABLE).setType("*/*");
        if (audio) i.putExtra(Intent.EXTRA_MIME_TYPES, new String[]{"audio/*", "application/ogg"});
        try { startActivityForResult(i, PICK); return true; }
        catch (ActivityNotFoundException e) { picking = null; return false; }
    }

    /* The address comes from another app. It must not point to the private files of this one.
       "contains", because Android also accepts a user number before the name, as in 0@name */
    private boolean isFromOutside(Uri uri) {
        return uri != null && "content".equals(uri.getScheme()) && uri.getAuthority() != null && !uri.getAuthority().contains(getPackageName());
    }

    @Override protected void onActivityResult(int code, int result, Intent data) {
        Uri uri = result == RESULT_OK && data != null ? data.getData() : null;
        if (!isFromOutside(uri)) uri = null;
        if (code == PICK && picking != null) { picking.onReceiveValue(uri == null ? null : new Uri[]{uri}); picking = null; }
        if (code == SAVE && saving != null) {
            boolean ok = uri != null;
            if (ok) try (OutputStream o = getContentResolver().openOutputStream(uri)) { copy(saving, o); } catch (IOException e) { ok = false; }
            saving = null;
            tell(ok ? "saved" : "saveFailed", "");
        }
    }

    private static void copy(File f, OutputStream o) throws IOException {
        try (InputStream in = new FileInputStream(f)) { byte[] b = new byte[65536]; for (int n; (n = in.read(b)) > 0; ) o.write(b, 0, n); }
    }

    private void saveInDownloads(File f, String type) {
        if (Build.VERSION.SDK_INT < 29) {
            saving = f;
            startActivityForResult(new Intent(Intent.ACTION_CREATE_DOCUMENT).addCategory(Intent.CATEGORY_OPENABLE).setType(type).putExtra(Intent.EXTRA_TITLE, f.getName()), SAVE);
            return;
        }
        /* Outside the main thread, and more than once: the phone's file service can be busy or restarting */
        new Thread(() -> {
            for (int i = 0; i < 4; i++) {
                if (i > 0) SystemClock.sleep(700L * i);
                if (writeDownload(f, type)) { tell("saved", ""); return; }
            }
            tell("saveFailed", "");
        }).start();
    }

    private boolean writeDownload(File f, String type) {
        ContentValues c = new ContentValues();
        c.put(MediaStore.MediaColumns.DISPLAY_NAME, f.getName());
        c.put(MediaStore.MediaColumns.MIME_TYPE, type);
        c.put(MediaStore.MediaColumns.RELATIVE_PATH, Environment.DIRECTORY_DOWNLOADS);
        Uri uri = null;
        try {
            uri = getContentResolver().insert(MediaStore.Downloads.EXTERNAL_CONTENT_URI, c);
            if (uri == null) throw new IOException("no address for the file");
            try (OutputStream o = getContentResolver().openOutputStream(uri)) { copy(f, o); }
            return true;
        } catch (Exception e) {
            android.util.Log.e("SpeakStill", "save, bytes: " + f.length(), e);
            try { if (uri != null) getContentResolver().delete(uri, null, null); } catch (RuntimeException ignored) {}
            return false;
        }
    }

    /* ---------- What the pages can call ---------- */
    private class Bridge {
        private File file;

        @JavascriptInterface public String voices() { return speech.voices(); }
        @JavascriptInterface public void speak(String id, String text, String lang, String voice, float rate) { speech.speak(id, text, lang, voice, rate, false); }
        @JavascriptInterface public void speakToFile(String id, String text, String lang, String voice, float rate) { speech.speak(id, text, lang, voice, rate, true); }
        @JavascriptInterface public void stopSpeaking() { speech.stop(); }

        @JavascriptInterface public boolean ringing() { return AlarmService.ringing; }
        @JavascriptInterface public void startAlarm(String title, String stop) {
            runOnUiThread(() -> {
                keepScreenOn(true);
                try { startForegroundService(new Intent(MainActivity.this, AlarmService.class).putExtra("title", title).putExtra("stop", stop)); }
                catch (IllegalStateException e) { /* Android does not allow it while the app is in the background */
                    android.util.Log.e("SpeakStill", "call", e);
                    keepScreenOn(false);
                    tell("alarmStopped", "");
                }
            });
        }
        @JavascriptInterface public void stopAlarm() { runOnUiThread(() -> { keepScreenOn(false); stopService(new Intent(MainActivity.this, AlarmService.class)); }); }

        /* Files arrive in pieces, because a backup with recordings can be large */
        @JavascriptInterface public boolean fileStart(String name) {
            File dir = new File(getCacheDir(), "share");
            dir.mkdirs();
            File[] old = dir.listFiles();
            if (old != null) for (File f : old) if (System.currentTimeMillis() - f.lastModified() > 3600000) f.delete();
            file = new File(dir, new File(name).getName());
            return !file.exists() || file.delete();
        }
        @JavascriptInterface public boolean fileAdd(String base64) {
            try (OutputStream o = new FileOutputStream(file, true)) { o.write(android.util.Base64.decode(base64, android.util.Base64.DEFAULT)); return true; }
            catch (IOException e) { return false; }
        }
        @JavascriptInterface public void fileSave(String type) { File f = file; runOnUiThread(() -> saveInDownloads(f, type)); }
        @JavascriptInterface public boolean fileShare(String type) {
            try {
                Uri uri = FileProvider.getUriForFile(MainActivity.this, getPackageName() + ".files", file);
                Intent i = new Intent(Intent.ACTION_SEND).setType(type).putExtra(Intent.EXTRA_STREAM, uri).addFlags(Intent.FLAG_GRANT_READ_URI_PERMISSION);
                i.setClipData(ClipData.newRawUri(null, uri));
                startActivity(Intent.createChooser(i, null));
                return true;
            } catch (RuntimeException e) { android.util.Log.e("SpeakStill", "share", e); return false; }
        }

        @JavascriptInterface public void dark(boolean dark) {
            runOnUiThread(() -> {
                root.setBackgroundColor(Color.parseColor(dark ? "#0D1619" : "#F3F6F7"));
                WindowInsetsControllerCompat c = WindowCompat.getInsetsController(getWindow(), root);
                c.setAppearanceLightStatusBars(!dark);
                c.setAppearanceLightNavigationBars(!dark);
            });
        }
    }
}
