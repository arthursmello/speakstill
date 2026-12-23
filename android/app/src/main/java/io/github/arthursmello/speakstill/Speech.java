package io.github.arthursmello.speakstill;

import android.content.Context;
import android.os.*;
import android.speech.tts.*;
import java.io.File;
import java.util.*;
import java.util.function.BiConsumer;
import org.json.*;

/** The phone voice. Works offline when the voice is installed on the phone. */
class Speech {
    private final BiConsumer<String, String> tell;
    private final File folder;
    private final Handler main = new Handler(Looper.getMainLooper());
    private final List<Runnable> waiting = new ArrayList<>();
    private TextToSpeech tts;
    private int state = 0; // 0 starting, 1 ready, -1 no voice on this phone

    Speech(Context c, BiConsumer<String, String> tell) {
        this.tell = tell;
        folder = new File(c.getCacheDir(), "out");
        folder.mkdirs();
        File[] old = folder.listFiles();
        if (old != null) for (File f : old) f.delete();
        tts = new TextToSpeech(c.getApplicationContext(), s -> main.post(() -> started(s)));
    }

    private void started(int status) {
        state = status == TextToSpeech.SUCCESS ? 1 : -1;
        if (state == 1) tts.setOnUtteranceProgressListener(new UtteranceProgressListener() {
            @Override public void onStart(String id) {}
            @Override public void onDone(String id) { tell.accept("done", id); }
            @Override public void onStop(String id, boolean interrupted) { tell.accept("error", id); }
            @Override public void onError(String id) { tell.accept("error", id); }
            @Override public void onError(String id, int code) { tell.accept("error", id); }
        });
        List<Runnable> now = new ArrayList<>(waiting);
        waiting.clear();
        for (Runnable r : now) r.run();
        tell.accept("voices", "");
    }

    File folder() { return folder; }

    /* The id becomes the name of a file, so it cannot have dots or slashes */
    private static boolean isId(String id) { return id != null && id.matches("[a-z0-9]{1,40}"); }
    void delete(String id) { if (isId(id)) new File(folder, id + ".wav").delete(); }

    void speak(String id, String text, String lang, String voice, float rate, boolean toFile) {
        if (!isId(id)) return;
        if (text == null || lang == null || voice == null) { tell.accept("error", id); return; }
        main.post(() -> {
            Runnable r = () -> {
                if (state != 1) { tell.accept("error", id); return; }
                Voice v = null;
                if (!voice.isEmpty()) try { for (Voice x : tts.getVoices()) if (x.getName().equals(voice)) v = x; } catch (RuntimeException ignored) {}
                if (v != null) tts.setVoice(v);
                else if (tts.setLanguage(Locale.forLanguageTag(lang)) < 0) { tell.accept("error", id); return; }
                tts.setSpeechRate(rate);
                int done = toFile ? tts.synthesizeToFile(text, null, new File(folder, id + ".wav"), id) : tts.speak(text, TextToSpeech.QUEUE_ADD, null, id);
                if (done != TextToSpeech.SUCCESS) tell.accept("error", id);
            };
            if (state == 0) waiting.add(r); else r.run();
        });
    }

    void stop() { main.post(() -> { waiting.clear(); if (state == 1) tts.stop(); }); }

    String voices() {
        JSONArray out = new JSONArray();
        if (state != 1) return out.toString();
        try {
            List<Voice> list = new ArrayList<>(tts.getVoices());
            list.removeIf(v -> v.getFeatures() != null && v.getFeatures().contains(TextToSpeech.Engine.KEY_FEATURE_NOT_INSTALLED));
            list.sort(Comparator.comparing(Voice::isNetworkConnectionRequired).thenComparing(Voice::getName));
            Map<String, Integer> count = new HashMap<>();
            for (Voice v : list) {
                String tag = v.getLocale().toLanguageTag();
                int n = count.merge(tag, 1, Integer::sum);
                out.put(new JSONObject().put("voiceURI", v.getName()).put("lang", tag).put("localService", !v.isNetworkConnectionRequired())
                    .put("name", v.getLocale().getDisplayName() + " " + n + (v.isNetworkConnectionRequired() ? " 🌐" : "")));
            }
        } catch (RuntimeException | JSONException ignored) {}
        return out.toString();
    }

    void shutdown() { tts.shutdown(); }
}
