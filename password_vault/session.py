"""Desktop clipboard, inactivity tracking and serialized vault workers."""

import hashlib
import hmac
import time
import uuid

from PySide6.QtCore import QMimeData, QObject, QRunnable, QThreadPool, QTimer, Signal, Slot
from PySide6.QtGui import QClipboard

from .vault import VaultError, VaultService


class SessionClock:
    def __init__(self, timeout=300, wall=time.time, monotonic=time.monotonic):
        self.timeout = timeout
        self._wall = wall
        self._monotonic = monotonic
        self.reset()

    def reset(self):
        self._last_wall = self._wall()
        self._last_monotonic = self._monotonic()

    def expired(self):
        wall_delta = self._wall() - self._last_wall
        mono_delta = self._monotonic() - self._last_monotonic
        # Fail closed on a backwards wall clock jump, and count sleep time.
        return wall_delta < 0 or max(wall_delta, mono_delta) >= self.timeout

    def touch(self):
        if self.expired():
            return False
        self.reset()
        return True


class ClipboardGuard(QObject):
    MIME = "application/x-personal-password-vault-copy"

    def __init__(self, clipboard: QClipboard, timeout_ms=20000, parent=None):
        super().__init__(parent)
        self._clipboard = clipboard
        self._token = None
        self._hash = None
        self._timeout_ms = timeout_ms
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self.clear)

    def copy(self, text: str):
        self._token = uuid.uuid4().hex.encode("ascii")
        self._hash = hashlib.sha256(text.encode("utf-8")).digest()
        data = QMimeData()
        data.setText(text)
        data.setData(self.MIME, self._token)
        # Never use Selection (the Linux primary selection).
        self._clipboard.setMimeData(data, QClipboard.Mode.Clipboard)
        self._timer.start(self._timeout_ms)

    def clear(self):
        self._timer.stop()
        current = self._clipboard.mimeData(QClipboard.Mode.Clipboard)
        if (
            self._token is not None
            and current is not None
            and bytes(current.data(self.MIME)) == self._token
            and hmac.compare_digest(
                hashlib.sha256(current.text().encode("utf-8")).digest(), self._hash
            )
        ):
            self._clipboard.clear(QClipboard.Mode.Clipboard)
        self._token = None
        self._hash = None


class _WorkerSignals(QObject):
    finished = Signal(int, int, str, bool, object)


class _Worker(QRunnable):
    def __init__(self, job_id, generation, operation, call):
        super().__init__()
        self.signals = _WorkerSignals()
        self.job_id = job_id
        self.generation = generation
        self.operation = operation
        self.call = call

    def run(self):
        try:
            value = self.call()
            success = True
        except VaultError as error:
            value = str(error)
            success = False
        except Exception:
            # Never print or display third-party exceptions: they can contain secrets.
            value = "Operation failed. Check the vault file, free space and permissions."
            success = False
        finally:
            self.call = None
        self.signals.finished.emit(self.job_id, self.generation, self.operation, success, value)


class VaultController(QObject):
    result = Signal(str, object)
    error = Signal(str)
    state_changed = Signal(bool)
    busy_changed = Signal(bool)

    OPERATIONS = frozenset(
        {
            "create",
            "unlock",
            "list_logins",
            "get",
            "add",
            "update",
            "delete",
            "change_master_password",
            "backup",
            "restore",
        }
    )

    def __init__(self, service=None, parent=None):
        super().__init__(parent)
        self._service = service or VaultService()
        self._pool = QThreadPool(self)
        self._pool.setMaxThreadCount(1)
        self._generation = 0
        self._next_id = 0
        self._jobs = {}
        self._closing = False
        self.is_unlocked = False

    @property
    def busy(self):
        return bool(self._jobs)

    def _enqueue(self, operation, call):
        self._next_id += 1
        job = _Worker(self._next_id, self._generation, operation, call)
        self._jobs[self._next_id] = job
        job.signals.finished.connect(self._finished)
        self.busy_changed.emit(True)
        self._pool.start(job)

    def request(self, operation, *args):
        if self._closing or self.busy:
            return False
        if operation not in self.OPERATIONS:
            raise ValueError("Unsupported vault operation")
        if not self.is_unlocked and operation not in {"create", "unlock", "restore"}:
            return False
        call = getattr(self._service, operation)
        self._enqueue(operation, lambda: call(*args))
        return True

    def lock(self):
        self._generation += 1
        self.is_unlocked = False
        self.state_changed.emit(False)
        # Queue behind an active save; never race a write or terminate its thread.
        self._enqueue("lock", self._service.lock)

    @Slot(int, int, str, bool, object)
    def _finished(self, job_id, generation, operation, success, value):
        self._jobs.pop(job_id, None)
        self.busy_changed.emit(self.busy)
        if self._closing or generation != self._generation or operation == "lock":
            return
        if success:
            if operation in {"create", "unlock"}:
                self.is_unlocked = True
                self.state_changed.emit(True)
            self.result.emit(operation, value)
        else:
            if self._service.path is None:
                self.is_unlocked = False
                self.state_changed.emit(False)
            self.error.emit(value)

    def shutdown(self):
        self._closing = True
        self.lock()
        self._pool.waitForDone()
        self._jobs.clear()
