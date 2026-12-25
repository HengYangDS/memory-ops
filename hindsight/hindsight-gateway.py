"""Hindsight's consolidation on a gateway model, once a day (owner's D-240, 2026-12-24:
「日常走网关吧，本地模型作为 fallback」).

Run by launchd (io.local.hindsight-gateway) once a day. It calls Hindsight's own consolidation for
every bank that has waiting facts except the two the owner kept back (`excluded`), on Claude Haiku
5.5 through the Claude Code login path (Hindsight's claude-code provider), in a process of its own:
the running API keeps its settings and is not restarted. The state file tells the local slice job
(hindsight-night.py) that the gateway holds consolidation for the day: a run that finished ok holds
it for `gateway_hold_hours`; a failed run, a missing state or a stale running one hands the waiting
facts back to the local model.

Stops at once on a 401 or 403, after three failures in a row, past the cost limit, or at the
deadline; what was consolidated stays, and the rest goes on waiting. Each run logs one START line
and one DONE line; nothing logged holds a token or memory content.

Usage: hindsight-gateway.py <config.toml>
"""

from __future__ import annotations

import asyncio
import collections
import contextvars
import datetime as dt
import errno
import importlib.util
import json
import logging
import os
import pathlib
import re
import subprocess
import sys
import time
import tomllib

HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

WAITING = (
    "consolidated_at IS NULL AND consolidation_failed_at IS NULL "
    "AND fact_type IN ('experience','world')"
)


def load(path: str) -> dict:
    cfg = tomllib.loads(pathlib.Path(path).expanduser().read_text(encoding="utf-8"))
    for key in ("token_file", "claude_settings", "api_plist", "state", "log"):
        cfg[key] = pathlib.Path(cfg[key]).expanduser()
    cfg["path"] = str(pathlib.Path(path).expanduser())
    return cfg


def log(cfg: dict, line: str) -> None:
    cfg["log"].parent.mkdir(parents=True, exist_ok=True)
    with cfg["log"].open("a", encoding="utf-8") as out:
        out.write(f"{dt.datetime.now():%F %T} {line}\n")


def waiting() -> dict[str, int]:
    import hsdb

    rows = hsdb.db(
        f"SELECT bank_id, count(*) AS n FROM public.memory_units WHERE {WAITING} GROUP BY 1"
    )
    return {r["bank_id"]: int(r["n"]) for r in rows}


PORTS_FULL = errno.EADDRNOTAVAIL  # 49 on macOS: the localhost port pool has no free port


def retry_ports(call, cfg: dict, what: str, attempts: int = 12, wait: float = 10.0):
    """Call call(); while it raises EADDRNOTAVAIL (every localhost port is busy or in TIME_WAIT,
    as Synology Drive's recent-files loop did on 12-25) log, wait and try again."""
    for attempt in range(1, attempts + 1):
        try:
            return call()
        except OSError as error:
            if error.errno != PORTS_FULL or attempt == attempts:
                raise
            log(cfg, f"{what}: no free localhost port (Errno 49), retry {attempt} in {wait:.0f} s")
            time.sleep(wait)
    raise AssertionError("unreachable")


async def retry_ports_async(call, cfg: dict, what: str, attempts: int = 12, wait: float = 10.0):
    """The same for a callable that returns an awaitable."""
    for attempt in range(1, attempts + 1):
        try:
            return await call()
        except OSError as error:
            if error.errno != PORTS_FULL or attempt == attempts:
                raise
            log(cfg, f"{what}: no free localhost port (Errno 49), retry {attempt} in {wait:.0f} s")
            await asyncio.sleep(wait)
    raise AssertionError("unreachable")


def allowed(waiting_map: dict[str, int], excluded: list[str]) -> dict[str, int]:
    """Waiting facts of the banks the gateway consolidates: every bank but the excluded ones."""
    return {b: n for b, n in waiting_map.items() if b not in excluded and n > 0}


def stop_on_failure(code: str | None, row: int) -> str:
    """The stop reason after one failed call: a 401 or 403 at once, three failures in a row."""
    if code in ("401", "403"):
        return f"status {code}"
    return "three failures in a row" if row >= 3 else ""


def yuan(counts: dict, cfg: dict) -> float:
    return (counts["in"] * cfg["price_in"] + counts["out"] * cfg["price_out"]) / 1e6 * cfg["rate"]


def write_state(cfg: dict, **fields) -> None:
    path = cfg["state"]
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(fields), encoding="utf-8")
    tmp.replace(path)


def api_key(helper: str) -> str:
    """The key the host's apiKeyHelper prints. Claude Code 2.1.358 no longer calls apiKeyHelper
    from --settings (12-26 04:57: Not logged in), so the gateway hands the key over in
    ANTHROPIC_API_KEY, which the CLI accepts."""
    out = subprocess.run(helper, shell=True, capture_output=True, text=True, check=True).stdout
    return out.strip()


def load_api_env() -> None:
    """The running Hindsight API's own settings, for a second process beside it. Values are never
    printed."""
    pid = subprocess.run(
        ["/usr/sbin/lsof", "-tiTCP:9077", "-sTCP:LISTEN"],
        capture_output=True,
        text=True,
    ).stdout.split()[0]
    line = subprocess.run(
        ["/bin/ps", "eww", "-p", pid, "-o", "command="], capture_output=True, text=True
    ).stdout
    found = dict(
        re.findall(
            r"(?<= )(HINDSIGHT_API_[A-Z_0-9]+|HF_HUB_OFFLINE)=(.*?)(?= [A-Z_][A-Z_0-9]*=|$)",
            line,
        )
    )
    assert found.get("HINDSIGHT_API_DATABASE_URL", "").split(":")[0] in (
        "postgresql",
        "postgres",
        "pg0",
    ), "no database address"
    os.environ.update(found)


def night_module():
    """hindsight-night.py, for the one cancellation routine it already owns."""
    spec = importlib.util.spec_from_file_location("hindsight_night", HERE / "hindsight-night.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def take_over(cfg: dict) -> tuple[int, str]:
    """Cancel any consolidation the local fallback slice has running, and wait until each stops at
    its next checkpoint, so the gateway does not consolidate the same facts twice."""
    hn = night_module()
    ncfg = {
        "api_base": cfg["api_base"],
        "token_file": cfg["token_file"],
        "api_plist": cfg["api_plist"],
        "slice_minutes": cfg["minutes"],
    }
    return hn.cancel(ncfg, ["consolidation"], settle=True)


async def run(cfg: dict, names: list[str], todo: dict[str, int], c, state) -> None:
    from hindsight_api.engine.consolidation import run_consolidation_job
    from hindsight_api.engine.memory_engine import MemoryEngine
    from hindsight_api.engine.providers.claude_code_llm import ClaudeCodeLLM
    from hindsight_api.models import RequestContext

    bank_now = contextvars.ContextVar("bank", default=None)
    real, begun = ClaudeCodeLLM.call, time.time()

    async def guarded(self, *a, **k):
        assert bank_now.get() in names, "a call outside the named banks"
        if state["stop"]:
            raise asyncio.CancelledError
        try:
            got = await real(self, *a, **k)
        except asyncio.CancelledError:
            raise
        except Exception as error:  # noqa: BLE001 - counted, then re-raised to Hindsight
            code = re.search(r"\b(401|403|429|5\d\d)\b", str(error))
            c["failed"] += 1
            state["row"] += 1
            log(
                cfg,
                f"failure {type(error).__name__} {code and code[1]} {bank_now.get()}",
            )
            state["stop"] = stop_on_failure(code and code[1], state["row"]) or state["stop"]
            raise
        c["calls"] += 1
        state["row"] = 0
        c["in"] += got.usage.input_tokens
        c["out"] += got.usage.output_tokens
        if yuan(c, cfg) > cfg["cost_limit_yuan"]:
            state["stop"] = f"cost over {cfg['cost_limit_yuan']} yuan"
        return got

    ClaudeCodeLLM.call = guarded

    async def start_engine():
        fresh = MemoryEngine(run_migrations=False)
        assert (
            fresh._consolidation_llm_config.provider == "claude-code"
            and fresh._consolidation_llm_config.model == cfg["model"]
        )
        await fresh.initialize()
        return fresh

    engine = await retry_ports_async(start_engine, cfg, "engine init")
    log(cfg, f"engine ready after {time.time() - begun:.0f} s")
    gate = asyncio.Semaphore(cfg["at_once"])

    async def one(bank):
        async with gate:
            bank_now.set(bank)
            t = time.time()
            total = collections.Counter()  # a bank's own setting ends a round after a few facts
            while total["memories_processed"] + total["memories_failed"] < todo[bank]:
                got = await run_consolidation_job(engine, bank, RequestContext(internal=True))
                total.update({k: v for k, v in got.items() if isinstance(v, int)})
                if not got.get("memories_processed") and not got.get("memories_failed"):
                    break
            log(
                cfg,
                f"{bank} {time.time() - t:.0f} s {dict((k, v) for k, v in total.items() if v)} "
                f"{yuan(c, cfg):.2f} yuan so far",
            )

    async def watch(tasks):
        while not all(t.done() for t in tasks):
            await asyncio.sleep(2)
            if time.time() - begun > cfg["minutes"] * 60:
                state["stop"] = state["stop"] or "deadline"
            if time.time() - state["last"] > 120:
                state["last"] = time.time()
                log(
                    cfg,
                    f"calls {c['calls']} failed {c['failed']} {yuan(c, cfg):.2f} yuan",
                )
            if state["stop"]:
                [t.cancel() for t in tasks]
                return

    tasks = [asyncio.create_task(one(b)) for b in sorted(names, key=lambda b: -todo[b])]
    await asyncio.gather(watch(tasks), *tasks, return_exceptions=True)
    for t in tasks:
        if t.done() and not t.cancelled() and t.exception():
            state["stop"] = state["stop"] or "bank failed"
            log(
                cfg,
                f"bank failed: {type(t.exception()).__name__} {str(t.exception())[:200]}",
            )
    await engine.close()


def main() -> int:
    cfg = load(sys.argv[1])
    started = time.time()
    log(cfg, f"START gateway model={cfg['model']}")
    write_state(cfg, status="running", started=started, date=dt.datetime.now().strftime("%F"))
    before: dict[str, int] = {}
    todo: dict[str, int] = {}
    c = collections.Counter()
    state = {"row": 0, "stop": "", "last": time.time()}
    reason = ""
    try:
        before = retry_ports(waiting, cfg, "waiting")
        todo = allowed(before, cfg["excluded"])
        names = sorted(todo, key=lambda b: -todo[b])
        if names:
            os.umask(0o077)
            host = json.loads(cfg["claude_settings"].read_text(encoding="utf-8"))
            os.environ["ANTHROPIC_API_KEY"] = api_key(host["apiKeyHelper"])
            settings = cfg["state"].parent / "settings.json"
            settings.parent.mkdir(parents=True, exist_ok=True)
            settings.write_text(
                json.dumps(
                    {
                        "apiKeyHelper": host["apiKeyHelper"],
                        "env": {"ANTHROPIC_BASE_URL": host["env"]["ANTHROPIC_BASE_URL"]},
                    }
                ),
                encoding="utf-8",
            )
            try:
                load_api_env()
                for k in (
                    "CONSOLIDATION_LLM_EXTRA_BODY",
                    "OPERATION_VALIDATOR_EXTENSION",
                    "TENANT_EXTENSION",
                ):
                    os.environ.pop("HINDSIGHT_API_" + k, None)
                os.environ.update(
                    {
                        "HINDSIGHT_API_" + k: v
                        for k, v in {
                            "CONSOLIDATION_LLM_PROVIDER": "claude-code",
                            "CONSOLIDATION_LLM_MODEL": cfg["model"],
                            "CONSOLIDATION_LLM_REASONING_EFFORT": cfg["reasoning_effort"],
                            "CONSOLIDATION_LLM_MAX_CONCURRENT": str(cfg["at_once"]),
                            "LLM_MAX_CONCURRENT": str(cfg["at_once"]),
                            "CONSOLIDATION_MAX_MEMORIES_PER_ROUND": "0",
                            "LLM_CLAUDE_CODE_SETTINGS": str(settings),
                            "ENABLE_AUTO_CONSOLIDATION": "false",
                            "SKIP_LLM_VERIFICATION": "true",
                        }.items()
                    }
                )
                logging.basicConfig(
                    level=logging.WARNING, filename=cfg["log"].parent / "warnings.log"
                )
                cancelled, line = retry_ports(lambda: take_over(cfg), cfg, "take over")
                if cancelled:
                    log(cfg, f"took over from the local slice: {line}")
                asyncio.run(run(cfg, names, todo, c, state))
                reason = state["stop"]
            finally:
                settings.unlink(missing_ok=True)
        status = "ok" if not reason else "failed"
    except Exception as error:  # noqa: BLE001 - any failure hands the facts back to the local model
        status, reason = "failed", f"{type(error).__name__}: {str(error)[:200]}"
    try:
        after = retry_ports(waiting, cfg, "waiting")
    except Exception as error:  # noqa: BLE001 - the run is over; record it without a fresh count
        log(cfg, f"waiting after the run failed: {type(error).__name__}: {str(error)[:200]}")
        after = before
    cost = round(yuan(c, cfg), 2)
    write_state(
        cfg,
        status=status,
        started=started,
        finished=time.time(),
        date=dt.datetime.now().strftime("%F"),
        reason=reason,
        calls=c["calls"],
        failed=c["failed"],
        yuan=cost,
        waiting_before=sum(todo.values()),
        waiting_after=sum(allowed(after, cfg["excluded"]).values()),
    )
    log(
        cfg,
        f"DONE {status}{' ' + reason if reason else ''}: {c['calls']} calls, {c['failed']} failed, "
        f"{cost} yuan, {round((time.time() - started) / 60, 1)} min; waiting "
        f"{sum(todo.values())} -> {sum(allowed(after, cfg['excluded']).values())}; "
        f"kept back {[before.get(b, 0) for b in cfg['excluded']]} -> "
        f"{[after.get(b, 0) for b in cfg['excluded']]}",
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
