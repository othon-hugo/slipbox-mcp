# Test-Driven Development (TDD) Workflow for Slipbox MCP

This document establishes the testing standards, methodology, and structure for the Slipbox MCP codebase.

## 1. The Red-Green-Refactor Cycle

Every feature, bugfix, or refactoring in Slipbox MCP must strictly follow the Red-Green-Refactor cycle:

1. **Red**: Write a failing test first that specifies the expected behavior, contract, or invariant. Run the test suite to confirm it fails for the expected reason.
2. **Green**: Write the minimum amount of production code needed to pass the failing test. Do not prematurely add features not covered by the test.
3. **Refactor**: Clean up the code while keeping tests green:
   - Eliminate duplication.
   - Enforce Readable Code Principles (Stepdown Rule, Universal Named Arguments, Paragraph Rhythm).
   - Ensure explicit type hints and pass strict Mypy checks.

## 2. Test Readability Standards (F.I.R.S.T. & AAA)

Every test must be:

- **Fast**: Unit tests must run in milliseconds. No network calls, no disk I/O in domain tests.
- **Independent**: Tests must not depend on the execution order or side effects of other tests.
- **Repeatable**: Tests produce identical results in any environment without reliance on wall-clock drift.
- **Self-Validating**: Tests output a clear boolean pass/fail status with informative failure messages.
- **Timely**: Tests are written immediately before the code that satisfies them.

### Arrange-Act-Assert (AAA) Layout

Every test function must visually separate the three phases using blank lines:

```python
def test_permanent_note_policy_requires_at_least_five_links() -> None:
    # Arrange
    policy = PermanentNotePolicy()
    note = create_stub_note(link_count=4)
    context = PolicyContext(
        target_folder=VaultFolder.NOTES,
        file_exists_lookup=lambda _: True,
    )

    # Act
    result = policy.evaluate(note=note, context=context)

    # Assert
    assert not result.is_satisfied
    assert any(v.rule_name == "LinkBlockAnchorsRule" for v in result.violations)
```

## 3. Test Suite Layering

The test directory is stratified to mirror the architecture:

```text
tests/
├── unit/
│   ├── domain/                # 100% pure domain tests. Zero disk I/O. Uses stub factories.
│   ├── application/           # Use cases and commands using isolated repos and SQLite DBs.
│   ├── infrastructure/parser/ # CommonMark AST parsing, custom tokenizers, round-trip rendering.
│   └── interfaces/
│       ├── mcp/               # MCP entrypoint argument parsing and sync-db tests.
│       └── cli/               # Administrative slipbox-cli command and output tests.
├── integration/
│   ├── filesystem/            # Real filesystem tests using isolated temporary vaults (tmp_path).
│   └── database/              # SQLite WAL tests, table schemas, and event projector handlers.
└── e2e/
    └── test_mcp_tools.py      # Full stack FastMCP tool invocation tests via client protocol.
```

## 4. Test Invariants

- **Zero Emojis**: Never use emojis in test names, assertion messages, or docstrings.
- **Explicit Test Names**: Names must state the unit, condition, and expected outcome (e.g., `test_rename_note_slug_rolls_back_when_file_write_fails`).
- **Deterministic Time**: Never rely on `datetime.now()` directly in domain tests; inject frozen timestamps or use deterministic generators.
