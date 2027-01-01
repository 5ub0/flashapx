"""The steps of the FlashApx GitHub action: `prepare`, `install`, `run`, and `stop` after a cancelled run.

It installs FlashApx with the customer's CI key, runs it and shows its reports on GitHub. Standard library only.
"""

import base64
import hashlib
import json
import os
import platform
import re
import secrets
import shlex
import shutil
import signal
import subprocess
import sys
import tarfile
import time
import urllib.error
import urllib.request
from pathlib import Path
from xml.etree import ElementTree

CLI_ARCHIVE = "https://developer.salesforce.com/media/salesforce-cli/sf/channels/stable/sf-{}.tar.xz"
ANNOTATIONS = 10  # GitHub shows no more per step
ROWS = 100
COVERAGE_GOAL = 75
RAN = (0, 1, 2)  # exit codes of a run that reached the tests
STOP_SECONDS = 20  # how long a cancelled run may take to end
RELEASE_SECONDS = 5  # how long giving back the CI place may take after that


class Problem(Exception):
    """A reason to stop that the user can act on."""


def main(step):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace", line_buffering=True)
    try:
        return {"prepare": prepare, "install": install, "run": run, "stop": stop}[step]()
    except Problem as problem:
        print(command("error", str(problem), title="FlashApx"))
        return 1


# --- GitHub ---

def command(name, message, **properties):
    """A workflow command. https://docs.github.com/actions/reference/workflow-commands-for-github-actions"""
    def escape(value):
        return str(value).replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")

    listed = ",".join(
        f"{key}={escape(value).replace(':', '%3A').replace(',', '%2C')}"
        for key, value in properties.items() if value
    )
    return f"::{name}{' ' if listed else ''}{listed}::{escape(message)}"


def set_outputs(**values):
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as file:
        for name, value in values.items():
            end = f"end-{secrets.token_hex(8)}"
            file.write(f"{name.replace('_', '-')}<<{end}\n{value}\n{end}\n")


def text_input(name):
    return os.environ.get(f"INPUT_{name}", "").strip()


def secret(name):
    """A secret from the action's input, or from the environment variable FlashApx itself knows."""
    return text_input(name) or os.environ.get(f"FLASH_APX_{name}", "").strip()


# --- prepare ---

def prepare():
    if not secret("CI_KEY"):
        raise Problem(
            "The input ci-key is empty. Save the CI key of your FlashApx account page as a secret of this repository. "
            "GitHub gives no secrets to pull requests from forks and to Dependabot."
        )
    shard, merging = text_input("SHARD"), text_input("MERGE_SHARDS").lower() == "true"
    if shard and not re.fullmatch(r"[0-9]+/[0-9]+", shard):
        raise Problem(f"The input shard must look like 1/4, not {shard}.")
    if merging and (shard or text_input("TESTS")):
        raise Problem("With merge-shards no test runs, so shard and tests must be empty.")
    if shard and text_input("TESTS"):
        raise Problem("A shard is a part of all test classes, so tests must be empty.")
    project = Path(text_input("PROJECT") or ".").resolve()
    if not (project / "sfdx-project.json").is_file():
        raise Problem(f"There is no sfdx-project.json in {project}. Check out the repository first, or set the input project.")
    home = Path(os.environ["RUNNER_TEMP"]).resolve() / "flash-apx"
    folder = next(path for path in (home / f"run-{number}" for number in range(1, 1000)) if not path.exists())
    reports = folder / "reports"
    reports.mkdir(parents=True)
    signed_in = bool(secret("SFDX_AUTH_URL"))
    part = "org" if signed_in else shard.replace("/", "-of-") or ("some" if text_input("TESTS") else "all")
    # A public repository's cache can be read through a pull request of anyone. It gets nothing of the project's
    # setup, the license or the program: only the prepared grammar, which saves about a minute.
    private = os.environ.get("PRIVATE_REPOSITORY") == "true"
    kept = (home / "cache", home / "uv") if private else (home / "cache" / "grammar",)
    base = f"flash-apx-1-{os.environ['RUNNER_OS']}-{os.environ['RUNNER_ARCH']}-{'private' if private else 'public'}-"
    prefix = f"{base}{part}-{source_state(project, text_input('WORKSPACE'))}-"
    state = {
        "home": str(home), "project": str(project), "reports": str(reports), "shards": str(folder / "shards"),
        "workspace": text_input("WORKSPACE"), "tests": text_input("TESTS"), "shard": shard, "merging": merging,
        "arguments": text_input("ARGUMENTS"), "version": text_input("VERSION"), "index": text_input("INDEX_URL"),
        "signed_in": signed_in, "cache_prefix": prefix,
    }
    (folder / "state.json").write_text(json.dumps(state), encoding="utf-8")
    name = text_input("REPORTS_NAME") or "flash-apx-reports"
    set_outputs(
        state=folder / "state.json", reports=reports, shards=folder / "shards",
        junit=reports / "junit.xml", cobertura=reports / "cobertura.xml",
        artifact=f"{name}-{shard.replace('/', '-of-')}" if shard else name,
        cache_path="\n".join(map(str, kept)), cache_prefix=prefix,
        restore_keys="\n".join((prefix, f"{base}{part}-", base)),
    )
    return 0


def source_state(project, workspace):
    """A short name for the project's committed content and the packed workspace: a cache with it is complete."""
    git = subprocess.run(
        ["git", "-C", str(project), "rev-parse", "HEAD:./"], capture_output=True, text=True, check=False
    )
    state = git.stdout.strip() if git.returncode == 0 else os.environ.get("GITHUB_SHA", "")
    digest = hashlib.sha256(state.encode())
    if workspace and Path(workspace).is_file():
        digest.update(Path(workspace).read_bytes())
    return digest.hexdigest()[:16]


def load_state():
    return json.loads(Path(os.environ["STATE"]).read_text(encoding="utf-8"))


# --- install ---

def install():
    state = load_state()
    home = Path(state["home"])
    package = "flash-apx" + (f"=={state['version']}" if state["version"] else "")
    environment = {
        **os.environ,
        "UV_INDEX_FLASHAPX_USERNAME": "license",
        "UV_INDEX_FLASHAPX_PASSWORD": secret("CI_KEY"),
        "UV_TOOL_DIR": str(home / "tools"),
        "UV_TOOL_BIN_DIR": str(home / "bin"),
        "UV_CACHE_DIR": str(home / "uv"),
        "PATH": os.pathsep.join((str(home / "bin"), os.environ["PATH"])),  # else uv advises to add it
    }
    arguments = [
        "uv", "tool", "install", package, "--python", "3.14", "--no-config", "--index", f"flashapx={state['index']}",
    ]
    if not index_answers(state["index"], secret("CI_KEY")):
        # FlashApx still checks the license, and accepts the one saved by an earlier job for up to 3 days.
        print(f"{state['index']} can't be reached. Trying the copy that an earlier job left in the cache.")
        arguments.append("--offline")
    if subprocess.run(arguments, env=environment, check=False).returncode:
        raise Problem("FlashApx could not be installed. The lines above say why.")
    program = flash_apx(home)
    version = subprocess.run([program, "--version"], capture_output=True, text=True, check=True).stdout.split()[-1]
    set_outputs(cache_key=state["cache_prefix"] + version)
    if state["signed_in"] and not shutil.which("sf"):
        install_salesforce_cli(home)
    return 0


def index_answers(index, key):
    """Whether the package index can be reached. It must have the package: when an index doesn't, uv takes one of
    the same name from the public PyPI, where anyone can publish."""
    login = base64.b64encode(f"license:{key}".encode()).decode()
    request = urllib.request.Request(f"{index.rstrip('/')}/flash-apx/", headers={"Authorization": f"Basic {login}"})
    for pause in (2, 5, 0):
        try:
            with urllib.request.urlopen(request, timeout=20):
                return True
        except urllib.error.HTTPError as error:
            error.close()
            if error.code in (401, 403):
                raise Problem(
                    f"{index} refused the CI key. Compare the secret with the CI key on your FlashApx account page."
                ) from None
            if error.code < 500 and error.code != 429:
                raise Problem(f"{index} has no FlashApx package (HTTP {error.code}). Check the input index-url.") from None
        except OSError:
            pass
        time.sleep(pause)
    return False


def flash_apx(home):
    return str(Path(home) / "bin" / ("flash-apx.exe" if os.name == "nt" else "flash-apx"))


def install_salesforce_cli(home):
    """Unpack Salesforce's archive: on a Windows runner that takes 25 seconds, `npm install` over 4 minutes."""
    system = {"Windows": "win32", "Darwin": "darwin"}.get(platform.system(), "linux")
    processor = "arm64" if platform.machine().lower() in ("arm64", "aarch64") else "x64"
    print(f"Installing the Salesforce CLI ({system}-{processor}), because sfdx-auth-url is set.")
    try:
        with (
            urllib.request.urlopen(CLI_ARCHIVE.format(f"{system}-{processor}"), timeout=60) as answer,
            tarfile.open(fileobj=answer, mode="r|xz") as archive,
        ):
            # Its links are only shortcuts for npm, and Windows lets only some users create links.
            archive.extractall(home, (item for item in archive if not item.issym()), filter="data")
    except (OSError, tarfile.TarError) as error:
        raise Problem(
            f"The Salesforce CLI could not be installed ({error}). Install it in a step before this one: "
            "npm install --global @salesforce/cli"
        ) from error


# --- run ---

def run():
    state = load_state()
    home, reports = Path(state["home"]), Path(state["reports"])
    junit, cobertura = reports / "junit.xml", reports / "cobertura.xml"
    outputs = ["--junit", str(junit), "--cobertura", str(cobertura)]
    if state["merging"]:
        Path(state["shards"]).mkdir(exist_ok=True)
        arguments = ["merge-reports", state["shards"], *outputs]
    else:
        arguments = ["run", *(state["tests"].split() or ["--all"]), "--ci", "--project", state["project"], *outputs]
        for option in ("shard", "workspace"):
            if state[option]:
                arguments += [f"--{option}", state[option]]
        arguments += shlex.split(state["arguments"])
    environment = {name: value for name, value in os.environ.items() if not name.startswith("INPUT_")}
    environment |= {
        "FLASH_APX_CI_KEY": secret("CI_KEY"), "FLASH_APX_SFDX_AUTH_URL": secret("SFDX_AUTH_URL"),
        "FLASH_APX_CACHE": str(home / "cache"), "PYTHONUNBUFFERED": "1", "PYTHONUTF8": "1",
        "PATH": os.pathsep.join((*([str(home / "sf" / "bin")] if (home / "sf").is_dir() else []), os.environ["PATH"])),
    }
    if state["signed_in"]:
        # FlashApx signs in within a temporary folder. The runner empties this one, also after a killed job.
        temporary = Path(state["reports"]).with_name("tmp")
        temporary.mkdir(exist_ok=True)
        environment |= dict.fromkeys(("TMPDIR", "TEMP", "TMP"), str(temporary))
    code, last = show([flash_apx(home), *arguments], environment, running_file(state))
    results = read_results(junit) if code in RAN else None
    if results is None:
        reason = " ".join(last) or "The log says why."
        print(command("error", reason, title="No Apex test ran"))
        summary = f"### FlashApx: no Apex test ran\n\n{cell(reason)}\n"
        set_outputs(exit_code=code)
    else:
        whole = not state["shard"] and not state["tests"]
        rates = read_coverage(cobertura) if whole else None
        annotate(results["problems"])
        summary = summarize(results, rates, state["shard"])
        set_outputs(
            exit_code=code, tests=results["tests"], failed=len(results["problems"]),
            coverage=f"{rates['total']:.1f}" if rates else "",
            save_cache="false" if state["merging"] else "true",
        )
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as file:
        file.write(summary)
    return code


def show(arguments, environment, running):
    """Run FlashApx and pass its output on. Returns its exit code and the last lines it printed. Text of a test could
    look like a workflow command, so GitHub reads none until the run is over."""
    token, last = secrets.token_hex(16), []
    print(f"::stop-commands::{token}")
    try:
        with subprocess.Popen(
            arguments, env=environment, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, encoding="utf-8", errors="replace",
        ) as process:
            running.write_text(str(process.pid), encoding="utf-8")
            for line in process.stdout:
                print(line, end="")
                if line.strip():
                    last = [*last[-2:], line.strip()]
        running.unlink(missing_ok=True)
    finally:
        print(f"\n::{token}::")
    return process.returncode, last


# --- stop ---

def running_file(state):
    """Holds the process id of FlashApx while it runs."""
    return Path(state["reports"]).with_name("running")


def stop():
    """After a cancelled run: end FlashApx, so that it gives its CI place back. GitHub ends only the shell of the
    step. FlashApx runs on until the job is over, and is then killed together with its process that would give the
    place back, so the next job would wait 5 minutes for the server to free it."""
    try:
        process = int(running_file(load_state()).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return 0  # it had not started, or had ended
    print("Ending FlashApx, so that the next job gets this one's CI place.")
    if os.name == "nt":
        # Its process beside it notices the end, and gives the place back.
        subprocess.run(
            ["taskkill", "/F", "/PID", str(process), "/FI", "IMAGENAME eq flash-apx.exe"], capture_output=True, check=False
        )
        time.sleep(RELEASE_SECONDS)
        return 0
    for number, seconds in ((signal.SIGINT, STOP_SECONDS), (signal.SIGKILL, RELEASE_SECONDS)):
        if not is_flash_apx(process):
            return 0
        os.kill(process, number)
        end = time.monotonic() + seconds
        while time.monotonic() < end and is_flash_apx(process):
            time.sleep(0.2)
    time.sleep(RELEASE_SECONDS)
    return 0


def is_flash_apx(process):
    """Whether the process still runs, and its number was not given to another program."""
    found = subprocess.run(["ps", "-p", str(process), "-o", "stat=,args="], capture_output=True, text=True, check=False)
    return "flash-apx" in found.stdout and not found.stdout.startswith("Z")


def read_results(path):
    """The counts of a JUnit file, and every test that did not pass."""
    if not path.is_file():
        return None
    root = ElementTree.parse(path).getroot()
    problems = []
    for case in root.iter("testcase"):
        for kind in ("failure", "error"):
            found = case.find(kind)
            if found is not None:
                name = f"{case.get('classname')}.{case.get('name')}"
                line = re.search(rf"^{re.escape(name)} on line ([0-9]+)", found.text or "", re.MULTILINE)
                problems.append({
                    "name": name, "kind": kind, "message": found.get("message") or "", "file": case.get("file"),
                    "line": line[1] if line else None,
                })
    return {
        "tests": int(root.get("tests")), "skipped": int(root.get("skipped", 0)),
        "seconds": float(root.get("time", 0)), "problems": problems,
    }


def read_coverage(path):
    """The project's coverage in percent, and the classes and triggers below Salesforce's goal."""
    if not path.is_file():
        return None
    root = ElementTree.parse(path).getroot()
    if not int(root.get("lines-valid", 0)):
        return None
    rates = [(100 * float(item.get("line-rate")), item.get("name")) for item in root.iter("class")]
    return {
        "total": 100 * int(root.get("lines-covered")) / int(root.get("lines-valid")),
        "low": sorted(rate for rate in rates if rate[0] < COVERAGE_GOAL),
    }


def annotate(problems):
    for problem in problems[:ANNOTATIONS]:
        print(command(
            "error", problem["message"], file=problem["file"], line=problem["line"], title=problem["name"]
        ))


def cell(text, limit=300):
    """Text of a test as plain text in a Markdown table."""
    text = " ".join(text.split())
    text = text[:limit] + (" ..." if len(text) > limit else "")
    return re.sub(r"([\\`*_{}\[\]<>#|~@])", r"\\\1", text)


def summarize(results, rates, shard):
    count, failed, skipped = results["tests"], len(results["problems"]), results["skipped"]
    title = f"{failed:,} of {count:,} Apex tests did not pass" if failed else f"{count - skipped:,} of {count:,} Apex tests passed"
    minutes, seconds = divmod(round(results["seconds"]), 60)
    facts = [("Part", shard)] if shard else []
    facts += [("Passed", f"{count - failed - skipped:,}"), ("Not passed", f"{failed:,}"), ("Skipped", f"{skipped:,}")]
    if rates:
        facts.append(("Code coverage", f"{rates['total']:.1f}%"))
    facts.append(("Time", f"{minutes}m {seconds:02d}s"))
    lines = [f"### FlashApx: {title}", "", *table([name for name, _ in facts], [[value for _, value in facts]])]
    if failed:
        rows = [[cell(problem["name"]), cell(problem["message"])] for problem in results["problems"]]
        lines += ["#### Not passed", "", *table(["Test", "Message"], rows)]
    if rates and rates["low"]:
        rows = [[cell(name), f"{rate:.1f}%"] for rate, name in rates["low"]]
        lines += [
            f"<details><summary>{len(rows)} classes and triggers below {COVERAGE_GOAL}% coverage</summary>", "",
            *table(["Name", "Coverage"], rows), "</details>", "",
        ]
    return "\n".join(lines) + "\n"


def table(names, rows):
    lines = [names, ["---"] * len(names), *rows[:ROWS]]
    more = [f"{len(rows) - ROWS:,} more are in the report files.", ""] if len(rows) > ROWS else []
    return [*(f"| {' | '.join(line)} |" for line in lines), "", *more]


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
