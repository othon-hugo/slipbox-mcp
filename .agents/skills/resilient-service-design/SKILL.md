---
name: resilient-service-design
description: Comprehensive, language-agnostic standard for designing resilient, defensive, fail-fast services across Python, TypeScript, Go, Java, C, and similar languages. Covers fail-fast invariant-enforcing initialization, explicit lifecycle state machines, context and cancellation propagation, structured concurrency with no orphaned tasks or goroutines, atomic multi-step operations with rollback handlers, idempotent and backoff-aware retries, blast-radius containment for destructive operations, safe and bounded subprocess execution (no command injection, no unbounded resource use), actionable context-enriched error handling, correlated structured logging, and centralized invariants with targeted non-full-scan data access. Use this skill any time a component, constructor, subprocess call, retry loop, cleanup routine, or service lifecycle is being designed, reviewed, or hardened against failure — even if the user never says "resilient" or "defensive" explicitly.
---

# Resilient Service Design & Defensive Engineering

## Overview

Software systems must be **correct by construction**, **lifetime-bound**, **state-safe**, **resilient to intermediate failures**, **safe to retry**, and **safe against catastrophic blast radius expansion**. This skill establishes universal, language-agnostic standards for building defensive, observable, and fail-fast services across Python, TypeScript, Go, Java, and C.

Assume every dependency will eventually be slow, every subprocess will eventually misbehave, every network call will eventually be retried, and every operator will eventually run this code against production by mistake. The rules below exist to make each of those inevitabilities survivable rather than catastrophic.

---

## Table of Contents

**Part I — Construction & Lifecycle Integrity**

1. Fail-Fast & Invariant-Enforcing Initialization
2. Explicit Lifecycle State Machines

**Part II — Concurrency, Cancellation & Time Budgets** 3. Lifetime, Context & Cancellation Propagation 4. Structured Concurrency: No Orphaned Tasks

**Part III — Multi-Step Operations & Retry Safety** 5. Atomic Multi-Step Operations & Rollback Handlers 6. Idempotent, Backoff-Aware Retries

**Part IV — Containment & Execution Safety** 7. Blast Radius Containment & Safe Resource Deletion 8. Safe & Bounded Subprocess Execution

**Part V — Observability & Error Semantics** 9. Actionable & Context-Enriched Error Encapsulation 10. Correlated, Structured Logging

**Part VI — Invariants & Data Access** 11. Centralized Invariants (No Magic Values) 12. Targeted Querying & Indexed Access

Quick Reference Checklist

---

## Part I — Construction & Lifecycle Integrity

_Nothing exists in an invalid state, and nothing changes state illegally._

### 1. Fail-Fast & Invariant-Enforcing Initialization

#### Principle

A component must never be constructible in an uninitialized, invalid, or partial state. All required dependencies (repositories, managers, runners) must be validated immediately upon instantiation. If an invariant is violated, instantiation MUST fail immediately.

---

#### Python

```python
# [Bad: Silently allows None dependencies; crashes later at runtime]
class WorkspaceService:
    def __init__(self, repo=None, manager=None):
        self.repo = repo
        self.manager = manager


# [Good: Enforces non-null invariants at construction time]
class WorkspaceService:
    def __init__(self, repo: WorkspaceRepository, manager: WorkspaceManager) -> None:
        if repo is None:
            raise TypeError("WorkspaceService: 'repo' dependency cannot be None.")
        if manager is None:
            raise TypeError("WorkspaceService: 'manager' dependency cannot be None.")
        self._repo = repo
        self._manager = manager
```

---

#### TypeScript

```typescript
// [Bad: Permits undefined/null; defers failure to method invocation]
export class WorkspaceService {
  constructor(
    private repo?: WorkspaceRepository,
    private manager?: WorkspaceManager,
  ) {}
}

// [Good: Strict compile-time and runtime invariant validation]
export class WorkspaceService {
  private readonly repo: WorkspaceRepository;
  private readonly manager: WorkspaceManager;

  constructor(repo: WorkspaceRepository, manager: WorkspaceManager) {
    if (!repo) {
      throw new TypeError("WorkspaceService: 'repo' dependency is required.");
    }
    if (!manager) {
      throw new TypeError(
        "WorkspaceService: 'manager' dependency is required.",
      );
    }
    this.repo = repo;
    this.manager = manager;
  }
}
```

---

#### Go

```go
// [Bad: Constructor does not return error or validate nil pointers]
func NewWorkspaceService(repo domain.WorkspaceRepository, mgr *workspace.Manager) *WorkspaceService {
    return &WorkspaceService{repo: repo, mgr: mgr}
}

// [Good: Returns error and validates all invariants fail-fast]
func NewWorkspaceService(repo domain.WorkspaceRepository, mgr *workspace.Manager) (*WorkspaceService, error) {
    if repo == nil {
        return nil, errors.New("workspace service: repository cannot be nil")
    }
    if mgr == nil {
        return nil, errors.New("workspace service: manager cannot be nil")
    }
    return &WorkspaceService{repo: repo, mgr: mgr}, nil
}
```

---

#### Java

```java
// [Bad: Unchecked null parameters leading to NullPointerException in business logic]
public class WorkspaceService {
    private WorkspaceRepository repo;
    private WorkspaceManager manager;

    public WorkspaceService(WorkspaceRepository repo, WorkspaceManager manager) {
        this.repo = repo;
        this.manager = manager;
    }
}

// [Good: Objects.requireNonNull fails fast with descriptive message]
public final class WorkspaceService {
    private final WorkspaceRepository repo;
    private final WorkspaceManager manager;

    public WorkspaceService(WorkspaceRepository repo, WorkspaceManager manager) {
        this.repo = Objects.requireNonNull(repo, "WorkspaceService: 'repo' cannot be null.");
        this.manager = Objects.requireNonNull(manager, "WorkspaceService: 'manager' cannot be null.");
    }
}
```

---

#### C

```c
/* [Bad: Unchecked pointers; dangerous dereference] */
WorkspaceService* workspace_service_create(WorkspaceRepository* repo, WorkspaceManager* mgr) {
    WorkspaceService* svc = (WorkspaceService*)malloc(sizeof(WorkspaceService));
    svc->repo = repo;
    svc->mgr = mgr;
    return svc;
}

/* [Good: Defensive validation, error status return, clean allocation] */
int workspace_service_create(WorkspaceRepository* repo, WorkspaceManager* mgr, WorkspaceService** out_svc) {
    if (repo == NULL || mgr == NULL || out_svc == NULL) {
        return ERR_INVALID_ARGUMENT;
    }

    WorkspaceService* svc = (WorkspaceService*)malloc(sizeof(WorkspaceService));
    if (svc == NULL) {
        return ERR_OUT_OF_MEMORY;
    }

    svc->repo = repo;
    svc->mgr = mgr;
    *out_svc = svc;
    return ERR_SUCCESS;
}
```

---

### 2. Explicit Lifecycle State Machines

#### Principle

A long-lived component (a workspace, an environment, a connection, a job) passes through a sequence of states over its life — created, running, stopping, stopped, failed. When those states are implicit, inferred from which fields happen to be set rather than tracked directly, illegal transitions become possible: starting something that's already running, deleting something mid-creation, or double-closing a resource. Model the states as an explicit enum and validate every transition against it before it happens.

---

#### Python

```python
# [Bad: state is implicit; nothing stops start() from running twice concurrently]
class Environment:
    def __init__(self):
        self.container_id: str | None = None

    def start(self):
        self.container_id = runtime.launch()

    def stop(self):
        runtime.kill(self.container_id)
        self.container_id = None


# [Good: explicit states, and every transition is validated before it happens]
class EnvironmentState(Enum):
    CREATED = "created"
    RUNNING = "running"
    STOPPED = "stopped"
    FAILED = "failed"

class Environment:
    def __init__(self):
        self._state = EnvironmentState.CREATED

    def start(self) -> None:
        if self._state != EnvironmentState.CREATED:
            raise IllegalStateError(f"Cannot start environment in state '{self._state.value}'.")
        self.container_id = runtime.launch()
        self._state = EnvironmentState.RUNNING

    def stop(self) -> None:
        if self._state != EnvironmentState.RUNNING:
            raise IllegalStateError(f"Cannot stop environment in state '{self._state.value}'.")
        runtime.kill(self.container_id)
        self._state = EnvironmentState.STOPPED
```

---

#### Go

```go
// [Bad: no state tracking — Stop() on an already-stopped environment double-frees resources]
func (e *Environment) Stop() error {
    return e.runtime.Kill(e.containerID)
}

// [Good: transitions are validated against an explicit state machine]
type State int

const (
    StateCreated State = iota
    StateRunning
    StateStopped
)

func (e *Environment) Stop() error {
    if e.state != StateRunning {
        return fmt.Errorf("environment: cannot stop from state %v (must be running)", e.state)
    }
    if err := e.runtime.Kill(e.containerID); err != nil {
        return err
    }
    e.state = StateStopped
    return nil
}
```

---

## Part II — Concurrency, Cancellation & Time Budgets

_Every wait has a deadline, and every spawned task has an owner._

### 3. Lifetime, Context & Cancellation Propagation

#### Principle

Any operation that performs I/O, invokes external processes, or waits for resources must accept a cancellation context/token propagated from the caller. Creating untracked background contexts inside service methods is strictly prohibited.

---

#### Python

```python
# [Bad: Ignores cancellation; blocks indefinitely or leaks background task]
async def fetch_status(env_id: str) -> str:
    proc = await asyncio.create_subprocess_exec("podman", "inspect", env_id)
    await proc.wait()
    return "running"


# [Good: Propagates timeout / cancellation cleanly]
async def fetch_status(env_id: str, timeout_seconds: float = 10.0) -> str:
    try:
        proc = await asyncio.create_subprocess_exec(
            "podman", "inspect", env_id,
            stdout=asyncio.subprocess.PIPE
        )
        stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=timeout_seconds)
        return stdout.decode().strip()
    except asyncio.TimeoutError:
        proc.kill()
        raise TimeoutError(f"fetch_status timed out for environment '{env_id}'.")
```

---

#### TypeScript

```typescript
// [Bad: No abort signal; unable to cancel long-running HTTP/Process execution]
async function executeCommand(cmd: string[]): Promise<string> {
  const res = await fetch("https://api.internal/run", { method: "POST" });
  return res.text();
}

// [Good: Accepts AbortSignal to propagate caller cancellation]
async function executeCommand(
  cmd: string[],
  signal?: AbortSignal,
): Promise<string> {
  const res = await fetch("https://api.internal/run", {
    method: "POST",
    signal,
  });
  return res.text();
}
```

---

#### Go

```go
// [Bad: Discards caller context; generates untracked background root]
func (s *EnvironmentService) Shell(name string) error {
    ctx := context.Background() // Cannot be cancelled by SIGINT or caller timeout
    return s.rt.Shell(ctx, env, wsPath)
}

// [Good: Context passed explicitly as first parameter]
func (s *EnvironmentService) Shell(ctx context.Context, name string) error {
    return s.rt.Shell(ctx, env, wsPath)
}
```

---

#### Java

```java
// [Bad: Ignores thread interrupt status]
public void waitForExecution(Process process) {
    try {
        process.waitFor();
    } catch (InterruptedException e) {
        // Swallowed or ignored
    }
}

// [Good: Preserves interrupt flag and cancels subprocess]
public void waitForExecution(Process process, Duration timeout) throws TimeoutException, InterruptedException {
    boolean finished = process.waitFor(timeout.toMillis(), TimeUnit.MILLISECONDS);
    if (!finished) {
        process.destroyForcibly();
        throw new TimeoutException("Process execution exceeded allotted timeout.");
    }
}
```

---

#### C

```c
/* [Bad: Uninterruptible infinite wait] */
void wait_for_job(pid_t pid) {
    waitpid(pid, NULL, 0);
}

/* [Good: Polling with volatile signal/cancellation check and timeout] */
int wait_for_job_with_cancel(pid_t pid, const volatile sig_atomic_t* cancel_flag, int timeout_ms) {
    int elapsed = 0;
    while (elapsed < timeout_ms) {
        if (*cancel_flag) {
            kill(pid, SIGTERM);
            return ERR_CANCELLED;
        }
        int status;
        pid_t res = waitpid(pid, &status, WNOHANG);
        if (res == pid) return ERR_SUCCESS;
        usleep(50000);
        elapsed += 50;
    }
    kill(pid, SIGKILL);
    return ERR_TIMEOUT;
}
```

---

### 4. Structured Concurrency: No Orphaned Tasks

#### Principle

A cancelled context does not, by itself, stop a goroutine, thread, or async task — the spawned work must check for cancellation itself, and the caller must still wait for it to actually exit before considering an operation complete. Every task that is spawned must have a clear owner that joins or awaits it; "fire and forget" without that join is a leak. On failure, the parent can return while an orphaned task keeps running, touching resources the parent has already rolled back.

---

#### Go

```go
// [Bad: goroutine leaks if the channel send never has a receiver, or the caller times out first]
func (s *EnvironmentService) WarmCaches(ctx context.Context, envs []string) {
    for _, name := range envs {
        go func(n string) {
            s.cache.Warm(n) // No one waits for this; errors are dropped; ctx is not checked
        }(name)
    }
}

// [Good: errgroup ties every goroutine's lifetime to a WaitGroup and propagates the first error]
func (s *EnvironmentService) WarmCaches(ctx context.Context, envs []string) error {
    g, ctx := errgroup.WithContext(ctx)
    for _, name := range envs {
        name := name
        g.Go(func() error {
            return s.cache.Warm(ctx, name)
        })
    }
    return g.Wait() // Caller cannot return until every spawned task has actually finished
}
```

---

## Part III — Multi-Step Operations & Retry Safety

_Multi-step side effects either fully happen, fully unwind, or safely repeat._

### 5. Atomic Multi-Step Operations & Rollback Handlers

#### Principle

When an operation executes multiple side effects across storage layers (e.g., Database Insert -> Filesystem Creation -> External Process), any failure in a downstream step MUST trigger registered rollback handlers to undo previous side effects.

---

#### Python

```python
# [Bad: Leaves orphan directory if database save fails]
def create_workspace(name: str, path: str):
    os.makedirs(path, mode=0o700)
    db.save(name=name, path=path)  # If this raises, directory remains orphan


# [Good: Compensating cleanup handler ensures atomicity]
def create_workspace(name: str, path: str) -> None:
    os.makedirs(path, mode=0o700)
    rollback_needed = True
    try:
        db.save(name=name, path=path)
        rollback_needed = False
    finally:
        if rollback_needed:
            shutil.rmtree(path, ignore_errors=True)
```

---

#### TypeScript

```typescript
// [Bad: Partial state left intact on error]
async function createWorkspace(ws: Workspace): Promise<void> {
  await fs.mkdir(ws.path);
  await db.insert(ws); // If fails, filesystem directory is leaked
}

// [Good: Stack of rollback actions executed on error]
async function createWorkspace(ws: Workspace): Promise<void> {
  const cleanups: Array<() => Promise<void>> = [];
  try {
    await fs.mkdir(ws.path, { recursive: true });
    cleanups.push(() => fs.rm(ws.path, { recursive: true, force: true }));

    await db.insert(ws);
  } catch (error) {
    for (const rollback of cleanups.reverse()) {
      await rollback().catch(() => {});
    }
    throw error;
  }
}
```

---

#### Go

```go
// [Bad: Ignores filesystem cleanup if repository save fails]
func (s *WorkspaceService) Create(ctx context.Context, name string) error {
    ws, _ := domain.NewWorkspace(name, "")
    _ = s.mgr.Init(ws)
    return s.repo.Save(ctx, ws) // If this fails, initialized folders remain on disk
}

// [Good: Armed rollback handler with explicit disarm on success]
func (s *WorkspaceService) Create(ctx context.Context, name string) error {
    ws, err := domain.NewWorkspace(name, "")
    if err != nil {
        return err
    }
    if err := s.repo.Save(ctx, ws); err != nil {
        return fmt.Errorf("workspace: save: %w", err)
    }

    rollback := true
    defer func() {
        if rollback {
            _ = s.repo.Delete(ctx, ws.ID())
        }
    }()

    if err := s.mgr.Init(ws); err != nil {
        return fmt.Errorf("workspace: init dir: %w", err)
    }

    rollback = false
    return nil
}
```

---

#### Java

```java
// [Bad: Orphan directory on database crash]
public void createWorkspace(Workspace ws) throws IOException, SQLException {
    Files.createDirectories(ws.getPath());
    db.save(ws);
}

// [Good: Transactional rollback cleanup pattern]
public void createWorkspace(Workspace ws) throws Exception {
    Path dir = Files.createDirectories(ws.getPath());
    boolean success = false;
    try {
        db.save(ws);
        success = true;
    } finally {
        if (!success) {
            deleteDirectoryRecursively(dir);
        }
    }
}
```

---

#### C

```c
/* [Bad: Memory and resource leak on step 2 failure] */
int init_workspace(const char* dir_path, const WorkspaceRecord* rec) {
    if (mkdir(dir_path, 0700) != 0) return -1;
    if (db_save_record(rec) != 0) return -2; /* dir_path leaked on disk */
    return 0;
}

/* [Good: Structured goto cleanup pattern] */
int init_workspace(const char* dir_path, const WorkspaceRecord* rec) {
    if (mkdir(dir_path, 0700) != 0) {
        return ERR_MKDIR_FAILED;
    }

    if (db_save_record(rec) != 0) {
        rmdir(dir_path); /* Rollback directory creation */
        return ERR_DB_FAILED;
    }

    return ERR_SUCCESS;
}
```

---

### 6. Idempotent, Backoff-Aware Retries

#### Principle

A caller that times out has no way to know whether the operation actually completed on the far side — retrying blindly can create a duplicate resource or run a destructive action twice. Two disciplines make retries safe:

1. **Idempotency** — design the operation so repeating it with the same key produces the same end state as running it once.
2. **A retry policy** that only retries genuinely retryable failures, with exponential backoff and jitter so a fleet of retrying clients doesn't synchronize into a thundering herd against an already-struggling dependency.

---

#### Python

```python
# [Bad: a retried request after a timeout creates a second workspace with a new random ID]
def create_workspace(name: str) -> Workspace:
    workspace_id = uuid4()
    return repo.insert(Workspace(id=workspace_id, name=name))


# [Good: the caller supplies an idempotency key; a retry with the same key returns the original]
def create_workspace(name: str, idempotency_key: str) -> Workspace:
    existing = repo.find_by_idempotency_key(idempotency_key)
    if existing is not None:
        return existing

    return repo.insert(Workspace(id=uuid4(), name=name, idempotency_key=idempotency_key))
```

---

#### Go

```go
// [Bad: retries every error identically, including ones that can never succeed, on a fixed delay]
func fetchWithRetry(ctx context.Context, url string) (*http.Response, error) {
    var err error
    for i := 0; i < 5; i++ {
        resp, err := http.Get(url)
        if err == nil {
            return resp, nil
        }
        time.Sleep(1 * time.Second) // Every retrying client sleeps the same amount, in lockstep
    }
    return nil, err
}

// [Good: only retries transient failures, with exponential backoff plus jitter]
func fetchWithRetry(ctx context.Context, url string) (*http.Response, error) {
    const maxAttempts = 5
    for attempt := 0; attempt < maxAttempts; attempt++ {
        resp, err := http.Get(url)
        if err == nil {
            return resp, nil
        }
        if !isRetryable(err) {
            return nil, fmt.Errorf("non-retryable fetch failure: %w", err)
        }

        backoff := time.Duration(1<<attempt) * 100 * time.Millisecond
        jitter := time.Duration(rand.Int63n(int64(backoff) / 2))
        select {
        case <-time.After(backoff + jitter):
        case <-ctx.Done():
            return nil, ctx.Err()
        }
    }
    return nil, fmt.Errorf("exhausted %d retry attempts for %s", maxAttempts, url)
}
```

---

## Part IV — Containment & Execution Safety

_Destructive actions and subprocess execution stay inside their box._

### 7. Blast Radius Containment & Safe Resource Deletion

#### Principle

Destructive operations (e.g., recursive deletion, process termination) must strictly verify that target identifiers or paths reside entirely within their designated sandbox root before execution.

---

#### Python

```python
# [Bad: Vulnerable to path traversal or root deletion with empty/relative paths]
def destroy_workspace(base_dir: str, ws_name: str) -> None:
    shutil.rmtree(os.path.join(base_dir, ws_name))


# [Good: Resolves absolute canonical paths and enforces containment check]
def destroy_workspace(base_dir: str, ws_name: str) -> None:
    root = os.path.realpath(base_dir)
    target = os.path.realpath(os.path.join(root, ws_name))

    if not target.startswith(root + os.sep) or target == root:
        raise SecurityError(f"Path traversal detected: '{target}' is outside root '{root}'.")

    if os.path.exists(target):
        shutil.rmtree(target)
```

---

#### TypeScript

```typescript
// [Bad: Deletes unverified joined path]
async function deleteFolder(base: string, folder: string): Promise<void> {
  await fs.rm(path.join(base, folder), { recursive: true });
}

// [Good: Verifies strict child path containment]
async function deleteFolder(base: string, folder: string): Promise<void> {
  const root = path.resolve(base);
  const target = path.resolve(root, folder);

  const relative = path.relative(root, target);
  if (!relative || relative.startsWith("..") || path.isAbsolute(relative)) {
    throw new Error(
      `Security Violation: Target '${target}' is outside sandbox '${root}'.`,
    );
  }

  await fs.rm(target, { recursive: true, force: true });
}
```

---

#### Go

```go
// [Bad: Deletes arbitrary target without boundary validation]
func (m *Manager) Destroy(path string) error {
    return os.RemoveAll(path)
}

// [Good: Validates strict path prefix containment before deletion]
func (m *Manager) Destroy(wsName string) error {
    root, _ := filepath.Abs(m.baseDir)
    target, _ := filepath.Abs(filepath.Join(root, "workspaces", wsName))

    rel, err := filepath.Rel(root, target)
    if err != nil || strings.HasPrefix(rel, "..") || rel == "." {
        return fmt.Errorf("security: path %q is outside sandbox root %q", target, root)
    }

    return os.RemoveAll(target)
}
```

---

#### Java

```java
// [Bad: Path traversal risk on unverified delete]
public void deleteWorkspace(Path baseDir, String wsName) throws IOException {
    Files.delete(baseDir.resolve(wsName));
}

// [Good: Canonical path containment verification]
public void deleteWorkspace(Path baseDir, String wsName) throws IOException {
    Path root = baseDir.toRealPath();
    Path target = root.resolve(wsName).normalize().toAbsolutePath();

    if (!target.startsWith(root) || target.equals(root)) {
        throw new SecurityException("Target path is outside allowed sandbox root.");
    }

    Files.walk(target)
        .sorted(Comparator.reverseOrder())
        .forEach(p -> { try { Files.delete(p); } catch (Exception ignored) {} });
}
```

---

#### C

```c
/* [Bad: Direct concatenation without canonicalization] */
void remove_workspace(const char* base_dir, const char* name) {
    char path[PATH_MAX];
    snprintf(path, sizeof(path), "%s/%s", base_dir, name);
    system_rmdir_recursive(path);
}

/* [Good: Realpath resolution and prefix validation] */
int remove_workspace_safe(const char* base_dir, const char* name) {
    char root_real[PATH_MAX];
    if (realpath(base_dir, root_real) == NULL) return ERR_INVALID_PATH;

    char target_candidate[PATH_MAX];
    snprintf(target_candidate, sizeof(target_candidate), "%s/%s", root_real, name);

    char target_real[PATH_MAX];
    if (realpath(target_candidate, target_real) == NULL) return ERR_INVALID_PATH;

    size_t root_len = strlen(root_real);
    if (strncmp(root_real, target_real, root_len) != 0 || target_real[root_len] != '/') {
        return ERR_SECURITY_VIOLATION;
    }

    return delete_dir_recursive(target_real);
}
```

---

### 8. Safe & Bounded Subprocess Execution

#### Principle

Every subprocess example elsewhere in this skill assumes the command is already safe to run — it rarely is by default. A subprocess invocation built from a string that includes external input is a command-injection vulnerability; a subprocess invocation without resource and privilege bounds can consume unbounded memory or CPU, or inherit privileges it doesn't need.

1. **Pass arguments as an array, never a shell string.** `shell=True` (Python), a template string handed to `child_process.exec` (Node), or manual shell-quoting anywhere is a command-injection risk the moment any part of the string can be influenced by external input.
2. **Scrub the environment.** Pass an explicit, minimal `env` rather than inheriting the parent process's full environment — an inherited credential the subprocess doesn't need is one it can now leak.
3. **Bound resources before exec, not after.** Set memory, CPU, and privilege limits before handing control to the child process — a runaway or hostile subprocess must not be able to exhaust or escalate beyond the host's intent.

---

#### Python

```python
# [Bad: shell=True turns any attacker-influenced substring into arbitrary command execution]
def inspect_container(container_id: str) -> str:
    return subprocess.check_output(f"podman inspect {container_id}", shell=True, text=True)


# [Good: argument array, explicit minimal environment, no shell interpretation]
def inspect_container(container_id: str) -> str:
    return subprocess.check_output(
        ["podman", "inspect", container_id],
        shell=False,
        env={"PATH": "/usr/bin:/bin"},
        text=True,
    )
```

---

#### TypeScript

```typescript
// [Bad: exec() runs the whole string through a shell — classic injection surface]
import { exec } from "child_process";

function inspectContainer(containerId: string): void {
  exec(`podman inspect ${containerId}`, (err, stdout) => {
    /* ... */
  });
}

// [Good: execFile() passes arguments directly to the binary — no shell involved]
import { execFile } from "child_process";

function inspectContainer(containerId: string): void {
  execFile(
    "podman",
    ["inspect", containerId],
    { env: { PATH: "/usr/bin:/bin" } },
    (err, stdout) => {
      /* ... */
    },
  );
}
```

---

#### Go

```go
// [Bad: subprocess inherits the parent's full environment and has no resource ceiling]
func InspectContainer(id string) ([]byte, error) {
    cmd := exec.Command("podman", "inspect", id)
    return cmd.Output()
}

// [Good: minimal environment and explicit resource/privilege bounds]
func InspectContainer(id string) ([]byte, error) {
    cmd := exec.Command("podman", "inspect", id)
    cmd.Env = []string{"PATH=/usr/bin:/bin"}
    cmd.SysProcAttr = &syscall.SysProcAttr{
        Credential: &syscall.Credential{Uid: unprivilegedUID, Gid: unprivilegedGID},
    }
    return cmd.Output()
}
```

---

## Part V — Observability & Error Semantics

_Failures — and everything else — leave a trail an operator can actually follow._

### 9. Actionable & Context-Enriched Error Encapsulation

#### Principle

Errors must never escape as cryptic, naked system errors. Every error must specify:

1. What operation was being attempted.
2. The specific resource / entity involved.
3. An actionable hint for the operator or developer to resolve the issue.

---

#### Python

```python
# [Bad: Naked FileNotFoundError with zero operational context]
def load_spec(path: str) -> dict:
    with open(path) as f:
        return yaml.safe_load(f)


# [Good: Enriches error with entity, path, and corrective action]
def load_spec(path: str) -> dict:
    try:
        with open(path) as f:
            return yaml.safe_load(f)
    except FileNotFoundError as err:
        raise ConfigurationError(
            f"Failed to load environment specification from '{path}'. "
            f"Ensure the file exists and run 'sec init' if this is a new workspace."
        ) from err
```

---

#### TypeScript

```typescript
// [Bad: Generic uninformative re-throw]
function resolveExecutable(name: string): string {
  try {
    return which.sync(name);
  } catch (err) {
    throw err; // "Error: not found"
  }
}

// [Good: Actionable context-rich error]
function resolveExecutable(name: string): string {
  try {
    return which.sync(name);
  } catch (err) {
    throw new Error(
      `Runtime Resolution Error: Executable '${name}' was not found in $PATH. ` +
        `Please verify that '${name}' is installed on your host system.`,
    );
  }
}
```

---

#### Go

```go
// [Bad: Opaque error without context]
func NewPodmanDriver() (*PodmanDriver, error) {
    bin, err := exec.LookPath("podman")
    if err != nil {
        return nil, err // Returns: "exec: \"podman\": executable file not found in $PATH"
    }
    return &PodmanDriver{podmanBin: bin}, nil
}

// [Good: Actionable error with domain context and hint]
func NewPodmanDriver() (*PodmanDriver, error) {
    bin, err := exec.LookPath("podman")
    if err != nil {
        return nil, fmt.Errorf("podman driver: failed to resolve binary: %w (ensure podman is installed and in PATH)", err)
    }
    return &PodmanDriver{podmanBin: bin}, nil
}
```

---

#### Java

```java
// [Bad: Throws raw IOException]
public Properties loadConfig(File file) throws IOException {
    Properties props = new Properties();
    props.load(new FileInputStream(file));
    return props;
}

// [Good: Custom domain exception with context and resolution guidance]
public Properties loadConfig(File file) {
    try (InputStream is = new FileInputStream(file)) {
        Properties props = new Properties();
        props.load(is);
        return props;
    } catch (IOException e) {
        throw new ConfigurationException(
            String.format("Unable to read config at '%s'. Check file read permissions.", file.getAbsolutePath()),
            e
        );
    }
}
```

---

#### C

```c
/* [Bad: Obscure return code without descriptive message] */
int open_storage_file(const char* path, FILE** out_fp) {
    *out_fp = fopen(path, "rb");
    if (*out_fp == NULL) return -1;
    return 0;
}

/* [Good: Structured error output with detailed diagnostic buffer] */
int open_storage_file(const char* path, FILE** out_fp, char* err_buf, size_t err_len) {
    *out_fp = fopen(path, "rb");
    if (*out_fp == NULL) {
        snprintf(err_buf, err_len, "Storage Error: Cannot open '%s' (errno %d: %s). Check path and permissions.",
                 path, errno, strerror(errno));
        return ERR_FILE_IO;
    }
    return ERR_SUCCESS;
}
```

---

### 10. Correlated, Structured Logging

#### Principle

A log line that's a free-form string is unsearchable at scale and impossible to correlate with the rest of the request it belongs to. Emit structured (key-value or JSON) log entries, and thread a single correlation or trace ID through every log line touched by one logical operation, so an operator can pull every line for one failed request with a single query instead of guessing from timestamps.

---

#### Python

```python
# [Bad: unstructured string concatenation; no way to correlate this line with the rest of the request]
logger.info(f"Created workspace {name} for user {user_id}")

# [Good: structured fields plus a correlation ID threaded from the request boundary]
logger.info(
    "workspace_created",
    extra={"correlation_id": ctx.correlation_id, "workspace_name": name, "user_id": user_id},
)
```

---

## Part VI — Invariants & Data Access

_The tunables and the data-access patterns that keep the rest of this honest._

### 11. Centralized Invariants (No Magic Values)

#### Principle

Magic strings, numbers, and permission bits must be extracted to centralized, named constants — not just for readability, but because a resilient system's tunables (timeouts, retry limits, file permission bits, poll intervals) need to be changeable from one place during an incident, not hunted down across every call site. The directory permission and the timeout used elsewhere in this skill's own examples are exactly this kind of value — worth naming once and reusing everywhere.

---

#### Python

```python
# [Bad: the same permission bit and timeout are repeated as bare literals at every call site]
os.makedirs(path, mode=0o700)
# ... elsewhere in the same codebase ...
stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=10.0)

# [Good: named once, reused everywhere, and changeable from a single location]
WORKSPACE_DIR_MODE: Final[int] = 0o700  # Owner read/write/execute only
SUBPROCESS_TIMEOUT_SECONDS: Final[float] = 10.0

os.makedirs(path, mode=WORKSPACE_DIR_MODE)
# ... elsewhere in the same codebase ...
stdout, _ = await asyncio.wait_for(proc.communicate(), timeout=SUBPROCESS_TIMEOUT_SECONDS)
```

---

### 12. Targeted Querying & Indexed Access

#### Principle

Data storage interfaces must provide targeted, indexed query methods (`find_by_name`, pagination) rather than forcing in-memory full-table scans ($O(N)$ memory and time waste that gets worse as the dataset grows).

---

#### Python

```python
# [Bad: Loads all records into memory to search by name]
def find_user(repo, name: str) -> User:
    all_users = repo.list_all()
    for u in all_users:
        if u.name == name:
            return u
    raise NotFoundError()


# [Good: Targeted database lookup with indexed query]
def find_user(repo: UserRepository, name: str) -> User:
    return repo.find_by_name(name=name)
```

---

#### TypeScript

```typescript
// [Bad: In-memory filter on entire database table]
async function getActiveEnvironment(
  repo: EnvironmentRepository,
  name: string,
): Promise<Environment> {
  const all = await repo.listAll();
  const found = all.find((e) => e.name === name);
  if (!found) throw new Error("Not found");
  return found;
}

// [Good: Direct repository query]
async function getActiveEnvironment(
  repo: EnvironmentRepository,
  name: string,
): Promise<Environment> {
  return repo.findByName(name);
}
```

---

#### Go

```go
// [Bad: In-memory full-scan filtering after ListAll]
func (s *EnvironmentService) findEnvByName(ctx context.Context, name string) (domain.Environment, error) {
    envs, err := s.envRepo.ListAll(ctx)
    if err != nil {
        return domain.Environment{}, err
    }
    i := slices.IndexFunc(envs, func(env domain.Environment) bool { return env.Name() == name })
    if i == -1 {
        return domain.Environment{}, domain.ErrNotFound
    }
    return envs[i], nil
}

// [Good: Query method on repository interface]
func (s *EnvironmentService) findEnvByName(ctx context.Context, name string) (domain.Environment, error) {
    return s.envRepo.FindByName(ctx, name)
}
```

---

#### Java

```java
// [Bad: Fetches entire table stream to filter in application memory]
public Environment findByName(EnvironmentRepository repo, String name) {
    return repo.findAll().stream()
        .filter(e -> e.getName().equals(name))
        .findFirst()
        .orElseThrow(() -> new NotFoundException("Environment not found"));
}

// [Good: Targeted indexed query method on repository]
public Environment findByName(EnvironmentRepository repo, String name) {
    return repo.findByName(name)
        .orElseThrow(() -> new NotFoundException("Environment '" + name + "' not found."));
}
```

---

#### C

```c
/* [Bad: Scans full linked-list/array when indexed lookup is possible] */
Environment* find_env(EnvironmentList* all, const char* name) {
    for (size_t i = 0; i < all->count; i++) {
        if (strcmp(all->items[i].name, name) == 0) {
            return &all->items[i];
        }
    }
    return NULL;
}

/* [Good: Direct hash map / indexed lookup] */
Environment* find_env(EnvironmentTable* table, const char* name) {
    return env_table_lookup(table, name);
}
```

---

## Quick Reference Checklist

**Construction & Lifecycle Integrity**

- [ ] Does every constructor/factory validate all required dependencies fail-fast?
- [ ] Are component states modeled explicitly, with every transition validated against the current state?

**Concurrency, Cancellation & Time Budgets**

- [ ] Is `ctx` / `AbortSignal` / timeout propagated to all I/O, subprocess, and network calls?
- [ ] Does every spawned task/goroutine/thread have a clear owner that waits for it — no fire-and-forget?

**Multi-Step Operations & Retry Safety**

- [ ] Are multi-step side effects protected by automatic rollback handlers on intermediate failure?
- [ ] Are retried operations idempotent (via a key or natural idempotence), backed off with jitter, and do they skip non-retryable errors?

**Containment & Execution Safety**

- [ ] Are recursive/destructive actions protected by strict sandbox path containment checks?
- [ ] Does every subprocess call use an argument array (never a shell string), a scrubbed environment, and bounded resources?

**Observability & Error Semantics**

- [ ] Are all errors encapsulated with operation context, target resource, and actionable hints?
- [ ] Are log lines structured (not free-form strings) and correlated with a request/operation ID?

**Invariants & Data Access**

- [ ] Are all magic values, timeouts, permissions, and file names centralized as named constants?
- [ ] Are repository interfaces designed with indexed, targeted query methods (`find_by_name`, pagination)?
