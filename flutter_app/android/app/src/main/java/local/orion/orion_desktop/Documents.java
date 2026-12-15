package local.orion.orion_desktop;

import android.content.Context;
import android.database.Cursor;
import android.graphics.*;
import android.net.Uri;
import android.provider.OpenableColumns;
import android.util.Xml;
import com.googlecode.tesseract.android.TessBaseAPI;
import com.tom_roush.pdfbox.android.PDFBoxResourceLoader;
import com.tom_roush.pdfbox.pdmodel.PDDocument;
import com.tom_roush.pdfbox.text.PDFTextStripper;
import java.io.*;
import java.nio.ByteBuffer;
import java.util.*;
import java.util.zip.*;
import org.xmlpull.v1.XmlPullParser;
import static java.nio.charset.StandardCharsets.UTF_8;

final class Documents {
    static byte[] bytes(InputStream in, int max) throws IOException {
        ByteArrayOutputStream out = new ByteArrayOutputStream();
        byte[] buffer = new byte[16384];
        int n;
        while ((n = in.read(buffer)) != -1) {
            if (out.size() + n > max) throw new IOException();
            out.write(buffer, 0, n);
        }
        return out.toByteArray();
    }

    private static String word(byte[] data) throws Exception {
        int left = 20 * 1024 * 1024;
        try (ZipInputStream zip = new ZipInputStream(new ByteArrayInputStream(data))) {
            for (int i = 0; i < 512; i++) {
                ZipEntry entry = zip.getNextEntry();
                if (entry == null) break;
                byte[] xml = bytes(zip, left);
                left -= xml.length;
                if (!"word/document.xml".equals(entry.getName())) continue;
                XmlPullParser parser = Xml.newPullParser();
                parser.setFeature(XmlPullParser.FEATURE_PROCESS_DOCDECL, false);
                parser.setInput(new ByteArrayInputStream(xml), "UTF-8");
                StringBuilder text = new StringBuilder();
                while (parser.next() != XmlPullParser.END_DOCUMENT && text.length() <= 60000) {
                    if (parser.getEventType() == XmlPullParser.START_TAG && "t".equals(parser.getName()))
                        text.append(parser.nextText());
                    if (parser.getEventType() == XmlPullParser.END_TAG && "p".equals(parser.getName()))
                        text.append('\n');
                }
                return text.toString();
            }
        }
        throw new IOException();
    }

    private static String image(Context c, byte[] data) throws Exception {
        BitmapFactory.Options o = new BitmapFactory.Options();
        o.inJustDecodeBounds = true;
        BitmapFactory.decodeByteArray(data, 0, data.length, o);
        if (o.outWidth <= 0 || o.outHeight <= 0) throw new IOException();
        o.inJustDecodeBounds = false;
        o.inSampleSize = 1;
        while (Math.max(o.outWidth, o.outHeight) / o.inSampleSize > 2100) o.inSampleSize *= 2;
        Bitmap bitmap = BitmapFactory.decodeByteArray(data, 0, data.length, o);
        if (bitmap == null) throw new IOException();
        File root = new File(c.getFilesDir(), "ocr");
        File dir = new File(root, "tessdata");
        if (!dir.isDirectory() && !dir.mkdirs()) throw new IOException();
        for (String language : new String[]{"ara", "eng"}) {
            String name = language + ".traineddata";
            File dest = new File(dir, name);
            if (!dest.exists()) {
                File temp = new File(dir, name + ".part");
                try (InputStream stream = c.getAssets().open(name);
                     FileOutputStream out = new FileOutputStream(temp)) {
                    out.write(bytes(stream, 6000000));
                }
                if (!temp.renameTo(dest)) throw new IOException();
            }
        }
        TessBaseAPI tess = new TessBaseAPI();
        try {
            if (!tess.init(root.getAbsolutePath(), "ara+eng", TessBaseAPI.OEM_LSTM_ONLY))
                throw new IOException();
            tess.setPageSegMode(TessBaseAPI.PageSegMode.PSM_AUTO);
            tess.setImage(bitmap);
            return tess.getUTF8Text();
        } finally {
            tess.recycle();
            bitmap.recycle();
        }
    }

    static Map<String, String> extract(Context c, Uri uri) throws Exception {
        String name = "مستند";
        try (Cursor cursor = c.getContentResolver().query(uri,
                new String[]{OpenableColumns.DISPLAY_NAME}, null, null, null)) {
            if (cursor != null && cursor.moveToFirst() && !cursor.isNull(0)) name = cursor.getString(0);
        }
        String lower = name.toLowerCase(Locale.ROOT);
        String mime = c.getContentResolver().getType(uri);
        String text;
        byte[] data;
        try (InputStream in = c.getContentResolver().openInputStream(uri)) {
            data = bytes(in, 12 * 1024 * 1024);
        }
        if ((mime != null && mime.startsWith("image/")) || lower.matches(".*\\.(jpe?g|png|webp)")) {
            text = image(c, data);
        } else if (lower.endsWith(".pdf") || "application/pdf".equals(mime)) {
            PDFBoxResourceLoader.init(c);
            try (PDDocument pdf = PDDocument.load(data)) {
                if (pdf.isEncrypted() || pdf.getNumberOfPages() > 80) throw new IOException();
                text = new PDFTextStripper().getText(pdf);
            }
        } else if (lower.endsWith(".docx")) {
            text = word(data);
        } else if (lower.matches(".*\\.(txt|csv|md)") || "text/plain".equals(mime)) {
            text = UTF_8.newDecoder().decode(ByteBuffer.wrap(data)).toString();
        } else throw new IOException();
        text = text.trim();
        if (text.isEmpty() || text.contains("\0") || text.length() > 60000) throw new IOException();
        Map<String, String> result = new HashMap<>();
        result.put("title", name);
        result.put("body", text);
        return result;
    }
}
