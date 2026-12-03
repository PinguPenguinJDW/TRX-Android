package dev.lostartefacts.trx;

import android.content.Context;

import java.io.File;

enum TrxGame {
    TR1("tr1", "Tomb Raider I", "1996", "phd", "title.webp"),
    TR2("tr2", "Tomb Raider II", "1997", "tr2", "title_eu.webp"),
    TR3("tr3", "Tomb Raider III", "1998", "tr2", "title_eu.webp"),
    TR4("tr4", "Tomb Raider IV", "1999", "tr4", "logo.webp");

    static final String EXTRA = "game";

    final String id;
    final String title;
    final String year;
    final String extension;
    final String titleImage;

    TrxGame(String id, String title, String year, String extension, String titleImage) {
        this.id = id;
        this.title = title;
        this.year = year;
        this.extension = extension;
        this.titleImage = titleImage;
    }

    static File storage(Context context) {
        File external = context.getExternalFilesDir(null);
        return external != null ? external : context.getFilesDir();
    }

    static TrxGame fromId(String id) {
        for (TrxGame game : values()) {
            if (game.id.equals(id)) {
                return game;
            }
        }
        return TR1;
    }

    File directory(File storage) {
        return new File(storage, "games/" + id);
    }

    File levels(File storage) {
        return new File(directory(storage), "levels");
    }

    boolean hasTitle(File storage) {
        return findFile(levels(storage), "title." + extension) != null;
    }

    boolean hasSupport(File storage) {
        File game = directory(storage);
        return new File(game, "injections/font.bin").isFile()
                && new File(game, "images/" + titleImage).isFile();
    }

    File artwork(File storage) {
        File launcherArt = new File(storage, "launcher/" + id + ".jpg");
        return launcherArt.isFile() ? launcherArt : new File(directory(storage), "images/" + titleImage);
    }

    String instructions(File storage) {
        return "Copy the ." + extension.toUpperCase(java.util.Locale.ROOT) + " files from your original "
                + title + " installation to\n" + levels(storage).getAbsolutePath() + ".";
    }

    static File findFile(File directory, String name) {
        File[] files = directory.listFiles((path, filename) -> filename.equalsIgnoreCase(name));
        if (files == null) {
            return null;
        }
        for (File file : files) {
            if (file.isFile() && file.length() > 0) {
                return file;
            }
        }
        return null;
    }
}
