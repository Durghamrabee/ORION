package local.orion.orion_desktop;

import android.app.*;
import android.content.*;
import android.net.Uri;
import org.json.*;
import java.util.*;

public final class Reminders extends BroadcastReceiver {
    private static final String CHANNEL = "orion.reminders";
    private static final String FIRE = "local.orion.mobile.REMINDER";
    static final java.util.concurrent.ExecutorService IO =
        java.util.concurrent.Executors.newSingleThreadExecutor();

    static boolean enabled(Context context) {
        NotificationManager nm = context.getSystemService(NotificationManager.class);
        nm.createNotificationChannel(new NotificationChannel(CHANNEL, "تذكيرات أوريون",
            NotificationManager.IMPORTANCE_HIGH));
        return nm.areNotificationsEnabled() &&
            nm.getNotificationChannel(CHANNEL).getImportance() != NotificationManager.IMPORTANCE_NONE;
    }

    private static PendingIntent alarm(Context c, String id) {
        Intent fire = new Intent(c, Reminders.class).setAction(FIRE)
            .setData(new Uri.Builder().scheme("orion").authority("reminder").appendPath(id).build());
        return PendingIntent.getBroadcast(c, 0, fire,
            PendingIntent.FLAG_UPDATE_CURRENT | PendingIntent.FLAG_IMMUTABLE);
    }

    private static Map<String, JSONObject> pending(String json) throws JSONException {
        Map<String, JSONObject> result = new HashMap<>();
        if (json == null) return result;
        JSONArray items = new JSONObject(json).getJSONArray("items");
        for (int i = 0; i < items.length(); i++) {
            JSONObject item = items.getJSONObject(i);
            if (!item.optBoolean("done") && item.optLong("due", 0) > 0)
                result.put(item.getString("id"), item);
        }
        return result;
    }

    static void schedule(Context c, String before, String after, boolean reset) throws Exception {
        AlarmManager manager = c.getSystemService(AlarmManager.class);
        SharedPreferences sent = c.getSharedPreferences("delivered", Context.MODE_PRIVATE);
        Map<String, JSONObject> items = pending(after);
        Map<String, JSONObject> old = pending(before);
        for (String id : old.keySet()) {
            if (!items.containsKey(id) || items.get(id).getLong("due") != old.get(id).getLong("due")) {
                manager.cancel(alarm(c, id));
                c.getSystemService(NotificationManager.class).cancel(id, 1);
                sent.edit().remove(id).apply();
            }
        }
        if (!enabled(c)) return;
        for (String id : items.keySet()) {
            long due = items.get(id).getLong("due");
            if (sent.getLong(id, 0) == due) continue;
            if (!reset && old.containsKey(id) && old.get(id).getLong("due") == due) continue;
            manager.setAndAllowWhileIdle(AlarmManager.RTC_WAKEUP, due, alarm(c, id));
        }
    }

    @Override public void onReceive(Context context, Intent intent) {
        PendingResult ticket = goAsync();
        IO.execute(() -> {
            try {
                String json = new Vault(context).read();
                if (!FIRE.equals(intent.getAction())) {
                    schedule(context, null, json, true);
                    return;
                }
                String id = intent.getData().getLastPathSegment();
                JSONObject item = pending(json).get(id);
                if (item == null || !enabled(context)) return;
                long due = item.getLong("due");
                if (due > System.currentTimeMillis()) {
                    schedule(context, null, json, true);
                    return;
                }
                SharedPreferences sent = context.getSharedPreferences("delivered", Context.MODE_PRIVATE);
                if (sent.getLong(id, 0) == due) return;
                PendingIntent open = PendingIntent.getActivity(context, 0,
                    new Intent(context, MainActivity.class).addFlags(Intent.FLAG_ACTIVITY_SINGLE_TOP),
                    PendingIntent.FLAG_IMMUTABLE | PendingIntent.FLAG_UPDATE_CURRENT);
                Notification note = new Notification.Builder(context, CHANNEL)
                    .setSmallIcon(android.R.drawable.ic_lock_idle_alarm).setContentTitle("تذكير من أوريون")
                    .setContentText(item.getString("title")).setVisibility(Notification.VISIBILITY_PRIVATE)
                    .setContentIntent(open).setAutoCancel(true).build();
                context.getSystemService(NotificationManager.class).notify(id, 1, note);
                sent.edit().putLong(id, due).apply();
            } catch (Exception ignored) {
                // A failed read must never replace the encrypted file.
            } finally { ticket.finish(); }
        });
    }
}
