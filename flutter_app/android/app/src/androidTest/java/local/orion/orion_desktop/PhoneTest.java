package local.orion.orion_desktop;

import android.content.Context;
import android.graphics.*;
import androidx.test.core.app.ActivityScenario;
import androidx.test.core.app.ApplicationProvider;
import androidx.test.ext.junit.runners.AndroidJUnit4;
import java.io.ByteArrayOutputStream;
import java.nio.charset.StandardCharsets;
import org.junit.Test;
import org.junit.runner.RunWith;
import static org.junit.Assert.*;

@RunWith(AndroidJUnit4.class)
public class PhoneTest {
    private final Context context = ApplicationProvider.getApplicationContext();

    @Test public void encryptedRoundTripAndTamperRejection() throws Exception {
        String record = "{\"v\":1,\"items\":[],\"chat\":[[\"مهمة\",\"اختبار\"]],\"desktop\":{},\"locale\":\"ar-IQ\"}";
        Vault vault = new Vault(context);
        vault.write(record);
        assertEquals(record, new Vault(context).read());
        byte[] portable = vault.backup("test-only-password");
        assertFalse(new String(portable, StandardCharsets.UTF_8).contains("مهمة"));
        assertEquals(record, vault.restore("test-only-password", portable));
        portable[portable.length-1] ^= 1;
        try {
            vault.restore("test-only-password", portable);
            fail("Accepted modified backup");
        } catch (java.security.GeneralSecurityException expected) {
            assertEquals(record, vault.read());
        }
    }

    @Test public void offlineImageReader() throws Exception {
        Bitmap image = Bitmap.createBitmap(1100,350,Bitmap.Config.ARGB_8888);
        Canvas canvas = new Canvas(image);
        canvas.drawColor(Color.WHITE);
        Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
        paint.setTextSize(90);
        paint.setColor(Color.BLACK);
        canvas.drawText("ORION MOBILE",60,135,paint);
        canvas.drawText("TEST DOCUMENT",60,270,paint);
        ByteArrayOutputStream bytes = new ByteArrayOutputStream();
        image.compress(Bitmap.CompressFormat.PNG, 100, bytes);
        assertTrue(Documents.image(context, bytes.toByteArray()).contains("ORION"));
    }

    @Test public void launchesWithNoPairing() {
        try (ActivityScenario<MainActivity> scenario = ActivityScenario.launch(MainActivity.class)) {
            scenario.onActivity(activity -> assertFalse(activity.isFinishing()));
        }
    }
}
