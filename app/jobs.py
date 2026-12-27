"""Steps run from the GUI: each as its own `python main.py <step>` process, so a crash or a stop never takes the
server down and the model's GPU memory is freed when the step ends. One run at a time per collection.
"""
import subprocess
import sys
import threading
from collections import deque
from pathlib import Path

MAIN = Path(__file__).resolve().parent.parent / "main.py"
ERROR_LINES = 12  # lines of a failed step's output kept as its error


class Job:
    """Some steps run one after another on a collection, with the last line each printed (its progress) and, when
    one fails, its last lines (the error)."""

    def __init__(self, steps, config, args=()):
        self.steps, self.config, self.args = steps, str(config), list(args)
        self.step, self.line, self.error, self.running = steps[0], "starting", "", True
        threading.Thread(target=self.run, daemon=True).start()

    def run(self):
        """Run every step in turn; stop at the first that fails and keep its last words as the error."""
        for step in self.steps:
            self.step = step
            proc = subprocess.Popen([sys.executable, str(MAIN), step, "-c", self.config, *self.args], cwd=MAIN.parent,
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            tail = deque(maxlen=ERROR_LINES)
            for line in proc.stdout:
                if line.strip() and "warn" not in line.lower():
                    self.line = line.strip()
                    tail.append(line.rstrip())
            if proc.wait() != 0:
                self.error, self.running = "\n".join(tail) or "it stopped without a message", False
                return
        self.running = False

    def state(self):
        """Where the job is, for the page."""
        return {"step": self.step, "line": self.line, "error": self.error, "running": self.running}


class Jobs:
    """The jobs of every collection, by collection name."""

    def __init__(self):
        self.jobs = {}

    def start(self, name, steps, config, args=()):
        """Run steps on the collection, each with the extra command-line args; ValueError when it already has a job
        running."""
        if self.busy(name):
            raise ValueError(f"{name} is already running {self.jobs[name].step}")
        self.jobs[name] = Job(steps, config, args)

    def rename(self, name, new_name):
        """Keep a renamed collection's last job under its new name."""
        if name != new_name and name in self.jobs:
            self.jobs[new_name] = self.jobs.pop(name)

    def busy(self, name):
        """True while the collection has a job running: its images are being written, so it is not reviewed."""
        return name in self.jobs and self.jobs[name].running

    def state(self, name):
        """The collection's last job, or None."""
        return self.jobs[name].state() if name in self.jobs else None
