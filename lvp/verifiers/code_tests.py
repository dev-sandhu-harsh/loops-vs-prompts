import os
import signal
import subprocess
import sys
import tempfile
from dataclasses import dataclass

OK_SENTINEL = "__LVP_OK__"


@dataclass
class ExecResult:
    passed: bool
    feedback: str
    error_kind: str   # pass | assert | exception | syntax | timeout | empty


def _limit_preexec(mem_bytes, cpu_seconds):
    def apply():
        os.setsid()
        import resource
        for res, soft in ((resource.RLIMIT_CPU, cpu_seconds),
                          (resource.RLIMIT_AS, mem_bytes)):
            try:
                resource.setrlimit(res, (soft, soft))
            except (ValueError, OSError):
                pass  # macOS may refuse RLIMIT_AS; the wall-clock timeout still bounds runs
    return apply


def _assemble(model_code, problem_prompt, entry_point, check_src):
    return (
        problem_prompt + "\n\n"          # imports and the original signature/docstring
        + model_code + "\n\n"            # candidate implementation overrides the stub
        + check_src + "\n\n"
        + f"check({entry_point})\n"
        + f"print({OK_SENTINEL!r})\n"
    )


def run_tests(model_code, problem_prompt, entry_point, check_src,
              timeout_s=10, mem_mb=2048, feedback_chars=1200):
    if not model_code.strip():
        return ExecResult(False, "No code was produced.", "empty")

    source = _assemble(model_code, problem_prompt, entry_point, check_src)
    workdir = tempfile.mkdtemp(prefix="lvp_exec_")
    path = os.path.join(workdir, "candidate.py")
    with open(path, "w") as fh:
        fh.write(source)

    proc = subprocess.Popen(
        [sys.executable, "-I", path],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, cwd=workdir,
        preexec_fn=_limit_preexec(mem_mb * 1024 * 1024, int(timeout_s) + 1),
    )
    try:
        out, err = proc.communicate(timeout=timeout_s)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
        except ProcessLookupError:
            pass
        proc.communicate()
        _cleanup(path, workdir)
        return ExecResult(False, f"Execution timed out after {timeout_s}s.", "timeout")

    _cleanup(path, workdir)

    if proc.returncode == 0 and OK_SENTINEL in out:
        return ExecResult(True, "", "pass")

    feedback = (err or out or "Program exited without passing the tests.").strip()
    feedback = feedback[-feedback_chars:]
    if "SyntaxError" in err:
        kind = "syntax"
    elif "AssertionError" in err:
        kind = "assert"
    else:
        kind = "exception"
    return ExecResult(False, feedback, kind)


def run_raw(source, timeout_s=10, mem_mb=2048, feedback_chars=1200):
    """Run an arbitrary assembled script in the sandbox. Pass = clean exit (rc 0).

    Used for MBPP-style tests whose asserts call the function by its real name.
    """
    workdir = tempfile.mkdtemp(prefix="lvp_raw_")
    path = os.path.join(workdir, "script.py")
    with open(path, "w") as fh:
        fh.write(source)
    proc = subprocess.Popen([sys.executable, "-I", path], stdout=subprocess.PIPE,
                            stderr=subprocess.PIPE, text=True, cwd=workdir,
                            preexec_fn=_limit_preexec(mem_mb * 1024 * 1024, int(timeout_s) + 1))
    try:
        out, err = proc.communicate(timeout=timeout_s)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
        except ProcessLookupError:
            pass
        proc.communicate()
        _cleanup(path, workdir)
        return ExecResult(False, f"timed out after {timeout_s}s", "timeout")
    _cleanup(path, workdir)
    if proc.returncode == 0:
        return ExecResult(True, "", "pass")
    return ExecResult(False, (err or out).strip()[-feedback_chars:], "exception")


def _cleanup(path, workdir):
    try:
        os.remove(path)
        os.rmdir(workdir)
    except OSError:
        pass
