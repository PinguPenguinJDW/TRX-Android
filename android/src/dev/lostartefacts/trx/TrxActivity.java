package dev.lostartefacts.trx;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.os.Build;
import android.os.Process;
import android.os.SystemClock;
import android.system.ErrnoException;
import android.util.Log;
import android.util.SparseIntArray;
import android.view.KeyEvent;

import org.libsdl.app.SDLActivity;

import java.io.File;
import java.io.IOException;

public final class TrxActivity extends SDLActivity {
    private static final String TAG = "TRX";
    private static final int LEFT_SHOULDER = 1;
    private static final int RIGHT_SHOULDER = 2;

    private final SparseIntArray shoulders = new SparseIntArray();
    private int interceptedStartDevice = Integer.MIN_VALUE;
    private TrxChoiceDialog returnDialog;

    @Override
    public void loadLibraries() {
        super.loadLibraries();
        File root = TrxGame.storage(this);
        try {
            TrxAssets.install(getAssets(), root);
            // Set this in SDL's native runtime, including on ABI-translated devices.
            nativeSetenv("TRX_DIR", root.getAbsolutePath());
            Log.i(TAG, "Game directory: " + root.getAbsolutePath());
        } catch (IOException | ErrnoException exception) {
            Log.e(TAG, "Preparing game directory " + root, exception);
            throw new IllegalStateException("Could not prepare the TRX game directory: " + root,
                    exception);
        }
    }

    @Override
    protected String[] getArguments() {
        TrxGame game = TrxGame.fromId(getIntent().getStringExtra(TrxGame.EXTRA));
        return new String[] {"--mod", game.id};
    }

    private int gameRefreshRate;

    // Invoked by the SDL thread after the engine reads its graphics settings.
    public void setGameRefreshRate(int fps) {
        runOnUiThread(() -> {
            gameRefreshRate = fps;
            TrxDisplay.apply(this, fps);
        });
    }

    @Override
    public void setOrientationBis(int width, int height, boolean resizable, String hint) {
        super.setOrientationBis(width, height, resizable, "LandscapeLeft LandscapeRight");
    }

    @Override
    public Intent registerReceiver(BroadcastReceiver receiver, IntentFilter filter) {
        // SDL2 registers USB system broadcasts alongside its private permission callback.
        if (Build.VERSION.SDK_INT >= 33 && filter.hasAction("org.libsdl.app.USB_PERMISSION")) {
            return super.registerReceiver(receiver, filter, Context.RECEIVER_NOT_EXPORTED);
        }
        return super.registerReceiver(receiver, filter);
    }

    @Override
    public boolean dispatchKeyEvent(KeyEvent event) {
        int key = event.getKeyCode();
        int device = event.getDeviceId();
        boolean down = event.getAction() == KeyEvent.ACTION_DOWN;
        int held = shoulders.get(device);
        if (key == KeyEvent.KEYCODE_BUTTON_L1 || key == KeyEvent.KEYCODE_BUTTON_R1) {
            int shoulder = key == KeyEvent.KEYCODE_BUTTON_L1 ? LEFT_SHOULDER : RIGHT_SHOULDER;
            shoulders.put(device, down ? held | shoulder : held & ~shoulder);
        }
        if (key == KeyEvent.KEYCODE_BUTTON_START) {
            if (device == interceptedStartDevice) {
                if (!down) {
                    interceptedStartDevice = Integer.MIN_VALUE;
                }
                return true;
            }
            if (down && event.getRepeatCount() == 0 && held == (LEFT_SHOULDER | RIGHT_SHOULDER)) {
                releaseShoulder(event, KeyEvent.KEYCODE_BUTTON_L1);
                releaseShoulder(event, KeyEvent.KEYCODE_BUTTON_R1);
                interceptedStartDevice = device;
                confirmReturn();
                return true;
            }
        }
        return super.dispatchKeyEvent(event);
    }

    private void releaseShoulder(KeyEvent source, int key) {
        long now = SystemClock.uptimeMillis();
        super.dispatchKeyEvent(new KeyEvent(now, now, KeyEvent.ACTION_UP, key, 0,
                source.getMetaState(), source.getDeviceId(), 0, 0, source.getSource()));
    }

    private void confirmReturn() {
        if (isFinishing() || isDestroyed() || (returnDialog != null && returnDialog.isShowing())) {
            return;
        }
        returnDialog = new TrxChoiceDialog(this, "Return to Game Selector?",
                "Progress since your last save will be lost.", "Stay", "Return", this::finish);
        returnDialog.show();
    }

    @Override
    public void onWindowFocusChanged(boolean hasFocus) {
        super.onWindowFocusChanged(hasFocus);
        if (hasFocus && gameRefreshRate > 0) {
            TrxDisplay.apply(this, gameRefreshRate);
        }
        if (!hasFocus) {
            shoulders.clear();
            interceptedStartDevice = Integer.MIN_VALUE;
        }
    }

    @Override
    protected void onDestroy() {
        if (returnDialog != null) {
            returnDialog.dismiss();
        }
        super.onDestroy();
        if (isFinishing()) {
            // SDL and the engine have process-wide state. The selector stays in its own process.
            Process.killProcess(Process.myPid());
        }
    }
}
