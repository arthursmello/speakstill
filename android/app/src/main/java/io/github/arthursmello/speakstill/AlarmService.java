package io.github.arthursmello.speakstill;

import android.app.*;
import android.content.Context;
import android.content.Intent;
import android.content.pm.ServiceInfo;
import android.media.*;
import android.net.Uri;
import android.os.*;

/** The call button. It rings until someone stops it, with the screen off or the app in the background.
 *  It uses the alarm volume, which phones keep on in silent mode. */
public class AlarmService extends Service {
    static final String STOP = "stop";
    static volatile boolean ringing = false;
    static Runnable onStopped;

    private MediaPlayer player;
    private PowerManager.WakeLock lock;
    private int volumeBefore = -1, attempt = 0;
    private final Handler again = new Handler(Looper.getMainLooper());
    private final AudioAttributes use = new AudioAttributes.Builder().setUsage(AudioAttributes.USAGE_ALARM).setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION).build();

    @Override public IBinder onBind(Intent i) { return null; }

    @Override public int onStartCommand(Intent intent, int flags, int id) {
        if (intent == null || STOP.equals(intent.getAction())) { stopSelf(); return START_NOT_STICKY; }
        showNotification(intent.getStringExtra("title"), intent.getStringExtra("stop"));
        if (!ringing) ring();
        return START_NOT_STICKY;
    }

    private void showNotification(String title, String stop) {
        NotificationManager m = getSystemService(NotificationManager.class);
        NotificationChannel c = new NotificationChannel("call", title, NotificationManager.IMPORTANCE_DEFAULT); // higher would cover the stop button of the app
        c.setSound(null, null);
        c.enableVibration(false);
        c.setLockscreenVisibility(Notification.VISIBILITY_PUBLIC);
        m.createNotificationChannel(c);
        PendingIntent open = PendingIntent.getActivity(this, 0, new Intent(this, MainActivity.class), PendingIntent.FLAG_IMMUTABLE);
        PendingIntent end = PendingIntent.getService(this, 1, new Intent(this, AlarmService.class).setAction(STOP), PendingIntent.FLAG_IMMUTABLE);
        Notification n = new Notification.Builder(this, "call")
            .setSmallIcon(android.R.drawable.ic_lock_idle_alarm).setContentTitle(title).setContentIntent(open)
            .setCategory(Notification.CATEGORY_ALARM).setVisibility(Notification.VISIBILITY_PUBLIC).setOngoing(true)
            .addAction(new Notification.Action.Builder(null, stop, end).build()).build();
        if (Build.VERSION.SDK_INT >= 29) startForeground(1, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PLAYBACK);
        else startForeground(1, n);
    }

    private void ring() {
        ringing = true;
        lock = getSystemService(PowerManager.class).newWakeLock(PowerManager.PARTIAL_WAKE_LOCK, "speakstill:call");
        lock.acquire();
        AudioManager audio = getSystemService(AudioManager.class);
        try {
            volumeBefore = audio.getStreamVolume(AudioManager.STREAM_ALARM);
            audio.setStreamVolume(AudioManager.STREAM_ALARM, audio.getStreamMaxVolume(AudioManager.STREAM_ALARM), 0);
        } catch (SecurityException e) { volumeBefore = -1; }
        sound();
        Vibrator v = getSystemService(Vibrator.class);
        if (v != null) v.vibrate(VibrationEffect.createWaveform(new long[]{0, 600, 200, 600, 200, 600, 500}, 0), use);
    }

    /* A call for help must not go silent. If the sound fails, at the start or later, it tries again until someone
       stops it, first with the siren of the app and then with the alarm sound of the phone */
    private void sound() {
        if (!ringing) return;
        if (player != null) player.release();
        Uri siren = Uri.parse("android.resource://" + getPackageName() + "/" + R.raw.siren), phone = RingtoneManager.getDefaultUri(RingtoneManager.TYPE_ALARM);
        try {
            player = new MediaPlayer();
            player.setAudioAttributes(use);
            player.setOnErrorListener((p, what, extra) -> { android.util.Log.e("SpeakStill", "alarm sound " + what); soundAgain(); return true; });
            player.setDataSource(this, attempt++ % 2 == 1 && phone != null ? phone : siren);
            player.setLooping(true);
            player.prepare();
            player.start();
        } catch (Exception e) { android.util.Log.e("SpeakStill", "alarm sound", e); soundAgain(); }
    }
    private void soundAgain() { again.removeCallbacksAndMessages(null); again.postDelayed(this::sound, 1000); }

    @Override public void onDestroy() {
        if (ringing) {
            ringing = false;
            again.removeCallbacksAndMessages(null);
            if (player != null) player.release();
            Vibrator v = getSystemService(Vibrator.class);
            if (v != null) v.cancel();
            if (volumeBefore >= 0) try { getSystemService(AudioManager.class).setStreamVolume(AudioManager.STREAM_ALARM, volumeBefore, 0); } catch (SecurityException ignored) {}
            if (lock != null && lock.isHeld()) lock.release();
            if (onStopped != null) onStopped.run();
        }
        super.onDestroy();
    }
}
