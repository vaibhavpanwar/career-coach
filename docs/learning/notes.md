# Python Concurrency & FastAPI Notes

## Table of Contents

1. How Python Executes Code
2. Process vs Thread vs Coroutine
3. Understanding the GIL
4. Multithreading
5. Multiprocessing
6. AsyncIO
7. Event Loop Deep Dive
8. Sync vs Async Execution
9. FastAPI Internals
10. Sync (`def`) vs Async (`async def`) Endpoints
11. When To Use What
12. Real-World Examples
13. Common Misconceptions
14. Interview Notes

---

# 1. How Python Executes Code

When you start a Python program:

```python
print("Hello")
```

The operating system creates a **process**.

Inside that process Python starts a **main thread**.

```text
Process
    |
    └── Main Thread
            |
            └── Python Code
```

Every line executes sequentially:

```python
print("A")
print("B")
print("C")
```

Output:

```text
A
B
C
```

The thread executes one instruction after another.

---

# 2. Process vs Thread vs Coroutine

This is the most important distinction.

## Process

A process is an independent running application.

Examples:

```text
Chrome
VSCode
Python
Spotify
```

Each has:

* Own memory
* Own resources
* Own Python interpreter

Example:

```text
Process A
Process B
Process C
```

They do not share memory by default.

---

## Thread

A thread is a unit of execution inside a process.

```text
Process
    |
    ├── Thread 1
    ├── Thread 2
    └── Thread 3
```

Threads share:

* Memory
* Variables
* Objects

Threads are lightweight compared to processes.

---

## Coroutine

A coroutine is an async function.

```python
async def get_user():
    pass
```

Calling it does not execute it immediately:

```python
coro = get_user()

print(coro)
```

Output:

```text
<coroutine object ...>
```

It must be scheduled by an event loop.

---

# 3. Understanding the GIL

GIL = Global Interpreter Lock

One Python process has one GIL.

Because of the GIL:

```text
Only one thread executes Python bytecode at a time.
```

Important:

The GIL mainly affects CPU-bound workloads.

---

Example:

```python
def heavy():
    for i in range(10**9):
        pass
```

Running this on multiple threads will not give true parallel execution.

---

# 4. Multithreading

Threading is useful when tasks spend time waiting.

Examples:

* HTTP requests
* Database calls
* Reading files
* Network operations

---

Example:

```python
import threading
import time

def task():
    time.sleep(5)
    print("Done")

t1 = threading.Thread(target=task)
t2 = threading.Thread(target=task)

t1.start()
t2.start()
```

Output:

```text
Done
Done
```

Approximately after 5 seconds.

---

Why?

Because sleeping releases execution.

---

Good for:

```text
I/O Bound Work
```

Examples:

* APIs
* Databases
* File access

---

Bad for:

```text
CPU Bound Work
```

Examples:

* Video encoding
* AI training
* Image processing

---

# 5. Multiprocessing

Multiprocessing creates multiple processes.

```python
from multiprocessing import Process
```

Example:

```python
from multiprocessing import Process

def work():
    print("Working")

p1 = Process(target=work)
p2 = Process(target=work)

p1.start()
p2.start()
```

---

Architecture:

```text
Process 1
    └── Python Interpreter

Process 2
    └── Python Interpreter
```

Each process has its own:

* Memory
* GIL
* Threads

---

Benefits:

True parallelism.

Perfect for:

```text
CPU Intensive Tasks
```

Examples:

* Machine Learning
* Image Processing
* Data Analysis
* Video Rendering

---

# 6. AsyncIO

AsyncIO provides concurrency using a single thread.

It works best for:

```text
I/O Bound Work
```

Examples:

* APIs
* Databases
* WebSockets
* External Services

---

Example:

```python
import asyncio

async def task():
    print("Start")

    await asyncio.sleep(5)

    print("End")

asyncio.run(task())
```

Output:

```text
Start
End
```

---

# 7. Event Loop Deep Dive

Event Loop is a scheduler.

It lives inside a thread.

Usually:

```text
Process
    |
    └── Main Thread
            |
            └── Event Loop
```

The event loop decides:

```text
Which coroutine runs?
Which coroutine pauses?
Which coroutine resumes?
```

---

Example:

```python
async def task1():
    await asyncio.sleep(5)

async def task2():
    await asyncio.sleep(5)
```

Execution:

```text
Run task1
Pause task1

Run task2
Pause task2

Wait

Resume task1
Resume task2
```

---

# What Does await Actually Do?

Example:

```python
await db.fetch()
```

This means:

```text
Pause me.
Resume me when result arrives.
```

The coroutine pauses.

The event loop runs something else.

---

# Important

Await does NOT mean:

```text
Create a new thread
```

Await does NOT mean:

```text
Run in parallel
```

Await means:

```text
Pause and let others run.
```

---

# 8. Sync vs Async Execution

## Sync

```python
def work():
    time.sleep(5)
```

Execution:

```text
Start
Wait 5 seconds
Finish
```

Thread is blocked.

---

## Async

```python
async def work():
    await asyncio.sleep(5)
```

Execution:

```text
Start
Pause
Run other tasks
Resume
Finish
```

Thread remains free.

---

# 9. FastAPI Internals

FastAPI runs on ASGI.

Usually:

```text
FastAPI
    ↓
Starlette
    ↓
AnyIO
    ↓
Uvicorn
```

---

Typical Startup:

```bash
uvicorn main:app
```

Creates:

```text
1 Worker Process
    |
    └── Main Thread
            |
            └── Event Loop
```

---

# 10. Sync Endpoints

Example:

```python
@app.get("/")
def users():
    time.sleep(5)

    return {}
```

This is synchronous.

---

FastAPI does NOT run this on the event loop.

Instead:

```text
Request
    ↓
Event Loop
    ↓
Thread Pool
    ↓
users()
```

---

Thread Pool

```text
Worker Process

Main Thread

Thread Pool
 ├── Thread 1
 ├── Thread 2
 ├── Thread 3
 └── Thread 4
```

---

If two requests arrive:

```python
def users():
    time.sleep(5)
```

Possible:

```text
Request A -> Thread 1
Request B -> Thread 2
```

Result:

```text
A -> 5 sec
B -> 5 sec
```

---

# 11. Async Endpoints

Example:

```python
@app.get("/")
async def users():
    await asyncio.sleep(5)

    return {}
```

Execution:

```text
Request A
Request B

Both pause

Both resume

Both complete
```

No thread pool required.

Everything runs through:

```text
Main Thread
    ↓
Event Loop
```

---

# 12. When To Use def vs async def

## Use def when

Using synchronous libraries.

Examples:

```python
requests
sqlalchemy sync
legacy code
```

Example:

```python
@app.get("/")
def users():
    return db.query(User).all()
```

---

## Use async def when

Using async libraries.

Examples:

```python
httpx.AsyncClient
asyncpg
sqlalchemy async
redis async
websockets
```

Example:

```python
@app.get("/")
async def users():
    users = await repo.get_users()

    return users
```

---

# Golden Rule

If your dependencies are sync:

```python
def endpoint():
```

If your dependencies are async:

```python
async def endpoint():
```

Do not force async.

---

# 13. Common Misconceptions

## Myth

Async = Faster

Wrong.

---

Async improves:

```text
Concurrency
```

Not raw CPU speed.

---

## Myth

await creates thread

Wrong.

No thread is created.

---

## Myth

async def means non-blocking

Wrong.

Example:

```python
async def bad():
    time.sleep(5)
```

Still blocks.

---

Correct:

```python
async def good():
    await asyncio.sleep(5)
```

---

## Myth

One worker = one thread

Wrong.

Example:

```text
1 Worker Process

Main Thread

Thread Pool
    ├── Thread 1
    ├── Thread 2
    ├── Thread 3
```

---

# 14. Interview Notes

## What is a process?

Independent running program with its own memory.

---

## What is a thread?

Execution unit inside a process.

---

## What is a coroutine?

Async function that can pause and resume.

---

## What is await?

Pause current coroutine and allow the event loop to run others.

---

## What is an event loop?

Scheduler responsible for managing coroutines.

---

## What is GIL?

Global Interpreter Lock allowing only one thread to execute Python bytecode at a time within a process.

---

## When to use threading?

I/O-bound work.

Examples:

* APIs
* Databases
* Files

---

## When to use multiprocessing?

CPU-bound work.

Examples:

* Machine Learning
* Data Processing
* Video Encoding

---

## When to use asyncio?

High concurrency I/O workloads.

Examples:

* FastAPI
* WebSockets
* External APIs

---

# Final Cheat Sheet

```text
CPU Bound
    ↓
Multiprocessing

I/O Bound + Sync Libraries
    ↓
Threading

I/O Bound + Async Libraries
    ↓
AsyncIO
```

```text
FastAPI

Sync Library
    ↓
def

Async Library
    ↓
async def
```

```text
Worker
    =
    Process

Thread Pool
    =
    Multiple Threads

Coroutine
    =
    Async Function

Event Loop
    =
    Coroutine Scheduler
```
