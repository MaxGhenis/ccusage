"""How long does `ccusage claude daily --since` take on a Mac with many old transcripts, checked one at a time or several at once? Made-up logs only.

bench.py BINARY FOLDER [OLD FILES] [NEW FILES]. bench.py BINARY FOLDER OLD NEW WARM COLD: rounds with the files in the cache, and after `purge`.
"""
import datetime as dt, hashlib, json, os, platform, random, subprocess, sys, time, uuid
binary, root = os.path.abspath(sys.argv[1]), sys.argv[2]; old, new = (int(n) for n in (sys.argv[3:5] or (30000, 300))); rounds_warm, rounds_cold = (int(n) for n in (sys.argv[5:7] or (5, 3)))
rng = random.Random(1); projects = os.path.join(root, "projects"); start = dt.datetime(2026, 1, 5, tzinfo=dt.timezone.utc)
def transcript(first, size):
    session = str(uuid.UUID(int=rng.getrandbits(128), version=4)); lines = []; at = first
    for _ in range(size):
        at += dt.timedelta(seconds=rng.randint(5, 90)); stamp = at.strftime("%Y-%m-%dT%H:%M:%S.000Z")
        lines.append({"type": "user", "sessionId": session, "timestamp": stamp, "message": {"role": "user", "content": "x" * rng.randint(200, 2500)}})
        usage = {"input_tokens": rng.randint(1, 50), "output_tokens": rng.randint(20, 900), "cache_creation_input_tokens": rng.randint(0, 9000), "cache_read_input_tokens": rng.randint(9000, 200000)}
        lines.append({"type": "assistant", "sessionId": session, "timestamp": stamp, "requestId": f"req_{rng.getrandbits(80):020x}", "version": "2.1.0",
                      "message": {"id": f"msg_{rng.getrandbits(80):020x}", "role": "assistant", "model": "claude-opus-5-5", "usage": usage, "content": [{"type": "text", "text": "y" * rng.randint(100, 1500)}]}})
    return session, "".join(json.dumps(line, separators=(",", ":")) + "\n" for line in lines), at.timestamp()
written = 0
for n in range(old + new):
    first = start + dt.timedelta(minutes=rng.randint(0, 340 * 1440)) if n < old else dt.datetime(2026, 12, 28, tzinfo=dt.timezone.utc) + dt.timedelta(minutes=rng.randint(0, 2700))
    session, text, end = transcript(first, rng.randint(5, 35)); folder = os.path.join(projects, f"-made-up-project-{n % 200}"); os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, session + ".jsonl")
    with open(path, "w") as f: f.write(text)
    os.utime(path, (end, end)); written += len(text)
print(f"{platform.platform()}, {platform.machine()}, {os.cpu_count()} cores; {old:,} old and {new:,} new files, {written / 1e9:.2f} GB", flush=True)
since = ["--since", "2026-12-28", "--until", "2026-12-29"]
modes = {"one at a time (released)": ({"SCRATCH_SITE": ""}, since), "4 at once": ({"SCRATCH_SITE": "before", "SCRATCH_LIMIT": "4"}, since), "8 at once": ({"SCRATCH_SITE": "before", "SCRATCH_LIMIT": "8"}, since),
         "every reader": ({"SCRATCH_SITE": "readers"}, since), "whole history, no --since": ({"SCRATCH_SITE": ""}, [])}
def run(name):
    env, args = modes[name]; begin = time.time()
    child = subprocess.Popen([binary, "claude", "daily", "--json", "--offline", "--timezone", "UTC", *args], env={**os.environ, "CLAUDE_CONFIG_DIR": root, **env}, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
    out = child.stdout.read(); _, status, used = os.wait4(child.pid, 0); assert status == 0, name
    return time.time() - begin, used.ru_utime, used.ru_stime, hashlib.sha256(out).hexdigest()[:12]
def median(values): return sorted(values)[len(values) // 2]
for state, rounds in (("files in the cache", rounds_warm), ("after purge", rounds_cold)):
    if not rounds: continue
    seen = {name: [] for name in modes}
    if state == "files in the cache": [run(name) for name in modes]
    for r in range(rounds):
        names = list(modes)[r % len(modes):] + list(modes)[:r % len(modes)]
        for name in names:
            if state == "after purge": subprocess.run(["sudo", "purge"], check=True)
            seen[name].append(run(name))
    print(f"\n{state}, median of {rounds}\n{'mode':28} {'wall s':>8} {'fastest':>8} {'slowest':>8} {'user s':>8} {'sys s':>8}  output")
    for name, runs in seen.items():
        wall, user, system, digests = zip(*runs); print(f"{name:28} {median(wall):8.2f} {min(wall):8.2f} {max(wall):8.2f} {median(user):8.2f} {median(system):8.2f}  {' '.join(sorted(set(digests)))}", flush=True)
