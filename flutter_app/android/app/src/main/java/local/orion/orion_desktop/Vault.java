package local.orion.orion_desktop;

import android.content.Context;
import android.security.keystore.KeyGenParameterSpec;
import android.security.keystore.KeyProperties;
import android.util.AtomicFile;
import java.io.*;
import java.security.KeyStore;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.*;
import javax.crypto.spec.*;
import static java.nio.charset.StandardCharsets.UTF_8;

/** The live vault uses an Android Keystore key. Portable copies use a separate passphrase. */
final class Vault {
    static final int LIMIT = 8 * 1024 * 1024;
    private static final String NAME = "orion.mobile.v1";
    private static final byte[] HEADER = "ORION01".getBytes(UTF_8);
    private final AtomicFile file;

    Vault(Context context) {
        file = new AtomicFile(new File(context.getNoBackupFilesDir(), NAME));
    }

    private SecretKey deviceKey(boolean create) throws Exception {
        KeyStore store = KeyStore.getInstance("AndroidKeyStore");
        store.load(null);
        if (store.containsAlias(NAME)) return (SecretKey) store.getKey(NAME, null);
        if (!create) throw new IOException();
        KeyGenerator gen = KeyGenerator.getInstance("AES", "AndroidKeyStore");
        gen.init(new KeyGenParameterSpec.Builder(NAME,
            KeyProperties.PURPOSE_ENCRYPT | KeyProperties.PURPOSE_DECRYPT)
            .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
            .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE).setKeySize(256).build());
        return gen.generateKey();
    }

    private static byte[] seal(SecretKey key, String json, byte[] salt) throws Exception {
        byte[] plain = json.getBytes(UTF_8);
        if (plain.length > LIMIT) throw new IOException();
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, key);
        cipher.updateAAD(HEADER);
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        out.write(HEADER);
        out.write(salt);
        out.write(cipher.getIV());
        out.write(cipher.doFinal(plain));
        return out.toByteArray();
    }

    private static String open(SecretKey key, byte[] data, int saltLength) throws Exception {
        int offset = HEADER.length + saltLength;
        if (data.length < offset + 28 || !Arrays.equals(HEADER, Arrays.copyOf(data, HEADER.length)))
            throw new IOException();
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.DECRYPT_MODE, key, new GCMParameterSpec(128, data, offset, 12));
        cipher.updateAAD(HEADER);
        return new String(cipher.doFinal(data, offset + 12, data.length - offset - 12), UTF_8);
    }

    String read() throws Exception {
        if (!file.getBaseFile().exists() && !new File(file.getBaseFile()+".bak").exists()) return null;
        return open(deviceKey(false), file.readFully(), 0);
    }

    void write(String json) throws Exception {
        byte[] data = seal(deviceKey(true), json, new byte[0]);
        FileOutputStream stream = file.startWrite();
        try {
            stream.write(data);
            file.finishWrite(stream);
        } catch (Exception e) {
            file.failWrite(stream);
            throw e;
        }
    }

    private static SecretKey portable(String password, byte[] salt) throws Exception {
        if (password.length() < 10 || password.length() > 256) throw new IOException();
        PBEKeySpec spec = new PBEKeySpec(password.toCharArray(), salt, 600000, 256);
        try {
            return new SecretKeySpec(SecretKeyFactory.getInstance("PBKDF2WithHmacSHA256")
                .generateSecret(spec).getEncoded(), "AES");
        } finally {
            spec.clearPassword();
        }
    }

    byte[] backup(String password) throws Exception {
        byte[] salt = new byte[16];
        new SecureRandom().nextBytes(salt);
        String json = read();
        if (json == null) throw new IOException();
        return seal(portable(password, salt), json, salt);
    }

    String restore(String password, byte[] data) throws Exception {
        if (data.length < 51) throw new IOException();
        byte[] salt = Arrays.copyOfRange(data, HEADER.length, HEADER.length + 16);
        return open(portable(password, salt), data, salt.length);
    }
}
