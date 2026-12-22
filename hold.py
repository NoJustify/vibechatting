"""Диктування, поки тримають клавішу: спільне для служб клавіш Linux, Windows і macOS."""
import subprocess
import threading


class HoldToTalk:
    """Один процес диктування за раз.

    Перший рядок у його stdin означає «клавішу відпущено», "again" — «на тебе чекає наступне диктування».
    """

    def __init__(self, command):
        self.command, self.child = command, None
        self.held = self.recording = self.queued = False
        self.lock = threading.Lock()

    def press(self):
        with self.lock:
            self.held = True
            if self.child is None or self.child.poll() is not None:
                self._start()
            elif not self.recording and not self.queued:
                # Попереднє ще розпізнається чи вставляється: почнемо, щойно воно закінчить.
                self.queued = True
                self._send(b"again\n")
                threading.Thread(target=self._start_after, args=(self.child,), daemon=True).start()

    def release(self):
        with self.lock:
            self.held = False
            if self.recording:
                self.recording = False
                self._send(b"release\n")

    def _start(self):
        if self.child:
            try:
                self.child.stdin.close()
            except OSError:
                pass
        self.child = subprocess.Popen(self.command, stdin=subprocess.PIPE)
        self.recording = True

    def _start_after(self, previous):
        previous.wait()
        with self.lock:
            self.queued = False
            if self.held and self.child is previous:
                self._start()

    def _send(self, line):
        try:
            self.child.stdin.write(line)
            self.child.stdin.flush()
        except OSError:
            pass  # процес уже завершився
