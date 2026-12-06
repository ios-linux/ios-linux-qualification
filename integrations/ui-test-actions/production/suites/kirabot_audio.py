"""Measure the fixture tone in a decoded sample window or an x86Sim output stream."""

import math
import socket
import struct
from time import monotonic


def matches_tone(samples, rate):
    def amplitude(hz):
        step = math.tau * hz / rate
        real = sum(x * math.cos(i * step) for i, x in enumerate(samples))
        imag = sum(x * math.sin(i * step) for i, x in enumerate(samples))
        return 2 * math.hypot(real, imag) / len(samples)

    return amplitude(733) > max(0.03, 8 * amplitude(487))


def capture_playback(tap_path, play, *, timeout=12):
    # Subscribe before clicking Play. The tap publishes output only, as float32 frames.
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as tap:
        tap.settimeout(3)
        tap.connect(str(tap_path))
        play()
        deadline = monotonic() + timeout
        streams = {}
        audio_frames = 0
        pcm_bytes = 0

        def read_exact(size):
            data = bytearray()
            while len(data) < size:
                remaining = deadline - monotonic()
                if remaining <= 0:
                    raise AssertionError(
                        f"Timed out reading playback (streams={len(streams)}, audio_frames={audio_frames}, pcm_bytes={pcm_bytes})"
                    )
                tap.settimeout(remaining)
                try:
                    chunk = tap.recv(size - len(data))
                except TimeoutError:
                    raise AssertionError(
                        f"Timed out reading playback (streams={len(streams)}, audio_frames={audio_frames}, pcm_bytes={pcm_bytes})"
                    ) from None
                if not chunk:
                    raise AssertionError("Playback tap closed")
                data.extend(chunk)
            return data

        while monotonic() < deadline:
            op, stream_id, size = struct.unpack("<BII", read_exact(9))
            if size > 65536:
                raise AssertionError("Unexpected playback tap frame size")
            data = read_exact(size)
            if op == 1:
                rate, channels = struct.unpack("<II", data)
                if rate in (44100, 48000) and channels in (1, 2):
                    streams[stream_id] = (rate, channels, [])
            elif op == 3:
                streams.pop(stream_id, None)
            elif op == 2 and stream_id in streams:
                audio_frames += 1
                pcm_bytes += len(data)
                rate, channels, samples = streams[stream_id]
                samples.extend(x[0] for x in struct.iter_unpack("<" + "f" * channels, data))
                window = rate // 4
                while len(samples) >= window:
                    if matches_tone(samples[:window], rate):
                        return True
                    del samples[:window]
    raise AssertionError("Recorded message playback did not reproduce the injected tone")
