"""Install the Python library and register the combined native test target."""
import os
import subprocess

Import("env")

library = env.Install("$PROJECT_DIR/python/bmsbridge", env["PIOMAINPROG"])
env.Default(library)

# Link the C test executable with the same objects as the shared library.
tests = env.Clone()
tests.Append(CPPPATH=["$PROJECT_INCLUDE_DIR"])
tests.Replace(PROGSUFFIX=".exe" if os.name == "nt" else "", LINKFLAGS=[])
test_object = tests.Object("$BUILD_DIR/test_capabilities", "$PROJECT_DIR/c_library/tests/test_capabilities.c")
binary = tests.Program("$BUILD_DIR/bmsbridge_tests", test_object + env["PIOBUILDFILES"])


def run_tests(source, target, env):
    subprocess.run([binary[0].abspath], check=True)
    subprocess.run(["uv", "run", "--locked", "pytest", "-m", "not hardware"],
                   cwd=env.subst("$PROJECT_DIR"), check=True)


env.AddCustomTarget("test", library + binary, run_tests,
                    title="Test BMSBridge", description="Run C and Python tests")
