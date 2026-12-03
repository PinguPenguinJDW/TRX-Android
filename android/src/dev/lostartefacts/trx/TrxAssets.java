package dev.lostartefacts.trx;

import android.content.res.AssetManager;
import android.system.ErrnoException;
import android.system.Os;
import android.util.AtomicFile;

import java.io.BufferedReader;
import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.IOException;
import java.io.InputStream;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.Map;
import java.util.TreeMap;
import java.util.zip.ZipEntry;
import java.util.zip.ZipInputStream;

final class TrxAssets {
    private static final String MANIFEST = "trx-assets.manifest";

    private TrxAssets() {
    }

    static void install(AssetManager assets, File root) throws IOException, ErrnoException {
        File directory = root.getCanonicalFile();
        Map<String, String> wanted = readManifest(assets.open(MANIFEST));
        AtomicFile manifest = new AtomicFile(new File(directory, "." + MANIFEST));
        Map<String, String> installed = manifest.getBaseFile().isFile()
                ? readManifest(manifest.openRead()) : new TreeMap<>();
        if (wanted.equals(installed)) {
            return;
        }

        for (Map.Entry<String, String> entry : installed.entrySet()) {
            if (!wanted.containsKey(entry.getKey())) {
                File retired = resolve(directory, entry.getKey());
                if (retired.isFile() && entry.getValue().equals(hashFile(retired))
                        && !retired.delete()) {
                    throw new IOException("Could not remove old TRX asset: " + retired);
                }
            }
        }

        try (ZipInputStream archive = new ZipInputStream(assets.open("trx-assets.zip"))) {
            byte[] buffer = new byte[65536];
            ZipEntry entry;
            while ((entry = archive.getNextEntry()) != null) {
                String name = entry.getName();
                if (entry.isDirectory() || !wanted.containsKey(name)) {
                    throw new IOException("Invalid TRX asset: " + name);
                }
                File target = resolve(directory, name);
                if (!target.isFile() || !wanted.get(name).equals(installed.get(name))) {
                    replaceAsset(archive, target, buffer);
                }
            }
        }

        FileOutputStream output = manifest.startWrite();
        try {
            for (Map.Entry<String, String> entry : wanted.entrySet()) {
                String line = entry.getValue() + " " + entry.getKey() + "\n";
                output.write(line.getBytes(StandardCharsets.UTF_8));
            }
            manifest.finishWrite(output);
        } catch (IOException exception) {
            manifest.failWrite(output);
            throw exception;
        }
    }

    private static Map<String, String> readManifest(InputStream input) throws IOException {
        Map<String, String> entries = new TreeMap<>();
        try (BufferedReader reader = new BufferedReader(new InputStreamReader(input,
                StandardCharsets.UTF_8))) {
            String line;
            while ((line = reader.readLine()) != null) {
                int separator = line.indexOf(' ');
                if (separator != 64 || line.length() <= separator + 1) {
                    throw new IOException("Invalid TRX asset manifest");
                }
                entries.put(line.substring(separator + 1), line.substring(0, separator));
            }
        }
        return entries;
    }

    private static File resolve(File root, String name) throws IOException {
        File target = new File(root, name).getCanonicalFile();
        if (!target.getPath().startsWith(root.getPath() + File.separator)) {
            throw new IOException("Invalid TRX asset path: " + name);
        }
        return target;
    }

    private static String hashFile(File file) throws IOException {
        MessageDigest digest;
        try {
            digest = MessageDigest.getInstance("SHA-256");
        } catch (NoSuchAlgorithmException exception) {
            throw new IllegalStateException(exception);
        }
        try (InputStream input = new FileInputStream(file)) {
            byte[] buffer = new byte[8192];
            int count;
            while ((count = input.read(buffer)) != -1) {
                digest.update(buffer, 0, count);
            }
        }
        StringBuilder hex = new StringBuilder(64);
        for (byte value : digest.digest()) {
            hex.append(Character.forDigit((value >> 4) & 15, 16));
            hex.append(Character.forDigit(value & 15, 16));
        }
        return hex.toString();
    }

    private static void replaceAsset(InputStream source, File target, byte[] buffer)
            throws IOException, ErrnoException {
        File parent = target.getParentFile();
        if (!parent.isDirectory() && !parent.mkdirs()) {
            throw new IOException("Could not create asset directory: " + parent);
        }
        File temporary = File.createTempFile(".trx-", ".tmp", parent);
        try {
            try (FileOutputStream output = new FileOutputStream(temporary)) {
                int count;
                while ((count = source.read(buffer)) != -1) {
                    output.write(buffer, 0, count);
                }
            }
            Os.rename(temporary.getAbsolutePath(), target.getAbsolutePath());
        } finally {
            temporary.delete();
        }
    }
}
