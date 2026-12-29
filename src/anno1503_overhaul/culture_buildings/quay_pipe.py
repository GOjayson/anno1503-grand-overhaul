"""One-way quickload replies for a single verified water-copy process."""

import re


_OUTBOUND = 0x00000002
_REJECT_REMOTE_CLIENTS = 0x00000008
_UNCHANGED = b"00000000"


def validate_profile(profile: str) -> None:
    if not re.fullmatch(r"[A-Za-z0-9_ -]{1,31}", profile) or profile != profile.strip():
        raise ValueError("Choose a local player name of 1–31 letters, digits, spaces, _ or -.")


def serve(process, profile: str, respond, progress) -> None:
    """Serve the launcher's Popen child until it exits. Never read client data."""
    validate_profile(profile)
    if process.poll() is not None:
        return

    import _winapi as win
    import ctypes
    from ctypes import wintypes as wt

    kernel = ctypes.WinDLL("kernel32", use_last_error=True)
    client_pid = kernel.GetNamedPipeClientProcessId
    client_pid.argtypes = [wt.HANDLE, ctypes.POINTER(wt.DWORD)]
    client_pid.restype = wt.BOOL
    flush = kernel.FlushFileBuffers
    disconnect = kernel.DisconnectNamedPipe
    for function in (flush, disconnect):
        function.argtypes = [wt.HANDLE]
        function.restype = wt.BOOL

    def finish(operation):
        # A blocking accept would keep the launcher alive after the game quits.
        # The Popen handle stays tied to the original process even after exit.
        completed = False
        try:
            ready = win.WaitForMultipleObjects(
                [int(process._handle), operation.event], False, win.INFINITE)
            completed = ready == win.WAIT_OBJECT_0 + 1
        finally:
            if not completed:
                operation.cancel()
            count, error = operation.GetOverlappedResult(True)
        if completed and error:
            raise ctypes.WinError(error)
        return count if completed else None

    name = rf"\\.\pipe\GO_Quay_{process.pid:08X}_{profile}"
    # One non-inheritable byte pipe. Keep the same instance between connections
    # so another server cannot claim the name while this launcher is running.
    pipe = win.CreateNamedPipe(
        name, _OUTBOUND | win.FILE_FLAG_FIRST_PIPE_INSTANCE | win.FILE_FLAG_OVERLAPPED,
        _REJECT_REMOTE_CLIENTS, 1, 8, 0, 0, win.NULL)
    try:
        progress("Venetian foundation quickload is ready.")
        while process.poll() is None:
            try:
                if finish(win.ConnectNamedPipe(pipe, overlapped=True)) is None:
                    return
                pid = wt.DWORD()
                if (not client_pid(pipe, ctypes.byref(pid)) or pid.value != process.pid
                        or process.poll() is not None):
                    continue
                try:
                    reply = respond()
                    if not isinstance(reply, bytes) or len(reply) != 8:
                        raise ValueError("Invalid quay reply")
                except Exception:
                    reply = _UNCHANGED
                    progress("Foundation check failed. Keeping the original quicksave.")
                if process.poll() is not None:
                    return
                write, _ = win.WriteFile(pipe, reply, overlapped=True)
                if finish(write) == 8:
                    # Disconnect discards unread bytes. Only the verified child
                    # can reach this point, and it closes its reader on exit.
                    flush(pipe)
            except OSError as exc:
                if exc.winerror not in (win.ERROR_NO_DATA, win.ERROR_BROKEN_PIPE):
                    raise
            finally:
                disconnect(pipe)
    finally:
        win.CloseHandle(pipe)
