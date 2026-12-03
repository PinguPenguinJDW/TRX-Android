package dev.lostartefacts.trx;

import android.app.Activity;
import android.app.Dialog;
import android.graphics.Color;
import android.graphics.drawable.ColorDrawable;
import android.view.InputDevice;
import android.view.KeyEvent;
import android.view.MotionEvent;
import android.view.ViewGroup;
import android.view.Window;
import android.view.WindowManager;
import android.widget.LinearLayout;

final class TrxChoiceDialog extends Dialog {
    private final TrxMenuStyle.Label[] buttons = new TrxMenuStyle.Label[2];
    private int selected;

    TrxChoiceDialog(Activity activity, String title, String detail, String cancel, String confirm,
            Runnable accepted) {
        super(activity);
        requestWindowFeature(Window.FEATURE_NO_TITLE);
        TrxMenuStyle style = new TrxMenuStyle(activity);
        TrxMenuStyle.Panel panel = style.new Panel();
        panel.setOrientation(LinearLayout.VERTICAL);
        panel.setPadding(style.dp(30), style.dp(18), style.dp(30), style.dp(18));
        panel.addView(style.label(title, 25), params(style.dp(46)));
        panel.addView(style.label(detail, 15), params(style.dp(34)));

        LinearLayout choices = new LinearLayout(activity);
        choices.setPadding(0, style.dp(12), 0, 0);
        for (int i = 0; i < buttons.length; i++) {
            int choice = i;
            TrxMenuStyle.Label button = style.new Label(i == 0 ? cancel : confirm, 17);
            button.choice = true;
            button.setOnClickListener(view -> {
                dismiss();
                if (choice == 1) {
                    accepted.run();
                }
            });
            buttons[i] = button;
            choices.addView(button, new LinearLayout.LayoutParams(0, style.dp(48), 1));
        }
        panel.addView(choices, params(ViewGroup.LayoutParams.WRAP_CONTENT));
        panel.addView(style.label("\020 Confirm     \021 Back", 12), params(style.dp(28)));
        setContentView(panel);
        setCanceledOnTouchOutside(false);
        Window window = getWindow();
        window.setBackgroundDrawable(new ColorDrawable(Color.TRANSPARENT));
        window.addFlags(WindowManager.LayoutParams.FLAG_DIM_BEHIND);
        window.setDimAmount(0.65f);
        setOnShowListener(dialog -> {
            int width = activity.getResources().getDisplayMetrics().widthPixels - style.dp(48);
            window.setLayout(Math.min(style.dp(580), width), ViewGroup.LayoutParams.WRAP_CONTENT);
            window.getDecorView().setSystemUiVisibility(activity.getWindow().getDecorView()
                    .getSystemUiVisibility());
            select(0);
        });
    }

    @Override
    public boolean dispatchKeyEvent(KeyEvent event) {
        int key = event.getKeyCode();
        if (key == KeyEvent.KEYCODE_VOLUME_UP || key == KeyEvent.KEYCODE_VOLUME_DOWN) {
            return super.dispatchKeyEvent(event);
        }
        if (event.getAction() == KeyEvent.ACTION_DOWN && event.getRepeatCount() == 0) {
            if (key == KeyEvent.KEYCODE_DPAD_LEFT || key == KeyEvent.KEYCODE_DPAD_UP) {
                select(0);
            } else if (key == KeyEvent.KEYCODE_DPAD_RIGHT || key == KeyEvent.KEYCODE_DPAD_DOWN) {
                select(1);
            } else if (isConfirm(key)) {
                buttons[selected].performClick();
            } else if (isCancel(key)) {
                cancel();
            }
        }
        return true;
    }

    @Override
    public boolean onGenericMotionEvent(MotionEvent event) {
        if (event.isFromSource(InputDevice.SOURCE_JOYSTICK)) {
            float direction = event.getAxisValue(MotionEvent.AXIS_HAT_X);
            if (Math.abs(direction) < 0.5f) {
                direction = event.getAxisValue(MotionEvent.AXIS_X);
            }
            if (Math.abs(direction) >= 0.5f) {
                select(direction > 0 ? 1 : 0);
            }
            return true;
        }
        return super.onGenericMotionEvent(event);
    }

    static boolean isConfirm(int key) {
        return key == KeyEvent.KEYCODE_BUTTON_A || key == KeyEvent.KEYCODE_ENTER
                || key == KeyEvent.KEYCODE_DPAD_CENTER;
    }

    static boolean isCancel(int key) {
        return key == KeyEvent.KEYCODE_BUTTON_B || key == KeyEvent.KEYCODE_BACK
                || key == KeyEvent.KEYCODE_ESCAPE;
    }

    private void select(int choice) {
        selected = choice;
        for (int i = 0; i < buttons.length; i++) {
            buttons[i].setSelected(i == selected);
        }
        buttons[selected].requestFocus();
    }

    private static LinearLayout.LayoutParams params(int height) {
        return new LinearLayout.LayoutParams(ViewGroup.LayoutParams.MATCH_PARENT, height);
    }
}
