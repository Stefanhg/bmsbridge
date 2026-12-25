"""Build the native PlatformIO target as a ctypes library."""
import sys

Import("env")

if sys.platform == "win32":
    env.Replace(PROGNAME="bmsbridge", PROGSUFFIX=".dll")
    env.Append(LINKFLAGS=["-shared", "-Wl,--export-all-symbols", "-static-libgcc"])
else:
    env.Replace(PROGNAME="libbmsbridge", PROGSUFFIX=".so")
    env.Append(CCFLAGS=["-fPIC"], LINKFLAGS=["-shared"])
