package dev.lostartefacts.trx;

import android.content.Context;
import android.graphics.Bitmap;
import android.graphics.BitmapFactory;
import android.graphics.Canvas;
import android.graphics.Color;
import android.graphics.LinearGradient;
import android.graphics.Paint;
import android.graphics.Path;
import android.graphics.RadialGradient;
import android.graphics.Rect;
import android.graphics.RectF;
import android.graphics.Shader;
import android.graphics.Typeface;
import android.os.Build;
import android.util.Log;
import android.widget.Button;
import android.widget.LinearLayout;

import org.json.JSONArray;
import org.json.JSONException;
import org.json.JSONObject;

import java.io.ByteArrayOutputStream;
import java.io.File;
import java.io.FileInputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;

final class TrxMenuStyle {
    private static final int GOLD = 0xffd7b175;
    private final Context context;
    private final Bitmap font;
    private final Glyph[] glyphs;

    TrxMenuStyle(Context context) {
        this.context = context;
        File launcher = new File(TrxGame.storage(context), "launcher");
        Bitmap bitmap = BitmapFactory.decodeFile(new File(launcher, "classic-font.png").getPath());
        Glyph[] metrics = null;
        if (bitmap != null) {
            try {
                metrics = loadGlyphs(new File(launcher, "classic-font.json"));
            } catch (IOException | JSONException exception) {
                Log.w("TRX", "The imported menu font could not be read", exception);
            }
        }
        font = bitmap;
        glyphs = metrics;
    }

    private static Glyph[] loadGlyphs(File file) throws IOException, JSONException {
        JSONObject data;
        try (FileInputStream input = new FileInputStream(file);
                ByteArrayOutputStream output = new ByteArrayOutputStream()) {
            byte[] buffer = new byte[4096];
            int count;
            while ((count = input.read(buffer)) != -1) {
                output.write(buffer, 0, count);
            }
            data = new JSONObject(new String(output.toByteArray(), StandardCharsets.UTF_8));
        }
        JSONArray widths = data.getJSONArray("widths");
        JSONArray mapping = data.getJSONArray("map");
        JSONArray metrics = data.getJSONArray("metrics");
        Glyph[] result = new Glyph[95];
        for (int i = 0; i < result.length; i++) {
            int index = mapping.getInt(i);
            JSONArray bounds = metrics.getJSONArray(index);
            int left = index % 16 * 32;
            int top = index / 16 * 32;
            Rect source = new Rect(left, top, left + bounds.getInt(0), top + bounds.getInt(1));
            result[i] = new Glyph(source, bounds.getInt(2), bounds.getInt(3), widths.getInt(index) + 1);
        }
        return result;
    }

    int dp(float value) {
        return Math.round(value * context.getResources().getDisplayMetrics().density);
    }

    Label label(String value, float size) {
        Label label = new Label(value, size);
        label.setFocusable(false);
        label.setClickable(false);
        return label;
    }

    final class Panel extends LinearLayout {
        private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
        private Shader background;

        Panel() {
            super(context);
            setWillNotDraw(false);
        }

        @Override
        protected void onSizeChanged(int width, int height, int oldWidth, int oldHeight) {
            super.onSizeChanged(width, height, oldWidth, oldHeight);
            if (width > 0) {
                background = new RadialGradient(width * 0.55f, height * 0.40f, width * 0.75f,
                        0xff192232, 0xff090b10, Shader.TileMode.CLAMP);
            }
        }

        @Override
        protected void onDraw(Canvas canvas) {
            float left = dp(12);
            float top = dp(8);
            float right = getWidth() - left;
            float bottom = getHeight() - top;
            paint.setColor(Color.WHITE);
            paint.setShader(background);
            canvas.drawRect(0, 0, getWidth(), getHeight(), paint);
            paint.setShader(null);
            paint.setStyle(Paint.Style.STROKE);
            paint.setStrokeWidth(dp(1));
            paint.setColor(0xff776645);
            canvas.drawRect(left, top, right, bottom, paint);
            paint.setColor(0xff302c24);
            float inset = dp(3);
            canvas.drawRect(left + inset, top + inset, right - inset, bottom - inset, paint);
            paint.setStyle(Paint.Style.FILL);
            paint.setColor(GOLD);
            for (float x : new float[] {left, right}) {
                for (float y : new float[] {top, bottom}) {
                    canvas.save();
                    canvas.rotate(45, x, y);
                    canvas.drawRect(x - inset, y - inset, x + inset, y + inset, paint);
                    canvas.restore();
                }
            }
        }
    }

    final class Label extends Button {
        private final Paint paint = new Paint(Paint.ANTI_ALIAS_FLAG);
        private final RectF glyphDestination = new RectF();
        private final Path arrow = new Path();
        private final float textSize;
        boolean choice;
        boolean centered = true;

        Label(String value, float size) {
            super(context);
            textSize = size;
            setText(value);
            setAllCaps(false);
            setBackgroundColor(Color.TRANSPARENT);
            setMinimumHeight(0);
            setMinimumWidth(0);
            setMinHeight(0);
            setMinWidth(0);
            setPadding(0, 0, 0, 0);
            setStateListAnimator(null);
            if (Build.VERSION.SDK_INT >= 26) {
                setDefaultFocusHighlightEnabled(false);
            }
        }

        @Override
        protected void onDraw(Canvas canvas) {
            if (choice && (isSelected() || isPressed())) {
                drawHighlight(canvas);
            }
            String value = getText().toString();
            if (glyphs == null) {
                drawSerif(canvas, value);
            } else {
                drawBitmapText(canvas, value);
            }
        }

        private void drawHighlight(Canvas canvas) {
            float width = getWidth();
            float height = getHeight();
            if (width <= 0) {
                return;
            }
            paint.setColor(Color.WHITE);
            paint.setShader(new LinearGradient(0, 0, width, 0,
                    new int[] {0x191f2659, 0xbb27335c, 0x191f2659}, null, Shader.TileMode.CLAMP));
            canvas.drawRect(dp(2), dp(4), width - dp(2), height - dp(4), paint);
            paint.setShader(null);
            paint.setColor(0xffa09273);
            paint.setStrokeWidth(dp(1));
            canvas.drawLine(dp(10), dp(4), width - dp(10), dp(4), paint);
            canvas.drawLine(dp(10), height - dp(4), width - dp(10), height - dp(4), paint);
            paint.setColor(GOLD);
            arrow.reset();
            arrow.moveTo(dp(7), height / 2 - dp(4));
            arrow.lineTo(dp(13), height / 2);
            arrow.lineTo(dp(7), height / 2 + dp(4));
            arrow.close();
            canvas.drawPath(arrow, paint);
        }

        private void drawSerif(Canvas canvas, String value) {
            value = value.replace('\020', '×').replace('\021', '○');
            paint.setAntiAlias(true);
            paint.setTypeface(Typeface.create("serif", Typeface.BOLD));
            float size = Math.min(dp(textSize), getHeight() * 0.75f);
            paint.setTextSize(size);
            float available = Math.max(1, getWidth() - dp(choice ? 30 : 8));
            float width = paint.measureText(value);
            if (width > available) {
                paint.setTextSize(size * available / width);
                width = available;
            }
            paint.setColor(GOLD);
            paint.setShadowLayer(dp(1), dp(1), dp(2), 0xff422b17);
            float x = centered ? (getWidth() - width) / 2 : dp(4);
            float baseline = (getHeight() - paint.descent() - paint.ascent()) / 2;
            canvas.drawText(value, x, baseline, paint);
            paint.clearShadowLayer();
        }

        private void drawBitmapText(Canvas canvas, String value) {
            float width = 0;
            for (int i = 0; i < value.length(); i++) {
                width += advance(value.charAt(i));
            }
            float available = Math.max(1, getWidth() - dp(choice ? 30 : 8));
            float scale = Math.min(Math.min(dp(textSize), getHeight() * 0.74f) / 16f,
                    available / Math.max(1, width));
            float x = centered ? (getWidth() - width * scale) / 2 : dp(4);
            float baseline = getHeight() / 2f + 6 * scale;
            paint.setColor(Color.WHITE);
            paint.setFilterBitmap(false);
            for (int i = 0; i < value.length(); i++) {
                char character = value.charAt(i);
                if (character >= 33 && character <= 126) {
                    Glyph glyph = glyphs[character - 32];
                    float left = x + glyph.x * scale;
                    float top = baseline + glyph.y * scale;
                    glyphDestination.set(left, top, left + glyph.source.width() * scale,
                            top + glyph.source.height() * scale);
                    canvas.drawBitmap(font, glyph.source, glyphDestination, paint);
                } else if (character == '\020' || character == '\021') {
                    drawControllerGlyph(canvas, character, x + 8 * scale, baseline - 6 * scale, scale);
                }
                x += advance(character) * scale;
            }
        }

        private int advance(char character) {
            if (character == '\020' || character == '\021') {
                return 18;
            }
            return character >= 33 && character <= 126 ? glyphs[character - 32].advance : 6;
        }

        private void drawControllerGlyph(Canvas canvas, char character, float x, float y, float scale) {
            float radius = 5.5f * scale;
            paint.setStyle(Paint.Style.STROKE);
            paint.setStrokeWidth(Math.max(dp(1), 1.5f * scale));
            if (character == '\020') {
                paint.setColor(0xff78b4ff);
                canvas.drawLine(x - radius, y - radius, x + radius, y + radius, paint);
                canvas.drawLine(x - radius, y + radius, x + radius, y - radius, paint);
            } else {
                paint.setColor(0xffff787d);
                canvas.drawCircle(x, y, radius, paint);
            }
            paint.setColor(Color.WHITE);
            paint.setStyle(Paint.Style.FILL);
        }
    }

    private static final class Glyph {
        final Rect source;
        final int x;
        final int y;
        final int advance;

        Glyph(Rect source, int x, int y, int advance) {
            this.source = source;
            this.x = x;
            this.y = y;
            this.advance = advance;
        }
    }
}
