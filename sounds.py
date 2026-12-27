import pygame
import math
import struct
import io

pygame.mixer.init(frequency=22050, size=-16, channels=1, buffer=512)

def make_tone(freq_start, freq_end, duration, volume=0.45):
    sample_rate = 22050
    n_samples = int(sample_rate * duration)
    buf = io.BytesIO()
    buf.write(b'RIFF' + struct.pack('<I', 36 + n_samples * 2) + b'WAVEfmt ')
    buf.write(struct.pack('<IHHIIHH', 16, 1, 1, sample_rate, sample_rate * 2, 2, 16))
    buf.write(b'data' + struct.pack('<I', n_samples * 2))
    for i in range(n_samples):
        t = i / sample_rate
        env = math.exp(-t * 18)
        freq = freq_start + (freq_end - freq_start) * (i / n_samples)
        val = int(32767 * volume * env * math.sin(2 * math.pi * freq * t))
        buf.write(struct.pack('<h', max(-32768, min(32767, val))))
    buf.seek(0)
    return pygame.mixer.Sound(buf)

SND_MOVE = make_tone(240, 110, 0.09, 0.5)
SND_CAPTURE = make_tone(420, 90, 0.14, 0.65)
SND_CHECK = make_tone(660, 520, 0.25, 0.55)
