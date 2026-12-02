"""Entry point for the workstation's standard batch status and download scripts."""

from pathlib import Path
import sys

from run_teacher_benchmark import status


if __name__ == '__main__':
    status(Path(sys.argv[1]).resolve())
