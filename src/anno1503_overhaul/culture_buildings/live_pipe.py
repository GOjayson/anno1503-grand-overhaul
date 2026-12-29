"""Handle one bounded construction request at a time from the verified game."""

from struct import pack, unpack_from
from time import monotonic

from .quay_pipe import validate_profile
from .quay_messages import message
from .quay import CANAL, DISTRICT_TOOLS, NARROW, PLAN_SIZES, SURVEY, TRIM
from .live_trim import CROSSINGS, JOBS, TOOL_NAMES, TOOLS
from .quay_prices import price


_REJECT_REMOTE_CLIENTS = 0x00000008
_MAX_PAYLOAD = 1 << 20
_MAX_REPLY = 1 << 16
_DECLINE = b"QNO2" + bytes(4)
_SEND_MAP = b"QMAP" + bytes(4)
_REFRESH_SECONDS = 0.20
_STABLE_SECONDS = 0.80
_REASONS = {
    13: "Check ownership and clear the site.",
    21: "Keep ships and fishing boats six tiles away.",
}


def _read_exact(read, size):
    """A byte pipe may complete a read at any boundary between writes."""
    data = bytearray()
    while len(data) < size:
        part = read(size - len(data))
        if not part:
            raise EOFError
        data.extend(part)
    return bytes(data)


def _exchange(read, write, respond, progress, *, feedback=None):
    header = _read_exact(read, 32)
    modern = header[:4] in (b"QPH3", b"QPL3")
    world = _read_exact(read, 16) if modern else None
    if modern:
        header = header[:3] + b"2" + header[4:]
    size = unpack_from("<I", header, 4)[0]
    selection = unpack_from("<I", header, 24)[0]
    w, h = PLAN_SIZES.get(selection, PLAN_SIZES[SURVEY])
    area = w * h
    islands = unpack_from("<H", header, 22)[0] == 1
    declined = "Kept as a free plan." if area == 16 and not islands else "No foundation built or charged."
    reply = _DECLINE
    offer = header[:4] == b"QPH2"
    preview = offer or header[:4] == b"QPV2"
    journal = getattr(feedback, "journal", None)
    trimming = selection in TOOLS
    if isinstance(feedback, PlacementReview):
        feedback.bind(header, world)
        if trimming and preview:
            # A failed, rejected or interrupted preview disarms the click.
            feedback.trim.ready = None
    if modern and not offer:
        header = header[:28] + bytes(4)
    if preview and journal is not None and not getattr(feedback, "seabed", None):
        # Feed the actual pointer target to the removal prompt, including
        # a land rejection or cached hover. Only the raw header has origin.
        journal.hover(header)
    if (header[:4] == b"QPL2" or (preview and feedback)) and 1 <= size <= _MAX_PAYLOAD:
        if offer:
            # The last four bytes hold the island origin only during negotiation.
            # Normalise the header for the existing planner and status messages.
            identity = header
            header = b"QPV2" + header[4:28] + bytes(4)
            result = feedback.reuse(identity)
            if result is None:
                write(_SEND_MAP)
        else:
            result = None
        payload = _read_exact(read, size) if result is None else None
        try:
            if payload is not None:
                result = respond(header, payload)

            if not isinstance(result, bytes) or not 8 <= len(result) <= _MAX_REPLY:
                raise ValueError("Invalid live quay response")
            if islands and result.startswith(b"QOK2") and (
                    len(result) < 16 or not 1 <= result[12] <= 64 or result[13] > 1
                    or result[14] >= area or (result[13] and result[14]) or result[15]
                    or (result[12] > 1 and (result[13] or result[14]))):
                raise ValueError("Invalid offshore quay price fields")
            if offer and payload is not None:
                feedback.remember(identity, result)
            reply = result
            # Tile coordinates stay island-local in the geometry cache. Two
            # different islands can have identical terrain and request bytes.
            if offer and reply == _DECLINE and feedback.obstruction is not None:
                x, y = feedback.obstruction
                w, h = unpack_from("<HH", identity, 8)
                ox, oy = unpack_from("<HH", identity, 28)
                if 0 <= x < w and 0 <= y < h and ox+x < 65535 and oy+y < 65535:
                    reply = b"QNO2" + pack("<HH", ox+x, oy+y)
        except Exception:
            progress("Live quay preview failed." if preview else f"Live quay check failed. {declined}")
            if feedback:
                feedback.report(header, "unavailable")
    write(reply)
    if trimming and reply.startswith(JOBS):
        status = unpack_from("<I", _read_exact(read, 4))[0]
        a, b, c, d = reply[12:16]
        if preview and not status:
            feedback.trim.ready = ((c, d), reply)
        w, h = 1+abs(a-c), 1+abs(b-d)
        tool = TOOL_NAMES[selection]
        tiles = w*h if selection == TRIM else unpack_from("<H", reply, 16)[0]
        reason = {0: tool + ("_ready" if preview else "_done"), 13: "occupied",
                  21: "ships", 22: "coins", 23: "tools", 24: "wood",
                  25: "bricks", 26: "trim_units"}.get(status, "stale")
        if selection == TRIM:
            feedback.report(header, reason, tiles=tiles)
        else:
            lane = bool(reply[18]) if selection == CANAL else None
            offshore = tool == "draw" and bool(reply[18])
            feedback.report(header, reason, tiles=tiles, offshore=offshore, shape=(w, h, lane),
                            meta=reply[18:20])
        if not preview:
            feedback.trim.reset()
            action = "removal" if selection == TRIM else tool
            progress(f"Quay {action} ({a}, {b}) to ({c}, {d}), {tiles} tiles, status {status}.")
        return
    if reply.startswith(b"QOK2"):
        status = unpack_from("<I", _read_exact(read, 4))[0]
        tiles = area * (reply[12] if len(reply) >= 13 else 1)
        # The planner and native payer use the whole plan area. The dry
        # count describes retained land and never discounts the price.
        offshore = islands and reply[13] == 1
        dry = reply[14] if islands else 0
        if feedback:
            if not preview and not status and journal is not None and not modern:
                journal.record(header, payload, reply)
            reason = {0: "ready" if preview else "built", 13: "occupied", 21: "ships",
                      22: "coins", 23: "tools", 24: "wood", 25: "bricks"}.get(status, "stale")
            feedback.report(header, reason, tiles=tiles, offshore=offshore, dry=dry)
        if preview:
            return  # No payment or construction occurs on a hover.
        if status:
            reason = _REASONS.get(status, f"The game declined construction (check {status}).")
            if 22 <= status <= 25:
                goods = ("coins", "tools", "wood", "bricks")[status-22]
                quantity = price(tiles, offshore=offshore)[(0, 3, 2, 1)[status-22]]
                reason = f"This job requires {quantity:,} {goods}."
            progress(f"{declined} {reason}")
        else:
            label = "Offshore quay" if offshore else "Quay"
            progress(f"{label} built and paid for. {tiles-dry} new tiles. Leave placement mode to build on them.")


def serve(process, profile: str, respond, progress, *, feedback=None) -> None:
    """Bind the pipe to this Popen child. Stop waiting as soon as the child exits."""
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
        completed = False
        try:
            ready = win.WaitForMultipleObjects(
                [int(process._handle), operation.event], False, win.INFINITE)
            completed = ready == win.WAIT_OBJECT_0 + 1
        finally:
            if not completed:
                operation.cancel()
            count, error = operation.GetOverlappedResult(True)
        if not completed:
            raise EOFError
        if error:
            raise ctypes.WinError(error)
        return count

    def read(size):
        operation, _ = win.ReadFile(pipe, size, overlapped=True)
        count = finish(operation)
        return operation.getbuffer()[:count]

    def write(reply):
        if process.poll() is not None:
            raise EOFError
        sent = 0
        while sent < len(reply):
            operation, _ = win.WriteFile(pipe, reply[sent:], overlapped=True)
            count = finish(operation)
            if not count:
                raise EOFError
            sent += count
        # The four-byte completion status acknowledges a successful reply.
        # A refusal has no acknowledgement. Let the reader consume it before
        # disconnecting, since disconnect discards outstanding bytes.
        if reply != _SEND_MAP and not reply.startswith((b"QOK2", *JOBS)):
            flush(pipe)

    name = rf"\\.\pipe\GO_QuayNow_{process.pid:08X}_{profile}"
    # Have a second listener ready before replying. The game can request
    # a click immediately after writing a preview status, while the first
    # connection is still reporting it. Process both serially, never replay.
    listeners = {}
    try:
        for i in range(2):
            mode = win.PIPE_ACCESS_DUPLEX | win.FILE_FLAG_OVERLAPPED
            if not i:
                mode |= win.FILE_FLAG_FIRST_PIPE_INSTANCE
            pipe = win.CreateNamedPipe(name, mode, _REJECT_REMOTE_CLIENTS, 2,
                                       _MAX_REPLY, _MAX_PAYLOAD + 32, 0, win.NULL)
            listeners[pipe] = win.ConnectNamedPipe(pipe, overlapped=True)
        progress("Live Venetian foundation construction is ready.")
        while process.poll() is None:
            ready = win.WaitForMultipleObjects(
                [int(process._handle), *(op.event for op in listeners.values())], False, win.INFINITE)
            if ready == win.WAIT_OBJECT_0:
                break
            pipe = list(listeners)[ready - win.WAIT_OBJECT_0 - 1]
            try:
                finish(listeners[pipe])
                pid = wt.DWORD()
                if (not client_pid(pipe, ctypes.byref(pid)) or pid.value != process.pid
                        or process.poll() is not None):
                    continue
                _exchange(read, write, respond, progress, feedback=feedback)
            except EOFError:
                pass
            except OSError as exc:
                if exc.winerror not in (win.ERROR_NO_DATA, win.ERROR_BROKEN_PIPE, 233):
                    raise
            finally:
                disconnect(pipe)
                listeners[pipe] = win.ConnectNamedPipe(pipe, overlapped=True)
    finally:
        for pipe, operation in listeners.items():
            try:
                operation.cancel()
                operation.GetOverlappedResult(True)
            finally:
                win.CloseHandle(pipe)


class PlacementReview:
    """One bounded, read-only hover cache. Clicks always use a fresh calculation."""

    def __init__(self, dimensions, progress, panel, language, *, islands=False, journal=None, infrastructure=False):
        self.dimensions, self.progress = dimensions, progress
        self.panel, self.language = panel, language
        from .live_trim import TrimSelection
        from .quay_seabed import Seabed
        self.islands, self.journal = islands, journal
        self.seabed = Seabed(journal.directory, progress) if islands and journal and TRIM in dimensions else None
        self.identity = None
        self.infrastructure = infrastructure
        self.trim = TrimSelection(infrastructure=infrastructure)
        self.last = self.cached = self.offer = self.last_job = None
        self.obstruction = None

    def bind(self, header, world):
        identity = world + header[28:32] + header[8:12] if world is not None else None
        if self.identity != identity:
            self.identity = identity
            self.offer = self.cached = self.last_job = None
        if identity and unpack_from("<I", header, 24)[0] in TOOLS:
            self.trim.hover(identity, header)
        else:
            self.trim.reset()

    def _site(self, identity):
        # The request carries the cursor, origin, rotation, city and tool.
        # The world GUID and the first corner are separate from that header.
        return identity, self.identity, self.trim.start

    def remember(self, identity, reply):
        # Back off only after two snapshots produce byte-identical jobs.
        # Prompts and rejections need a short refresh. Never retain a native
        # approval or extend this deadline on a header-only poll.
        site = self._site(identity)
        job = (site, reply) if reply.startswith((b"QOK2", *JOBS)) else None
        stable = job is not None and job == self.last_job
        self.last_job = job
        delay = _STABLE_SECONDS if stable else _REFRESH_SECONDS
        self.offer = site, monotonic() + delay, reply

    def reuse(self, identity):
        if self.offer:
            site, expiry, reply = self.offer
            if site == self._site(identity) and monotonic() < expiry:
                if self.cached:
                    key, geometry, error = self.cached
                    return self._result(key[0], geometry, error)
                return reply
            self.offer = None
        return None

    def report(self, header, reason, *, tiles=0, waiting=False, offshore=False, dry=0, shape=None, meta=bytes(2)):
        preview = header[:4] == b"QPV2"
        ident, = unpack_from("<I", header, 24)
        district = (ident, header[18], *meta) if ident in DISTRICT_TOOLS or meta[1] else None
        if self.infrastructure and ident == CANAL and "no shoal" in reason.lower() and self.trim.channel:
            reason, waiting = "canal_measured", True
        title = message(self.language, reason, tiles=tiles, offshore=offshore, dry=dry,
                        shape=shape, district=district,
                        landing=ident == CANAL and bool(self.trim.channel and self.trim.channel.landing))
        if self.infrastructure:
            from .quay_edges import SECTION_CATALOGUE
            from .quay_messages import infrastructure_hint
            from .quay_crossing import BRIDGE_BASE
            title = infrastructure_hint(self.language, title, ident or SURVEY, header[18], reason,
                                        self.trim.channel, self.obstruction, tiles, meta,
                                        arches=BRIDGE_BASE in self.dimensions,
                                        frontages=SECTION_CATALOGUE in self.dimensions)
        success = None if waiting else reason in (
            "ready", "built", "trim_ready", "trim_done", "draw_ready", "draw_done", "canal_ready", "canal_done",
            "crossing_ready", "crossing_done", "unbridge_ready", "unbridge_done",
            "restyle_ready", "restyle_done", "berth_ready", "berth_done")
        if preview:
            self.panel.show(success, title)
        else:
            self.panel.show(success, title, seconds=0.65 if reason.endswith("_next") else 2.5)
        if not preview or self.last != (header, reason):
            _, _, x, y = unpack_from("<4H", header, 8)
            ident = ident or SURVEY
            kind = "Preview" if preview else "Construction"
            self.progress(f"{kind} {ident} at ({x}, {y}): {reason}")
        self.last = header, reason

    def __call__(self, header, payload):
        from .live_plan import plan, preview_key
        preview = header[:4] == b"QPV2"
        # A click, guard rejection, or any new poll invalidates the offer.
        # Clicks always carry a fresh snapshot and bypass both caches.
        self.offer = None
        guard, flags = unpack_from("<HH", header, 20)
        if flags != int(self.islands):
            self.cached = self.obstruction = self.last_job = None
            self.report(header, "unavailable")
            return _DECLINE
        if not preview or guard:
            self.last_job = None
        if guard:
            self.cached = self.obstruction = None
            self.trim.channel = None
            if not self.seabed and self.islands and preview and guard == 5 and unpack_from("<I", header, 24)[0] == NARROW:
                reason, tiles = self.journal.status() if self.journal else ("remove", 0)
                self.report(header, reason, tiles=tiles, waiting=reason != "remove_blocked")
                return _DECLINE
            self.report(header, {3: "boundary", 4: "island_fit" if self.islands else "offshore",
                                 5: "level_land" if self.islands else "land",
                                 6: "unowned"}.get(guard, "unavailable"))
            return _DECLINE

        if unpack_from("<I", header, 24)[0] in TOOLS:
            return self._trim(header, payload, preview)
        # Cache only the proposed geometry. The game still revalidates
        # occupancy, ships and stocks before answering every preview.
        key = preview_key(header, payload) if preview else None
        if preview and self.cached and self.cached[0] == key:
            _, reply, error = self.cached
        else:
            self.cached = self.obstruction = None
            try:
                reply = plan(b"QPL2" + header[4:], payload, self.dimensions, infrastructure=self.infrastructure)
                if self.seabed:
                    # Check extension history even before displaying a price.
                    try:
                        self.seabed.check_build(self.identity, payload, reply, preview=preview)
                    except (ValueError, RuntimeError, OSError) as exc:
                        raise ValueError("trim_history") from exc
                error = None
            except (ValueError, RuntimeError, OSError) as exc:
                reply, error = _DECLINE, str(exc)
                if self.islands and "would join another plot or cliff" in error:
                    error = "shore_fit"
                if preview:
                    self.obstruction = getattr(exc, "tile", None)
            if preview:
                self.cached = key, reply, error
        return self._result(header, reply, error)

    def _trim(self, header, payload, preview):
        from .live_trim import MARK
        ident, = unpack_from("<I", header, 24)
        tool = TOOL_NAMES[ident]
        self.cached = self.obstruction = None
        if not self.seabed or not self.identity:
            self.report(header, "trim_history")
            return _DECLINE
        try:
            reply = self.trim.propose(header, payload, self.dimensions, self.seabed)
        except (ValueError, RuntimeError, OSError) as exc:
            detail = str(exc)
            self.trim.ready = None
            self.obstruction = getattr(exc, "tile", None)
            if "original" in detail or "identity" in detail or not isinstance(exc, ValueError):
                reason = "trim_history"
            elif self.infrastructure and "bollard" in detail.lower():
                reason = "bridge_post"
            elif self.infrastructure and "leave a bridge span" in detail.lower():
                reason = "short_arch"
            elif self.infrastructure and "berth" in detail.lower():
                reason = "berth_blocked" if "occupied" in detail.lower() else detail
            elif "bridge" in detail and ident not in CROSSINGS:
                reason = "trim_bridge"
            elif "occupied" in detail or "contains an object" in detail:
                reason = "occupied"
            elif "must own" in detail:
                reason = "unowned"
            elif self.trim.start is None:
                reason = tool + "_first"
            elif ident != TRIM:
                reason = detail
            else:
                reason = "trim_invalid"
            if self.last != (header, reason):
                self.progress(f"Quay selection declined. {detail}")
            self.report(header, reason)
            if self.trim.start:
                if ident != TRIM:
                    return b"QBLK" + bytes((*self.trim.start, *(self.obstruction or (255, 255))))
                return b"QBLK" + pack("<HH", *self.trim.start)
            return _DECLINE
        if reply == MARK:
            self.report(header, tool + ("_first" if self.trim.start is None else "_next"), waiting=True)
        return reply

    def _result(self, header, reply, error):
        if error:
            preview = header[:4] == b"QPV2"
            # One 4x4 strip along a longer wall has to wait for its
            # neighbours. Keep that deliberate planning mode available.
            standard = not unpack_from("<I", header, 24)[0]
            if standard and error.startswith(("Incomplete row.", "Join surveys along full edges",
                                               "Canal dredging still requires", "Project parallel banks")):
                self.report(header, "pending" if error.startswith("Incomplete row.") else error, waiting=True)
                # The islands build also requires explicit consent on a
                # click. A rejected or unpaid job must never leave a marker.
                return b"QWT2" + bytes(4) if preview or self.islands else _DECLINE
            self.report(header, error)
        return reply


def serve_construction(process, profile, dimensions, progress, language, *, islands=False, journal=None, infrastructure=False):
    if language is None and not islands and journal is None:
        from .live_plan import responder
        return serve(process, profile, responder(dimensions, progress), progress)
    from .quay_feedback import QuayFeedback
    with QuayFeedback(process.pid) as panel:
        review = PlacementReview(dimensions, progress, panel, language or "en",
                                 islands=islands, journal=journal, infrastructure=infrastructure)
        serve(process, profile, review, progress, feedback=review)
