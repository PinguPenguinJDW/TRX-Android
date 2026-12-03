package dev.lostartefacts.trx;

import android.os.Build;
import android.util.Log;
import android.view.Display;
import android.view.Surface;
import android.view.Window;
import android.view.WindowManager;

import org.libsdl.app.SDLActivity;

final class TrxDisplay {
    private TrxDisplay() {}

    static void apply(TrxActivity activity, int fps) {
        Window window = activity.getWindow();
        Display display = activity.getWindowManager().getDefaultDisplay();
        Display.Mode current = display.getMode();
        Display.Mode best = current;
        double bestScore = Double.MAX_VALUE;
        for (Display.Mode mode : display.getSupportedModes()) {
            if (mode.getPhysicalWidth() != current.getPhysicalWidth()
                    || mode.getPhysicalHeight() != current.getPhysicalHeight()) {
                continue;
            }
            // Prefer integer cadences (30 on 60, for example), then the
            // closest rate. Other devices may expose only a 60 Hz mode.
            double rate = mode.getRefreshRate();
            long divisor = Math.max(1, Math.round(rate / fps));
            double error = Math.abs(rate / divisor - fps);
            double score = error < 0.5 ? divisor - 1 : 1000 + Math.abs(rate - fps);
            if (score < bestScore) {
                bestScore = score;
                best = mode;
            }
        }
        WindowManager.LayoutParams attrs = window.getAttributes();
        if (attrs.preferredDisplayModeId != best.getModeId()) {
            attrs.preferredDisplayModeId = best.getModeId();
            window.setAttributes(attrs);
        }
        Surface surface = SDLActivity.getNativeSurface();
        if (Build.VERSION.SDK_INT >= 30 && surface != null && surface.isValid()) {
            surface.setFrameRate(fps, Surface.FRAME_RATE_COMPATIBILITY_DEFAULT);
        }
        Log.i("TRX", "Frame target " + fps + " FPS, requested display mode "
                + best.getRefreshRate() + " Hz");
    }
}
