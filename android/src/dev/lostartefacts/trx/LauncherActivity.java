package dev.lostartefacts.trx;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Intent;
import android.content.SharedPreferences;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.media.AudioManager;
import android.os.Bundle;
import android.os.SystemClock;
import android.system.ErrnoException;
import android.text.util.Linkify;
import android.util.Log;
import android.view.Gravity;
import android.view.InputDevice;
import android.view.KeyEvent;
import android.view.MotionEvent;
import android.view.View;
import android.view.ViewGroup;
import android.view.WindowManager;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.TextView;

import java.io.File;
import java.io.FileNotFoundException;
import java.io.IOException;
import java.io.InputStreamReader;
import java.nio.charset.StandardCharsets;

public final class LauncherActivity extends Activity {
    private static final TrxGame[] GAMES = TrxGame.values();
    private final TrxMenuStyle.Label[] choices = new TrxMenuStyle.Label[GAMES.length];

    private File storage;
    private SharedPreferences preferences;
    private LauncherMusic player;
    private TrxMenuStyle style;
    private ImageView artwork;
    private File displayedArtwork;
    private TrxMenuStyle.Label gameTitle;
    private TrxMenuStyle.Label year;
    private TrxMenuStyle.Label availability;
    private TrxMenuStyle.Label play;
    private TrxMenuStyle.Label musicButton;
    private int selected;
    private long lastStickMove;
    private boolean assetsReady;
    private boolean resumed;
    private boolean openingGame;
    private boolean musicEnabled;
    private String testerNotices;

    @Override
    protected void onCreate(Bundle state) {
        super.onCreate(state);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        enterImmersiveMode();
        setVolumeControlStream(AudioManager.STREAM_MUSIC);
        storage = TrxGame.storage(this);
        preferences = getPreferences(MODE_PRIVATE);
        selected = TrxGame.fromId(preferences.getString("game", TrxGame.TR1.id)).ordinal();
        musicEnabled = preferences.getBoolean("music", true);
        player = new LauncherMusic(this);
        style = new TrxMenuStyle(this);
        testerNotices = readTesterNotices();
        buildContent();
        updateSelection();
        new Thread(this::prepareData, "TRX asset setup").start();
    }

    private void prepareData() {
        try {
            TrxAssets.install(getAssets(), storage);
            for (TrxGame game : GAMES) {
                File directory = game.levels(storage);
                if (!directory.isDirectory() && !directory.mkdirs()) {
                    throw new IOException("Could not create " + directory);
                }
            }
            runOnUiThread(() -> {
                if (!isDestroyed() && !isFinishing()) {
                    assetsReady = true;
                    updateSelection();
                }
            });
        } catch (IOException | ErrnoException exception) {
            Log.e("TRX", "Could not prepare the selector data in " + storage, exception);
            runOnUiThread(() -> {
                if (!isDestroyed() && !isFinishing()) {
                    availability.setText("Game data setup failed");
                    new AlertDialog.Builder(this).setTitle("Could not prepare TRX")
                            .setMessage(exception.getMessage()).setPositiveButton("Close", null).show();
                }
            });
        }
    }

    private void buildContent() {
        TrxMenuStyle.Panel root = style.new Panel();
        root.setOrientation(LinearLayout.VERTICAL);
        root.setPadding(style.dp(31), style.dp(12), style.dp(31), style.dp(12));

        LinearLayout header = new LinearLayout(this);
        header.setGravity(Gravity.CENTER_VERTICAL);
        TrxMenuStyle.Label brand = style.label("TOMB RAIDER", 36);
        brand.centered = false;
        header.addView(brand, new LinearLayout.LayoutParams(0, style.dp(49), 1));
        musicButton = style.new Label(musicLabel(), 15);
        musicButton.setOnClickListener(view -> toggleMusic());
        header.addView(musicButton, new LinearLayout.LayoutParams(style.dp(114), style.dp(46)));
        root.addView(header, row(style.dp(49)));

        LinearLayout body = new LinearLayout(this);
        root.addView(body, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1));

        LinearLayout list = new LinearLayout(this);
        list.setOrientation(LinearLayout.VERTICAL);
        list.setPadding(0, 0, style.dp(14), 0);
        body.addView(list, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.MATCH_PARENT, 0.43f));
        list.addView(style.label("Select Adventure", 18), row(style.dp(32)));
        for (int i = 0; i < GAMES.length; i++) {
            int entry = i;
            TrxMenuStyle.Label button = style.new Label(GAMES[i].title, 18);
            button.choice = true;
            button.setOnClickListener(view -> select(entry));
            choices[i] = button;
            list.addView(button, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1));
        }

        LinearLayout preview = new LinearLayout(this);
        preview.setOrientation(LinearLayout.VERTICAL);
        preview.setPadding(style.dp(10), style.dp(7), 0, 0);
        body.addView(preview, new LinearLayout.LayoutParams(0, ViewGroup.LayoutParams.MATCH_PARENT, 0.57f));
        artwork = new ImageView(this);
        artwork.setScaleType(ImageView.ScaleType.FIT_CENTER);
        preview.addView(artwork, new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, 0, 1));
        gameTitle = style.label("", 20);
        preview.addView(gameTitle, row(style.dp(30)));
        year = style.label("", 13);
        preview.addView(year, row(style.dp(21)));
        availability = style.label("", 12);
        preview.addView(availability, row(style.dp(22)));
        play = style.new Label("Play Game", 19);
        play.choice = true;
        play.setSelected(true);
        play.setOnClickListener(view -> playSelected());
        preview.addView(play, row(style.dp(42)));

        LinearLayout footer = new LinearLayout(this);
        footer.addView(style.label("D-pad / Stick - Select", 13), new LinearLayout.LayoutParams(0, style.dp(32), 1));
        footer.addView(style.label("\020 Confirm", 13), new LinearLayout.LayoutParams(0, style.dp(32), 1));
        TrxMenuStyle.Label about = style.label("TRX", 12);
        if (testerNotices != null) {
            about.setText("Licenses / Square");
            about.setOnClickListener(view -> showTesterNotices());
        }
        footer.addView(about, new LinearLayout.LayoutParams(0, style.dp(32), 1));
        root.addView(footer, row(style.dp(32)));
        root.addView(style.label("L1 + R1 + Options / Start - Game Selector", 12), row(style.dp(23)));
        setContentView(root);
    }

    private void select(int entry) {
        int selection = Math.max(0, Math.min(GAMES.length - 1, entry));
        if (selection != selected) {
            selected = selection;
            preferences.edit().putString("game", GAMES[selected].id).apply();
            updateSelection();
        }
    }

    private void updateSelection() {
        for (int i = 0; i < choices.length; i++) {
            choices[i].setSelected(i == selected);
        }
        TrxGame game = GAMES[selected];
        gameTitle.setText(game.title);
        year.setText(game.year);
        boolean supportReady = testerNotices == null || game.hasSupport(storage);
        boolean installed = supportReady && game.hasTitle(storage);
        availability.setText(!assetsReady ? "Preparing Games"
                : !supportReady ? "Support Files Needed" : installed ? "Ready to Play" : "Game Files Needed");
        play.setText(installed ? "Play Game" : "Game Information");
        play.setEnabled(assetsReady);

        File art = game.artwork(storage);
        if (!art.equals(displayedArtwork)) {
            Bitmap bitmap = art.isFile() ? BitmapFactory.decodeFile(art.getAbsolutePath()) : null;
            artwork.setImageBitmap(bitmap);
            artwork.setContentDescription(bitmap != null ? game.title + " artwork" : null);
            displayedArtwork = bitmap != null ? art : null;
        }
    }

    private void playSelected() {
        if (!assetsReady || openingGame) {
            return;
        }
        TrxGame game = GAMES[selected];
        boolean supportReady = testerNotices == null || game.hasSupport(storage);
        if (!supportReady || !game.hasTitle(storage)) {
            String instructions = game.instructions(storage);
            if (!supportReady) {
                instructions = "Follow the tester setup instructions to add TRX's support files.\n\n" + instructions;
            }
            new AlertDialog.Builder(this).setTitle(game.title).setMessage(instructions)
                    .setPositiveButton("OK", null).show();
            return;
        }
        openingGame = true;
        player.stop();
        startActivity(new Intent(this, TrxActivity.class).putExtra(TrxGame.EXTRA, game.id));
    }

    private String musicLabel() {
        return musicEnabled ? "Music On" : "Music Off";
    }

    private String readTesterNotices() {
        try (InputStreamReader reader = new InputStreamReader(getAssets().open("trx-tester-notices.txt"),
                StandardCharsets.UTF_8)) {
            StringBuilder text = new StringBuilder();
            char[] buffer = new char[4096];
            int count;
            while ((count = reader.read(buffer)) != -1) {
                text.append(buffer, 0, count);
            }
            return text.toString();
        } catch (FileNotFoundException exception) {
            return null;
        } catch (IOException exception) {
            Log.w("TRX", "Could not read tester notices", exception);
            return null;
        }
    }

    private void showTesterNotices() {
        AlertDialog dialog = new AlertDialog.Builder(this).setTitle("Licenses and Source").setMessage(testerNotices)
                .setPositiveButton("Close", null).show();
        TextView message = dialog.findViewById(android.R.id.message);
        if (message != null) {
            Linkify.addLinks(message, Linkify.WEB_URLS);
        }
    }

    private void toggleMusic() {
        musicEnabled = !musicEnabled;
        preferences.edit().putBoolean("music", musicEnabled).apply();
        musicButton.setText(musicLabel());
        if (resumed && musicEnabled) {
            player.start(storage);
        } else {
            player.stop();
        }
    }

    @Override
    protected void onResume() {
        super.onResume();
        resumed = true;
        openingGame = false;
        updateSelection();
        if (musicEnabled) {
            player.start(storage);
        }
    }

    @Override
    protected void onPause() {
        resumed = false;
        player.stop();
        super.onPause();
    }

    @Override
    protected void onDestroy() {
        player.stop();
        super.onDestroy();
    }

    @Override
    public void onWindowFocusChanged(boolean hasFocus) {
        super.onWindowFocusChanged(hasFocus);
        if (hasFocus) {
            enterImmersiveMode();
        }
    }

    private void enterImmersiveMode() {
        getWindow().getDecorView().setSystemUiVisibility(View.SYSTEM_UI_FLAG_FULLSCREEN
                | View.SYSTEM_UI_FLAG_HIDE_NAVIGATION | View.SYSTEM_UI_FLAG_IMMERSIVE_STICKY);
    }

    @Override
    public boolean dispatchKeyEvent(KeyEvent event) {
        int key = event.getKeyCode();
        boolean keyDown = event.getAction() == KeyEvent.ACTION_DOWN;
        if (key == KeyEvent.KEYCODE_DPAD_UP || key == KeyEvent.KEYCODE_DPAD_DOWN) {
            if (keyDown) {
                select(selected + (key == KeyEvent.KEYCODE_DPAD_DOWN ? 1 : -1));
            }
            return true;
        }
        if (TrxChoiceDialog.isConfirm(key) || key == KeyEvent.KEYCODE_BUTTON_START) {
            if (keyDown && event.getRepeatCount() == 0) {
                playSelected();
            }
            return true;
        }
        if (key == KeyEvent.KEYCODE_BUTTON_Y) {
            if (keyDown && event.getRepeatCount() == 0) {
                toggleMusic();
            }
            return true;
        }
        if (testerNotices != null && key == KeyEvent.KEYCODE_BUTTON_X) {
            if (keyDown && event.getRepeatCount() == 0) {
                showTesterNotices();
            }
            return true;
        }
        if (key == KeyEvent.KEYCODE_BUTTON_B || key == KeyEvent.KEYCODE_ESCAPE) {
            if (keyDown && event.getRepeatCount() == 0) {
                onBackPressed();
            }
            return true;
        }
        return super.dispatchKeyEvent(event);
    }

    @Override
    public boolean onGenericMotionEvent(MotionEvent event) {
        if (event.isFromSource(InputDevice.SOURCE_JOYSTICK)) {
            float direction = event.getAxisValue(MotionEvent.AXIS_HAT_Y);
            if (Math.abs(direction) < 0.5f) {
                direction = event.getAxisValue(MotionEvent.AXIS_Y);
            }
            long now = SystemClock.uptimeMillis();
            if (Math.abs(direction) >= 0.5f && now - lastStickMove >= 220) {
                select(selected + (direction > 0 ? 1 : -1));
                lastStickMove = now;
            }
            return true;
        }
        return super.onGenericMotionEvent(event);
    }

    @Override
    public void onBackPressed() {
        new TrxChoiceDialog(this, "Exit TRX?", "You can return to this selector from the app icon.",
                "Stay", "Exit", this::finish).show();
    }

    private static LinearLayout.LayoutParams row(int height) {
        return new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, height);
    }
}
