import os
import shlex
import signal
from scheduler import handle_command, scheduler
from memory import handle_memory
from storage import storage


class Job:
    def __init__(self, pid, command, background):
        self.pid = pid
        self.command = command
        self.background = background
        self.status = "Running"


jobs = {}
next_job_id = 1


def reap_jobs(signum=None, frame=None):
    # Only reap background jobs, since foreground jobs have their own wait.
    for job in list(jobs.values()):
        if job.background and job.status != "Done":
            while True:
                try:
                    pid, status = os.waitpid(job.pid, os.WNOHANG | os.WUNTRACED | os.WCONTINUED)
                except ChildProcessError:
                    break
                if pid == 0:
                    break
                if os.WIFSTOPPED(status):
                    job.status = "Stopped"
                elif os.WIFCONTINUED(status):
                    job.status = "Running"
                else:
                    job.status = "Done"
                    break


def show_jobs():
    for job_id, job in jobs.items():
        print(f"[{job_id}] {job.status}    {job.command}")


def get_job_id(args):
    if len(args) != 2:
        print(f"Usage: {args[0]} job_id")
        return None
    try:
        job_id = int(args[1])
    except ValueError:
        print("myshell: invalid job number")
        return None
    if job_id not in jobs or jobs[job_id].status == "Done":
        print("myshell: no such active job")
        return None
    return job_id


def foreground(args):
    job_id = get_job_id(args)
    if job_id is None:
        return
    job = jobs[job_id]
    job.background = False
    print(job.command, flush=True)
    try:
        if job.status != "Done":
            if job.status == "Stopped":
                os.kill(job.pid, signal.SIGCONT)
            pid, status = os.waitpid(job.pid, os.WUNTRACED)
            if os.WIFSTOPPED(status):
                job.status = "Stopped"
                job.background = True
                return
    except (ChildProcessError, ProcessLookupError):
        pass
    del jobs[job_id]

def background_job(args):
    job_id = get_job_id(args)
    if job_id is None:
        return

    job = jobs[job_id]

    try:
        os.kill(job.pid, signal.SIGCONT)
        job.background = True
        job.status = "Running"
        print(f"[{job_id}] {job.command}")
    except ProcessLookupError:
        print("myshell: process no longer exists")


def kill_job(args):
    job_id = get_job_id(args)
    if job_id is None:
        return
    job = jobs[job_id]
    job.background = False
    try:
        if job.status != "Done":
            # SIGKILL also works on stopped jobs or jobs ignoring SIGTERM.
            os.kill(job.pid, signal.SIGKILL)
            os.waitpid(job.pid, 0)
    except (ChildProcessError, ProcessLookupError):
        pass
    print(f"[{job_id}] Terminated {job.command}")
    del jobs[job_id]


def execute(args, background):
    global next_job_id
    try:
        pid = os.fork()
    except OSError as error:
        print(f"myshell: {error}")
        return
    if pid == 0:
        signal.signal(signal.SIGINT, signal.SIG_DFL)
        try:
            os.execvp(args[0], args)
        except FileNotFoundError:
            print(f"myshell: {args[0]}: command not found", flush=True)
        except OSError as error:
            print(f"myshell: {error}", flush=True)
        os._exit(1)
    elif background:
        command = " ".join(args)
        jobs[next_job_id] = Job(pid, command, True)
        print(f"[{next_job_id}] {pid} {command}")
        next_job_id += 1
        reap_jobs()
    else:
        os.waitpid(pid, 0)

def cleanup_jobs():
    signal.signal(signal.SIGCHLD, signal.SIG_DFL)
    reap_jobs()

    for job in jobs.values():
        if job.status != "Done":
            try:
                os.kill(job.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass

            try:
                os.waitpid(job.pid, 0)
            except ChildProcessError:
                pass

    jobs.clear()


def main():
    signal.signal(signal.SIGCHLD, reap_jobs)
    signal.signal(signal.SIGINT, signal.SIG_IGN)
    while True:
        reap_jobs()
        try:
            line = input("myshell> ").strip()
            args = shlex.split(line)
        except EOFError:
            break
        except ValueError as error:
            print(f"myshell: {error}")
            continue
        if not args:
            continue
        if args[0] != "history":
            storage.record_history(line)
        args = storage.expand_alias(args)
        background = args[-1] == "&" and line.endswith("&") and not line.endswith("\\&")
        if background:
            args.pop()
        if not args:
            continue
        if args[0] == "exit":
            break
        elif args[0] == "cd":
            try:
                if len(args) == 1:
                    os.chdir(os.environ["HOME"])
                elif len(args) == 2:
                    os.chdir(args[1])
                else:
                    print("Usage: cd [directory]")
            except OSError as error:
                print(f"myshell: cd: {error}")
        elif args[0] == "jobs":
            show_jobs()
        elif args[0] == "fg":
            foreground(args)
        elif args[0] == "bg":
            background_job(args)
        elif args[0] == "help":
            print("Built-in commands:")
            print("cd, exit, jobs, fg, bg, kill, help")
            print("submit, queue, policy, run, stats")
            print("memstat, alloc, free, memmap")
            print("fs, fsstat, history, alias, unalias, joblogs")
        elif args[0] == "kill":
            kill_job(args)
        elif storage.handle(args):
            pass
        elif args[0] == "run":
            had_jobs = bool(scheduler.pending)
            handle_command(args)
            if had_jobs:
                storage.record_jobs(scheduler.completed)
        elif handle_memory(args):
            pass
        elif handle_command(args):
            pass
        else:
            execute(args, background)
    cleanup_jobs()


if __name__ == "__main__":
    main()
