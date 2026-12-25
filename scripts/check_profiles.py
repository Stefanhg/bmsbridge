"""Build individual profiles with GCC and inspect the resulting native library."""
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
PROFILES = {
    "jk-bd6a32s15p": {"jk02_driver"},
    "jk-b2a8s30p": {"jk02_driver"},
    "jk-b2a16s": set(),
    "daly-a5": {"daly_driver", "classic", "bms_daly_a5_available"},
    "daly-d2": {"daly_driver", "modbus"},
    "daly-81": {"daly_driver", "modbus"},
}
SYMBOLS = set.union(*PROFILES.values())


def check(profile, destination):
    switches = ["-DBMS_ENABLE_" + name.upper().replace("-", "_") + "=0"
                for name in PROFILES if name != profile]
    source = ROOT / "c_library"
    library = destination / "bmsbridge" / ("bmsbridge.dll" if os.name == "nt" else "libbmsbridge.so")
    subprocess.run(["gcc", "-std=c99", "-Wall", "-Wextra", "-Werror", "-pedantic", "-shared",
                    "-fPIC", "-DBMS_HOST", "-I", source / "include", *switches,
                    *sorted((source / "src").rglob("*.c")), "-o", library], check=True)
    symbols = subprocess.check_output(["nm", library], text=True)
    found = SYMBOLS.intersection(symbols.split())
    if found != PROFILES[profile]:
        raise RuntimeError(f"{profile} expected {PROFILES[profile]}, found {found}")
    # A separate process reloads ctypes and releases the DLL before the next build.
    subprocess.run([sys.executable, "-c", """
import sys
from bmsbridge import BMS, Request, list_bms
profile = sys.argv[1]
assert [d.id for d in list_bms()] == [profile]
bms = BMS(profile)
assert (bms.product is not None) == (profile == "daly-a5")
if bms.device.category == "bms":
    assert bms.get_request(Request.STATUS if profile.startswith("daly") else Request.DEVICE_INFO)
""", profile], cwd=destination, check=True)
    print(f"{profile} passed ({library.stat().st_size} bytes)")


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory)
        shutil.copytree(ROOT / "python/bmsbridge", path / "bmsbridge",
                        ignore=shutil.ignore_patterns("*.dll", "*.so", "__pycache__"))
        for profile in PROFILES:
            check(profile, path)
