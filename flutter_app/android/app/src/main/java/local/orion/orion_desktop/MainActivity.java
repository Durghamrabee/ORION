package local.orion.orion_desktop;

import android.Manifest;
import android.app.Activity;
import android.content.Intent;
import android.content.pm.PackageManager;
import android.net.Uri;
import android.os.*;
import android.speech.*;
import android.speech.tts.*;
import android.view.WindowManager;
import com.google.mediapipe.tasks.genai.llminference.LlmInference;
import io.flutter.embedding.android.FlutterActivity;
import io.flutter.embedding.engine.FlutterEngine;
import io.flutter.plugin.common.MethodCall;
import io.flutter.plugin.common.MethodChannel;
import io.flutter.plugin.common.MethodChannel.Result;
import java.io.*;
import java.nio.file.*;
import java.util.*;
import java.util.concurrent.*;

public class MainActivity extends FlutterActivity {
    private static final int PICK = 401, MIC = 402, NOTIFY = 403;
    private static final ExecutorService WORK = Executors.newSingleThreadExecutor();
    private Result pending;
    private MethodCall request;
    private SpeechRecognizer recognizer;
    private TextToSpeech speaker;
    private final Handler timer = new Handler(Looper.getMainLooper());
    private final Runnable expired = () -> failVoice();

    @Override public void configureFlutterEngine(FlutterEngine engine) {
        super.configureFlutterEngine(engine);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_SECURE);
        new MethodChannel(engine.getDartExecutor().getBinaryMessenger(), "orion/mobile")
            .setMethodCallHandler(this::handle);
    }

    private void async(Executor executor, Result result, Callable<Object> work) {
        executor.execute(() -> {
            try {
                Object response = work.call();
                runOnUiThread(() -> result.success(response));
            } catch (Exception | LinkageError | OutOfMemoryError error) {
                runOnUiThread(() -> result.error("unavailable", null, null));
            }
        });
    }

    private File model() { return new File(getNoBackupFilesDir(), "model.task"); }

    private void handle(MethodCall call, Result out) {
        Vault vault = new Vault(this);
        switch (call.method) {
            case "read":
                async(Reminders.IO, out, vault::read);
                return;
            case "write":
                async(Reminders.IO, out, () -> {
                    String json = call.argument("json");
                    String old = vault.read();
                    vault.write(json);
                    try {
                        Reminders.schedule(this, old, json, false);
                        return Reminders.enabled(this);
                    } catch (Exception e) { return false; }
                });
                return;
            case "status":
                async(Reminders.IO, out, () -> {
                    Map<String,Object> status = new HashMap<>();
                    status.put("model", model().length());
                    status.put("alerts", Reminders.enabled(this));
                    if (Boolean.TRUE.equals(call.argument("reset")))
                        Reminders.schedule(this, null, vault.read(), true);
                    return status;
                });
                return;
            case "forgetModel":
                async(WORK, out, () -> Files.deleteIfExists(model().toPath()));
                return;
            case "answer":
                async(WORK, out, () -> {
                    String question = call.argument("prompt");
                    if (!model().exists() || question == null || question.length() > 2500)
                        throw new IOException();
                    LlmInference.LlmInferenceOptions options = LlmInference.LlmInferenceOptions.builder()
                        .setModelPath(model().getAbsolutePath()).setMaxTokens(2048).build();
                    try (LlmInference engine = LlmInference.createFromOptions(this, options)) {
                        return engine.generateResponse(question);
                    }
                });
                return;
            case "stop":
                if (speaker != null) speaker.stop();
                out.success(null);
                return;
            case "speak":
                speak(call.argument("text"), out);
                return;
            default:
                if (pending != null) { out.error("busy", null, null); return; }
                pending = out;
                request = call;
                try {
                    switch (call.method) {
                        case "alerts":
                            if (Build.VERSION.SDK_INT >= 33 && !granted(Manifest.permission.POST_NOTIFICATIONS))
                                requestPermissions(new String[]{Manifest.permission.POST_NOTIFICATIONS}, NOTIFY);
                            else finishAlerts();
                            break;
                        case "listen":
                            if (Build.VERSION.SDK_INT < 31 || !SpeechRecognizer.isOnDeviceRecognitionAvailable(this))
                                failVoice();
                            else if (!granted(Manifest.permission.RECORD_AUDIO))
                                requestPermissions(new String[]{Manifest.permission.RECORD_AUDIO}, MIC);
                            else listen();
                            break;
                        case "backup": case "restore": case "document": case "model":
                            boolean export = "backup".equals(call.method);
                            Intent pick = new Intent(export ? Intent.ACTION_CREATE_DOCUMENT : Intent.ACTION_OPEN_DOCUMENT);
                            pick.addCategory(Intent.CATEGORY_OPENABLE);
                            pick.setType(export ? "application/octet-stream" : "*/*");
                            pick.putExtra(Intent.EXTRA_LOCAL_ONLY, true);
                            if (export) pick.putExtra(Intent.EXTRA_TITLE, "ORION-" + System.currentTimeMillis() + ".backup");
                            startActivityForResult(pick, PICK);
                            break;
                        default: take().notImplemented();
                    }
                } catch (RuntimeException e) {
                    if (pending != null) take().error("unavailable", null, null);
                }
        }
    }

    private Result take() {
        Result value = pending;
        pending = null;
        request = null;
        return value;
    }

    @Override protected void onActivityResult(int code, int resultCode, Intent data) {
        super.onActivityResult(code, resultCode, data);
        if (code != PICK || pending == null) return;
        MethodCall call = request;
        Result out = take();
        if (resultCode != Activity.RESULT_OK || data == null || data.getData() == null) {
            out.success(null);
            return;
        }
        Uri uri = data.getData();
        if (!"content".equals(uri.getScheme())) { out.error("uri", null, null); return; }
        async(WORK, out, () -> {
            Vault vault = new Vault(this);
            switch (call.method) {
                case "backup":
                    byte[] backup = vault.backup(call.argument("password"));
                    try (OutputStream stream = getContentResolver().openOutputStream(uri, "wt")) {
                        stream.write(backup);
                    }
                    return true;
                case "restore":
                    try (InputStream stream = getContentResolver().openInputStream(uri)) {
                        return vault.restore(call.argument("password"), Documents.bytes(stream, Vault.LIMIT + 128));
                    }
                case "model": return importModel(uri);
                default: return Documents.extract(this, uri);
            }
        });
    }

    private long importModel(Uri uri) throws Exception {
        File temp = new File(getNoBackupFilesDir(), "model.part");
        try {
            long size = 0;
            try (InputStream input = getContentResolver().openInputStream(uri);
                 OutputStream stream = new FileOutputStream(temp)) {
                byte[] buf = new byte[262144];
                int n;
                while ((n = input.read(buf)) != -1) {
                    size += n;
                    if (size > 4294967296L || temp.getUsableSpace() < 128L * 1024 * 1024)
                        throw new IOException();
                    stream.write(buf, 0, n);
                }
            }
            if (size < 1024 * 1024) throw new IOException();
            try (RandomAccessFile file = new RandomAccessFile(temp, "r")) {
                file.seek(4);
                int magic = file.readInt();
                // MediaPipe bundles have a four-byte prefix. Raw TFLite uses TFL3.
                if (magic != 0x504b0304 && magic != 0x54464c33) throw new IOException();
            }
            Files.move(temp.toPath(), model().toPath(), StandardCopyOption.ATOMIC_MOVE,
                StandardCopyOption.REPLACE_EXISTING);
            return size;
        } finally { temp.delete(); }
    }

    private boolean granted(String permission) {
        return checkSelfPermission(permission) == PackageManager.PERMISSION_GRANTED;
    }

    private void finishAlerts() {
        async(Reminders.IO, take(), () -> {
            Reminders.schedule(this, null, new Vault(this).read(), true);
            return Reminders.enabled(this);
        });
    }

    @Override public void onRequestPermissionsResult(int code, String[] perms, int[] grants) {
        super.onRequestPermissionsResult(code, perms, grants);
        if (pending == null) return;
        if (code == NOTIFY) finishAlerts();
        if (code == MIC) {
            if (granted(Manifest.permission.RECORD_AUDIO)) listen();
            else failVoice();
        }
    }

    private void closeMic() {
        timer.removeCallbacks(expired);
        if (recognizer != null) { recognizer.destroy(); recognizer = null; }
    }

    private void failVoice() {
        closeMic();
        if (pending != null && "listen".equals(request.method)) take().error("voice", null, null);
    }

    private void listen() {
        if (Build.VERSION.SDK_INT < 31) { failVoice(); return; }
        try {
            recognizer = SpeechRecognizer.createOnDeviceSpeechRecognizer(this);
            recognizer.setRecognitionListener(new RecognitionListener() {
                public void onReadyForSpeech(Bundle params) {}
                public void onBeginningOfSpeech() {}
                public void onRmsChanged(float rms) {}
                public void onBufferReceived(byte[] data) {}
                public void onEndOfSpeech() {}
                public void onPartialResults(Bundle data) {}
                public void onEvent(int kind, Bundle data) {}
                public void onError(int error) { failVoice(); }
                public void onResults(Bundle data) {
                    ArrayList<String> texts = data.getStringArrayList(SpeechRecognizer.RESULTS_RECOGNITION);
                    if (texts == null || texts.isEmpty()) { failVoice(); return; }
                    closeMic();
                    if (pending != null && "listen".equals(request.method)) take().success(texts.get(0));
                }
            });
            Intent intent = new Intent(RecognizerIntent.ACTION_RECOGNIZE_SPEECH);
            intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE_MODEL, RecognizerIntent.LANGUAGE_MODEL_FREE_FORM);
            intent.putExtra(RecognizerIntent.EXTRA_LANGUAGE, (String) request.argument("locale"));
            intent.putExtra(RecognizerIntent.EXTRA_PREFER_OFFLINE, true);
            timer.postDelayed(expired, 25000);
            recognizer.startListening(intent);
        } catch (RuntimeException e) { failVoice(); }
    }

    private void speak(String text, Result out) {
        if (speaker != null) speaker.shutdown();
        speaker = new TextToSpeech(this, status -> runOnUiThread(() -> {
            if (status == TextToSpeech.SUCCESS && speaker != null && speaker.getVoices() != null) {
                for (Voice voice : speaker.getVoices()) {
                    if ("ar".equals(voice.getLocale().getLanguage()) && !voice.isNetworkConnectionRequired()
                            && speaker.setVoice(voice) == TextToSpeech.SUCCESS
                            && speaker.speak(text, TextToSpeech.QUEUE_FLUSH, null, "orion") == TextToSpeech.SUCCESS) {
                        out.success(null);
                        return;
                    }
                }
            }
            out.error("voice", null, null);
        }));
    }

    @Override protected void onDestroy() {
        closeMic();
        if (speaker != null) { speaker.shutdown(); speaker = null; }
        super.onDestroy();
    }
}
