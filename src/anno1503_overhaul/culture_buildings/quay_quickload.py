"""Water-copy View continuation for the in-game quickload command.

The original open already holds LastGame.sav against writers. Keep it
open while the verified launcher checks that save. Accept only the stem
of a new sibling, never a path. Continue through the normal scene loader.
"""

from hashlib import sha256


SITE = (0x868FE, "488bc8ff15f9a70100")
LAST_GAME = 0xB2458
FORMAT = rb"\\.\pipe\GO_Quay_%08X_%.31s" + b"\0"


def verify(image):
    # Key handler, load frame including the directory/path buffers, and
    # the exact local formatter used below. Identical on both View hosts.
    for start, end, digest in (
        (0x867B0, 0x867E8, "923756de86161f6ead0e367e12aa4d7674b61b01e15ee093a7aeca1174b27a40"),
        (0x867F0, 0x86C28, "9d56406099311ac70ac553846a21170f1a9810f0a034efff730378798e4f5e8e"),
        (0x128D0, 0x1292E, "e445481ff987f2e6ee910bd7249049207b8c60852d7d35db02a8aac534df357a"),
    ):
        if sha256(image.read(start, end - start)).hexdigest() != digest:
            raise ValueError("Unexpected View quickload function")
    if ((0x86843, 0x869CD, 0xC7D98) not in image.function_table()
            or image.read(LAST_GAME, 13) != b"LastGame.sav\0"):
        raise ValueError("Unexpected View quickload layout")


def _read_only(code, flags):
    code.emit("ba00000080 41b801000000 4533c9")   # GENERIC_READ, share read
    code.emit("c744242003000000 c7442428" + flags)
    code.emit("48c744243000000000")              # OPEN_EXISTING, no template
    code.reference("ff15", 0xA1120)               # CreateFileA
    code.emit("4883f8ff")


def emit(code):
    # RBX holds the caller's filename pointer. Only the quickload handler
    # passes the actual literal. Menu-selected saves take the native path.
    code.reference("4c8d15", LAST_GAME)
    code.emit("4c3bd3")
    code.branch("85", "q_close")
    code.emit("488bd8")                          # RBX = original file handle
    # Ensure a longer profile cannot match an opted-in 31-byte prefix.
    code.emit("33c9")
    code.label("q_profile")
    code.emit("807c0d6800")                      # [rbp+rcx+68h]
    code.branch("84", "q_request")
    code.emit("ffc1 83f920")
    code.branch("82", "q_profile")
    code.jump("q_done")
    code.label("q_request")
    code.reference("ff15", 0xA1180)               # GetCurrentProcessId
    code.emit("448bc0 4c8d4d68")                 # R8D = PID, R9 = local profile
    code.reference("488d15", "q_format")
    # The 260-byte directory scratch at +280h expired after formatting
    # the full path at +170h. Reuse it for the pipe name and reply.
    code.emit("488d8d80020000")
    code.call(0x128D0)
    code.emit("488d8d80020000")
    _read_only(code, "00001000")                  # SECURITY_SQOS_PRESENT | ANONYMOUS
    code.branch("84", "q_done")
    code.emit("4c8bf8 488bc8 488d9580020000 41b808000000 4c8d8d90020000")
    code.emit("48c744242000000000")
    code.reference("ff15", 0xA10F0)               # ReadFile, exactly eight bytes
    code.emit("898594020000 498bcf")
    code.reference("ff15", 0xA1100)               # CloseHandle(pipe)
    code.emit("4533ff 83bd9402000000")
    code.branch("84", "q_done")
    code.emit("83bd9002000008")
    code.branch("85", "q_done")
    code.emit("488d9580020000 803a51")           # 'Q' + seven decimal digits
    code.branch("85", "q_done")
    code.emit("b901000000")
    code.label("q_digit")
    code.emit("8a040a 2c30 3c09")
    code.branch("87", "q_done")
    code.emit("ffc1 83f908")
    code.branch("82", "q_digit")
    # Scan up to MAX_PATH. Verify the entire final component first.
    code.emit("4c8d9570010000 33c9")
    code.label("q_path")
    code.emit("41803c0a00")
    code.branch("84", "q_end")
    code.emit("ffc1 81f904010000")
    code.branch("82", "q_path")
    code.jump("q_done")
    code.label("q_end")
    code.emit("83f90d")
    code.branch("82", "q_done")
    code.emit("4d8d5c0af4 41807bff5c")           # R11 = final stem
    code.branch("85", "q_done")
    code.reference("488b05", LAST_GAME)
    code.emit("493903")
    code.branch("85", "q_done")
    code.emit("41817b082e736176")
    code.branch("85", "q_done")
    code.emit("488b02 498903 4d8bfb 498bca")     # same-length stem only
    _read_only(code, "80000000")
    code.branch("84", "q_restore")
    code.emit("488bc8")
    code.reference("ff15", 0xA1100)
    code.jump("q_reset")
    code.label("q_restore")
    code.reference("488b05", LAST_GAME)
    code.emit("498907")
    code.label("q_reset")
    code.emit("4533ff")
    code.label("q_done")
    code.emit("488bc3")
    code.label("q_close")
    code.emit("488bc8")
    code.reference("ff15", 0xA1100)               # original CloseHandle
    code.jump(0x86907)
    code.label("q_format")
    code.data.extend(FORMAT)
