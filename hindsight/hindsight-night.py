"""Hindsight's model work in queued slices (owner's D-30, 2026-11-23; replaces night-only mode D-29
for consolidation).

Run once a minute by launchd (io.local.hindsight-night). Hindsight's API stays in its idle setting:
automatic
consolidation off and the page-refresh sweep off (HINDSIGHT_API_ENABLE_AUTO_CONSOLIDATION=false,
HINDSIGHT_API_MENTAL_MODEL_REFRESH_TICK_SECONDS=0 in its launchd job), so new memories are stored
but no model runs.
Model work happens only in slices, each run as the child of one ETHOS host ticket (host rules 2 and
9):

- consolidation slice, day and night, while any bank has pending facts: POST /consolidate for those
banks; the
  consolidation model is the one Hindsight's launchd job names in
  HINDSIGHT_API_CONSOLIDATION_LLM_MODEL.
- page slice, inside the window, after the night's first consolidation slice (consolidation first,
then pages): the
  refresh sweep is switched on for the slice (API reload) and back off at its end. Up to
  `page_slices_per_night` page
  slices a night (owner's D-127, 12-04; one when the setting is absent): another follows only when
  the last one
  stopped on time or yielded with refreshes cancelled, and while facts are pending a consolidation
  slice runs first.
  Hindsight's sweep skips a paused page (a failed refresh after its last success) until an explicit
  refresh
  succeeds, so each page slice first retries up to `paused_retry_per_slice` paused pages, each at
  most once in
  `paused_retry_days` (owner's D-128, 12-04). A page's `max_tokens` is only the length its text aims
  at, not a limit
  on the model's output (Hindsight 1.3.0 `_run_reflect_agent_inner`), so a retry leaves it as it is.

A slice ends after `slice_minutes`, when its work is done, or at once on a memory reading out of
bounds (host rule
9's, as `rule9` reads it: a pressure level other than normal, swap at or above the rule's limit, or
a reading or the
rule that cannot be read). At its end, still inside the ticket, it cancels its
remaining operations until two listings in a row find none, waits until each consolidation that was
running has
stopped at its next checkpoint (at most Hindsight's consolidation wall timeout), and unloads its own
model; a slice
never loads the other one, but an agent's question to Hindsight (reflect) can load the page model in
the daytime.
Hindsight's own model (HINDSIGHT_API_LLM_MODEL) stays loaded unless memory stopped the slice: other
callers share it
(the symphron judge since 12-16, whose calls abstained for the seconds of each reload), and Ollama's
keep-alive frees it
(owner's 「交给它改」, 12-16, given to the local-models session).
After a stop on memory, no slice is queued for `pressure_cooldown_minutes`. Each slice logs START
(queued, with the
readings), ADMITTED, and DONE lines; nothing logged holds a token or memory content.

With `yield_to_waiting` (11-30, proposed by the iteration-speed session from that day's queue
readings) the job gives
the host queue's two slots back to other work: the minute check queues a slice only while a slot is
free, and a
consolidation slice ends like a timed-out one as soon as `ethos host status` lists a waiting ticket
(in ETHOS a ticket
waits only while every slot is held). A failed or late status read is logged once and changes
nothing. The night's
first page slice does not yield, so that every night refreshes some pages; later page slices yield
like consolidation.

With the daily gateway job (owner's D-240, 2026-12-24: 「日常走网关吧，本地模型作为 fallback」), the
local model is the fallback: while the gateway job's state says it finished ok within
`gateway_hold_hours` or is running now (and started less than `gateway_stale_minutes` ago), no
consolidation slice is queued and the night's page slices do not wait for one; a failed, missing or
stale state hands consolidation back to the local model as before.

ETHOS is the version that `ticket_root`'s mise configuration pins, found at each call by
libexec/queue-ticket.py's
find_ethos (the one rule for which `ethos` a queue entry runs), so a version removal that reads
mise's tracked
configurations sees this job. Without it the minute check queues nothing, logs NO ETHOS once an hour
and exits 1
(12-18 to 12-19: an install path written here outlived its install, and every minute failed for 27.9
hours with a
traceback that only stderr.log held).

Usage: hindsight-night.py <config.toml>                 the minute check (queues at most one slice
and waits for it)
       hindsight-night.py <config.toml> --slice <kind>  the ticket's child: run one slice (kind:
       consolidation|pages)
       hindsight-night.py <config.toml> --decide <HH:MM> <pressure> <swap GiB> <pending facts>
       <state JSON>
                                                        print what the minute check would do; change
                                                        nothing
"""

from __future__ import annotations

import datetime as dt
import errno
import importlib.util
import json
import os
import pathlib
import plistlib
import subprocess
import sys
import time
import tomllib
import urllib.error
import urllib.parse
import urllib.request

IDLE_KEYS = {
    "HINDSIGHT_API_ENABLE_AUTO_CONSOLIDATION": "false",
    "HINDSIGHT_API_MENTAL_MODEL_REFRESH_TICK_SECONDS": "0",
}
# Removed during a page slice: Hindsight's default sweep.
PAGES_ON = "HINDSIGHT_API_MENTAL_MODEL_REFRESH_TICK_SECONDS"
_QUEUE_TICKET = None


def queue_ticket():
    # loaded on first use: the gateway runs this file under Python 3.13 and never calls this,
    # while queue-ticket.py may use 3.14-only syntax (12-26 SyntaxError in the gateway's import)
    global _QUEUE_TICKET
    if _QUEUE_TICKET is None:
        path = pathlib.Path.home() / ".local/libexec/agent/queue-ticket.py"
        spec = importlib.util.spec_from_file_location("queue_ticket", path)
        _QUEUE_TICKET = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(_QUEUE_TICKET)
    return _QUEUE_TICKET


def load(path: str) -> dict:
    cfg = tomllib.loads(pathlib.Path(path).expanduser().read_text(encoding="utf-8"))
    for key in (
        "api_plist",
        "log",
        "state",
        "token_file",
        "ticket_root",
        "ticket_log",
        "ollama_server_log",
        "gateway_state",
    ):
        cfg[key] = pathlib.Path(cfg[key]).expanduser()
    cfg["path"] = str(pathlib.Path(path).expanduser())
    return cfg


def log(cfg: dict, line: str) -> None:
    cfg["log"].parent.mkdir(parents=True, exist_ok=True)
    with cfg["log"].open("a", encoding="utf-8") as f:
        f.write(f"{dt.datetime.now():%F %T} {line}\n")


def readings() -> tuple[str, float | None]:
    press = subprocess.run(
        ["sysctl", "-n", "kern.memorystatus_vm_pressure_level"],
        capture_output=True,
        text=True,
    ).stdout.strip()
    swap_line = subprocess.run(
        ["sysctl", "-n", "vm.swapusage"], capture_output=True, text=True
    ).stdout.split()
    swap = None
    if "used" in swap_line:
        value = swap_line[swap_line.index("used") + 2]
        number, unit = float(value[:-1]), value[-1]
        swap = number / 1024 if unit == "M" else number if unit == "G" else None
    return press, swap


def rule9() -> tuple[float, str] | None:
    """Host rule 9's swap limit now, in GiB, and its normal pressure level; None when the rule
    cannot be read.
    The limit is the rule's absolute GiB cap, read from the rule's own words by
    libexec/queue-ticket.py, which owns
    rule 9 for every entry: until 12-19 this file compared against a copy of the 32 GiB cap in its
    config, and queued
    a slice at 12:22 above the 15.2 GiB that the rule landed at 12:15 asked for."""
    bounds = queue_ticket().rule9_bounds()
    if bounds is None:
        return None
    return float(bounds[0]), bounds[1]


def calm(cfg: dict, press: str, swap: float | None) -> bool:
    bound = rule9()
    return bound is not None and swap is not None and press == bound[1] and swap < bound[0]


def in_window(cfg: dict, now: dt.datetime) -> bool:
    start = dt.time.fromisoformat(cfg["window_start"])
    end = dt.time.fromisoformat(cfg["window_end"])
    t = now.time()
    return start <= t < end if start < end else (t >= start or t < end)


def night_of(cfg: dict, now: dt.datetime) -> str:
    """The date a window belongs to: the date it started on."""
    start = dt.time.fromisoformat(cfg["window_start"])
    day = now.date() if now.time() >= start else now.date() - dt.timedelta(days=1)
    return day.isoformat()


def state(cfg: dict) -> dict:
    try:
        return json.loads(cfg["state"].read_text())
    except (OSError, ValueError):
        return {}


def save_state(cfg: dict, st: dict) -> None:
    cfg["state"].parent.mkdir(parents=True, exist_ok=True)
    cfg["state"].write_text(json.dumps(st))


def api(cfg: dict, method: str, path: str, body: dict | None = None, attempts=6, wait=5.0):
    token = json.loads(cfg["token_file"].read_text()).get("apiToken") or ""
    data = json.dumps(body).encode() if body is not None else b"" if method == "POST" else None
    req = urllib.request.Request(cfg["api_base"] + path, data=data, method=method)
    req.add_header("Content-Type", "application/json")
    if token:
        req.add_header("Authorization", "Bearer " + token)
    for left in range(attempts - 1, -1, -1):
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                return json.loads(resp.read() or b"{}")
        except urllib.error.URLError as error:
            # 49 EADDRNOTAVAIL: no free localhost port (Synology Drive's recent-files loop, 12-25)
            if getattr(error.reason, "errno", None) != errno.EADDRNOTAVAIL or not left:
                raise
            time.sleep(wait)


def banks(cfg: dict) -> list[str]:
    data = api(cfg, "GET", "/v1/default/banks?limit=1000")
    items = data.get("banks", data) if isinstance(data, dict) else data
    return [b.get("bank_id") or b.get("id") for b in items if isinstance(b, dict)]


def q(bank: str) -> str:
    return urllib.parse.quote(bank, safe="")


def pending_by_bank(cfg: dict) -> dict[str, int]:
    out = {}
    for bank in banks(cfg):
        try:
            out[bank] = int(
                api(cfg, "GET", f"/v1/default/banks/{q(bank)}/stats").get("pending_consolidation")
                or 0
            )
        except Exception:  # noqa: BLE001 - a transient error counts as nothing pending for that bank
            out[bank] = 0
    return out


def ops(cfg: dict, kind: str) -> list[tuple[str, str, str]]:
    """(bank, operation id, status) of every pending or processing operation of one type."""
    found = []
    for bank in banks(cfg):
        for status in ("pending", "processing"):
            try:
                path = (
                    f"/v1/default/banks/{q(bank)}/operations?status={status}&type={kind}&limit=100"
                )
                res = api(cfg, "GET", path)
            except Exception:  # noqa: BLE001
                continue
            found += [
                (bank, o.get("operation_id") or o.get("id"), status)
                for o in res.get("operations", [])
            ]
    return found


def settle_seconds(cfg: dict) -> int:
    """The longest a cancelled consolidation can keep calling the model: Hindsight's wall timeout
    from its launchd job,
    or the slice's own length when the job sets none."""
    value = api_env(cfg).get("HINDSIGHT_API_CONSOLIDATION_WALL_TIMEOUT")
    return int(value) if value else cfg["slice_minutes"] * 60


def cancel(cfg: dict, kinds: list[str], settle: bool) -> tuple[int, str]:
    """(operations cancelled, the line to log). Cancel every operation of these types until two
    listings in a row
    find none; with `settle`, then wait until each one that was processing has passed its next
    checkpoint (its
    progress time moves past the cancel; Hindsight stops a cancelled consolidation there). A
    round-limited
    consolidation queues its next round as a new operation when a round ends; on 11-28 one cancel
    pass met a finishing
    round and the chain ran on outside any ticket from 16:03 to 16:37."""
    t_end = time.time() + settle_seconds(cfg)
    t_list = time.time()
    running: dict[tuple[str, str], dt.datetime] = {}
    n, refused, quiet = 0, [], 0
    while quiet < 2 and time.time() < t_end:
        found = [x for kind in kinds for x in ops(cfg, kind)]
        quiet = 0 if found else quiet + 1
        for bank, op, status in found:
            at = dt.datetime.now(dt.UTC)
            try:
                api(cfg, "DELETE", f"/v1/default/banks/{q(bank)}/operations/{op}")
                n += 1
                if status == "processing":
                    running[(bank, op)] = at
            except urllib.error.HTTPError as e:
                refused.append(str(e.code))
            except Exception as e:  # noqa: BLE001
                refused.append(type(e).__name__)
        time.sleep(3)
    t_settle = time.time()
    while settle and running and time.time() < t_end:
        for (bank, op), at in list(running.items()):
            try:
                res = api(cfg, "GET", f"/v1/default/banks/{q(bank)}/operations/{op}")
            except Exception:  # noqa: BLE001
                continue
            moved = (res.get("progress") or {}).get("at")
            if res.get("status") != "cancelled" or (
                moved and dt.datetime.fromisoformat(moved) > at
            ):
                del running[(bank, op)]
        if running:
            time.sleep(10)
    out = f"cancelled {n}"
    if refused:
        out += f" (refused: {', '.join(refused)})"
    if settle and running:
        out += f"; {len(running)} not seen stopping within {settle_seconds(cfg)} s"
    # How long each part took (12-01: a yield's release came 64 to 110 s after the wait began, cause
    # not visible).
    out += f"; listing {round(t_settle - t_list)} s"
    if settle:
        out += f"; settle {round(time.time() - t_settle)} s"
    return n, out


def reload_api(cfg: dict) -> bool:
    uid = subprocess.run(["id", "-u"], capture_output=True, text=True).stdout.strip()
    label = f"gui/{uid}/{cfg['api_label']}"
    subprocess.run(["launchctl", "bootout", label], capture_output=True)
    for _ in range(30):
        if subprocess.run(["launchctl", "print", label], capture_output=True).returncode != 0:
            break
        time.sleep(1)
    domain = label.rsplit("/", 1)[0]
    if (
        subprocess.run(
            ["launchctl", "bootstrap", domain, str(cfg["api_plist"])],
            capture_output=True,
        ).returncode
        != 0
    ):
        return False
    for _ in range(90):
        try:
            with urllib.request.urlopen(cfg["api_base"] + "/health", timeout=3) as resp:
                if resp.status == 200:
                    return True
        except Exception:  # noqa: BLE001
            pass
        time.sleep(2)
    return False


def api_env(cfg: dict) -> dict:
    return plistlib.loads(cfg["api_plist"].read_bytes()).get("EnvironmentVariables", {})


def set_api(cfg: dict, pages: bool) -> bool:
    """Idle setting, or idle with the page-refresh sweep on; reload the API only when the
    setting changes."""
    plist = plistlib.loads(cfg["api_plist"].read_bytes())
    env = plist.setdefault("EnvironmentVariables", {})
    want = dict(IDLE_KEYS)
    if pages:
        want.pop(PAGES_ON)
    changed = any(env.get(k) != v for k, v in want.items()) or (pages and PAGES_ON in env)
    if not changed:
        return True
    env.update(want)
    if pages:
        env.pop(PAGES_ON, None)
    cfg["api_plist"].write_bytes(plistlib.dumps(plist))
    return reload_api(cfg)


def slice_model(cfg: dict, kind: str) -> list[str]:
    """The model a slice loads, read from Hindsight's launchd job: consolidation's, or the
    page-refresh model for pages
    (D-35, 11-24: both the llama.cpp model); the old rule, the other listed model, only when the job
    names none."""
    env = api_env(cfg)
    cons = env.get("HINDSIGHT_API_CONSOLIDATION_LLM_MODEL", "")
    if kind == "consolidation":
        return [cons]
    page = env.get("HINDSIGHT_API_MENTAL_MODEL_REFRESH_LLM_MODEL", "")
    return [page] if page else [m for m in cfg["models"] if m != cons]


def unload_models(cfg: dict, models: list[str], memory: bool = False) -> list[str]:
    """Stop the slice's models in Ollama, Hindsight's shared one only after a stop on memory;
    returns what it stopped."""
    shared = "" if memory else api_env(cfg).get("HINDSIGHT_API_LLM_MODEL", "")
    stopped = [m for m in models if m and m != shared]
    for model in stopped:
        subprocess.run([cfg["ollama"], "stop", model], capture_output=True)
    return stopped


def ollama_one_slot(cfg: dict) -> str:
    """Ollama at `ollama_parallel` slots: set it and restart Ollama only when it differs, no model
    is loaded and no
    download runs (a restart during a pull lost one, 11-22). Returns what was found or done."""
    want = str(cfg["ollama_parallel"])
    try:
        text = cfg["ollama_server_log"].read_text(errors="replace")
        got = (
            text.rsplit("OLLAMA_NUM_PARALLEL:", 1)[1].split()[0].rstrip("]")
            if "OLLAMA_NUM_PARALLEL:" in text
            else ""
        )
    except OSError:
        got = ""
    if got == want:
        return f"parallel {got}"
    if subprocess.run(["pgrep", "-f", "ollama pull"], capture_output=True).returncode == 0:
        return f"parallel {got or '?'}; a pull runs, not restarted"
    loaded = (
        subprocess.run([cfg["ollama"], "ps"], capture_output=True, text=True)
        .stdout.strip()
        .splitlines()[1:]
    )
    if loaded:
        return f"parallel {got or '?'}; a model is loaded, not restarted"
    subprocess.run(["launchctl", "setenv", "OLLAMA_NUM_PARALLEL", want], capture_output=True)
    subprocess.run(["pkill", "-TERM", "-x", "Ollama"], capture_output=True)
    # Wait until every process of the app has ended: on 11-24 16:41 a relaunch 3 s after the kill
    # came up with the
    # old OLLAMA_NUM_PARALLEL although launchd held the new one; the 16:5x relaunch after a full
    # exit read it.
    for _ in range(30):
        if (
            subprocess.run(
                ["pgrep", "-f", "/Applications/Ollama.app"], capture_output=True
            ).returncode
            != 0
        ):
            break
        time.sleep(1)
    subprocess.run(["open", "-a", "Ollama"], capture_output=True)
    for _ in range(60):
        try:
            with urllib.request.urlopen("http://127.0.0.1:11434/api/version", timeout=2):
                break
        except Exception:  # noqa: BLE001
            time.sleep(2)
    text = cfg["ollama_server_log"].read_text(errors="replace")
    got = (
        text.rsplit("OLLAMA_NUM_PARALLEL:", 1)[1].split()[0].rstrip("]")
        if "OLLAMA_NUM_PARALLEL:" in text
        else ""
    )
    return f"parallel set to {got} (restarted)"


def recover_failed(cfg: dict) -> int:
    count = 0
    for bank in banks(cfg):
        try:
            count += int(
                api(cfg, "POST", f"/v1/default/banks/{q(bank)}/consolidation/recover").get(
                    "retried_count"
                )
                or 0
            )
        except Exception:  # noqa: BLE001
            pass
    return count


def when(text: str | None) -> dt.datetime | None:
    return dt.datetime.fromisoformat(text) if text else None


def paused(page: dict) -> bool:
    """Hindsight's own rule (`_MM_REFRESH_PAUSED_SQL`): a failed refresh later than the last
    success. Its automatic
    triggers skip such a page until an explicit refresh succeeds."""
    failed, done = (
        when(page.get("last_refresh_failed_at")),
        when(page.get("last_refreshed_at")),
    )
    return failed is not None and (done is None or failed > done)


# The ways a delta edit fails (Hindsight 1.3.0 `_delta_failure_reason`); such a page is retried as a
# full regeneration.
DELTA_FAILURES = {
    "delta_ops_failed",
    "delta_ops_all_skipped",
    "delta_not_applied",
    "structured_doc_unreadable",
}


def retry_paused(
    cfg: dict, st: dict, now: float, deadline: float
) -> tuple[dict[str, tuple[str, float]], str]:
    """Retry up to `paused_retry_per_slice` paused pages, oldest failure first, each at most once in
    `paused_retry_days`
    (owner's D-128, 12-04); a page whose delta edit failed is retried in full. Nothing starts after
    `deadline`, the
    slice's end.
    Returns {page id: (bank, submission time)} and the line to log; nothing when the setting is
    absent."""
    days = cfg.get("paused_retry_days")
    if not days:
        return {}, ""
    tried = {k for k, at in (st.get("paused_tried") or {}).items() if now - at < days * 86400}
    found = []
    for bank in banks(cfg):
        if time.time() >= deadline:
            break
        try:
            if int(
                api(cfg, "GET", f"/v1/default/banks/{q(bank)}/stats").get("paused_mental_models")
                or 0
            ):
                items = api(
                    cfg, "GET", f"/v1/default/banks/{q(bank)}/mental-models?limit=1000"
                ).get("items", [])
                found += [(bank, page) for page in items if paused(page)]
        except Exception:  # noqa: BLE001 - a bank that cannot be read is skipped this slice
            continue
    if not found:
        return {}, ""
    found.sort(key=lambda bp: when(bp[1]["last_refresh_failed_at"]))
    submitted, notes = {}, []
    for bank, page in [bp for bp in found if bp[1]["id"] not in tried][
        : cfg.get("paused_retry_per_slice", 1)
    ]:
        base = f"/v1/default/banks/{q(bank)}/mental-models/{q(page['id'])}"
        note = page.get("name") or page["id"]
        if time.time() >= deadline:
            notes.append(f"{note}: not started, the slice's time is up")
            continue
        try:
            history = api(cfg, "GET", base + "/history")
            last = (
                next((h for h in history if h.get("kind") == "refresh_failed"), {})
                if isinstance(history, list)
                else {}
            )
            full = last.get("failure_reason") in DELTA_FAILURES
            api(cfg, "POST", base + "/refresh", {"mode": "full"} if full else None)
            submitted[page["id"]] = (bank, now)
            notes.append(note + (" (full)" if full else ""))
        except Exception as e:  # noqa: BLE001 - one page's error does not stop the others
            notes.append(f"{note}: {type(e).__name__}")
    return (
        submitted,
        f"paused pages: {len(found)} found; retried {len(submitted)}: "
        f"{', '.join(notes) or 'none due'}",
    )


def settle_retries(cfg: dict, submitted: dict[str, tuple[str, float]]) -> tuple[list[str], str]:
    """After the page slice: the retried pages with neither a success nor a failure stamped since
    their submission, so
    that they are due again at the next page slice, and the line to log. Such a refresh was
    cancelled before it ran,
    or failed on something transient, which Hindsight does not stamp; either way it is not
    settled."""
    back, ok, failed = [], 0, 0
    for pid, (bank, at) in submitted.items():
        since = dt.datetime.fromtimestamp(at, dt.UTC)
        try:
            path = f"/v1/default/banks/{q(bank)}/mental-models/{q(pid)}?detail=content"
            page = api(cfg, "GET", path)
        except Exception:  # noqa: BLE001
            page = {}
        done, failed_at = (
            when(page.get("last_refreshed_at")),
            when(page.get("last_refresh_failed_at")),
        )
        if done and done >= since:
            ok += 1
        elif failed_at and failed_at >= since:
            failed += 1
        else:
            back.append(pid)
    return (
        back,
        f"paused pages retried {len(submitted)}: {ok} refreshed, {failed} failed again, "
        f"{len(back)} not settled",
    )


def parse_queue(text: str) -> tuple[int, int, int, dict[int, dt.datetime]]:
    """(live tickets, slots, waiting tickets, each waiting ticket's queue time by pid) from the JSON
    of
    `ethos host status --json`. A ticket's `since` is when it entered the queue; admission does not
    change it
    (ETHOS beta.11 `host_admission.py`, `enter`)."""
    data = json.loads(text)["data"]
    entries = data["queue"]
    waiting = {
        int(e["pid"]): dt.datetime.fromisoformat(e["since"])
        for e in entries
        if e.get("state") == "waiting" and e.get("pid") is not None and e.get("since")
    }
    return (
        len(entries),
        int(data["declaration"]["slots"]),
        sum(1 for e in entries if e.get("state") == "waiting"),
        waiting,
    )


def longest_wait(waiting: dict[int, dt.datetime], start: dt.datetime, now: dt.datetime) -> float:
    """The longest any of these tickets has waited while this slice held its slot, in seconds: from
    its queue time
    or the slice's admission, whichever is later. The page slice's reopen line is measured this way
    (12-01: one
    ticket's wait, not a stretch in which several tickets waited one after another)."""
    return (
        max((now - max(since, start)).total_seconds() for since in waiting.values())
        if waiting
        else 0.0
    )


def ethos_bin(cfg: dict) -> tuple[str | None, str]:
    """The `ethos` that libexec/queue-ticket.py's find_ethos resolves at `ticket_root`, the one rule
    for every queue
    entry on this host, or None with its reason. launchd's PATH holds mise and no `ethos`, so this
    is the pin."""
    found, source = queue_ticket().find_ethos(
        str(cfg["ticket_root"]), timeout=cfg["queue_read_seconds"]
    )
    return (found, "") if found else (None, source)


def queue_state(cfg: dict) -> tuple[tuple[int, int, int] | None, str]:
    """The host queue now, or None with the reason when the read fails or runs past
    `queue_read_seconds`."""
    exe, why = ethos_bin(cfg)
    if exe is None:
        return None, why
    try:
        res = subprocess.run(
            [exe, "host", "status", "--json", "--root", str(cfg["ticket_root"])],
            stdin=subprocess.DEVNULL,
            capture_output=True,
            text=True,
            timeout=cfg["queue_read_seconds"],
        )
        return parse_queue(res.stdout), ""
    except subprocess.TimeoutExpired:
        return None, f"no answer within {cfg['queue_read_seconds']} s"
    except (OSError, ValueError, KeyError, TypeError) as e:
        return None, type(e).__name__


def page_slice_number(st: dict, night: str) -> int:
    """The number the next page slice of this night gets: 1 for the night's first."""
    done = st.get("pages_slices") or {}
    return (done.get("count", 0) if done.get("night") == night else 0) + 1


def gateway_state(cfg: dict, now_ts: float) -> tuple[bool, bool]:
    """(holds consolidation, a run is in progress). A page slice waits during a run (12-29); the
    hold is the last ok run within `gateway_hold_hours`, or a run started within the stale age."""
    try:
        gst = json.loads(pathlib.Path(cfg["gateway_state"]).expanduser().read_text())
    except (KeyError, OSError, ValueError):
        return False, False
    if gst.get("status") == "running":
        running = now_ts - (gst.get("started") or 0) < cfg.get("gateway_stale_minutes", 180) * 60
        return running, running
    hold = cfg.get("gateway_hold_hours", 26) * 3600
    return gst.get("status") == "ok" and now_ts - (gst.get("finished") or 0) < hold, False


def decide(cfg: dict, now: dt.datetime, is_calm: bool, pending: int, st: dict) -> str | None:
    """The slice to queue now, or None. At night: consolidation first, then page slices until
    the night is closed or `page_slices_per_night` is reached (one when absent), with a
    consolidation slice between two page slices while facts are pending. While the gateway job
    holds consolidation (owner's D-240), pending counts as zero: no consolidation slice runs
    locally and page slices do not wait for one; no page slice runs during a gateway run."""
    if not is_calm or now.timestamp() < st.get("cooldown_until", 0):
        return None
    hold, running = gateway_state(cfg, now.timestamp())
    pending = 0 if hold else pending
    night = night_of(cfg, now)
    number = page_slice_number(st, night)
    pages = (
        in_window(cfg, now)
        and not running
        and st.get("pages_night") != night
        and number <= cfg.get("page_slices_per_night", 1)
        and (st.get("consolidated_night") == night or pending == 0)
    )
    if pages and number > 1 and pending > 0 and st.get("last_slice") != "consolidation":
        pages = False
    if pages:
        return "pages"
    return "consolidation" if pending > 0 else None


def slice_run(cfg: dict, kind: str) -> int:
    t0 = time.time()
    now = dt.datetime.now()
    st = state(cfg)
    night = night_of(cfg, now)
    number = page_slice_number(st, night)
    yields = kind == "consolidation" or number > 1
    press, swap = readings()
    log(cfg, f"ADMITTED {kind} (pressure={press} swap={swap}GiB); Ollama {ollama_one_slot(cfg)}")
    if kind == "pages" and not in_window(cfg, now):
        log(cfg, "DONE pages: admitted after the window; nothing run")
        return 0
    if in_window(cfg, now) and cfg.get("recover_failed") and st.get("recovered_night") != night:
        st["recovered_night"] = night
        save_state(cfg, st)
        log(cfg, f"failed facts reset {recover_failed(cfg)}")
    limit = cfg["slice_minutes"] * 60
    before = sum(pending_by_bank(cfg).values())
    stop = "time"
    submitted = {}
    if kind == "consolidation":
        n_banks = 0
        for bank, n in pending_by_bank(cfg).items():
            if n > 0:
                try:
                    api(cfg, "POST", f"/v1/default/banks/{q(bank)}/consolidate")
                    n_banks += 1
                except Exception:  # noqa: BLE001
                    pass
        log(cfg, f"consolidation: {before} facts pending; submitted for {n_banks} banks")
    else:
        ok = set_api(cfg, pages=True)
        log(cfg, f"pages: refresh sweep on; reload {'ok' if ok else 'FAILED'}")
        if not ok:
            stop = "reload failed"
        else:
            submitted, retried = retry_paused(
                cfg, st, t0, t0 + limit
            )  # t0: earlier than any submission
            if retried:
                log(cfg, retried)
            if submitted:
                st = state(cfg)
                days = cfg["paused_retry_days"] * 86400
                marks = {
                    k: at for k, at in (st.get("paused_tried") or {}).items() if t0 - at < days
                }
                st["paused_tried"] = marks | {k: at for k, (bank, at) in submitted.items()}
                save_state(cfg, st)
    quiet = 0
    peak_swap, peak_press = swap or 0.0, press
    read_failed_logged = False
    admitted, kept_waiting = dt.datetime.now(dt.UTC), 0.0
    while stop == "time" and time.time() - t0 < limit:
        time.sleep(30)
        press, swap = readings()
        peak_swap, peak_press = max(peak_swap, swap or 0.0), max(peak_press, press or "9")
        if not calm(cfg, press, swap):
            stop = f"pressure={press or 'empty'} swap={swap}"
            break
        if cfg.get("yield_to_waiting"):
            now_q, why = queue_state(cfg)
            if now_q is None and not read_failed_logged:
                read_failed_logged = True
                log(cfg, f"queue read failed ({why}); the slice goes on")
            elif now_q is not None and yields and now_q[2] > 0:
                stop = f"yield: {now_q[2]} ticket waiting"
                break
            elif now_q is not None and len(now_q) > 3:
                kept_waiting = max(
                    kept_waiting,
                    longest_wait(now_q[3], admitted, dt.datetime.now(dt.UTC)),
                )
        if kind == "consolidation":
            if not ops(cfg, "consolidation"):
                stop = "done"
        else:
            quiet = quiet + 1 if not ops(cfg, "refresh_mental_model") else 0
            if time.time() - t0 > cfg["page_sweep_wait_seconds"] and quiet >= 2:
                stop = "done"
    kinds = ["consolidation"] if kind == "consolidation" else ["refresh_mental_model"]
    log(cfg, f"STOP {kind} ({stop}) after {round((time.time() - t0) / 60, 1)} min; cancelling")
    # Pages: the API reload just below ends any refresh still running, so only consolidation waits
    # to settle.
    n_cancelled, cancelled = cancel(cfg, kinds, settle=kind == "consolidation")
    if kind == "pages":
        set_api(cfg, pages=False)
    back, settled = settle_retries(cfg, submitted) if submitted else ([], "")
    unloaded = unload_models(cfg, slice_model(cfg, kind), memory=stop.startswith("pressure"))
    st = state(cfg)
    for pid in back:
        st.get("paused_tried", {}).pop(pid, None)
    if stop.startswith("pressure"):
        st["cooldown_until"] = time.time() + cfg["pressure_cooldown_minutes"] * 60
    st["last_slice"] = kind
    following = ""
    if in_window(cfg, dt.datetime.now()) or in_window(cfg, now):
        if kind == "consolidation":
            st["consolidated_night"] = night
        else:
            allowed = cfg.get("page_slices_per_night", 1)
            st["pages_slices"] = {"night": night, "count": number}
            more = (
                (stop == "time" or stop.startswith("yield"))
                and n_cancelled > 0
                and number < allowed
            )
            if not more:
                st["pages_night"] = night
            following = (
                f"; page slice {number} of {allowed}{'; another may follow' if more else ''}"
            )
    save_state(cfg, st)
    after = sum(pending_by_bank(cfg).values())
    if settled:
        log(cfg, settled)
    waited = ""
    if kind == "pages" and cfg.get("yield_to_waiting"):
        over = kept_waiting > cfg.get("page_wait_reopen_minutes", 15) * 60
        waited = (
            f"; longest ticket wait during the slice {kept_waiting / 60:.1f} min"
            f"{' OVER the reopen line' if over else ''}"
        )
    log(
        cfg,
        f"DONE {kind} ({stop}) after {round((time.time() - t0) / 60, 1)} min; "
        f"pending facts {before} -> {after};"
        f" {cancelled}; unloaded {', '.join(unloaded) or 'none'}; "
        f"peak swap {peak_swap:.1f}GiB, highest pressure {peak_press}"
        f"{waited}{following}",
    )
    return 0


def main() -> int:
    cfg = load(sys.argv[1])
    if len(sys.argv) > 3 and sys.argv[2] == "--slice":
        return slice_run(cfg, sys.argv[3])
    if len(sys.argv) > 2 and sys.argv[2] == "--decide":
        hhmm, press, swap_s, pending, st = sys.argv[3:8]
        now = dt.datetime.combine(dt.date.today(), dt.time.fromisoformat(hhmm))
        swap = float(swap_s) if swap_s != "-" else None
        print(decide(cfg, now, calm(cfg, press, swap), int(pending), json.loads(st)) or "nothing")
        return 0
    # The minute check. A slice left over from a crash: put the API back to idle.
    if any(api_env(cfg).get(k) != v for k, v in IDLE_KEYS.items()):
        log(
            cfg,
            f"IDLE restored (API was not idle); "
            f"reload {'ok' if set_api(cfg, pages=False) else 'FAILED'}",
        )
    now = dt.datetime.now()
    st = state(cfg)
    press, swap = readings()
    is_calm = calm(cfg, press, swap)
    if not is_calm:
        hour = f"{now:%F %H}"
        if st.get("waiting_logged") != hour:
            st["waiting_logged"] = hour
            save_state(cfg, st)
            bound = rule9()
            until = (
                f"rule 9's readings hold (swap limit {bound[0]:.1f} GiB)"
                if bound
                else "rule 9 can be read"
            )
            log(
                cfg,
                f"WAITING (pressure={press or 'empty'} swap={swap}); "
                f"no slice is queued until {until}",
            )
        return 0
    try:
        pending = sum(pending_by_bank(cfg).values())
    except Exception:  # noqa: BLE001 - the API is down or restarting; the next minute retries
        return 0
    kind = decide(cfg, now, is_calm, pending, st)
    if not kind:
        return 0
    exe, why = ethos_bin(cfg)
    if exe is None:
        hour = f"{now:%F %H}"
        if st.get("no_ethos_logged") != hour:
            st["no_ethos_logged"] = hour
            save_state(cfg, st)
            log(
                cfg,
                f"NO ETHOS ({why}); no slice is queued until `mise which ethos` "
                f"answers in {cfg['ticket_root']}, whose .config/mise pins it: "
                "`mise install --locked` there installs the pin (`mise use` would change it)",
            )
        return 1
    if cfg.get("yield_to_waiting"):
        now_q, why = queue_state(cfg)
        if now_q is None:
            log(cfg, f"queue read failed ({why}); queued without it")
        elif now_q[0] >= now_q[1]:
            hour = f"{now:%F %H}"
            if st.get("busy_logged") != hour:
                st["busy_logged"] = hour
                save_state(cfg, st)
                log(
                    cfg,
                    f"BUSY ({now_q[0]} tickets for {now_q[1]} slots); "
                    "no slice is queued until a slot is free",
                )
            return 0
    log(
        cfg,
        f"START {kind} queued (pressure={press} swap={swap:.1f}GiB; {pending} facts pending)",
    )
    cfg["ticket_log"].parent.mkdir(parents=True, exist_ok=True)
    wait = cfg["ticket_wait_seconds"]
    with cfg["ticket_log"].open("a") as out:
        rc = subprocess.run(
            [
                exe,
                "host",
                "run",
                "--wait",
                str(wait),
                "--root",
                str(cfg["ticket_root"]),
                "--",
                sys.executable,
                "-I",
                __file__,
                cfg["path"],
                "--slice",
                kind,
            ],
            stdin=subprocess.DEVNULL,
            stdout=out,
            stderr=out,
            timeout=wait + cfg["slice_minutes"] * 60 + 900,
            env=dict(
                os.environ, ETHOS_ACTOR="agent:hindsight-night"
            ),  # no session exists, so the ticket names this job
        ).returncode
    log(cfg, f"RELEASED {kind} exit {rc}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
