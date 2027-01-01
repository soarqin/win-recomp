"""Generate a selected Windows port, then build it with CMake."""

import argparse
import importlib
import os
import platform
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import cmake
import pygit2
from common.tools import EXE, HOST, PC, ROOT, WORK, zig

sys.dont_write_bytecode = True
HAS_TESTS = (ROOT / "common/tests").is_dir()
CMAKE = Path(cmake.CMAKE_BIN_DIR) / ("cmake" + EXE)
NINJA = Path(sys.executable).parent / ("ninja" + EXE)
SYSTEMS = {"windows-gnu": "Windows", "linux-gnu": "Linux", "macos": "Darwin"}
TARGETS = [f"{arch}-{system}" for system in SYSTEMS for arch in ("x86_64", "aarch64")]
SYSTEMS["windows-msvc"] = "Windows"
TARGETS.append("x86-windows-msvc")
REVISION = (ROOT / "cmake/pcrecomp.rev").read_text(encoding="ascii").strip()


def native_target():
    machine = platform.machine().lower()
    arch = {"amd64": "x86_64", "arm64": "aarch64"}.get(machine, machine)
    system = {"win32": "windows-gnu", "linux": "linux-gnu", "darwin": "macos"}.get(sys.platform)
    return f"{arch}-{system}"


def runnable(target):
    return target == native_target() or (target == "x86-windows-msvc" and sys.platform == "win32")


def game_ids():
    return sorted(p.parent.name for p in (ROOT / "games").glob("*/generate.py"))


def targets_for(port):
    available = importlib.import_module(f"games.{port}").TARGETS
    return sorted(available, key=lambda target: target != native_target())


def build_directory(port, target, debug):
    return WORK / port / HOST / target / ("debug" if debug else "release")


def arguments():
    parser = argparse.ArgumentParser(description=__doc__, epilog="Use --self-test alone for the asset-free suite." if HAS_TESTS else None)
    parser.add_argument("port", choices=game_ids())
    parser.add_argument("--game", type=Path, required=True, help="Original game directory")
    parser.add_argument("--target", choices=TARGETS, help="Desktop target (default: this host)")
    parser.add_argument(
        "--generate-only", action="store_true", help="Stop before CMake configuration"
    )
    parser.add_argument(
        "--package-assets",
        action="store_true",
        help="Stage the port's read-only assets for a local packaged build",
    )
    parser.add_argument("--debug", action="store_true", help="Build Debug instead of Release")
    if HAS_TESTS:
        tests = parser.add_mutually_exclusive_group()
        tests.add_argument(
            "--test", action="store_true", help="Run a smoke test in an isolated directory"
        )
        tests.add_argument("--verify", action="store_true", help="Run the full regression suite")
        parser.add_argument("--reference", action="store_true", help="Compare smoke frames with the original under winevdm")
        parser.add_argument(
            "--coverage", action="store_true", help="Measure guest entry coverage during verification"
        )
    else:
        parser.set_defaults(test=False, verify=False, coverage=False, reference=False)
    parser.add_argument(
        "--install", action="store_true", help="Copy the executable and libraries to --game"
    )
    args = parser.parse_args()
    if args.reference and (not args.test or sys.platform != "win32" or
                           not (ROOT / "games" / args.port / "tests/reference.py").is_file()):
        parser.error("--reference requires --test on Windows and a port with reference tests")
    if args.coverage and (not args.verify or args.install):
        parser.error("--coverage requires --verify and cannot be installed")
    if args.generate_only and (args.test or args.verify or args.install):
        parser.error("--generate-only cannot be combined with tests or installation")
    if args.generate_only and args.target:
        parser.error("--generate-only does not compile a target")
    native = native_target()
    targets = targets_for(args.port)
    args.target = args.target or (native if native in targets else targets[0])
    if not args.generate_only and args.target not in targets:
        parser.error(f"{args.port} supports {', '.join(targets)}")
    if not args.generate_only and args.target not in TARGETS:
        parser.error(f"Unsupported native target: {args.target}")
    if args.target == "x86-windows-msvc" and sys.platform != "win32" and not args.generate_only:
        parser.error("The MSVC x86 host requires Windows and Visual Studio C++")
    if not runnable(args.target) and (args.test or args.verify):
        parser.error("--test and --verify require the native target")
    args.game = args.game.resolve()
    if not args.game.is_dir():
        parser.error(f"Not a game directory: {args.game}")
    generated = (WORK / args.port / "generated").resolve()
    if args.game.is_relative_to(generated) or generated.is_relative_to(args.game):
        parser.error("Keep the original installation separate from generated output")
    return args


def pcrecomp():
    if not PC.resolve().is_relative_to(ROOT):
        raise SystemExit(f"External pcrecomp is unsupported: {PC.resolve()}")
    if not (PC / ".git").is_dir() or str(pygit2.Repository(PC).head.target) != REVISION:
        raise SystemExit(
            f"Expected {REVISION} in {PC}. Check cmake/pcrecomp.rev or move the "
            "existing checkout aside to refetch. See docs/build.md."
        )
    for rel in (
        "tools/ne/ne_link.py", "tools/ne/wine_spec_to_json.py",
        "tools/lift/drive32.py", "tools/lift/lift16.py", "tools/lift/lift32.py",
        "tools/disasm/disasm32.py", "runtime/win16/host/main.c",
        "runtime/recomp32/recomp_types.h", "runtime/replay/replay.c",
    ):
        if not (PC / rel).is_file() or not (PC / rel).resolve().is_relative_to(PC.resolve()):
            raise SystemExit(f"Invalid project dependency: {PC / rel}")
    print(f"pcrecomp {REVISION} in {PC}", flush=True)


def configure(source, dest, *options, msvc=False):
    generator = ["-A", "Win32"] if msvc else ["-G", "Ninja", f"-DCMAKE_MAKE_PROGRAM={NINJA.as_posix()}"]
    subprocess.run(
        [
            CMAKE, "-S", source, "-B", dest, *generator,
            *options,
        ],
        cwd=WORK,
        check=True,
    )


def prepare():
    if not WORK.resolve().is_relative_to(ROOT):
        raise SystemExit(".work must be inside this project")
    if not PC.parent.resolve().is_relative_to(ROOT):
        raise SystemExit(f"External dependency directory is unsupported: {PC.parent.resolve()}")
    WORK.mkdir(exist_ok=True)
    for name in ("TEMP", "TMP", "TMPDIR"):
        os.environ[name] = str(WORK)
    os.environ.update(PYTHONDONTWRITEBYTECODE="1", PYTHONUTF8="1",
                      ZIG_GLOBAL_CACHE_DIR=str(WORK / "zig-cache" / HOST),
                      ZIG_LOCAL_CACHE_DIR=str(WORK / "zig-local"))
    configure(
        ROOT / "cmake", WORK / "deps" / f"portable-{HOST}",
        f"-DWIN_PYTHON={Path(sys.executable).as_posix()}",
    )
    pcrecomp()
    sys.path[:0] = [str(PC / "tools" / name) for name in ("disasm", "lift", "pe", "ne")]


def generate(port, game, work):
    output = work / "generated"
    if work.resolve().parent != WORK.resolve() or work.is_symlink() or work.is_junction():
        raise ValueError(f"Invalid work directory: {work}")
    work.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        stage = Path(tmp)
        port.generate(game, stage)
        # Preserve Ninja's timestamps on a repeat build. Replace the tree only
        # after generation succeeds, so a failed input never destroys a build.
        if output.is_symlink() or output.is_junction():
            raise ValueError(f"Invalid generated directory: {output}")
        if output.exists():
            for path in output.rglob("*"):
                if path.is_symlink() or path.is_junction():
                    raise ValueError(f"Linked generated output: {path}")
                new = stage / path.relative_to(output)
                if path.is_file() and new.is_file() and new.read_bytes() == path.read_bytes():
                    shutil.copystat(path, new)
            old = work / ("old-" + stage.name)
            output.rename(old)
            try:
                stage.rename(output)
            except OSError:
                old.rename(output)
                raise
            shutil.rmtree(old)
        else:
            stage.rename(output)
    print(f"Generated {output}", flush=True)


def compile_game(args, port, work):
    config = "Debug" if args.debug else "Release"
    build_dir = build_directory(args.port, args.target, args.debug)
    arch, system = args.target.split("-", 1)
    os.environ["ZIG_GLOBAL_CACHE_DIR"] = str(WORK / "zig-cache" / HOST)
    os.environ["ZIG_LOCAL_CACHE_DIR"] = str(build_dir / "zig-cache")
    toolchain = [] if system == "linux-gnu" and args.target == native_target() else [
        f"-DCMAKE_TOOLCHAIN_FILE={ROOT.as_posix()}/cmake/zig.cmake",
        f"-DWIN_ZIG={zig().as_posix()}",
    ]
    msvc = system == "windows-msvc"
    if msvc:
        toolchain = [f"-DCMAKE_RUNTIME_OUTPUT_DIRECTORY_{config.upper()}={build_dir.as_posix()}/bin"]
    configure(
        ROOT, build_dir,
        *toolchain,
        *([] if msvc else [f"-DCMAKE_SYSTEM_NAME={SYSTEMS[system]}", f"-DCMAKE_SYSTEM_PROCESSOR={arch}"]),
        f"-DWIN_TARGET={args.target}",
        f"-DWIN_GAME={args.port}",
        f"-DBUILD_TESTING={'ON' if args.verify else 'OFF'}",
        f"-DWIN_COVERAGE={'ON' if args.coverage else 'OFF'}",
        f"-DCMAKE_BUILD_TYPE={config}",
        msvc=msvc,
    )
    targets = [port.TARGET]
    if args.verify:
        targets.append("win_verify")
    subprocess.run(
        [CMAKE, "--build", build_dir, "--config", config, "--parallel", str(min(12, os.cpu_count() or 2)), "--target", *targets],
        cwd=work,
        check=True,
    )
    return build_dir / "bin" / (port.TARGET + (".exe" if SYSTEMS[system] == "Windows" else ""))


def main():
    if HAS_TESTS and sys.argv[1:] == ["--self-test"]:
        from common.tests.toolchain import check
        return check()
    args = arguments()
    package = f"games.{args.port}"
    prepare()
    port = importlib.import_module(f"{package}.generate")
    work = WORK / args.port
    generate(port, args.game, work)
    if args.package_assets:
        from common.assets import package as stage_assets
        stage_assets(port, args.game, work)
    if args.generate_only:
        return
    exe = compile_game(args, port, work)
    print(exe, flush=True)
    (exe.parent / "NOTICES.txt").write_text(
        "\n\n".join(p.read_text(encoding="utf-8") for p in
                    (ROOT / "LICENSE", PC / "LICENSE", PC / "NOTICE")), encoding="utf-8")
    if args.verify:
        for check in ("cpu16_test", "mmx_test", "replay_test"):
            subprocess.run([exe.with_name(check + exe.suffix)], cwd=work, check=True, timeout=30)
    if args.test or args.verify:
        from common import replay
        tests = importlib.import_module(f"{package}.tests." + ("verify" if args.verify else "smoke"))
        if args.coverage:
            replay.coverage_dir = replay.directory(work, "coverage-")
            shutil.copyfile(work / "generated/blocks.txt", replay.coverage_dir / "blocks.txt")
        compared = tests.check(exe, args.game, work)
        if args.reference:
            reference = importlib.import_module(f"{package}.tests.reference")
            reference.check(args.game, work, compared)
        if args.coverage:
            from common.coverage import report
            report(replay.coverage_dir, getattr(port, "DEAD_BLOCKS", ()), compared or ())
    if args.install:
        from common.assets import stage_binary
        stage_binary(exe, args.game)
        print(f"Installed {args.game / exe.name}")


if __name__ == "__main__":
    main()
