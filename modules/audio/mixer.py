"""Mixes decoded voice from several speakers into one 48 kHz stream, one 20 ms frame per tick.

Each speaker gets a short queue (a tiny jitter buffer). A tick takes one frame from every speaker that has
audio, adds them with clipping and returns the result; with one speaker the frame passes through untouched.
No timer here: the caller ticks every 20 ms, which keeps this testable without a clock."""
from __future__ import annotations

from array import array
from collections import deque

PREBUFFER = 2            # frames a new speaker collects before playing (40 ms against network jitter)
MAX_QUEUE = 12           # frames; older audio is dropped so a burst never builds up delay


class VoiceMixer:
    def __init__(self, frame_bytes: int, *, prebuffer: int = PREBUFFER, max_queue: int = MAX_QUEUE) -> None:
        """FRN sends 200 ms packets: it needs a deeper prebuffer and queue than Mumble's 20 ms frames."""
        self.frame_bytes = frame_bytes
        self.prebuffer = prebuffer
        self.max_queue = max_queue
        self._queues: dict[int, deque[bytes]] = {}
        self._playing: set[int] = set()
        self.dropped = 0

    def push(self, speaker: int, pcm: bytes) -> None:
        n = self.frame_bytes
        q = self._queues.setdefault(speaker, deque())
        for i in range(0, len(pcm) - n + 1, n):       # a 40/60 ms Opus packet decodes into 2/3 frames
            q.append(pcm[i:i + n])
        while len(q) > self.max_queue:
            q.popleft()
            self.dropped += 1

    def end(self, speaker: int) -> None:
        """Speaker released PTT: play what is queued, even below the prebuffer."""
        if speaker in self._queues:
            self._playing.add(speaker)

    def remove(self, speaker: int) -> None:
        self._queues.pop(speaker, None)
        self._playing.discard(speaker)

    def clear(self) -> None:
        self._queues.clear()
        self._playing.clear()

    def active(self) -> set[int]:
        return {s for s, q in self._queues.items() if q}

    def tick(self) -> bytes | None:
        frames = []
        for speaker, q in list(self._queues.items()):
            if speaker not in self._playing:
                if len(q) < self.prebuffer:
                    continue
                self._playing.add(speaker)
            if q:
                frames.append(q.popleft())
            else:
                self._playing.discard(speaker)          # underrun: prebuffer again
                del self._queues[speaker]
        if not frames:
            return None
        if len(frames) == 1:
            return frames[0]
        acc = array("i", bytes(len(frames[0]) * 2))
        for f in frames:
            a = array("h", f)
            for i, v in enumerate(a):
                acc[i] += v
        return array("h", (32767 if v > 32767 else -32768 if v < -32768 else v for v in acc)).tobytes()
