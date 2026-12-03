package dev.lostartefacts.trx;

import android.content.Context;
import android.media.AudioAttributes;
import android.media.AudioFocusRequest;
import android.media.AudioManager;
import android.media.MediaPlayer;
import android.os.Build;
import android.util.Log;

import java.io.File;
import java.io.IOException;

final class LauncherMusic {
    private static final float VOLUME = 0.45f;
    private final AudioManager audio;
    private final AudioManager.OnAudioFocusChangeListener listener = this::onAudioFocusChange;
    private final AudioAttributes attributes = new AudioAttributes.Builder()
            .setUsage(AudioAttributes.USAGE_GAME)
            .setContentType(AudioAttributes.CONTENT_TYPE_MUSIC)
            .build();
    private MediaPlayer player;
    private AudioFocusRequest focusRequest;
    private boolean focused;
    private boolean prepared;
    private boolean pausedForFocus;

    LauncherMusic(Context context) {
        audio = context.getSystemService(AudioManager.class);
    }

    void start(File storage) {
        if (player != null || audio == null) {
            return;
        }
        File track = findTitleTrack(storage);
        if (track == null || !requestFocus()) {
            return;
        }
        focused = true;
        try {
            player = new MediaPlayer();
            player.setAudioAttributes(attributes);
            player.setDataSource(track.getAbsolutePath());
            player.setLooping(true);
            player.setVolume(VOLUME, VOLUME);
            player.setOnPreparedListener(ready -> {
                if (player == ready) {
                    prepared = true;
                    if (!pausedForFocus) {
                        ready.start();
                    }
                }
            });
            player.setOnErrorListener((failed, reason, extra) -> {
                if (player == failed) {
                    Log.w("TRX", "Selector music playback failed: " + reason + "/" + extra);
                    stop();
                }
                return true;
            });
            player.prepareAsync();
        } catch (IOException | IllegalArgumentException | IllegalStateException exception) {
            Log.w("TRX", "The TR1 title music could not be opened", exception);
            stop();
        }
    }

    private boolean requestFocus() {
        int result;
        if (Build.VERSION.SDK_INT >= 26) {
            focusRequest = new AudioFocusRequest.Builder(AudioManager.AUDIOFOCUS_GAIN)
                    .setAudioAttributes(attributes)
                    .setOnAudioFocusChangeListener(listener)
                    .build();
            result = audio.requestAudioFocus(focusRequest);
        } else {
            result = audio.requestAudioFocus(listener, AudioManager.STREAM_MUSIC,
                    AudioManager.AUDIOFOCUS_GAIN);
        }
        return result == AudioManager.AUDIOFOCUS_REQUEST_GRANTED;
    }

    private void onAudioFocusChange(int change) {
        if (player == null) {
            return;
        }
        switch (change) {
            case AudioManager.AUDIOFOCUS_LOSS:
                stop();
                break;
            case AudioManager.AUDIOFOCUS_LOSS_TRANSIENT:
                pausedForFocus = true;
                if (prepared) {
                    player.pause();
                }
                break;
            case AudioManager.AUDIOFOCUS_LOSS_TRANSIENT_CAN_DUCK:
                player.setVolume(0.12f, 0.12f);
                break;
            case AudioManager.AUDIOFOCUS_GAIN:
                player.setVolume(VOLUME, VOLUME);
                if (pausedForFocus && prepared) {
                    player.start();
                }
                pausedForFocus = false;
                break;
            default:
                break;
        }
    }

    void stop() {
        if (player != null) {
            player.release();
            player = null;
        }
        if (focused) {
            if (Build.VERSION.SDK_INT >= 26) {
                audio.abandonAudioFocusRequest(focusRequest);
            } else {
                audio.abandonAudioFocus(listener);
            }
            focused = false;
        }
        prepared = false;
        pausedForFocus = false;
    }

    private static File findTitleTrack(File storage) {
        File tr1 = TrxGame.TR1.directory(storage);
        File[] folders = {new File(tr1, "music"), new File(tr1, "audio"), new File(storage, "audio")};
        String[] names = {"track02.ogg", "track_02.ogg", "track2.ogg", "track02.flac", "track02.mp3"};
        for (File folder : folders) {
            for (String name : names) {
                File track = TrxGame.findFile(folder, name);
                if (track != null) {
                    return track;
                }
            }
        }
        return null;
    }
}
