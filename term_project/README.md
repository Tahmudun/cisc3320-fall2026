# PyShell OS

Tahmudun Nabi  
CISC 3320 - Operating Systems  
Professor Swann Thantsin

## Overview

PyShell OS combines five operating system concepts into a single Python command line program. It builds on the assignments completed throughout the semester and connects process management, scheduling, concurrency, memory management and file storage.

## Requirements

- Linux (tested on Debian)
- Python 3
- No external Python packages required

## Running the project

From the repository root:

```bash
cd term_project
python3 pyshell.py
```

Type `help` to see the available commands.

## Process management

The shell uses fork, exec and wait to execute Linux commands. Background jobs are tracked in a job table and can be resumed, terminated or brought into the foreground.

Example:

```
echo Hello
sleep 30 &
jobs
fg 1
```

## Scheduling and concurrency

The scheduler supports FCFS and Round Robin. Submitted jobs enter a shared queue protected by a lock and condition variable. A worker executes the jobs and records their waiting and turnaround times.

Example:

```
policy rr
submit sleep 0.4
submit sleep 0.3
queue
run
stats
```

Use `policy fcfs` to switch to FCFS.

## Memory management

The allocator uses first-fit placement, block splitting and coalescing. Scheduled jobs receive simulated memory blocks that are released when execution finishes.

```
alloc 100
alloc 200
memmap
free 0
free 100
memmap
memstat
```

The memstat command also displays actual Linux memory statistics from /proc/meminfo.

## File system

The toy file system uses a disk image containing 256 blocks of 256 bytes each. It supports directories, inodes, allocation bitmaps and direct and indirect block pointers.

```
fs mkdir /demo
fs write /demo/note Hello World
fs cat /demo/note
fs ls /demo
fs stat /demo/note
fsstat
fs check
```

Use `fs rm /demo/note` to remove the file.

The fs prefix distinguishes toy file system commands from ordinary Linux commands.

## Persistence

Command history, aliases and scheduling logs are stored inside the toy file system.

```
alias greet echo Hello
greet
history
joblogs
exit
```

Restart the shell and run greet, history and joblogs again to verify persistence.

The disk image is created automatically as pyshell.img. Set the PYSHELL_IMAGE environment variable to use a different image.

## Testing

Run the following from the term_project directory:

```bash
python3 test_queue.py
python3 test_scheduler.py
python3 test_memory.py
python3 test_integration.py
```

These tests cover concurrent queue access, scheduling order, measured execution statistics, first-fit allocation, coalescing, file system consistency and persistence across separate shell sessions.

## Source files

- pyshell.py - Shell and process management
- scheduler.py - FCFS and Round Robin scheduling
- job_queue.py - Thread-safe producer-consumer queue
- memory.py - Memory allocator and memory statistics
- toyfs.py - Block-based file system
- storage.py - Persistent history, aliases and job logs
- test_*.py - Automated tests

## Limitations

PyShell OS runs in user space rather than kernel space. Ordinary shell commands use fork and exec, while commands entered through submit use the scheduler.

The scheduler controls Linux processes using signals but does not replace the Linux kernel scheduler. The allocator simulates memory management rather than controlling physical memory.

The file system has a fixed capacity and is stored in a disk image. History and job logs are limited in size to avoid consuming the entire disk. The image is intended to be used by one shell instance at a time.

## Sources

CISC 3320 course lectures and Homework 2 through Homework 6.

Python standard library documentation:
https://docs.python.org/3/library/

Linux manual pages:
https://man7.org/linux/man-pages/
