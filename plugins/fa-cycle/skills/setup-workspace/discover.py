"""List the repos of Azure DevOps organizations and GitHub owners.

Reads them with `az` and `gh`, which must be signed in already. Nothing is
cloned, and no token is asked for, printed or stored.

Usage:
    discover.py --out <file> [--ado <org>...] [--gh <owner>...]

At least one organization or owner is required. The file is JSON:

    {"repos": [{"source", "org", "project", "name", "url", "ssh_url",
                "archived", "empty"}],
     "failed": [{"source", "reason"}]}

A source is "ado:<org>" or "gh:<owner>". If the file exists, the repos of each
source that was read now are replaced and all others stay, also those of a
source that failed now. They are sorted by source, then name. "failed" has only
the failures of this run.

Prints one line per source:
    SOURCE: <source> <n> repos
    FAILED: <source> <reason>

Exit code: 0 if all sources were read, 1 if some failed, 2 on bad usage or an
--out file that can't be used (it is left as it is).
"""
import argparse
import json
import locale
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
from urllib.parse import unquote

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "map-dependencies"))
from depmap import emit  # noqa: E402

TIMEOUT = 300  # seconds, per call
ADO_PAGE = 100
GH_LIMIT = 10000
ORG_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]*")
PROJECT_ID = re.compile(r"[0-9A-Fa-f-]+")
PAGE_TOKEN = re.compile(r"[A-Za-z0-9][A-Za-z0-9+/=_.-]*")
TEXT_FIELDS = ("source", "org", "project", "name", "url", "ssh_url")
FLAG_FIELDS = ("archived", "empty")

# The user info goes up to the last @ before the first slash, so that nothing of
# a password with an @, # or ? in it is left.
USER_INFO = re.compile(r"^(\s*https?://)[^/]*@", re.IGNORECASE)
# (form, the kind of the path after it); the first group, if any, is the organization.
URL_FORMS = (
    (re.compile(r"https://dev\.azure\.com/([^/]+)/(.+)", re.IGNORECASE), "ado"),
    (re.compile(r"https://([a-z0-9-]+)\.visualstudio\.com/(?:DefaultCollection/)?(.+)",
                re.IGNORECASE), "ado"),
    (re.compile(r"git@ssh\.dev\.azure\.com:v3/([^/]+)/(.+)", re.IGNORECASE), "ado-ssh"),
    # The older form; the user is the organization, which the path has too.
    (re.compile(r"[^/@:]+@vs-ssh\.visualstudio\.com:v3/([^/]+)/(.+)", re.IGNORECASE), "ado-ssh"),
    (re.compile(r"(?:https://github\.com/|git@github\.com:|ssh://git@github\.com/)(.+)",
                re.IGNORECASE), "github"),
)


class SourceFailed(Exception):
    """A source could not be read; the text is the reason."""


def strip_user(url):
    """The URL without the user info, if it is an http(s) URL; any other form as it is."""
    return USER_INFO.sub(r"\1", url)


def repo_key(url):
    """The same key for all URL forms of one repo; None if it is not such a URL.

    ado/<org>/<project>/<repo> or github/<owner>/<repo>, in lower case.
    """
    url = strip_user(url.strip()).rstrip("/")
    if "?" in url or "#" in url:
        return None
    for form, kind in URL_FORMS:
        match = form.fullmatch(url)
        if match:
            break
    else:
        return None
    parts = [unquote(p).casefold() for group in match.groups() for p in group.split("/")]
    if kind == "github":
        if parts[-1].endswith(".git"):
            parts[-1] = parts[-1][:-len(".git")]
        names, count = ["github"] + parts, 3
    else:
        if kind == "ado":
            if len(parts) < 3 or parts[-2] != "_git":
                return None
            del parts[-2]
            if len(parts) == 2:  # no project in the URL: it has the repo's name
                parts.append(parts[-1])
        names, count = ["ado"] + parts, 4
    # A name can't contain a slash; an encoded one would make two keys look alike.
    if len(names) != count or any(not n or "/" in n for n in names):
        return None
    return "/".join(names)


def replace_file(path, content):
    """Replace the file in one move, so a crash never leaves half a file."""
    folder, name = os.path.split(os.path.abspath(path))
    handle, tmp = tempfile.mkstemp(prefix=name + ".", suffix=".tmp", dir=folder)
    try:
        with os.fdopen(handle, "wb") as f:
            f.write(content)
        os.replace(tmp, path)
    except BaseException:
        os.remove(tmp)
        raise


def write_json(path, data):
    text = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    replace_file(path, text.encode("utf-8", "replace"))


def find_program(name):
    path = shutil.which(name)
    # On Windows, which also looks in the current folder, and that result is relative.
    if not path or not os.path.isabs(path):
        raise SourceFailed(f"{name} not found")
    return path


def stop_process(process):
    """Stop the process and its children, which would go on working without it.

    It must have been started with start_new_session=True.
    """
    if os.name == "nt":
        taskkill = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32",
                                "taskkill.exe")
        try:
            subprocess.run([taskkill, "/T", "/F", "/PID", str(process.pid)],
                           stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                           stderr=subprocess.DEVNULL)
        except OSError:
            pass
    else:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except (ProcessLookupError, PermissionError):
            pass
    process.kill()


def run_program(command, timeout=TIMEOUT):
    """The output, as bytes; SourceFailed if the program fails."""
    # Files, not pipes: a child that outlives the program would keep a pipe open, and
    # we would wait for it.
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        try:
            # Its own session, so that its children can be stopped too: az is a .cmd file
            # on Windows, which starts the real program.
            process = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=out,
                                       stderr=err, start_new_session=True)
        except (OSError, ValueError) as e:  # ValueError: a null character in an argument
            raise SourceFailed(f"can't be started: {e}") from None
        try:
            code = process.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            raise SourceFailed(f"timed out after {timeout} seconds") from None
        finally:  # also after Ctrl+C
            if process.poll() is None:
                stop_process(process)
                process.wait()
        if code != 0:
            err.seek(0)
            lines = _decode(err.read()).splitlines()
            raise SourceFailed(next((line.strip() for line in lines if line.strip()),
                                    f"exit code {code}"))
        out.seek(0)
        return out.read()


def _decode(data):
    """az on Windows writes in the system's code page when its output is not a console."""
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError:
        return data.decode(locale.getpreferredencoding(False), "replace")


def _read_json(program, *args):
    output = run_program([find_program(program), *args])
    try:
        return json.loads(_decode(output))
    except (ValueError, RecursionError):
        raise SourceFailed(f"{program} printed no valid JSON") from None


def _object_list(program, found):
    if not isinstance(found, list) or not all(isinstance(item, dict) for item in found):
        raise SourceFailed(f"{program} printed unexpected data")
    return found


def _read_list(program, *args):
    """The list of objects that the program prints as JSON."""
    return _object_list(program, _read_json(program, *args))


def _is_repo(value):
    return (isinstance(value, dict)
            and all(isinstance(value.get(k), str) for k in TEXT_FIELDS)
            and all(isinstance(value.get(k), bool) for k in FLAG_FIELDS)
            and bool(value["name"] and value["url"]))


def _checked(program, repos):
    if not all(_is_repo(r) for r in repos):
        raise SourceFailed(f"{program} printed unexpected data")
    return repos


def _read_projects(url, options):
    """All projects of the organization.

    Paged by continuation token: some organizations ignore --skip and send the
    first page each time.
    """
    projects, seen, more = [], set(), ()
    while True:
        page = _read_json("az", "devops", "project", "list", "--org", url,
                          "--top", str(ADO_PAGE), *more, *options)
        token = None
        if isinstance(page, dict):
            page, token = page.get("value"), page.get("continuationToken")
        projects += _object_list("az", page)
        if token is None or token == "":
            return projects
        # Like a project's id, the token goes through the command shell on Windows.
        if not isinstance(token, str) or not PAGE_TOKEN.fullmatch(token):
            raise SourceFailed("az printed unexpected data")
        if token in seen:
            raise SourceFailed("az sent the same page of projects again")
        seen.add(token)
        more = ("--continuation-token", token)


def read_ado(org):
    """The repos of an Azure DevOps organization."""
    url = f"https://dev.azure.com/{org}"
    options = ("--detect", "false", "--only-show-errors", "-o", "json")
    repos = []
    for project in _read_projects(url, options):
        # The id goes through the command shell on Windows, so it must be one.
        project_id = project.get("id")
        if not isinstance(project_id, str) or not PROJECT_ID.fullmatch(project_id):
            raise SourceFailed("az printed unexpected data")
        for repo in _read_list("az", "repos", "list", "--org", url, "--project", project_id,
                               *options):
            repos.append({"source": f"ado:{org}", "org": org, "project": project.get("name"),
                          "name": repo.get("name"),
                          "url": strip_user(str(repo.get("remoteUrl") or "")),
                          "ssh_url": repo.get("sshUrl") or "",
                          "archived": bool(repo.get("isDisabled")),
                          "empty": not repo.get("defaultBranch")})
    return _checked("az", repos)


def read_gh(owner):
    """The repos of a GitHub user or organization."""
    found = _read_list("gh", "repo", "list", owner, "--limit", str(GH_LIMIT),
                       "--json", "name,url,sshUrl,isArchived,isEmpty")
    if len(found) >= GH_LIMIT:
        raise SourceFailed("limit reached")
    return _checked("gh", [
        {"source": f"gh:{owner}", "org": owner, "project": "", "name": repo.get("name"),
         "url": strip_user(str(repo.get("url") or "")), "ssh_url": repo.get("sshUrl") or "",
         "archived": bool(repo.get("isArchived")), "empty": bool(repo.get("isEmpty"))}
        for repo in found])


def _sort_key(repo):
    """By source, then name, without case; the rest makes the order always the same."""
    fields = [repo[k] for k in ("source", "name", "project", "url", "ssh_url")]
    return [f.casefold() for f in fields], fields


def load_repos(path):
    """The repos in an earlier --out file, or [] if there is none.

    OSError if it can't be read, ValueError if it is not valid.
    """
    try:
        with open(path, encoding="utf-8-sig") as f:
            data = json.load(f)
    except FileNotFoundError:
        return []
    except RecursionError:
        raise ValueError("nested too deeply") from None
    if (not isinstance(data, dict) or not isinstance(data.get("failed"), list)
            or not isinstance(data.get("repos"), list)
            or not all(_is_repo(r) for r in data["repos"])):
        raise ValueError("not a list of repos")
    return data["repos"]


def _org_name(text):
    if not ORG_NAME.fullmatch(text):
        raise argparse.ArgumentTypeError(f"not a valid name: {text!r}")
    return text


def main(argv):
    ap = argparse.ArgumentParser(prog="discover.py", allow_abbrev=False)
    ap.add_argument("--out", required=True, metavar="<file>")
    ap.add_argument("--ado", nargs="+", action="extend", type=_org_name, default=[],
                    metavar="<org>")
    ap.add_argument("--gh", nargs="+", action="extend", type=_org_name, default=[],
                    metavar="<owner>")
    args = ap.parse_args(argv)  # exits with 2 on bad usage
    # The names are compared without case, as both services do. A name given twice is read once.
    sources = {}
    for prefix, read, names in (("ado", read_ado, args.ado), ("gh", read_gh, args.gh)):
        for name in names:
            sources.setdefault(f"{prefix}:{name}".casefold(), (f"{prefix}:{name}", read, name))
    if not sources:
        ap.error("give at least one --ado or --gh")
    if not os.path.isdir(os.path.dirname(os.path.abspath(args.out))):
        ap.error(f"the folder of --out does not exist: {args.out}")
    try:
        old = load_repos(args.out)
    except (OSError, ValueError) as e:
        ap.error(f"can't use {args.out}: {e}")

    repos, failed, done = [], [], set()
    for key, (source, read, name) in sources.items():
        try:
            found = read(name)
        except SourceFailed as e:
            failed.append({"source": source, "reason": str(e)})
            emit(f"FAILED: {source} {e}")
            continue
        repos += found
        done.add(key)
        emit(f"SOURCE: {source} {len(found)} repos")
    kept = [r for r in old if r["source"].casefold() not in done]
    try:
        write_json(args.out, {"repos": sorted(kept + repos, key=_sort_key), "failed": failed})
    except OSError as e:
        ap.error(f"can't write {args.out}: {e}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
