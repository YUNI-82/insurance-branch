"""사무실 PC 작업 스케줄러용: GitHub 서버에서 막히는 근로복지공단 자료만 받아 올린다."""
import os, subprocess, sys, datetime

os.chdir(os.path.dirname(os.path.abspath(__file__)))
log = open("update.log", "w", encoding="utf-8")
env = {**os.environ, "PYTHONIOENCODING": "utf-8", "GIT_TERMINAL_PROMPT": "0"}


def run(*cmd):
    r = subprocess.run(cmd, env=env, capture_output=True, encoding="utf-8", errors="replace",
                       timeout=900, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    log.write(f"$ {' '.join(cmd[-4:])}\n{r.stdout}{r.stderr}")
    log.flush()
    if r.returncode:
        sys.exit(r.returncode)


log.write(f"{datetime.datetime.now():%Y-%m-%d %H:%M}\n")
run("git", "checkout", "--", "data.json", "dept.json")
run("git", "pull", "--rebase")
run(sys.executable.replace("pythonw.exe", "python.exe"), "dept.py", "comwel.or.kr")
run("git", "add", "dept.json")
if subprocess.run(["git", "diff", "--cached", "--quiet"], creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).returncode:
    run("git", "commit", "-m", "근로복지공단 부서 자료 갱신(PC)")
    run("git", "push")
log.write("완료\n")
