"""One asyncio loop on a worker thread for every network-facing backend call.

The GTK main loop must never wait on the network. Callers submit a coroutine and get the result back
through the event-bus dispatcher (``GLib.idle_add`` in the app), i.e. on the main thread. ``stop()`` is
called on shutdown: the thread is a daemon and is joined, so nothing keeps running after the window closes."""
from __future__ import annotations

import asyncio
import logging
import threading
from collections.abc import Callable, Coroutine
from concurrent.futures import Future
from typing import Any, TypeVar

from .events import Dispatcher

log = logging.getLogger(__name__)
T = TypeVar("T")


class AsyncRunner:
    def __init__(self, dispatcher: Dispatcher | None = None) -> None:
        self._dispatcher = dispatcher or (lambda fn: fn())
        self._loop = asyncio.new_event_loop()
        self._thread = threading.Thread(target=self._run, name="linux-waves-async", daemon=True)
        self._started = False

    def _run(self) -> None:
        asyncio.set_event_loop(self._loop)
        self._loop.run_forever()
        pending = asyncio.all_tasks(self._loop)
        for task in pending:
            task.cancel()
        if pending:
            self._loop.run_until_complete(asyncio.gather(*pending, return_exceptions=True))
        self._loop.close()

    def start(self) -> None:
        if not self._started:
            self._thread.start()
            self._started = True

    @property
    def running(self) -> bool:
        return self._thread.is_alive()

    def submit(self, coro: Coroutine[Any, Any, T], on_done: Callable[[T], None] | None = None,
               on_error: Callable[[BaseException], None] | None = None) -> Future[T]:
        self.start()
        fut = asyncio.run_coroutine_threadsafe(coro, self._loop)

        def done(f: Future[T]) -> None:
            if f.cancelled():
                return
            exc = f.exception()
            if exc is not None:
                if on_error:
                    self._dispatcher(lambda: on_error(exc))
                else:
                    log.error("Background task failed: %r", exc)
            elif on_done:
                result = f.result()
                self._dispatcher(lambda: on_done(result))

        fut.add_done_callback(done)
        return fut

    def stop(self, timeout: float = 2.0) -> None:
        if self._started and self._thread.is_alive():
            self._loop.call_soon_threadsafe(self._loop.stop)
            self._thread.join(timeout)
