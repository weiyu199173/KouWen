"""Read-only QA counters for one newly launched, owned Linux pet process tree.

No window discovery, command-line/environ reading, all-machine process scan,
network, screenshot, input, provider or model. Call only from an explicit
one-renderer visual QA launcher, using its own Popen(start_new_session=True).
No signal or implicit launch is issued here; the launcher owns cleanup.
"""
from dataclasses import dataclass
from pathlib import Path
from statistics import median
from time import monotonic, sleep
import os
import subprocess

_PROC = Path("/proc")
_DRM = Path("/sys/class/drm")


@dataclass(frozen=True)
class Proc:
    pid: int
    parent: int
    session: int
    start: int
    ticks: int
    rss_pages: int


def parse_proc_stat(text, expected_pid):
    # comm can contain whitespace and ')' characters; never retain it.
    head, close, tail = text.rpartition(")")
    if not close or not head.startswith(str(expected_pid) + " ("):
        raise ValueError("stat format")
    fields = tail.split()  # begins with kernel field 3 (state)
    if len(fields) < 22:
        raise ValueError("stat truncated")
    parent, session, user, system, start, rss = (int(fields[i]) for i in (1, 3, 11, 12, 19, 21))
    if min(parent, session, user, system, start, rss) < 0:
        raise ValueError("stat range")
    return Proc(expected_pid, parent, session, start, user + system, rss)


def _stat(pid, proc=_PROC):
    p = proc / str(pid)
    if p.stat().st_uid != os.getuid():
        raise ValueError("foreign process")
    return parse_proc_stat((p / "stat").read_text(), pid)


def _children(pid, proc):
    p = proc / str(pid) / "task"
    tids = list(p.iterdir())
    if len(tids) > 256:
        raise ValueError("thread cap")
    children = set()
    for t in tids:
        if not t.name.isdecimal():
            raise ValueError("thread entry")
        children.update(int(v) for v in (t / "children").read_text().split())
        if len(children) > 64:
            raise ValueError("child cap")
    return children


def _pss(pid, proc):
    try:
        # rollup only, never individual mapped-object paths.
        with (proc / str(pid) / "smaps_rollup").open() as f:
            for line in f:
                if line.startswith("Pss:"):
                    parts = line.split()
                    if len(parts) == 3 and parts[2] == "kB" and parts[1].isdecimal():
                        return int(parts[1])
    except (OSError, ValueError):
        pass
    return None


@dataclass(frozen=True)
class TreeSample:
    seconds: float
    ticks: dict
    rss_bytes: int | None
    pss_kib: int | None
    complete: bool


class OwnedPetCounters:
    """Accept only the exact fresh private-session child of this process."""
    def __init__(self, process, *, proc=_PROC):
        if type(process) is not subprocess.Popen:
            raise ValueError("expected own Popen handle")
        self._process, self._proc = process, proc
        root = _stat(process.pid, proc)
        if (process.poll() is not None or root.parent != os.getpid()
                or root.session != root.pid):
            raise ValueError("expected newly launched own private-session child")
        self._root = root
        self._pagesize = os.sysconf("SC_PAGE_SIZE")

    def sample(self):
        now = monotonic()
        seen, queued = {}, [(self._root.pid, os.getpid())]
        complete, all_pss = True, True
        rss, pss = 0, 0
        if self._process.poll() is not None:
            return TreeSample(now, {}, None, None, False)
        while queued:
            pid, parent = queued.pop()
            if pid in seen:
                complete = False
                continue
            if len(seen) >= 64:
                complete = False
                break
            try:
                row = _stat(pid, self._proc)
                if (row.parent != parent or row.session != self._root.session or
                        (pid == self._root.pid and row.start != self._root.start)):
                    complete = False
                    continue
                try:
                    kids = _children(pid, self._proc)
                except (OSError, ValueError):
                    # Some kernels/containers omit task/*/children. Keep
                    # the known root/observed counters, never pretend a
                    # complete tree or scan unrelated processes.
                    kids = set()
                    complete = False
                value = _pss(pid, self._proc)
                # Reject observations if the process changed during the read.
                again = _stat(pid, self._proc)
                if (again.start, again.parent, again.session) != (row.start, row.parent, row.session):
                    complete = False
                    continue
            except (OSError, ValueError):
                complete = False
                continue
            seen[pid] = row
            rss += row.rss_pages * self._pagesize
            if value is None:
                all_pss = False
            else:
                pss += value
            # Only own enumerated children; never list /proc itself.
            queued.extend((child, pid) for child in kids)
        if self._root.pid not in seen:
            complete = False
        return TreeSample(now, {(r.pid, r.start): r.ticks for r in seen.values()},
                          rss if seen else None, pss if seen and all_pss else None, complete)


def summarize(samples, hz=None):
    if len(samples) < 2:
        raise ValueError("need two observations")
    hz = os.sysconf("SC_CLK_TCK") if hz is None else hz
    elapsed = samples[-1].seconds - samples[0].seconds
    if elapsed <= 0 or hz <= 0:
        raise ValueError("time range")
    complete = all(s.complete for s in samples)
    stable = complete and all(s.ticks.keys() == samples[0].ticks.keys() for s in samples)
    delta = 0
    for a, b in zip(samples, samples[1:]):
        if b.seconds <= a.seconds:
            raise ValueError("nonmonotonic")
        for identity in a.ticks.keys() & b.ticks.keys():
            d = b.ticks[identity] - a.ticks[identity]
            if d < 0:
                complete = stable = False
            else:
                delta += d
    rss = [s.rss_bytes for s in samples if s.rss_bytes is not None]
    pss = [s.pss_kib for s in samples if s.pss_kib is not None]
    # Churn misses short-lived tasks; report a known lower bound, not a false
    # precise aggregate. RSS counts shared pages repeatedly; PSS is optional.
    return {
        "sampleSeconds": round(elapsed, 2),
        "coverage": "stableObserved" if stable else "churnObserved" if complete else "unknown",
        "ownCpuOneCorePctLowerBound": round(100 * delta / hz / elapsed, 2) if any(s.ticks for s in samples) else None,
        "ownObservedStableCpuOneCorePct": round(100 * delta / hz / elapsed, 2) if stable else None,
        "ownRSSSumMedianMiB": round(median(rss) / (1024 ** 2), 2) if len(rss) == len(samples) and complete else None,
        "ownRSSSumPeakMiB": round(max(rss) / (1024 ** 2), 2) if len(rss) == len(samples) and complete else None,
        "ownPSSSumMedianMiB": round(median(pss) / 1024, 2) if len(pss) == len(samples) and complete else None,
        "peakObservedProcesses": max(map(lambda s: len(s.ticks), samples)),
    }


def gpu_sensors(drm=_DRM):
    """Only existing DRM device hwmon numeric channels; no all-host scan."""
    rows = []
    try:
        cards = sorted(p for p in drm.glob("card*") if p.name[4:].isdecimal())
        for card in cards[:16]:
            for hw in sorted((card / "device" / "hwmon").glob("hwmon*"))[:16]:
                for prefix, limit, unit in (("temp", (-30000, 180000), "tempMilliC"),
                                             ("fan", (0, 100000), "fanRPM")):
                    for p in sorted(hw.glob(prefix + "*_input"))[:16]:
                        channel = p.name[len(prefix):-6]
                        if not channel.isdecimal():
                            continue
                        try:
                            n = int(p.read_text().strip())
                            if limit[0] <= n <= limit[1]:
                                rows.append((card.name, hw.name, p.name, unit, n))
                        except (OSError, ValueError):
                            continue
    except OSError:
        pass
    # Names/paths are not delivered; only min/max across readable GPU channels.
    report = {}
    for unit in ("tempMilliC", "fanRPM"):
        values = [row[-1] for row in rows if row[-2] == unit]
        report[unit] = {"channels": len(values), "min": min(values), "max": max(values)} if values else None
    return report


def _metric(value):
    keys = {"status", "renderer", "webgl2", "draws", "callbacks", "elapsedMs"}
    if type(value) is not dict or set(value) != keys:
        return None
    if (value["status"] != "ready" or value["renderer"] not in ("canvas2d", "hardware", "software", "unknown")
            or type(value["webgl2"]) is not bool
            or any(type(value[k]) is not int or not 0 <= value[k] <= 2**31-1 for k in ("draws", "callbacks", "elapsedMs"))):
        return None
    if value["webgl2"] != (value["renderer"] != "canvas2d"):
        return None
    return value


def frame_delta(before, after):
    """Two actual read-only WebKit observations from the same view/epoch."""
    a, b = _metric(before), _metric(after)
    if a is None or b is None or any(a[k] != b[k] for k in ("renderer", "webgl2")):
        return None
    draws = b["draws"] - a["draws"]
    callbacks = b["callbacks"] - a["callbacks"]
    ms = b["elapsedMs"] - a["elapsedMs"]
    if ms <= 0 or min(draws, callbacks) < 0 or draws > callbacks:
        return None
    return {"renderer": a["renderer"], "webgl2": a["webgl2"], "elapsedMs": ms,
            "draws": draws, "callbacks": callbacks, "drawsPerSecond": round(1000 * draws / ms, 2),
            "presentationFPS": None}  # actual monitor presentation not measured


def measure(process=None, *, warmup=60, seconds=60, interval=1.0):
    """Bounded observer only. Caller owns one read-only native QA window."""
    if not (0 <= warmup <= 120 and 5 <= seconds <= 120 and .5 <= interval <= 5):
        raise ValueError("measurement bounds")
    collector = OwnedPetCounters(process) if process is not None else None
    sleep(warmup)
    gpu_before = gpu_sensors()
    start = monotonic()
    samples = []
    while True:
        if collector is not None:
            samples.append(collector.sample())
        remaining = seconds - (monotonic() - start)
        if remaining <= 0:
            break
        sleep(min(interval, remaining))
    report = summarize(samples) if samples else None
    return {"schema": 1, "ownPet": report, "gpuAtStart": gpu_before,
            "gpuAtEnd": gpu_sensors(), "externalGPUAttribution": None}


def _decode_metric(line):
    import json
    try:
        obj = json.loads(line)
    except (ValueError, UnicodeError):
        return None
    if type(obj) is not dict or obj.get("kind") != "orb_metrics":
        return None
    if obj.get("schema") != 1 or type(obj["schema"]) is not int or obj.get("stage") not in ("baseline", "final"):
        raise ValueError("metric envelope")
    stage = obj["stage"]
    value = {k:v for k,v in obj.items() if k not in ("schema", "stage", "kind")}
    if _metric(value) is None:
        raise ValueError("metric invalid")
    return stage, value


def measure_native(renderer, *, archive=None, warmup=60, seconds=60):
    """Explicitly run one known native visual fixture, never the official Host.

    The child supplies two fixed metrics from its same private WebKit view.
    This wrapper observes only its descendants and existing GPU counters.
    """
    import selectors
    import sys
    from tempfile import TemporaryDirectory

    if renderer not in ("canvas2d", "three") or (renderer == "three") != bool(archive):
        raise ValueError("one fixed renderer")
    if not (type(warmup) is int and type(seconds) is int and 5 <= warmup <= 120 and 5 <= seconds <= 120):
        raise ValueError("measurement bounds")
    result = {"schema": 1, "variant": renderer, "status": "unknown", "ownPet": None,
              "frameObservation": None, "gpuAtStart": None, "gpuAtEnd": None,
              "childExitKnown": False, "observedDescendantsRetired": None}
    with TemporaryDirectory(prefix="kouwen-orb-perf-") as folder:
        # A fresh visual-only profile. Only existing display/session plumbing
        # is forwarded to GTK; no provider keys, tokens or config overrides.
        env = {k:os.environ[k] for k in ("DISPLAY","WAYLAND_DISPLAY","XAUTHORITY",
               "XDG_RUNTIME_DIR","DBUS_SESSION_BUS_ADDRESS","LANG","LC_ALL") if k in os.environ}
        env.update(HOME=folder, XDG_CONFIG_HOME=folder, XDG_DATA_HOME=folder,
                   XDG_CACHE_HOME=folder, TMPDIR=folder, PATH="/usr/bin:/bin", PYTHONDONTWRITEBYTECODE="1")
        cmd = [sys.executable, "-B", "-m", "desktop.qa.native_three_orb_preview",
               "--renderer", renderer, "--confirmed-read-only-orb-preview",
               "--warmup-seconds", str(warmup), "--sample-seconds", str(seconds)]
        if archive:
            cmd += ["--three-archive", str(archive)]
        proc = subprocess.Popen(cmd, env=env, stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, start_new_session=True)
        samples, identities, stage_metrics = [], set(), {}
        try:
            collector = OwnedPetCounters(proc)
            clock = monotonic()
            next_tick = None
            deadline = clock + warmup + 20
            buf, lines = b"", 0
            with selectors.DefaultSelector() as sel:
                os.set_blocking(proc.stdout.fileno(), False)
                sel.register(proc.stdout, selectors.EVENT_READ)
                while monotonic() < deadline:
                    now = monotonic()
                    if next_tick is not None and now >= next_tick:
                        samples.append(collector.sample())
                        identities.update(samples[-1].ticks)
                        next_tick = now + 1
                    for _, _ in sel.select(max(0,min(0.2,deadline-now))):
                        chunk = os.read(proc.stdout.fileno(),4096)
                        if not chunk:
                            sel.unregister(proc.stdout)
                            deadline = monotonic()
                            break
                        buf += chunk
                        while b"\n" in buf:
                            line, buf = buf.split(b"\n",1)
                            lines += 1
                            if len(line)>1024 or lines>64:
                                raise ValueError("metric output bounds")
                            decoded = _decode_metric(line)
                            if decoded is None:
                                continue # child status text never returned or logged
                            stage, value = decoded
                            if stage in stage_metrics or stage != ("baseline" if not stage_metrics else "final"):
                                raise ValueError("metric order")
                            if renderer == "three" and not value["webgl2"] or renderer == "canvas2d" and value["renderer"]!="canvas2d":
                                raise ValueError("renderer mismatch")
                            stage_metrics[stage] = value
                            t = collector.sample()
                            samples.append(t)
                            identities.update(t.ticks)
                            if stage == "baseline":
                                result["gpuAtStart"] = gpu_sensors()
                                next_tick = monotonic()+1
                                deadline = monotonic()+seconds+15
                            else:
                                result["gpuAtEnd"] = gpu_sensors()
                                deadline = monotonic()
                        if len(buf)>1024:
                            raise ValueError("metric output bounds")
                    if "final" in stage_metrics:
                        break
            if set(stage_metrics) == {"baseline","final"}:
                f = frame_delta(stage_metrics["baseline"],stage_metrics["final"])
                own = summarize(samples)
                if f is not None and abs(f["elapsedMs"]/1000-own["sampleSeconds"])<=2:
                    result["frameObservation"] = f
                    result["ownPet"] = own
                    result["status"] = "observed" if own["coverage"] != "unknown" else "unknown"
        except (OSError, ValueError, RuntimeError):
            pass  # fixed unknown, no raw output/errors
        finally:
            # This Popen is our own child. The fixture normally closes after
            # final. On timeout only request its own normal termination.
            normal = False
            try:
                normal = proc.wait(timeout=5) == 0
            except subprocess.TimeoutExpired:
                proc.terminate()
                try:
                    proc.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    proc.kill()
                    proc.wait()
            proc.stdout.close()
            result["childExitKnown"] = normal
            # Retired means only identities we observed; not a claim about
            # every possible escaping process or system-wide GPU activity.
            if identities:
                retired = True
                for pid,generation in identities:
                    try:
                        row = _stat(pid)
                        if row.start == generation:
                            retired = False
                    except FileNotFoundError:
                        continue
                    except (OSError, ValueError):
                        retired = None
                        break
                result["observedDescendantsRetired"] = retired
            if not normal or result["observedDescendantsRetired"] is not True:
                result["status"] = "unknown"
    return result


if __name__ == "__main__":
    import argparse, json
    parser = argparse.ArgumentParser(description="Explicit read-only native renderer measurement (no model or audio).")
    parser.add_argument("--variant", choices=("baseline","canvas2d","three"), required=True)
    parser.add_argument("--three-archive", type=Path)
    parser.add_argument("--warmup", type=int, default=60)
    parser.add_argument("--seconds", type=int, default=60)
    args = parser.parse_args()
    if args.variant == "baseline" and args.three_archive:
        parser.error("baseline has no asset")
    try:
        if args.variant == "baseline":
            report = measure(warmup=args.warmup, seconds=args.seconds)
            report["variant"] = "baseline"
        else:
            report = measure_native(args.variant, archive=args.three_archive, warmup=args.warmup, seconds=args.seconds)
    except (OSError, ValueError, RuntimeError):
        report = {"schema":1,"variant":args.variant,"status":"unknown"}
    print(json.dumps(report,separators=(",",":")))
    if report.get("status") == "unknown":
        raise SystemExit(2)
