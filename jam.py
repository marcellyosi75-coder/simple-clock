"""Membuat proyek Jam native (Java, tanpa pustaka): Alarm, Stopwatch, Hitung mundur. Keluaran di proyek/."""
import base64
from pathlib import Path

FILES = {}

FILES["settings.gradle"] = r'''pluginManagement {
    repositories { google(); mavenCentral(); gradlePluginPortal() }
}
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories { google(); mavenCentral() }
}
rootProject.name = "jam"
include ":app"
'''

FILES["build.gradle"] = r'''plugins {
    id 'com.android.application' version '8.7.3' apply false
}
'''

FILES["gradle.properties"] = r'''org.gradle.jvmargs=-Xmx2g
android.useAndroidX=false
'''

FILES["app/build.gradle"] = r'''plugins {
    id 'com.android.application'
}

android {
    namespace 'id.jam'
    compileSdk 35

    defaultConfig {
        applicationId 'id.jam.app'
        minSdk 24
        targetSdk 34
        versionCode 1
        versionName '1.0'
    }
    signingConfigs {
        debug {
            storeFile file('debug.keystore')
            storePassword 'android'
            keyAlias 'androiddebugkey'
            keyPassword 'android'
        }
    }
    compileOptions {
        sourceCompatibility JavaVersion.VERSION_17
        targetCompatibility JavaVersion.VERSION_17
    }
}
'''

FILES["app/src/main/AndroidManifest.xml"] = r'''<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <uses-permission android:name="android.permission.VIBRATE" />
    <uses-permission android:name="android.permission.WAKE_LOCK" />
    <uses-permission android:name="android.permission.USE_FULL_SCREEN_INTENT" />
    <uses-permission android:name="android.permission.FOREGROUND_SERVICE" />
    <uses-permission android:name="android.permission.FOREGROUND_SERVICE_MEDIA_PLAYBACK" />
    <uses-permission android:name="android.permission.POST_NOTIFICATIONS" />
    <uses-permission android:name="android.permission.RECEIVE_BOOT_COMPLETED" />

    <application
        android:allowBackup="false"
        android:icon="@drawable/ic"
        android:label="Jam"
        android:theme="@style/T">
        <activity
            android:name=".MainActivity"
            android:exported="true"
            android:screenOrientation="portrait">
            <intent-filter>
                <action android:name="android.intent.action.MAIN" />
                <category android:name="android.intent.category.LAUNCHER" />
            </intent-filter>
        </activity>
        <activity
            android:name=".RingActivity"
            android:excludeFromRecents="true"
            android:exported="false"
            android:launchMode="singleTask"
            android:screenOrientation="portrait"
            android:showWhenLocked="true"
            android:turnScreenOn="true" />
        <service
            android:name=".AlarmService"
            android:exported="false"
            android:foregroundServiceType="mediaPlayback" />
        <receiver
            android:name=".AlarmReceiver"
            android:exported="false" />
        <receiver
            android:name=".BootReceiver"
            android:exported="true">
            <intent-filter>
                <action android:name="android.intent.action.BOOT_COMPLETED" />
            </intent-filter>
        </receiver>
    </application>
</manifest>
'''

FILES["app/src/main/res/drawable/ic.xml"] = r'''<?xml version="1.0" encoding="utf-8"?>
<vector xmlns:android="http://schemas.android.com/apk/res/android"
    android:width="108dp"
    android:height="108dp"
    android:viewportWidth="108"
    android:viewportHeight="108">
    <path android:fillColor="#5B8CFF" android:pathData="M0,0h108v108h-108z" />
    <path android:fillColor="#FFFFFF" android:pathData="M54,24a30,30 0 1,0 0.01,0zM54,32a22,22 0 1,1 -0.01,0z" />
    <path android:fillColor="#FFFFFF" android:pathData="M51,38h6v18l11,7l-3,5l-14,-9z" />
</vector>
'''

FILES["app/src/main/res/values/styles.xml"] = r'''<?xml version="1.0" encoding="utf-8"?>
<resources>
    <style name="T" parent="android:Theme.Material.Light.NoActionBar">
        <item name="android:colorAccent">#5B8CFF</item>
        <item name="android:colorControlActivated">#5B8CFF</item>
    </style>
</resources>
'''

FILES["app/src/main/res/values-night/styles.xml"] = r'''<?xml version="1.0" encoding="utf-8"?>
<resources>
    <style name="T" parent="android:Theme.Material.NoActionBar">
        <item name="android:colorAccent">#7FA3FF</item>
        <item name="android:colorControlActivated">#7FA3FF</item>
    </style>
</resources>
'''

FILES["app/src/main/java/id/jam/AlarmReceiver.java"] = r'''package id.jam;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.os.Build;

import java.util.List;
import java.util.Locale;

public class AlarmReceiver extends BroadcastReceiver {
    @Override
    public void onReceive(Context c, Intent i) {
        int id = i.getIntExtra("id", -1);
        String label = "Alarm";
        if (id == AlarmStore.TIMER_ID) {
            AlarmStore.prefs(c).edit().putInt("t_state", 0).putLong("t_end", 0).apply();
            label = "Hitung mundur selesai";
        } else if (id == AlarmStore.SNOOZE_ID) {
            label = "Alarm (ditunda)";
        } else {
            List<AlarmStore.Alarm> list = AlarmStore.load(c);
            for (AlarmStore.Alarm a : list) {
                if (a.id == id) {
                    label = String.format(Locale.US, "Alarm %02d:%02d", a.hour, a.minute);
                    if (a.repeat) {
                        AlarmStore.schedule(c, a);
                    } else {
                        a.enabled = false;
                    }
                }
            }
            AlarmStore.save(c, list);
        }
        Intent service = new Intent(c, AlarmService.class).putExtra("label", label);
        if (Build.VERSION.SDK_INT >= 26) {
            c.startForegroundService(service);
        } else {
            c.startService(service);
        }
    }
}
'''

FILES["app/src/main/java/id/jam/AlarmService.java"] = r'''package id.jam;

import android.app.Notification;
import android.app.NotificationChannel;
import android.app.NotificationManager;
import android.app.PendingIntent;
import android.app.Service;
import android.content.Intent;
import android.content.pm.ServiceInfo;
import android.media.AudioAttributes;
import android.media.MediaPlayer;
import android.media.RingtoneManager;
import android.net.Uri;
import android.os.Build;
import android.os.Handler;
import android.os.IBinder;
import android.os.Looper;
import android.os.VibrationEffect;
import android.os.Vibrator;

/** Membunyikan alarm: suara berulang, getar, dan notifikasi layar penuh. */
public class AlarmService extends Service {
    static final String ACTION_STOP = "id.jam.STOP";
    static final String ACTION_SNOOZE = "id.jam.SNOOZE";
    private static final String CHANNEL = "alarm";

    private MediaPlayer player;
    private Vibrator vibrator;
    private final Handler handler = new Handler(Looper.getMainLooper());
    private final Runnable giveUp = new Runnable() {
        @Override
        public void run() {
            stopSelf();
        }
    };

    @Override
    public IBinder onBind(Intent intent) {
        return null;
    }

    @Override
    public int onStartCommand(Intent intent, int flags, int startId) {
        String action = intent == null ? null : intent.getAction();
        if (ACTION_SNOOZE.equals(action)) {
            AlarmStore.setClock(this, AlarmStore.SNOOZE_ID, System.currentTimeMillis() + 5 * 60 * 1000L);
            stopSelf();
            return START_NOT_STICKY;
        }
        if (ACTION_STOP.equals(action)) {
            stopSelf();
            return START_NOT_STICKY;
        }
        String label = intent == null ? null : intent.getStringExtra("label");
        if (label == null) {
            label = "Alarm";
        }
        Notification n = buildNotification(label);
        if (Build.VERSION.SDK_INT >= 29) {
            startForeground(1, n, ServiceInfo.FOREGROUND_SERVICE_TYPE_MEDIA_PLAYBACK);
        } else {
            startForeground(1, n);
        }
        startRinging();
        handler.removeCallbacks(giveUp);
        handler.postDelayed(giveUp, 90000);
        return START_NOT_STICKY;
    }

    private Notification buildNotification(String label) {
        if (Build.VERSION.SDK_INT >= 26) {
            NotificationManager nm = getSystemService(NotificationManager.class);
            NotificationChannel ch = new NotificationChannel(CHANNEL, "Alarm", NotificationManager.IMPORTANCE_HIGH);
            ch.setSound(null, null);
            ch.enableVibration(false);
            nm.createNotificationChannel(ch);
        }
        int imm = PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE;
        PendingIntent ring = PendingIntent.getActivity(this, 1,
                new Intent(this, RingActivity.class).putExtra("label", label)
                        .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK | Intent.FLAG_ACTIVITY_CLEAR_TOP), imm);
        PendingIntent stop = PendingIntent.getService(this, 2,
                new Intent(this, AlarmService.class).setAction(ACTION_STOP), imm);
        Notification.Builder b = Build.VERSION.SDK_INT >= 26
                ? new Notification.Builder(this, CHANNEL)
                : new Notification.Builder(this);
        b.setSmallIcon(android.R.drawable.ic_lock_idle_alarm)
                .setContentTitle(label)
                .setContentText("Ketuk untuk membuka")
                .setCategory(Notification.CATEGORY_ALARM)
                .setPriority(Notification.PRIORITY_MAX)
                .setOngoing(true)
                .setContentIntent(ring)
                .setFullScreenIntent(ring, true)
                .addAction(0, "Matikan", stop);
        return b.build();
    }

    private void startRinging() {
        if (player == null) {
            try {
                Uri uri = RingtoneManager.getDefaultUri(RingtoneManager.TYPE_ALARM);
                if (uri == null) {
                    uri = RingtoneManager.getDefaultUri(RingtoneManager.TYPE_NOTIFICATION);
                }
                player = new MediaPlayer();
                player.setAudioAttributes(new AudioAttributes.Builder()
                        .setUsage(AudioAttributes.USAGE_ALARM)
                        .setContentType(AudioAttributes.CONTENT_TYPE_SONIFICATION)
                        .build());
                player.setDataSource(this, uri);
                player.setLooping(true);
                player.prepare();
                player.start();
            } catch (Exception e) {
                if (player != null) {
                    player.release();
                    player = null;
                }
            }
        }
        vibrator = (Vibrator) getSystemService(VIBRATOR_SERVICE);
        long[] pattern = {0, 700, 500};
        if (vibrator != null) {
            if (Build.VERSION.SDK_INT >= 26) {
                vibrator.vibrate(VibrationEffect.createWaveform(pattern, 0));
            } else {
                vibrator.vibrate(pattern, 0);
            }
        }
    }

    @Override
    public void onDestroy() {
        handler.removeCallbacks(giveUp);
        if (player != null) {
            try {
                player.stop();
            } catch (IllegalStateException ignored) {
                // sudah berhenti
            }
            player.release();
            player = null;
        }
        if (vibrator != null) {
            vibrator.cancel();
        }
        stopForeground(true);
        super.onDestroy();
    }
}
'''

FILES["app/src/main/java/id/jam/AlarmStore.java"] = r'''package id.jam;

import android.app.AlarmManager;
import android.app.PendingIntent;
import android.content.Context;
import android.content.Intent;
import android.content.SharedPreferences;

import java.util.ArrayList;
import java.util.Calendar;
import java.util.Collections;
import java.util.List;

/** Penyimpanan alarm dan penjadwalan lewat AlarmManager (setAlarmClock, tanpa izin alarm tepat). */
final class AlarmStore {
    static final int TIMER_ID = 100000;
    static final int SNOOZE_ID = 100001;

    static final class Alarm {
        int id;
        int hour;
        int minute;
        boolean enabled;
        boolean repeat;

        Alarm(int id, int hour, int minute, boolean enabled, boolean repeat) {
            this.id = id;
            this.hour = hour;
            this.minute = minute;
            this.enabled = enabled;
            this.repeat = repeat;
        }
    }

    private AlarmStore() {
    }

    static SharedPreferences prefs(Context c) {
        return c.getSharedPreferences("jam", Context.MODE_PRIVATE);
    }

    static List<Alarm> load(Context c) {
        List<Alarm> out = new ArrayList<>();
        String raw = prefs(c).getString("alarms", "");
        if (!raw.isEmpty()) {
            for (String line : raw.split(";")) {
                String[] p = line.split(",");
                if (p.length == 5) {
                    try {
                        out.add(new Alarm(Integer.parseInt(p[0]), Integer.parseInt(p[1]),
                                Integer.parseInt(p[2]), p[3].equals("1"), p[4].equals("1")));
                    } catch (NumberFormatException ignored) {
                        // baris rusak dilewati
                    }
                }
            }
        }
        Collections.sort(out, (a, b) -> (a.hour * 60 + a.minute) - (b.hour * 60 + b.minute));
        return out;
    }

    static void save(Context c, List<Alarm> list) {
        StringBuilder sb = new StringBuilder();
        for (int i = 0; i < list.size(); i++) {
            Alarm a = list.get(i);
            if (i > 0) {
                sb.append(';');
            }
            sb.append(a.id).append(',').append(a.hour).append(',').append(a.minute).append(',')
                    .append(a.enabled ? 1 : 0).append(',').append(a.repeat ? 1 : 0);
        }
        prefs(c).edit().putString("alarms", sb.toString()).apply();
    }

    static int nextId(List<Alarm> list) {
        int max = 0;
        for (Alarm a : list) {
            max = Math.max(max, a.id);
        }
        return max + 1;
    }

    static long nextTime(Alarm a) {
        Calendar c = Calendar.getInstance();
        c.set(Calendar.HOUR_OF_DAY, a.hour);
        c.set(Calendar.MINUTE, a.minute);
        c.set(Calendar.SECOND, 0);
        c.set(Calendar.MILLISECOND, 0);
        if (c.getTimeInMillis() <= System.currentTimeMillis()) {
            c.add(Calendar.DAY_OF_YEAR, 1);
        }
        return c.getTimeInMillis();
    }

    static void schedule(Context c, Alarm a) {
        setClock(c, a.id, nextTime(a));
    }

    static void setClock(Context c, int id, long at) {
        AlarmManager am = (AlarmManager) c.getSystemService(Context.ALARM_SERVICE);
        Intent fire = new Intent(c, AlarmReceiver.class).putExtra("id", id);
        PendingIntent pi = PendingIntent.getBroadcast(c, id, fire,
                PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
        PendingIntent show = PendingIntent.getActivity(c, 0, new Intent(c, MainActivity.class),
                PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
        am.setAlarmClock(new AlarmManager.AlarmClockInfo(at, show), pi);
    }

    static void cancel(Context c, int id) {
        AlarmManager am = (AlarmManager) c.getSystemService(Context.ALARM_SERVICE);
        PendingIntent pi = PendingIntent.getBroadcast(c, id, new Intent(c, AlarmReceiver.class),
                PendingIntent.FLAG_NO_CREATE | PendingIntent.FLAG_IMMUTABLE);
        if (pi != null) {
            am.cancel(pi);
            pi.cancel();
        }
    }

    static void rescheduleAll(Context c) {
        for (Alarm a : load(c)) {
            if (a.enabled) {
                schedule(c, a);
            }
        }
        SharedPreferences p = prefs(c);
        long end = p.getLong("t_end", 0);
        if (p.getInt("t_state", 0) == 1 && end > System.currentTimeMillis()) {
            setClock(c, TIMER_ID, end);
        }
    }
}
'''

FILES["app/src/main/java/id/jam/AlarmTab.java"] = r'''package id.jam;

import android.app.AlertDialog;
import android.content.Context;
import android.graphics.Color;
import android.graphics.Typeface;
import android.view.Gravity;
import android.view.View;
import android.view.animation.DecelerateInterpolator;
import android.widget.CheckBox;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.NumberPicker;
import android.widget.ScrollView;
import android.widget.Switch;
import android.widget.TextView;
import android.widget.Toast;

import java.util.List;
import java.util.Locale;

/** Tab Alarm: daftar alarm bergaya kartu glossy dan tombol tambah. */
final class AlarmTab extends FrameLayout {
    private final Context ctx;
    private final LinearLayout list;

    AlarmTab(Context c) {
        super(c);
        ctx = c;
        ScrollView sv = new ScrollView(c);
        sv.setVerticalScrollBarEnabled(false);
        sv.setClipToPadding(false);
        sv.setPadding(Ui.dp(20), Ui.dp(8), Ui.dp(20), Ui.dp(120));
        list = new LinearLayout(c);
        list.setOrientation(LinearLayout.VERTICAL);
        sv.addView(list);
        addView(sv, new FrameLayout.LayoutParams(-1, -1));

        TextView fab = Ui.button(c, "+", Ui.accent(), Color.WHITE);
        fab.setTextSize(34);
        FrameLayout.LayoutParams lp = new FrameLayout.LayoutParams(Ui.dp(64), Ui.dp(64),
                Gravity.BOTTOM | Gravity.END);
        lp.setMargins(0, 0, Ui.dp(24), Ui.dp(28));
        fab.setOnClickListener(v -> edit(null));
        addView(fab, lp);
        rebuild();
    }

    private void rebuild() {
        list.removeAllViews();
        List<AlarmStore.Alarm> alarms = AlarmStore.load(ctx);
        if (alarms.isEmpty()) {
            TextView empty = Ui.text(ctx, "Belum ada alarm\nKetuk + untuk menambah", 16, Ui.dim, false);
            empty.setGravity(Gravity.CENTER);
            empty.setPadding(0, Ui.dp(90), 0, 0);
            list.addView(empty, new LinearLayout.LayoutParams(-1, -2));
            return;
        }
        for (int i = 0; i < alarms.size(); i++) {
            final AlarmStore.Alarm a = alarms.get(i);
            LinearLayout card = new LinearLayout(ctx);
            card.setGravity(Gravity.CENTER_VERTICAL);
            card.setBackground(Ui.card());
            card.setPadding(Ui.dp(22), Ui.dp(16), Ui.dp(18), Ui.dp(16));
            card.setClickable(true);
            Ui.press(card);

            LinearLayout info = new LinearLayout(ctx);
            info.setOrientation(LinearLayout.VERTICAL);
            final TextView time = Ui.text(ctx, String.format(Locale.US, "%02d:%02d", a.hour, a.minute),
                    40, a.enabled ? Ui.fg : Ui.dim, false);
            time.setTypeface(Typeface.create("sans-serif-light", Typeface.NORMAL));
            final TextView sub = Ui.text(ctx, subtitle(a), 13, Ui.dim, false);
            info.addView(time);
            info.addView(sub);
            card.addView(info, new LinearLayout.LayoutParams(0, -2, 1f));

            Switch sw = new Switch(ctx);
            sw.setChecked(a.enabled);
            sw.setOnCheckedChangeListener((button, on) -> {
                a.enabled = on;
                List<AlarmStore.Alarm> all = AlarmStore.load(ctx);
                for (AlarmStore.Alarm x : all) {
                    if (x.id == a.id) {
                        x.enabled = on;
                    }
                }
                AlarmStore.save(ctx, all);
                if (on) {
                    AlarmStore.schedule(ctx, a);
                } else {
                    AlarmStore.cancel(ctx, a.id);
                }
                time.setTextColor(on ? Ui.fg : Ui.dim);
                sub.setText(subtitle(a));
            });
            card.addView(sw);
            card.setOnClickListener(v -> edit(a));

            LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(-1, -2);
            lp.bottomMargin = Ui.dp(12);
            list.addView(card, lp);

            card.setAlpha(0f);
            card.setTranslationY(Ui.dp(24));
            card.animate().alpha(1f).translationY(0f).setStartDelay(45L * i).setDuration(340)
                    .setInterpolator(new DecelerateInterpolator(1.6f)).start();
        }
    }

    private static String subtitle(AlarmStore.Alarm a) {
        String base = a.repeat ? "Setiap hari" : "Sekali";
        return a.enabled ? base + " · " + until(a) : base;
    }

    private static String until(AlarmStore.Alarm a) {
        long min = (AlarmStore.nextTime(a) - System.currentTimeMillis()) / 60000;
        if (min < 1) {
            return "kurang dari 1 mnt";
        }
        long h = min / 60;
        long m = min % 60;
        return "dalam " + (h > 0 ? h + " j " : "") + m + " mnt";
    }

    private void edit(final AlarmStore.Alarm existing) {
        LinearLayout box = new LinearLayout(ctx);
        box.setOrientation(LinearLayout.VERTICAL);
        box.setPadding(Ui.dp(24), Ui.dp(16), Ui.dp(24), 0);

        LinearLayout row = new LinearLayout(ctx);
        row.setGravity(Gravity.CENTER);
        final NumberPicker hour = Ui.picker(ctx, 0, 23, existing == null ? 7 : existing.hour);
        final NumberPicker minute = Ui.picker(ctx, 0, 59, existing == null ? 0 : existing.minute);
        TextView colon = Ui.text(ctx, ":", 30, Ui.fg, true);
        colon.setPadding(Ui.dp(12), 0, Ui.dp(12), 0);
        row.addView(hour);
        row.addView(colon);
        row.addView(minute);
        box.addView(row);

        final CheckBox repeat = new CheckBox(ctx);
        repeat.setText("Ulangi setiap hari");
        repeat.setChecked(existing != null && existing.repeat);
        box.addView(repeat);

        AlertDialog.Builder b = new AlertDialog.Builder(ctx)
                .setTitle(existing == null ? "Alarm baru" : "Ubah alarm")
                .setView(box)
                .setNegativeButton("Batal", null)
                .setPositiveButton("Simpan", (d, w) -> {
                    List<AlarmStore.Alarm> all = AlarmStore.load(ctx);
                    AlarmStore.Alarm target = null;
                    if (existing != null) {
                        for (AlarmStore.Alarm x : all) {
                            if (x.id == existing.id) {
                                target = x;
                            }
                        }
                    }
                    if (target == null) {
                        target = new AlarmStore.Alarm(AlarmStore.nextId(all), 0, 0, true, false);
                        all.add(target);
                    }
                    target.hour = hour.getValue();
                    target.minute = minute.getValue();
                    target.repeat = repeat.isChecked();
                    target.enabled = true;
                    AlarmStore.save(ctx, all);
                    AlarmStore.schedule(ctx, target);
                    Toast.makeText(ctx, "Alarm " + until(target), Toast.LENGTH_SHORT).show();
                    rebuild();
                });
        if (existing != null) {
            b.setNeutralButton("Hapus", (d, w) -> {
                List<AlarmStore.Alarm> all = AlarmStore.load(ctx);
                for (int i = all.size() - 1; i >= 0; i--) {
                    if (all.get(i).id == existing.id) {
                        all.remove(i);
                    }
                }
                AlarmStore.save(ctx, all);
                AlarmStore.cancel(ctx, existing.id);
                rebuild();
            });
        }
        b.show();
    }

    @Override
    protected void onAttachedToWindow() {
        super.onAttachedToWindow();
        // perbarui teks "dalam ..." dan status yang mungkin berubah saat alarm berbunyi
        View first = list.getChildAt(0);
        if (first != null) {
            rebuild();
        }
    }
}
'''

FILES["app/src/main/java/id/jam/BootReceiver.java"] = r'''package id.jam;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;

public class BootReceiver extends BroadcastReceiver {
    @Override
    public void onReceive(Context c, Intent i) {
        AlarmStore.rescheduleAll(c);
    }
}
'''

FILES["app/src/main/java/id/jam/MainActivity.java"] = r'''package id.jam;

import android.animation.ArgbEvaluator;
import android.app.Activity;
import android.content.pm.PackageManager;
import android.os.Build;
import android.os.Bundle;
import android.view.Gravity;
import android.view.View;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.TextView;

import java.text.SimpleDateFormat;
import java.util.Date;
import java.util.Locale;

public class MainActivity extends Activity {
    private static final String[] TABS = {"Alarm", "Stopwatch", "Hitung mundur"};

    private Pager pager;
    private FrameLayout bar;
    private View pill;
    private final TextView[] labels = new TextView[3];
    private final ArgbEvaluator argb = new ArgbEvaluator();
    private int pillWidth;

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        Ui.init(this);
        getWindow().setStatusBarColor(Ui.bg1);
        getWindow().setNavigationBarColor(Ui.bg2);
        int flags = 0;
        if (!Ui.night) {
            flags |= View.SYSTEM_UI_FLAG_LIGHT_STATUS_BAR;
            if (Build.VERSION.SDK_INT >= 26) {
                flags |= View.SYSTEM_UI_FLAG_LIGHT_NAVIGATION_BAR;
            }
        }
        getWindow().getDecorView().setSystemUiVisibility(flags);
        if (Build.VERSION.SDK_INT >= 33
                && checkSelfPermission("android.permission.POST_NOTIFICATIONS") != PackageManager.PERMISSION_GRANTED) {
            requestPermissions(new String[]{"android.permission.POST_NOTIFICATIONS"}, 1);
        }

        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setBackground(Ui.background());

        TextView title = Ui.text(this, "Jam", 30, Ui.fg, true);
        title.setPadding(Ui.dp(24), Ui.dp(20), Ui.dp(24), 0);
        root.addView(title);
        String date = new SimpleDateFormat("EEEE, d MMMM yyyy", new Locale("id", "ID")).format(new Date());
        TextView sub = Ui.text(this, date, 14, Ui.dim, false);
        sub.setPadding(Ui.dp(24), Ui.dp(2), Ui.dp(24), 0);
        root.addView(sub);

        bar = new FrameLayout(this);
        bar.setBackground(Ui.card());
        LinearLayout.LayoutParams bp = new LinearLayout.LayoutParams(-1, Ui.dp(52));
        bp.setMargins(Ui.dp(20), Ui.dp(18), Ui.dp(20), Ui.dp(8));
        root.addView(bar, bp);

        pill = new View(this);
        pill.setBackground(Ui.accent());
        FrameLayout.LayoutParams pl = new FrameLayout.LayoutParams(Ui.dp(10), -1);
        pl.setMargins(Ui.dp(4), Ui.dp(4), 0, Ui.dp(4));
        bar.addView(pill, pl);

        LinearLayout row = new LinearLayout(this);
        row.setPadding(Ui.dp(4), 0, Ui.dp(4), 0);
        for (int i = 0; i < 3; i++) {
            final int index = i;
            TextView t = Ui.text(this, TABS[i], 14, Ui.dim, true);
            t.setGravity(Gravity.CENTER);
            t.setOnClickListener(v -> pager.goTo(index, true));
            labels[i] = t;
            row.addView(t, new LinearLayout.LayoutParams(0, -1, 1f));
        }
        bar.addView(row, new FrameLayout.LayoutParams(-1, -1));
        bar.addOnLayoutChangeListener((v, l, t, r, b, ol, ot, or, ob) -> {
            int w = (bar.getWidth() - Ui.dp(8)) / 3;
            if (w != pillWidth && w > 0) {
                pillWidth = w;
                FrameLayout.LayoutParams lp = (FrameLayout.LayoutParams) pill.getLayoutParams();
                lp.width = w;
                pill.setLayoutParams(lp);
            }
        });

        pager = new Pager(this);
        pager.addPage(new AlarmTab(this));
        pager.addPage(new StopwatchTab(this));
        pager.addPage(new TimerTab(this));
        pager.setListener(this::onPosition);
        root.addView(pager, new LinearLayout.LayoutParams(-1, 0, 1f));
        setContentView(root);

        final int start = state == null ? 0 : state.getInt("page", 0);
        pager.post(() -> pager.goTo(start, false));
    }

    private void onPosition(float pos) {
        pill.setTranslationX(pos * pillWidth);
        for (int i = 0; i < labels.length; i++) {
            float closeness = 1f - Math.min(1f, Math.abs(i - pos));
            labels[i].setTextColor((Integer) argb.evaluate(closeness, Ui.dim, 0xFFFFFFFF));
        }
    }

    @Override
    protected void onSaveInstanceState(Bundle out) {
        super.onSaveInstanceState(out);
        out.putInt("page", pager.getPage());
    }
}
'''

FILES["app/src/main/java/id/jam/Pager.java"] = r'''package id.jam;

import android.animation.ValueAnimator;
import android.content.Context;
import android.view.MotionEvent;
import android.view.VelocityTracker;
import android.view.View;
import android.view.ViewConfiguration;
import android.view.animation.PathInterpolator;
import android.widget.FrameLayout;

/** Pager geser horizontal buatan sendiri: halaman bergeser, memudar, dan mengecil dengan mulus. */
final class Pager extends FrameLayout {
    interface Listener {
        void onPosition(float pos);
    }

    private final int slop;
    private float pos;
    private float downX;
    private float downY;
    private float startPos;
    private boolean dragging;
    private int page;
    private VelocityTracker tracker;
    private ValueAnimator anim;
    private Listener listener;

    Pager(Context c) {
        super(c);
        slop = ViewConfiguration.get(c).getScaledTouchSlop();
    }

    void setListener(Listener l) {
        listener = l;
    }

    void addPage(View v) {
        addView(v, new FrameLayout.LayoutParams(-1, -1));
    }

    int getPage() {
        return page;
    }

    @Override
    protected void onLayout(boolean changed, int l, int t, int r, int b) {
        super.onLayout(changed, l, t, r, b);
        apply();
    }

    void goTo(int target, boolean animate) {
        target = Math.max(0, Math.min(getChildCount() - 1, target));
        page = target;
        if (anim != null) {
            anim.cancel();
        }
        if (!animate) {
            setPos(target);
            return;
        }
        anim = ValueAnimator.ofFloat(pos, target);
        anim.setDuration(300 + (long) (Math.abs(target - pos) * 120));
        anim.setInterpolator(new PathInterpolator(0.2f, 0f, 0f, 1f));
        anim.addUpdateListener(a -> setPos((Float) a.getAnimatedValue()));
        anim.start();
    }

    private void setPos(float p) {
        pos = Math.max(0f, Math.min(getChildCount() - 1, p));
        apply();
        if (listener != null) {
            listener.onPosition(pos);
        }
    }

    private void apply() {
        int w = getWidth();
        if (w == 0) {
            return;
        }
        for (int i = 0; i < getChildCount(); i++) {
            View v = getChildAt(i);
            float d = i - pos;
            float ad = Math.min(1f, Math.abs(d));
            v.setTranslationX(d * w);
            v.setAlpha(1f - 0.85f * ad);
            float s = 1f - 0.08f * ad;
            v.setScaleX(s);
            v.setScaleY(s);
            v.setVisibility(ad >= 1f ? INVISIBLE : VISIBLE);
        }
    }

    private void beginDrag(MotionEvent e) {
        dragging = true;
        startPos = pos;
        downX = e.getX();
        tracker = VelocityTracker.obtain();
        tracker.addMovement(e);
        if (getParent() != null) {
            getParent().requestDisallowInterceptTouchEvent(true);
        }
    }

    @Override
    public boolean onInterceptTouchEvent(MotionEvent e) {
        switch (e.getActionMasked()) {
            case MotionEvent.ACTION_DOWN:
                downX = e.getX();
                downY = e.getY();
                dragging = false;
                if (anim != null && anim.isRunning()) {
                    anim.cancel();
                    beginDrag(e);
                    return true;
                }
                break;
            case MotionEvent.ACTION_MOVE:
                float dx = e.getX() - downX;
                float dy = e.getY() - downY;
                if (!dragging && Math.abs(dx) > slop && Math.abs(dx) > Math.abs(dy) * 1.3f) {
                    beginDrag(e);
                    return true;
                }
                break;
            default:
                break;
        }
        return false;
    }

    @Override
    public boolean onTouchEvent(MotionEvent e) {
        switch (e.getActionMasked()) {
            case MotionEvent.ACTION_DOWN:
                downX = e.getX();
                downY = e.getY();
                return true;
            case MotionEvent.ACTION_MOVE:
                if (!dragging) {
                    float dx = e.getX() - downX;
                    float dy = e.getY() - downY;
                    if (Math.abs(dx) > slop && Math.abs(dx) > Math.abs(dy) * 1.3f) {
                        beginDrag(e);
                    } else {
                        return true;
                    }
                }
                tracker.addMovement(e);
                setPos(startPos - (e.getX() - downX) / Math.max(1, getWidth()));
                return true;
            case MotionEvent.ACTION_UP:
            case MotionEvent.ACTION_CANCEL:
                if (dragging) {
                    tracker.addMovement(e);
                    tracker.computeCurrentVelocity(1000);
                    float vx = tracker.getXVelocity();
                    tracker.recycle();
                    tracker = null;
                    dragging = false;
                    int target = Math.round(pos);
                    if (Math.abs(vx) > 900) {
                        target = vx < 0 ? (int) Math.floor(pos) + 1 : (int) Math.ceil(pos) - 1;
                    }
                    goTo(target, true);
                }
                return true;
            default:
                return true;
        }
    }
}
'''

FILES["app/src/main/java/id/jam/RingActivity.java"] = r'''package id.jam;

import android.animation.ObjectAnimator;
import android.animation.PropertyValuesHolder;
import android.app.Activity;
import android.content.Intent;
import android.graphics.Color;
import android.os.Bundle;
import android.view.Gravity;
import android.view.View;
import android.view.WindowManager;
import android.view.animation.AccelerateDecelerateInterpolator;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.TextClock;
import android.widget.TextView;

/** Layar alarm berbunyi: muncul di atas layar kunci dengan tombol Tunda dan Matikan. */
public class RingActivity extends Activity {
    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        Ui.init(this);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_SHOW_WHEN_LOCKED
                | WindowManager.LayoutParams.FLAG_TURN_SCREEN_ON
                | WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON
                | WindowManager.LayoutParams.FLAG_DISMISS_KEYGUARD);
        getWindow().setStatusBarColor(Ui.bg1);
        getWindow().setNavigationBarColor(Ui.bg2);
        String label = getIntent().getStringExtra("label");
        if (label == null) {
            label = "Alarm";
        }

        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setGravity(Gravity.CENTER_HORIZONTAL);
        root.setBackground(Ui.background());
        root.setPadding(Ui.dp(24), Ui.dp(24), Ui.dp(24), Ui.dp(32));

        View space = new View(this);
        root.addView(space, new LinearLayout.LayoutParams(-1, 0, 1f));

        FrameLayout orb = new FrameLayout(this);
        orb.setBackground(new Ui.Gloss(Ui.ACCENT1, Ui.ACCENT2, 120, 0x66FFFFFF));
        TextClock clock = new TextClock(this);
        clock.setFormat24Hour("HH:mm");
        clock.setFormat12Hour("HH:mm");
        clock.setTextSize(54);
        clock.setTextColor(Color.WHITE);
        clock.setGravity(Gravity.CENTER);
        orb.addView(clock, new FrameLayout.LayoutParams(-2, -2, Gravity.CENTER));
        root.addView(orb, new LinearLayout.LayoutParams(Ui.dp(240), Ui.dp(240)));

        ObjectAnimator pulse = ObjectAnimator.ofPropertyValuesHolder(orb,
                PropertyValuesHolder.ofFloat(View.SCALE_X, 1f, 1.1f),
                PropertyValuesHolder.ofFloat(View.SCALE_Y, 1f, 1.1f));
        pulse.setDuration(900);
        pulse.setRepeatCount(ObjectAnimator.INFINITE);
        pulse.setRepeatMode(ObjectAnimator.REVERSE);
        pulse.setInterpolator(new AccelerateDecelerateInterpolator());
        pulse.start();

        TextView title = Ui.text(this, label, 22, Ui.fg, true);
        title.setGravity(Gravity.CENTER);
        LinearLayout.LayoutParams tp = new LinearLayout.LayoutParams(-2, -2);
        tp.topMargin = Ui.dp(36);
        root.addView(title, tp);

        View space2 = new View(this);
        root.addView(space2, new LinearLayout.LayoutParams(-1, 0, 1f));

        TextView snooze = Ui.button(this, "Tunda 5 menit", Ui.card(), Ui.fg);
        snooze.setTextSize(18);
        snooze.setOnClickListener(v -> {
            startService(new Intent(this, AlarmService.class).setAction(AlarmService.ACTION_SNOOZE));
            finish();
        });
        LinearLayout.LayoutParams sp = new LinearLayout.LayoutParams(-1, Ui.dp(64));
        sp.bottomMargin = Ui.dp(14);
        root.addView(snooze, sp);

        TextView stop = Ui.button(this, "Matikan", Ui.danger(), Color.WHITE);
        stop.setTextSize(18);
        stop.setOnClickListener(v -> {
            startService(new Intent(this, AlarmService.class).setAction(AlarmService.ACTION_STOP));
            finish();
        });
        root.addView(stop, new LinearLayout.LayoutParams(-1, Ui.dp(64)));

        setContentView(root);
    }
}
'''

FILES["app/src/main/java/id/jam/RingView.java"] = r'''package id.jam;

import android.content.Context;
import android.graphics.Canvas;
import android.graphics.Paint;
import android.graphics.RectF;
import android.graphics.SweepGradient;
import android.view.View;

/** Cincin progres bergradasi, dipakai stopwatch dan hitung mundur. */
final class RingView extends View {
    private final Paint track = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final Paint arc = new Paint(Paint.ANTI_ALIAS_FLAG);
    private final RectF box = new RectF();
    private final float stroke;
    private float progress;

    RingView(Context c) {
        super(c);
        stroke = Ui.dp(14);
        track.setStyle(Paint.Style.STROKE);
        track.setStrokeWidth(stroke);
        track.setColor(Ui.night ? 0x22FFFFFF : 0x16000000);
        arc.setStyle(Paint.Style.STROKE);
        arc.setStrokeWidth(stroke);
        arc.setStrokeCap(Paint.Cap.ROUND);
    }

    void setProgress(float p) {
        progress = Math.max(0f, Math.min(1f, p));
        invalidate();
    }

    @Override
    protected void onSizeChanged(int w, int h, int ow, int oh) {
        float half = stroke / 2f + Ui.dp(2);
        box.set(half, half, w - half, h - half);
        arc.setShader(new SweepGradient(w / 2f, h / 2f,
                new int[]{Ui.ACCENT1, Ui.ACCENT2, Ui.ACCENT1}, null));
    }

    @Override
    protected void onDraw(Canvas c) {
        c.drawArc(box, 0f, 360f, false, track);
        if (progress > 0f) {
            c.save();
            c.rotate(-90f, getWidth() / 2f, getHeight() / 2f);
            c.drawArc(box, 0f, 360f * progress, false, arc);
            c.restore();
        }
    }
}
'''

FILES["app/src/main/java/id/jam/StopwatchTab.java"] = r'''package id.jam;

import android.content.Context;
import android.graphics.Color;
import android.graphics.Typeface;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.view.Gravity;
import android.view.animation.DecelerateInterpolator;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

/** Tab Stopwatch: cincin satu putaran per menit, tombol glossy, dan daftar putaran. */
final class StopwatchTab extends LinearLayout {
    private static long accumulated;
    private static long startedAt;
    private static final List<Long> laps = new ArrayList<>();

    private final Context ctx;
    private final RingView ring;
    private final TextView timeView;
    private final TextView left;
    private final TextView right;
    private final LinearLayout lapList;
    private final Handler handler = new Handler(Looper.getMainLooper());
    private final Runnable tick = new Runnable() {
        @Override
        public void run() {
            refresh();
            if (startedAt > 0) {
                handler.postDelayed(this, 33);
            }
        }
    };

    StopwatchTab(Context c) {
        super(c);
        ctx = c;
        setOrientation(VERTICAL);
        setGravity(Gravity.CENTER_HORIZONTAL);
        setPadding(Ui.dp(20), Ui.dp(12), Ui.dp(20), 0);

        FrameLayout box = new FrameLayout(c);
        ring = new RingView(c);
        box.addView(ring, new FrameLayout.LayoutParams(-1, -1));
        timeView = Ui.text(c, "00:00.00", 40, Ui.fg, false);
        timeView.setTypeface(Typeface.create("sans-serif-light", Typeface.NORMAL));
        timeView.setFontFeatureSettings("tnum");
        timeView.setGravity(Gravity.CENTER);
        box.addView(timeView, new FrameLayout.LayoutParams(-2, -2, Gravity.CENTER));
        addView(box, new LinearLayout.LayoutParams(Ui.dp(260), Ui.dp(260)));

        LinearLayout buttons = new LinearLayout(c);
        buttons.setGravity(Gravity.CENTER);
        left = Ui.button(c, "Putaran", Ui.card(), Ui.fg);
        right = Ui.button(c, "Mulai", Ui.accent(), Color.WHITE);
        LinearLayout.LayoutParams bl = new LinearLayout.LayoutParams(0, Ui.dp(60), 1f);
        bl.setMargins(Ui.dp(8), 0, Ui.dp(8), 0);
        buttons.addView(left, bl);
        buttons.addView(right, new LinearLayout.LayoutParams(bl));
        LinearLayout.LayoutParams bp = new LinearLayout.LayoutParams(-1, -2);
        bp.topMargin = Ui.dp(24);
        addView(buttons, bp);

        ScrollView sv = new ScrollView(c);
        sv.setVerticalScrollBarEnabled(false);
        lapList = new LinearLayout(c);
        lapList.setOrientation(VERTICAL);
        sv.addView(lapList);
        LinearLayout.LayoutParams sp = new LinearLayout.LayoutParams(-1, 0, 1f);
        sp.topMargin = Ui.dp(12);
        addView(sv, sp);

        right.setOnClickListener(v -> {
            if (startedAt > 0) {
                accumulated = elapsed();
                startedAt = 0;
            } else {
                startedAt = SystemClock.elapsedRealtime();
            }
            updateButtons();
            handler.removeCallbacks(tick);
            handler.post(tick);
        });
        left.setOnClickListener(v -> {
            if (startedAt > 0) {
                laps.add(elapsed());
                rebuildLaps(true);
            } else if (accumulated > 0) {
                accumulated = 0;
                laps.clear();
                rebuildLaps(false);
                refresh();
                updateButtons();
            }
        });
        refresh();
        updateButtons();
        rebuildLaps(false);
    }

    private static long elapsed() {
        return accumulated + (startedAt > 0 ? SystemClock.elapsedRealtime() - startedAt : 0);
    }

    private static String fmt(long ms) {
        long h = ms / 3600000;
        long m = (ms / 60000) % 60;
        long s = (ms / 1000) % 60;
        long cs = (ms / 10) % 100;
        if (h > 0) {
            return String.format(Locale.US, "%d:%02d:%02d.%02d", h, m, s, cs);
        }
        return String.format(Locale.US, "%02d:%02d.%02d", m, s, cs);
    }

    private void refresh() {
        long ms = elapsed();
        timeView.setText(fmt(ms));
        ring.setProgress((ms % 60000) / 60000f);
    }

    private void updateButtons() {
        boolean running = startedAt > 0;
        boolean idle = !running && accumulated == 0;
        right.setText(running ? "Berhenti" : (idle ? "Mulai" : "Lanjut"));
        right.setBackground(running ? Ui.danger() : Ui.accent());
        left.setText(running ? "Putaran" : "Atur ulang");
        left.setAlpha(idle ? 0.4f : 1f);
        left.setEnabled(!idle);
    }

    private void rebuildLaps(boolean animateFirst) {
        lapList.removeAllViews();
        for (int i = laps.size() - 1; i >= 0; i--) {
            long total = laps.get(i);
            long prev = i > 0 ? laps.get(i - 1) : 0;
            LinearLayout row = new LinearLayout(ctx);
            row.setGravity(Gravity.CENTER_VERTICAL);
            row.setPadding(Ui.dp(8), Ui.dp(12), Ui.dp(8), Ui.dp(12));
            TextView n = Ui.text(ctx, "Putaran " + (i + 1), 14, Ui.dim, false);
            TextView split = Ui.text(ctx, "+" + fmt(total - prev), 16, Ui.fg, true);
            split.setGravity(Gravity.CENTER);
            TextView all = Ui.text(ctx, fmt(total), 14, Ui.dim, false);
            all.setGravity(Gravity.END);
            row.addView(n, new LinearLayout.LayoutParams(0, -2, 1f));
            row.addView(split, new LinearLayout.LayoutParams(0, -2, 1.2f));
            row.addView(all, new LinearLayout.LayoutParams(0, -2, 1f));
            lapList.addView(row, new LinearLayout.LayoutParams(-1, -2));
            if (animateFirst && i == laps.size() - 1) {
                row.setAlpha(0f);
                row.setTranslationY(-Ui.dp(16));
                row.animate().alpha(1f).translationY(0f).setDuration(300)
                        .setInterpolator(new DecelerateInterpolator(1.6f)).start();
            }
        }
    }

    @Override
    protected void onAttachedToWindow() {
        super.onAttachedToWindow();
        updateButtons();
        handler.removeCallbacks(tick);
        handler.post(tick);
    }

    @Override
    protected void onDetachedFromWindow() {
        handler.removeCallbacks(tick);
        super.onDetachedFromWindow();
    }
}
'''

FILES["app/src/main/java/id/jam/TimerTab.java"] = r'''package id.jam;

import android.content.Context;
import android.content.SharedPreferences;
import android.graphics.Color;
import android.graphics.Typeface;
import android.os.Handler;
import android.os.Looper;
import android.view.Gravity;
import android.view.View;
import android.view.animation.DecelerateInterpolator;
import android.widget.FrameLayout;
import android.widget.LinearLayout;
import android.widget.NumberPicker;
import android.widget.TextView;
import android.widget.Toast;

import java.util.Locale;

/** Tab Hitung mundur: atur jam/menit/detik, lalu jalan, jeda, atau atur ulang. */
final class TimerTab extends LinearLayout {
    private final Context ctx;
    private final SharedPreferences prefs;
    private final FrameLayout stage;
    private final LinearLayout idleView;
    private final FrameLayout runView;
    private final RingView ring;
    private final TextView timeView;
    private final NumberPicker ph;
    private final NumberPicker pm;
    private final NumberPicker ps;
    private final TextView left;
    private final TextView right;
    private final Handler handler = new Handler(Looper.getMainLooper());
    private int shown = -1;
    private final Runnable tick = new Runnable() {
        @Override
        public void run() {
            refresh();
            if (prefs.getInt("t_state", 0) == 1) {
                handler.postDelayed(this, 50);
            }
        }
    };

    TimerTab(Context c) {
        super(c);
        ctx = c;
        prefs = AlarmStore.prefs(c);
        setOrientation(VERTICAL);
        setGravity(Gravity.CENTER_HORIZONTAL);
        setPadding(Ui.dp(20), Ui.dp(12), Ui.dp(20), 0);

        stage = new FrameLayout(c);
        addView(stage, new LinearLayout.LayoutParams(-1, 0, 1f));

        // Tampilan atur waktu
        idleView = new LinearLayout(c);
        idleView.setOrientation(VERTICAL);
        idleView.setGravity(Gravity.CENTER);
        long total = prefs.getLong("t_total", 5 * 60000L);
        long secs = total / 1000;
        ph = Ui.picker(c, 0, 23, (int) (secs / 3600));
        pm = Ui.picker(c, 0, 59, (int) ((secs / 60) % 60));
        ps = Ui.picker(c, 0, 59, (int) (secs % 60));
        LinearLayout pickers = new LinearLayout(c);
        pickers.setGravity(Gravity.CENTER);
        pickers.setBackground(Ui.card());
        pickers.setPadding(Ui.dp(16), Ui.dp(14), Ui.dp(16), Ui.dp(14));
        pickers.addView(column("jam", ph));
        pickers.addView(column("menit", pm));
        pickers.addView(column("detik", ps));
        idleView.addView(pickers, new LinearLayout.LayoutParams(-2, -2));

        LinearLayout presets = new LinearLayout(c);
        presets.setGravity(Gravity.CENTER);
        int[] minutes = {1, 5, 10, 30};
        for (final int min : minutes) {
            TextView chip = Ui.button(c, min + " mnt", Ui.card(), Ui.fg);
            chip.setTextSize(14);
            chip.setOnClickListener(v -> {
                ph.setValue(0);
                pm.setValue(min);
                ps.setValue(0);
            });
            LinearLayout.LayoutParams cp = new LinearLayout.LayoutParams(Ui.dp(72), Ui.dp(44));
            cp.setMargins(Ui.dp(5), 0, Ui.dp(5), 0);
            presets.addView(chip, cp);
        }
        LinearLayout.LayoutParams pp = new LinearLayout.LayoutParams(-2, -2);
        pp.topMargin = Ui.dp(22);
        idleView.addView(presets, pp);
        stage.addView(idleView, new FrameLayout.LayoutParams(-1, -1));

        // Tampilan berjalan
        runView = new FrameLayout(c);
        FrameLayout box = new FrameLayout(c);
        ring = new RingView(c);
        box.addView(ring, new FrameLayout.LayoutParams(-1, -1));
        timeView = Ui.text(c, "00:00", 46, Ui.fg, false);
        timeView.setTypeface(Typeface.create("sans-serif-light", Typeface.NORMAL));
        timeView.setFontFeatureSettings("tnum");
        box.addView(timeView, new FrameLayout.LayoutParams(-2, -2, Gravity.CENTER));
        runView.addView(box, new FrameLayout.LayoutParams(Ui.dp(260), Ui.dp(260), Gravity.CENTER));
        stage.addView(runView, new FrameLayout.LayoutParams(-1, -1));

        LinearLayout buttons = new LinearLayout(c);
        buttons.setGravity(Gravity.CENTER);
        left = Ui.button(c, "Batal", Ui.card(), Ui.fg);
        right = Ui.button(c, "Mulai", Ui.accent(), Color.WHITE);
        LinearLayout.LayoutParams bl = new LinearLayout.LayoutParams(0, Ui.dp(60), 1f);
        bl.setMargins(Ui.dp(8), 0, Ui.dp(8), 0);
        buttons.addView(left, bl);
        buttons.addView(right, new LinearLayout.LayoutParams(bl));
        LinearLayout.LayoutParams bp = new LinearLayout.LayoutParams(-1, -2);
        bp.topMargin = Ui.dp(12);
        bp.bottomMargin = Ui.dp(36);
        addView(buttons, bp);

        right.setOnClickListener(v -> onRight());
        left.setOnClickListener(v -> onLeft());
    }

    private LinearLayout column(String caption, NumberPicker p) {
        LinearLayout col = new LinearLayout(ctx);
        col.setOrientation(VERTICAL);
        col.setGravity(Gravity.CENTER_HORIZONTAL);
        col.addView(p);
        TextView t = Ui.text(ctx, caption, 13, Ui.dim, false);
        t.setGravity(Gravity.CENTER);
        col.addView(t);
        LinearLayout.LayoutParams lp = new LinearLayout.LayoutParams(-2, -2);
        lp.setMargins(Ui.dp(6), 0, Ui.dp(6), 0);
        col.setLayoutParams(lp);
        return col;
    }

    private void onRight() {
        int state = prefs.getInt("t_state", 0);
        long now = System.currentTimeMillis();
        if (state == 0) {
            long total = ((long) ph.getValue() * 3600 + pm.getValue() * 60 + ps.getValue()) * 1000L;
            if (total <= 0) {
                Toast.makeText(ctx, "Atur waktu dulu", Toast.LENGTH_SHORT).show();
                return;
            }
            prefs.edit().putLong("t_total", total).putLong("t_end", now + total).putInt("t_state", 1).apply();
            AlarmStore.setClock(ctx, AlarmStore.TIMER_ID, now + total);
        } else if (state == 1) {
            long rem = Math.max(0, prefs.getLong("t_end", now) - now);
            prefs.edit().putLong("t_left", rem).putInt("t_state", 2).apply();
            AlarmStore.cancel(ctx, AlarmStore.TIMER_ID);
        } else {
            long rem = prefs.getLong("t_left", 0);
            prefs.edit().putLong("t_end", now + rem).putInt("t_state", 1).apply();
            AlarmStore.setClock(ctx, AlarmStore.TIMER_ID, now + rem);
        }
        sync(true);
    }

    private void onLeft() {
        if (prefs.getInt("t_state", 0) == 0) {
            return;
        }
        AlarmStore.cancel(ctx, AlarmStore.TIMER_ID);
        prefs.edit().putInt("t_state", 0).putLong("t_end", 0).apply();
        sync(true);
    }

    private static String fmt(long ms) {
        long s = (ms + 999) / 1000;
        long h = s / 3600;
        long m = (s / 60) % 60;
        long sec = s % 60;
        if (h > 0) {
            return String.format(Locale.US, "%d:%02d:%02d", h, m, sec);
        }
        return String.format(Locale.US, "%02d:%02d", m, sec);
    }

    /** Menyelaraskan tampilan dengan status tersimpan; animate = pindah halus antar tampilan. */
    private void sync(boolean animate) {
        int state = prefs.getInt("t_state", 0);
        if (state == 1 && prefs.getLong("t_end", 0) <= System.currentTimeMillis()) {
            prefs.edit().putInt("t_state", 0).putLong("t_end", 0).apply();
            state = 0;
        }
        int want = state == 0 ? 0 : 1;
        if (shown != want) {
            View in = want == 0 ? idleView : runView;
            View out = want == 0 ? runView : idleView;
            if (animate && shown != -1) {
                swap(out, in);
            } else {
                in.setVisibility(VISIBLE);
                in.setAlpha(1f);
                out.setVisibility(GONE);
            }
            shown = want;
        }
        right.setText(state == 0 ? "Mulai" : (state == 1 ? "Jeda" : "Lanjut"));
        right.setBackground(state == 1 ? Ui.danger() : Ui.accent());
        left.setAlpha(state == 0 ? 0.4f : 1f);
        left.setEnabled(state != 0);
        refresh();
        handler.removeCallbacks(tick);
        if (state == 1) {
            handler.post(tick);
        }
    }

    private void swap(final View out, View in) {
        in.animate().cancel();
        out.animate().cancel();
        in.setVisibility(VISIBLE);
        in.setAlpha(0f);
        in.setScaleX(0.92f);
        in.setScaleY(0.92f);
        in.animate().alpha(1f).scaleX(1f).scaleY(1f).setDuration(340)
                .setInterpolator(new DecelerateInterpolator(1.5f)).start();
        out.animate().alpha(0f).scaleX(1.06f).scaleY(1.06f).setDuration(220)
                .withEndAction(() -> {
                    out.setVisibility(GONE);
                    out.setScaleX(1f);
                    out.setScaleY(1f);
                }).start();
    }

    private void refresh() {
        int state = prefs.getInt("t_state", 0);
        if (state == 0) {
            return;
        }
        long total = Math.max(1, prefs.getLong("t_total", 1));
        long rem;
        if (state == 1) {
            rem = prefs.getLong("t_end", 0) - System.currentTimeMillis();
            if (rem <= 0) {
                prefs.edit().putInt("t_state", 0).putLong("t_end", 0).apply();
                sync(true);
                return;
            }
        } else {
            rem = prefs.getLong("t_left", 0);
        }
        timeView.setText(fmt(rem));
        ring.setProgress(rem / (float) total);
    }

    @Override
    protected void onAttachedToWindow() {
        super.onAttachedToWindow();
        sync(false);
    }

    @Override
    protected void onDetachedFromWindow() {
        handler.removeCallbacks(tick);
        super.onDetachedFromWindow();
    }
}
'''

FILES["app/src/main/java/id/jam/Ui.java"] = r'''package id.jam;

import android.content.Context;
import android.content.res.Configuration;
import android.graphics.Canvas;
import android.graphics.ColorFilter;
import android.graphics.LinearGradient;
import android.graphics.Paint;
import android.graphics.PixelFormat;
import android.graphics.Rect;
import android.graphics.RectF;
import android.graphics.Shader;
import android.graphics.Typeface;
import android.graphics.drawable.Drawable;
import android.graphics.drawable.GradientDrawable;
import android.view.Gravity;
import android.view.MotionEvent;
import android.view.View;
import android.view.animation.OvershootInterpolator;
import android.widget.NumberPicker;
import android.widget.TextView;

import java.util.Locale;

/** Warna tema (gelap/terang mengikuti HP), drawable glossy, dan pembantu tampilan. */
final class Ui {
    static boolean night;
    static float density = 1f;
    static int bg1;
    static int bg2;
    static int card1;
    static int card2;
    static int fg;
    static int dim;

    static final int ACCENT1 = 0xFF5B8CFF;
    static final int ACCENT2 = 0xFF8A5BFF;
    static final int RED1 = 0xFFFF6B7A;
    static final int RED2 = 0xFFD92B4B;

    private Ui() {
    }

    static void init(Context c) {
        night = (c.getResources().getConfiguration().uiMode & Configuration.UI_MODE_NIGHT_MASK)
                == Configuration.UI_MODE_NIGHT_YES;
        density = c.getResources().getDisplayMetrics().density;
        if (night) {
            bg1 = 0xFF0B1020;
            bg2 = 0xFF1B2347;
            card1 = 0xFF2B3563;
            card2 = 0xFF1A2147;
            fg = 0xFFFFFFFF;
            dim = 0xFFA5ADCB;
        } else {
            bg1 = 0xFFF4F7FF;
            bg2 = 0xFFD9E3FF;
            card1 = 0xFFFFFFFF;
            card2 = 0xFFE8EDFF;
            fg = 0xFF12172B;
            dim = 0xFF5F6787;
        }
    }

    static int dp(float v) {
        return Math.round(v * density);
    }

    static Drawable background() {
        return new GradientDrawable(GradientDrawable.Orientation.TOP_BOTTOM, new int[]{bg1, bg2});
    }

    static Drawable card() {
        return new Gloss(card1, card2, 24, night ? 0x30FFFFFF : 0xCCFFFFFF);
    }

    static Drawable accent() {
        return new Gloss(ACCENT1, ACCENT2, 30, 0x66FFFFFF);
    }

    static Drawable danger() {
        return new Gloss(RED1, RED2, 30, 0x66FFFFFF);
    }

    static TextView text(Context c, String s, float sp, int color, boolean bold) {
        TextView t = new TextView(c);
        t.setText(s);
        t.setTextSize(sp);
        t.setTextColor(color);
        t.setTypeface(Typeface.create(bold ? "sans-serif-medium" : "sans-serif", Typeface.NORMAL));
        return t;
    }

    static TextView button(Context c, String s, Drawable bg, int color) {
        TextView t = text(c, s, 16, color, true);
        t.setGravity(Gravity.CENTER);
        t.setBackground(bg);
        t.setClickable(true);
        press(t);
        return t;
    }

    /** Umpan balik sentuhan: mengecil halus saat ditekan, memantul saat dilepas. */
    static void press(View v) {
        v.setOnTouchListener((view, e) -> {
            switch (e.getActionMasked()) {
                case MotionEvent.ACTION_DOWN:
                    view.animate().scaleX(0.94f).scaleY(0.94f).setDuration(110).start();
                    break;
                case MotionEvent.ACTION_UP:
                case MotionEvent.ACTION_CANCEL:
                    view.animate().scaleX(1f).scaleY(1f).setDuration(260)
                            .setInterpolator(new OvershootInterpolator(2.2f)).start();
                    break;
                default:
                    break;
            }
            return false;
        });
    }

    static NumberPicker picker(Context c, int min, int max, int value) {
        NumberPicker p = new NumberPicker(c);
        p.setMinValue(min);
        p.setMaxValue(max);
        p.setWrapSelectorWheel(true);
        p.setFormatter(new NumberPicker.Formatter() {
            @Override
            public String format(int v) {
                return String.format(Locale.US, "%02d", v);
            }
        });
        p.setValue(value);
        p.setDescendantFocusability(NumberPicker.FOCUS_BLOCK_DESCENDANTS);
        return p;
    }

    /** Latar glossy: gradasi vertikal, kilau setengah atas, dan garis tepi tipis. */
    static final class Gloss extends Drawable {
        private final Paint base = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final Paint shine = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final Paint edge = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final RectF rect = new RectF();
        private final RectF hi = new RectF();
        private final int top;
        private final int bottom;
        private final int hiColor;
        private final float radius;

        Gloss(int top, int bottom, int radiusDp, int hiColor) {
            this.top = top;
            this.bottom = bottom;
            this.hiColor = hiColor;
            this.radius = dp(radiusDp);
            edge.setStyle(Paint.Style.STROKE);
            edge.setStrokeWidth(dp(1));
            edge.setColor(night ? 0x2AFFFFFF : 0x1A000000);
        }

        @Override
        protected void onBoundsChange(Rect b) {
            rect.set(b.left + 0.5f, b.top + 0.5f, b.right - 0.5f, b.bottom - 0.5f);
            base.setShader(new LinearGradient(0, b.top, 0, b.bottom, top, bottom, Shader.TileMode.CLAMP));
            hi.set(b.left + dp(4), b.top + dp(3), b.right - dp(4), b.top + b.height() * 0.48f);
            shine.setShader(new LinearGradient(0, hi.top, 0, hi.bottom, hiColor, 0x00FFFFFF, Shader.TileMode.CLAMP));
        }

        @Override
        public void draw(Canvas c) {
            c.drawRoundRect(rect, radius, radius, base);
            float hr = Math.min(radius * 0.85f, hi.height() / 2f);
            c.drawRoundRect(hi, hr, hr, shine);
            c.drawRoundRect(rect, radius, radius, edge);
        }

        @Override
        public void setAlpha(int alpha) {
            base.setAlpha(alpha);
            shine.setAlpha(alpha);
            edge.setAlpha(alpha);
            invalidateSelf();
        }

        @Override
        public void setColorFilter(ColorFilter filter) {
        }

        @Override
        public int getOpacity() {
            return PixelFormat.TRANSLUCENT;
        }
    }
}
'''

for name, content in FILES.items():
    path = Path("proyek") / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")

KEYSTORE = """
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
"""
Path("proyek/app/debug.keystore").write_bytes(base64.b64decode(KEYSTORE))
print(f"{len(FILES)} file dibuat di proyek/")
