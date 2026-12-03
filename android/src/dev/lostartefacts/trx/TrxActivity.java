package dev.lostartefacts.trx;

import android.content.BroadcastReceiver;
import android.content.Context;
import android.content.Intent;
import android.content.IntentFilter;
import android.os.Build;
import android.system.ErrnoException;
import android.system.Os;
import android.util.Log;

import org.libsdl.app.SDLActivity;

import java.io.File;
import java.io.IOException;

public final class TrxActivity extends SDLActivity {
    private static final String TAG = "TRX";

    @Override
    public void loadLibraries() {
        super.loadLibraries();
        File root = getExternalFilesDir(null);
        if (root == null) {
            root = getFilesDir();
        }
        try {
            TrxAssets.install(getAssets(), root);
            Os.setenv("TRX_DIR", root.getAbsolutePath(), true);
            Log.i(TAG, "Game directory: " + root.getAbsolutePath());
        } catch (IOException | ErrnoException exception) {
            Log.e(TAG, "Preparing game directory " + root, exception);
            throw new IllegalStateException("Could not prepare the TRX game directory: " + root,
                    exception);
        }
        if (!hasCaves(root)) {
            File levels = new File(root, "games/tr1/levels");
            levels.mkdirs();
            String message = "Copy the .PHD files from your original Tomb Raider I DATA folder to "
                    + levels.getAbsolutePath() + " and reopen TRX.";
            Log.w(TAG, message);
            throw new IllegalStateException(message);
        }
    }

    @Override
    protected String[] getArguments() {
        return new String[] {"--mod", "tr1", "--level", "1"};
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

    private static boolean hasCaves(File root) {
        File[] locations = {new File(root, "games/tr1/levels"), new File(root, "data"), root};
        for (File location : locations) {
            File[] matching = location.listFiles((directory, name) ->
                    name.equalsIgnoreCase("level1.phd"));
            if (matching != null && matching.length > 0 && matching[0].isFile()) {
                return true;
            }
        }
        return false;
    }
}
