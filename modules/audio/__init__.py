"""Audio through GStreamer (PipeWire on Ubuntu): playback of received audio and a read-only microphone meter.

Nothing here changes system audio settings: playback uses the app's own stream volume, the microphone is
only measured (never recorded, stored or sent) and only while the user has switched the monitor on."""
