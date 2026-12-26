"""Build individual profiles with GCC and inspect the resulting native library."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from registry import ROOT, registry

PROTOCOLS, PROFILES = registry()
# Additional check for the two independently compiled Daly implementations.
EXTRA_SYMBOLS = {
    "daly_a5": {"classic", "bms_daly_a5_available"},
    "daly_d2": {"modbus", "bms_daly_modbus_available"},
    "daly_81": {"modbus", "bms_daly_modbus_available"},
}
SYMBOLS = {p.driver + "_driver" for p in PROTOCOLS.values()}.union(*EXTRA_SYMBOLS.values())


def check(profile, destination):
    protocol = PROTOCOLS[profile.protocol]
    expected = {protocol.driver + "_driver"} | EXTRA_SYMBOLS.get(protocol.key, set())
    switches = [f"-DBMS_ENABLE_{p.switch}=0" for p in PROFILES if p != profile]
    source = ROOT / "c_library"
    library = destination / "bmsbridge" / ("bmsbridge.dll" if os.name == "nt" else "libbmsbridge.so")
    subprocess.run(["gcc", "-std=c99", "-Wall", "-Wextra", "-Werror", "-pedantic", "-shared",
                    "-fPIC", "-DBMS_HOST", "-I", source / "include", *switches,
                    *sorted((source / "src").rglob("*.c")), "-o", library], check=True)
    symbols = subprocess.check_output(["nm", library], text=True)
    found = SYMBOLS.intersection(symbols.split())
    if found != expected:
        raise RuntimeError(f"{profile.id} expected {expected}, found {found}")
    # A separate process reloads ctypes and releases the DLL before the next build.
    subprocess.run([sys.executable, "-c", """
import sys
from bmsbridge import BMS, Request, list_bms
profile, protocol = sys.argv[1:]
assert [d.id for d in list_bms()] == [profile]
bms = BMS(profile)
assert bms.device.protocol == protocol
assert (bms.product is not None) == (protocol in ("daly_a5", "daly_d2", "daly_81"))
if protocol == "jk02_32s":
    assert bms.get_request(Request.DEVICE_INFO)
elif protocol in ("daly_a5", "daly_81", "daly_d2"):
    assert bms.get_request(Request.STATUS)
""", profile.id, protocol.key], cwd=destination, check=True)
    print(f"{profile.id} passed ({library.stat().st_size} bytes)")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory)
        shutil.copytree(ROOT / "python/bmsbridge", path / "bmsbridge",
                        ignore=shutil.ignore_patterns("*.dll", "*.so", "__pycache__"))
        for profile in PROFILES:
            check(profile, path)
