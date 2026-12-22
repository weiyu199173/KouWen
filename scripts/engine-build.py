#!/usr/bin/env python3
"""Build the verified, CPU-only legacy llama.cpp source tree on the target OS."""
import argparse
import os
import platform
import subprocess
from pathlib import Path

a = argparse.ArgumentParser()
a.add_argument("source", type=Path)
a.add_argument("output", type=Path)
a.add_argument("--upstream-commit", help="Revision of the verified source archive, not the enclosing checkout")
a.add_argument("--upstream-build", type=int)
c = a.parse_args()
# Avoid host-specific instructions, plugin DLLs, network/UI extras and
# subprocess tools. Local HTTP is loopback only, managed by the Go launcher.
disabled = """
    BUILD_SHARED_LIBS GGML_NATIVE GGML_ACCELERATE GGML_BACKEND_DL
    GGML_METAL GGML_BLAS GGML_OPENMP GGML_AVX GGML_AVX2 GGML_AVX512
    GGML_FMA GGML_F16C GGML_BMI2 GGML_SSE42 GGML_LLAMAFILE
    LLAMA_OPENSSL LLAMA_BUILD_UI LLAMA_USE_PREBUILT_UI LLAMA_BUILD_TESTS
    LLAMA_BUILD_EXAMPLES LLAMA_SUBPROCESS LLAMA_CONNECT LLAMA_BUILD_APP
""".split()
flags = {name: "OFF" for name in disabled}
flags.update(LLAMA_BUILD_TOOLS="ON", LLAMA_BUILD_SERVER="ON", CMAKE_BUILD_TYPE="Release")
if c.upstream_commit:
    flags["LLAMA_BUILD_COMMIT"] = c.upstream_commit[:12]
if c.upstream_build is not None:
    flags["LLAMA_BUILD_NUMBER"] = c.upstream_build
if platform.system() == "Darwin":
    flags.update(CMAKE_OSX_DEPLOYMENT_TARGET="12.0", CMAKE_OSX_ARCHITECTURES=platform.machine())
if os.name == "nt":
    flags["CMAKE_MSVC_RUNTIME_LIBRARY"] = "MultiThreaded"

subprocess.run(["cmake", "-S", str(c.source), "-B", str(c.output),
                *(f"-D{k}={v}" for k, v in flags.items())], check=True)
subprocess.run(["cmake", "--build", str(c.output), "--config", "Release",
                "--target", "llama-server", "--parallel", "4"], check=True)
