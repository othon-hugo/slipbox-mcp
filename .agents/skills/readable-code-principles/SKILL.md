---
name: readable-code-principles
title: Readabe Code Principles
---

# Readable Code Principles

## Overview

Code is read far more often than it is written. This skill establishes a universal, language-agnostic standard for **Readable Code Principles**: combining **the Stepdown Rule (Newspaper Metaphor)**, **Paragraph Rhythm**, **Strict Invariant Encapsulation**, **Intention-Revealing Naming**, **Single-Level-of-Abstraction Functions**, and **Self-Documenting Structure** across projects in Python, Go, C, and beyond.

Every rule below exists to shrink the distance between a reader's question ("what does this do, and why?") and the answer sitting on the screen. Apply the rules together — they reinforce each other. A well-named function still has to live in the right place in the file; a well-placed function still has to be short enough to read in one breath.

## Table of Contents

**Part I — Structure & Architecture**

1. File Structural Ordering (The Stepdown Rule / Newspaper Metaphor)
2. Module Granularity & Package Architecture
3. Class & Struct Member Ordering
4. Dependency Direction & Coupling

**Part II — Naming & Types** 5. Naming Conventions 6. Type System & Primitive Obsession

**Part III — Function & Control-Flow Design** 7. Function Design & Single Level of Abstraction 8. Paragraph Rhythm (Vertical Spacing & Pre-Return Breath) 9. Isolated Guard Clauses & Nesting Depth 10. Error Handling & Null Safety

**Part IV — Comments & Documentation** 11. Comment Philosophy: Why, Not What 12. Three-Tier Comment Hierarchy & Formatting Standard

**Part V — Calling Conventions, Literals & Formatting** 13. Universal Named Arguments & Explicit Parameter Structs 14. Zero Magic Literals & Single Source of Truth 15. Line-Length Trigger for Multi-Line Breaking 16. Vertical Distance & Declaration Proximity 17. Strict Emoji Prohibition

**Part VI — Testing & Security-Sensitive Code** 18. Test Readability (F.I.R.S.T. & Arrange-Act-Assert) 19. Legibility for Security-Sensitive Code

Quick Reference Checklist

## Part I — Structure & Architecture

_Where things live: files, modules, classes, and the dependencies between them._

### 1. File Structural Ordering (The Stepdown Rule / Newspaper Metaphor)

Every source file must read like a well-crafted newspaper article—headline and top-level summary first, followed by supporting implementation details in decreasing order of abstraction:

1. **Module Docstring / Header**: Purpose, role, and context of the file.
2. **Imports (Three-Block Segmentation)**:
   - Group 1: Standard Library.
   - Group 2: Third-Party / External libraries.
   - Group 3: Local / Internal project modules.
     _(Separated by a single blank line, sorted alphabetically, absolute imports preferred)._
3. **Invariants & Domain Types (Single Source of Truth)**:
   - Module-level Constants (`Final[T]`, `const`, `UPPER_SNAKE_CASE`), Enums, and Type definitions.
4. **Primary Public API / Main Entrypoint**:
   - The primary function, main class, or exported interface that external callers interact with.
5. **Private Sub-routines & Helpers**:
   - Lower-level helper functions placed **below** the callers that use them, ordered from highest to lowest abstraction level.

#### Python Example:

```python
"""
Order processing service module.
Coordinates validation, billing, and fulfillment for customer orders.
"""

from typing import Final
from uuid import UUID

from external_payment_gateway import PaymentClient

from ecommerce.database import DatabaseConnection
from ecommerce.models import Order, OrderStatus, Receipt

# [Constants & Invariants]

DEFAULT_TAX_RATE: Final[float] = 0.08
MAX_RETRY_ATTEMPTS: Final[int] = 3


# [Public API Entrypoint]

def process_customer_order(db: DatabaseConnection, order: Order) -> Receipt:
    _validate_order_inventory(db=db, order=order)

    tax_amount = _calculate_tax(subtotal=order.subtotal, rate=DEFAULT_TAX_RATE)
    total_amount = order.subtotal + tax_amount

    payment_receipt = _execute_payment(order=order, total=total_amount)
    _persist_completed_order(db=db, order=order, receipt=payment_receipt)

    return payment_receipt


# [Internal Helpers & Lower-Level Subroutines]

def _validate_order_inventory(db: DatabaseConnection, order: Order) -> None:
    for item in order.items:
        if not db.has_stock(item_id=item.id, quantity=item.quantity):
            raise StockUnavailableError(item_id=item.id)


def _calculate_tax(subtotal: float, rate: float) -> float:
    return subtotal * rate


def _execute_payment(order: Order, total: float) -> Receipt:
    client = PaymentClient()
    return client.charge(user_id=order.user_id, amount=total)


def _persist_completed_order(db: DatabaseConnection, order: Order, receipt: Receipt) -> None:
    order.status = OrderStatus.PAID
    order.receipt_id = receipt.id
    db.save(order=order)
```

#### Go Example:

```go
package orders

import (
    "fmt"
    "time"

    "github.com/external/payment"
    "myproject/internal/database"
    "myproject/internal/models"
)

// [Constants & Invariants]

const (
    DefaultTaxRate    = 0.08
    MaxRetryAttempts  = 3
)

// [Public API Entrypoint]

func ProcessCustomerOrder(db *database.Connection, order *models.Order) (*models.Receipt, error) {
    if err := validateOrderInventory(db, order); err != nil {
        return nil, err
    }

    taxAmount := calculateTax(order.Subtotal, DefaultTaxRate)
    totalAmount := order.Subtotal + taxAmount

    receipt, err := executePayment(order, totalAmount)
    if err != nil {
        return nil, err
    }

    if err := persistCompletedOrder(db, order, receipt); err != nil {
        return nil, err
    }

    return receipt, nil
}

// [Internal Helpers & Lower-Level Subroutines]

func validateOrderInventory(db *database.Connection, order *models.Order) error {
    for _, item := range order.Items {
        if !db.HasStock(item.ID, item.Quantity) {
            return fmt.Errorf("insufficient stock for item %s", item.ID)
        }
    }
    return nil
}

func calculateTax(subtotal, rate float64) float64 {
    return subtotal * rate
}

func executePayment(order *models.Order, total float64) (*models.Receipt, error) {
    client := payment.NewClient()
    return client.Charge(order.UserID, total)
}

func persistCompletedOrder(db *database.Connection, order *models.Order, receipt *models.Receipt) error {
    order.Status = models.StatusPaid
    order.ReceiptID = receipt.ID
    return db.Save(order)
}
```

#### C Example:

```c
#include <stdio.h>
#include <stdbool.h>
#include <string.h>

#include "external/payment.h"
#include "internal/database.h"
#include "internal/order.h"

/* [Constants & Invariants] */

#define DEFAULT_TAX_RATE 0.08
#define MAX_RETRY_ATTEMPTS 3

/* [Function Prototypes - Stepdown Overview] */

static bool validate_order_inventory(DatabaseConnection* db, const Order* order);
static double calculate_tax(double subtotal, double rate);
static Receipt execute_payment(const Order* order, double total);
static void persist_completed_order(DatabaseConnection* db, Order* order, const Receipt* receipt);

/* [Public API Entrypoint] */

ProcessResult process_customer_order(DatabaseConnection* db, Order* order) {
    if (!validate_order_inventory(db, order)) {
        return (ProcessResult){ .success = false, .error_code = ERR_STOCK_UNAVAILABLE };
    }

    double tax_amount = calculate_tax(order->subtotal, DEFAULT_TAX_RATE);
    double total_amount = order->subtotal + tax_amount;

    Receipt receipt = execute_payment(order, total_amount);
    persist_completed_order(db, order, &receipt);

    return (ProcessResult){ .success = true, .receipt = receipt };
}

/* [Internal Helpers & Lower-Level Subroutines] */

static bool validate_order_inventory(DatabaseConnection* db, const Order* order) {
    for (size_t i = 0; i < order->item_count; i++) {
        if (!db_has_stock(db, order->items[i].id, order->items[i].quantity)) {
            return false;
        }
    }
    return true;
}

static double calculate_tax(double subtotal, double rate) {
    return subtotal * rate;
}

static Receipt execute_payment(const Order* order, double total) {
    return payment_charge(order->user_id, total);
}

static void persist_completed_order(DatabaseConnection* db, Order* order, const Receipt* receipt) {
    order->status = ORDER_STATUS_PAID;
    order->receipt_id = receipt->id;
    db_save_order(db, order);
}
```

### 2. Module Granularity & Package Architecture

- **Single Responsibility Principle**: Each file owns one focused component (e.g., `lexer.py`, `parser.py`, `codegen.py`, `vm.py`).
- **File Size Threshold**: When a file exceeds ~300–500 lines or handles multiple distinct concerns, decompose it into focused sub-modules.
- **Explicit Package Exports**: Define public API boundaries using `__all__` in Python, exported capital identifiers in Go, or public header files (`.h`) in C. The boundary must be declared, not implied — a reader (and the compiler) should be able to tell what a module promises to the rest of the codebase without reading its implementation.
- **Mirrored Test Layout**: Test directory structure directly mirrors package source files (e.g., `minilisp/lexer.py` -> `tests/test_lexer.py`).
- **One reason to change per module.** If edits to unrelated behavior (billing rules, logging format) keep landing in the same file, that file has more than one responsibility and should split along the seam between them.

### 3. Class & Struct Member Ordering

Inside classes and structs, members must follow a strict lifecycle and abstraction hierarchy:

1. **Class Attributes, Slots & Fields**: Static configurations and dataclass fields.
2. **Constructors & Initializers**: `__init__`, `__post_init__`, `NewStruct`, factory methods.
3. **Public Properties & Accessors**: `@property`, getters, setters.
4. **Public Methods**: Core business actions ordered by execution workflow.
5. **Private Helper Methods (`_prefix`)**: Low-level implementation details placed at the bottom.

#### Python Example:

```python
class CompilerPipeline:
    """Orchestrates end-to-end compilation passes."""

    def __init__(self, source_code: str, optimize: bool = True) -> None:
        self.source_code: str = source_code
        self.optimize: bool = optimize
        self._symbol_table: SymbolTable = SymbolTable()

    @property
    def total_symbols(self) -> int:
        return len(self._symbol_table)

    # [Public Methods]

    def compile(self) -> list[Instruction]:
        tokens = self._run_lexer()
        ast = self._run_parser(tokens=tokens)
        self._run_semantic_analysis(ast=ast)

        if self.optimize:
            ast = self._optimize_ast(ast=ast)

        return self._generate_code(ast=ast)

    # [Private Helpers]

    def _run_lexer(self) -> list[Token]:
        lexer = Lexer(source=self.source_code)
        return lexer.tokenize()

    def _run_parser(self, tokens: list[Token]) -> ASTNode:
        parser = Parser(tokens=tokens)
        return parser.parse()

    def _run_semantic_analysis(self, ast: ASTNode) -> None:
        analyzer = SemanticAnalyzer(symbol_table=self._symbol_table)
        analyzer.analyze(node=ast)

    def _optimize_ast(self, ast: ASTNode) -> ASTNode:
        optimizer = ASTOptimizer()
        return optimizer.optimize(node=ast)

    def _generate_code(self, ast: ASTNode) -> list[Instruction]:
        generator = CodeGenerator(symbol_table=self._symbol_table)
        return generator.generate(node=ast)
```

### 4. Dependency Direction & Coupling

A reader should be able to tell what a function depends on **by reading its signature alone**. Hidden dependencies — global state, ambient singletons, deeply chained accessors — force the reader to hold invisible context in their head while tracing the code.

- **Depend on abstractions, not concretions.** High-level modules should reference an interface, protocol, or abstract base — not a concrete implementation class — so the dependency can be read, swapped, and tested without tracing into the implementation.
- **Law of Demeter (the one-dot rule).** A method should talk to its immediate collaborators only: its own fields, its parameters, and objects it creates. Avoid reaching through an object to command an object it holds (`order.get_customer().get_address().get_zip_code()`). Each extra dot is one more class the reader has to load into memory to understand a single line.
- **No hidden global mutable state.** If a function's behavior depends on a global variable, singleton, or module-level cache, that dependency must be visible in the signature (as a parameter) — never left for the reader to discover by grepping the codebase.

#### Python Example:

```python
# [Bad: violates Law of Demeter — reader must know Customer and Address internals]
def format_shipping_label(order: Order) -> str:
    return order.get_customer().get_address().get_zip_code()


# [Good: Order exposes what callers need; internals stay encapsulated]
def format_shipping_label(order: Order) -> str:
    return order.shipping_zip_code()


# [Bad: depends on a concrete class — cannot substitute or mock without editing this function]
def send_receipt(receipt: Receipt) -> None:
    gateway = SendGridEmailClient()
    gateway.send(receipt.customer_email, receipt.to_pdf())


# [Good: depends on an abstraction — the caller decides which implementation to inject]
def send_receipt(receipt: Receipt, mailer: EmailSender) -> None:
    mailer.send(receipt.customer_email, receipt.to_pdf())
```

## Part II — Naming & Types

_What things are called, and what the type system is allowed to hide._

### 5. Naming Conventions

A name is the smallest unit of documentation in a codebase, and it is read far more often than it is written. A well-chosen name lets a reader skip the implementation entirely; a poor one forces them to read the body just to find out what the thing does.

- **Reveal intention.** A name should answer _why it exists_, _what it does_, and _how it is used_ without needing a comment. `d` tells the reader nothing; `elapsed_time_in_days` tells them everything.
- **Avoid disinformation.** Do not call a collection `user_list` unless it is actually a `list` — call it `users` instead. Do not name two things similarly (`Controller` / `Controlller`, `get_account` / `get_accounts`) when they mean different things.
- **Make meaningful distinctions.** `product`, `product_data`, and `product_info` in the same file are noise — pick one and mean one thing by it. Never use a number series (`token1`, `token2`) where a descriptive name (`access_token`, `refresh_token`) is available.
- **Prefer searchable, pronounceable names.** Reserve single-letter names for the smallest scopes — a loop counter inside a five-line block, a lambda parameter. Anything that lives longer, or that another engineer will need to grep for, earns a full word.
- **One word per concept.** Pick a single verb for a given operation across the whole codebase — don't mix `fetch_user`, `retrieve_user`, and `get_user` for the same operation in different files. Inconsistent verbs make the reader wonder if there's a meaningful difference.
- **Name booleans as questions.** Prefix booleans and boolean-returning functions with `is_`, `has_`, `can_`, or `should_` (`is_valid`, `has_permission`) so a call site reads like a sentence: `if is_valid(order):`.
- **Classes are nouns, functions are verbs.** `OrderValidator`, `PaymentGateway` (noun phrases) vs. `validate_order`, `charge_card` (verb phrases). A class named `ProcessOrder` or a function named `order_validator` inverts the reader's expectation.
- **Avoid encoded prefixes unless the language expects them.** Hungarian notation (`strName`, `iCount`) adds no information a modern editor doesn't already show. Exception: encodings idiomatic to the ecosystem (Python's `_` for an intentionally discarded value) are fine because readers of that language expect them.

#### Casing Conventions by Language

| Element                     | Python                               | Go                                    | C                                                |
| --------------------------- | ------------------------------------ | ------------------------------------- | ------------------------------------------------ |
| Variables / local functions | `snake_case`                         | `camelCase` (unexported)              | `snake_case`                                     |
| Exported functions          | `snake_case` (exposed via `__all__`) | `PascalCase` (capitalized = exported) | `snake_case` with a module prefix (`db_connect`) |
| Classes / structs           | `PascalCase`                         | `PascalCase`                          | `PascalCase` or `snake_case_t` (typedef)         |
| Constants                   | `UPPER_SNAKE_CASE`                   | `PascalCase` or `UPPER_SNAKE_CASE`    | `UPPER_SNAKE_CASE` (`#define` / `const`)         |
| Files                       | `snake_case.py`                      | `snake_case.go`                       | `snake_case.c` / `.h`                            |

#### Python Example:

```python
# [Bad: noise words, inconsistent verbs, undocumented boolean]
def get_data(flag):
    info = fetch_the_stuff()
    return info if flag else None


# [Good: intention-revealing, one verb family, self-documenting boolean]
def fetch_active_subscriptions(include_trial_users: bool) -> list[Subscription]:
    subscriptions = fetch_all_subscriptions()
    return subscriptions if include_trial_users else _exclude_trials(subscriptions)
```

### 6. Type System & Primitive Obsession

A type system is documentation that the compiler enforces. Every time a primitive (`str`, `int`, `float`, a raw dict) stands in for a domain concept, that documentation is lost — passing a `product_id` where an `order_id` was expected won't raise an error until runtime, if it raises one at all. This is the type-level counterpart to Rule 14 (Zero Magic Literals): that rule stops raw _values_ from hiding meaning, this one stops raw _types_ from hiding meaning.

- **Type everything at the boundary.** Public functions, exported APIs, and anything crossing a module boundary must have complete type annotations (full signatures in Python, explicit types in Go, no untyped `void*` in C's public headers). Internal throwaway scripts are the only exception.
- **Avoid escape-hatch types in public signatures.** `Any` (Python), `interface{}`/`any` (Go), and `void*` (C) turn off the type checker exactly where it matters most — a function's boundary with the rest of the system. Reserve them for genuinely generic internals (a cache, a serializer), never for a domain value.
- **Wrap primitives that carry meaning.** When a primitive value has domain rules attached — it can't be negative, it must match a format, it must not be confused with a similarly-typed but semantically different value — wrap it in a small domain type instead of passing the raw primitive around.

#### Python Example:

```python
# [Bad: primitive obsession — nothing stops a caller from swapping the arguments]
def transfer_funds(from_account: str, to_account: str, amount: float) -> None:
    ...

transfer_funds(amount, from_account, to_account)  # Silently wrong; no type error


# [Good: domain types make the mistake impossible to compile]
@dataclass(frozen=True)
class AccountId:
    value: str

@dataclass(frozen=True)
class Money:
    cents: int
    currency: str

def transfer_funds(from_account: AccountId, to_account: AccountId, amount: Money) -> None:
    ...
```

#### Go Example:

```go
// [Bad: two int64 IDs can be swapped at the call site with no compiler warning]
func GrantAccess(userID int64, resourceID int64) error { ... }

// [Good: distinct named types make an accidental swap a compile error]
type UserID int64
type ResourceID int64

func GrantAccess(userID UserID, resourceID ResourceID) error { ... }
```

## Part III — Function & Control-Flow Design

_What happens inside a function, from its argument list to its error paths._

### 7. Function Design & Single Level of Abstraction

A function should do one thing, do it well, and do it at one level of abstraction. When a function mixes high-level orchestration ("process the order") with low-level detail ("multiply subtotal by 0.08"), the reader has to constantly zoom in and out to follow it. This section governs what happens _inside_ a function; Paragraph Rhythm (Rule 8) governs how its body is visually organized once these rules are satisfied.

- **Single Level of Abstraction (SLA) per function.** Every statement in a function body should sit at the same conceptual altitude. If one line calls a well-named helper and the next line manually loops over a list doing arithmetic, those two lines are not at the same level — extract the second into its own helper.
- **Extract till you drop.** If you can pull another function out of a function, with a name that is not merely a restatement of the code, do it. Keep extracting until every function is small enough to read without scrolling, with exactly one reason to change.
- **Argument count ceiling.** Prefer zero, one, or two parameters. A third is a signal to reconsider; a fourth or more must become an explicit parameter struct or config object — the same discipline as Rule 13 (Universal Named Arguments), applied at the point of function _design_ rather than just the call site.
- **No boolean flag arguments.** A `bool` parameter that changes what a function does (`def render(doc, is_pdf: bool)`) is proof the function does two different things depending on the flag. Split it into two functions (`render_as_pdf`, `render_as_html`) instead.
- **Command-Query Separation (CQS).** A function should either _do_ something (a command that changes state, returning nothing) or _answer_ something (a query that returns a value, changing nothing) — never both. A function like `save_and_return_id()` hides a side effect behind what looks like a simple lookup.

#### Python Example:

```python
# [Bad: mixed abstraction levels, a flag argument, and a command hiding as a query]
def process(order, send_email: bool):
    order.status = "PAID"
    db.save(order)  # Side effect buried inside a function that looks like a query
    total = 0
    for item in order.items:  # Low-level loop sitting beside high-level orchestration
        total += item.price * item.quantity
    if send_email:
        email_client.send(order.customer_email, f"Total: {total}")
    return total


# [Good: one level of abstraction, no flag argument, command and query separated]
def mark_order_paid(order: Order) -> None:
    order.status = OrderStatus.PAID
    repository.save(order=order)


def calculate_order_total(order: Order) -> Money:
    return sum(item.subtotal() for item in order.items)


def send_payment_confirmation(order: Order, total: Money) -> None:
    email_client.send(recipient=order.customer_email, body=_format_receipt(total=total))
```

### 8. Paragraph Rhythm (Vertical Spacing & Pre-Return Breath)

Functions must be structured into distinct visual paragraphs separated by single blank lines:

- **Setup & Pre-conditions**: Initial state extraction or cursor advancement.
- **Computation / Staging**: Calculations and data transformations.
- **Side-effects & Mutations**: State updates, emitter invocations, database writes.
- **Pre-Return Breath**: Always precede the final `return` (or `yield`) statement with a blank line.

#### Python Example:

```python
def execute_transaction(account_id: str, amount: float) -> TransactionResult:
    # 1. Setup & Pre-conditions
    account = repository.find_by_id(account_id=account_id)

    # 2. Validation
    if account.balance < amount:
        raise InsufficientFundsError(account_id=account_id, amount=amount)

    # 3. Computation & Staging
    fee = calculate_transaction_fee(amount=amount)
    total_deduction = amount + fee

    # 4. Side-effects & State Mutation
    account.balance -= total_deduction
    repository.save(account=account)

    # 5. Pre-return breath
    return TransactionResult(status=TransactionStatus.SUCCESS, balance=account.balance)
```

### 9. Isolated Guard Clauses & Nesting Depth

- Surround guard clauses, error checks, and early returns with blank lines above and below to clearly highlight control-flow boundaries.
- **Cap nesting depth at two or three levels.** Each additional level of `if`/`for` nesting inside a function is another piece of state the reader must hold at once. When code drifts toward the "arrow anti-pattern" — an ever-deepening staircase of indentation — invert the conditions and return early instead of nesting deeper.

#### Python Example — Guard Clauses:

```python
def parse_token(stream: TokenStream) -> Token:
    curr = stream.peek()

    if curr.type == TokenType.EOF:
        raise UnexpectedEOFError()

    token = stream.advance()

    if not token.is_valid():
        raise InvalidTokenError(token=token)

    return token
```

#### Python Example — Flattening Nested Conditionals:

```python
# [Bad: arrow anti-pattern — four levels of nesting to reach the real logic]
def calculate_discount(order):
    if order is not None:
        if order.customer is not None:
            if order.customer.is_member:
                if order.total > MEMBER_DISCOUNT_THRESHOLD:
                    return order.total * MEMBER_DISCOUNT_RATE
    return 0


# [Good: guard clauses invert each condition and exit early — one level deep]
def calculate_discount(order: Order | None) -> Money:
    if order is None or order.customer is None:
        return Money.zero()

    if not order.customer.is_member:
        return Money.zero()

    if order.total <= MEMBER_DISCOUNT_THRESHOLD:
        return Money.zero()

    return order.total * MEMBER_DISCOUNT_RATE
```

### 10. Error Handling & Null Safety

Error handling is a first-class concern, not an afterthought bolted on with a broad `except:` at the end of a function. Code that handles errors well keeps the _happy path_ uncluttered while making every failure mode explicit at the point it can occur.

- **Never return `null`/`None`/`nil` where an empty result would do.** A caller who forgets a null check crashes; a caller who forgets an empty-list check just does nothing. Return an empty collection, an `Optional`/`Option` type, or a documented sentinel.
- **Never pass `null` as an argument.** A function that must special-case a null parameter has two different contracts. If a value is genuinely optional, model it in the type (`Optional[Customer]`) so the compiler forces the caller to handle both cases.
- **Exceptions carry context, not just a message.** An exception should include the identifiers needed to diagnose it without a debugger attached — the order ID, the account ID, the value that failed validation.
- **Never use exceptions for control flow.** An exception marks something exceptional. Using `try`/`except` to implement ordinary branching (checking whether a key exists with `KeyError` instead of `in`) forces the reader to trace an error path to understand normal behavior.
- **Fail loudly, never swallow silently.** A bare `except: pass` (or a Go `if err != nil { }` block that discards `err`) deletes information the next reader needs. If an error genuinely can be ignored, say so explicitly with a comment naming why — never with an empty block.

#### Python Example:

```python
# [Bad: swallows the error, returns None on both 'not found' and 'crashed']
def find_active_subscription(user_id):
    try:
        return db.query(user_id)
    except Exception:
        return None


# [Good: distinguishes 'not found' from 'failed', and the exception carries context]
def find_active_subscription(user_id: UserId) -> Subscription | None:
    try:
        return db.query_active_subscription(user_id=user_id)
    except DatabaseConnectionError as exc:
        raise SubscriptionLookupError(user_id=user_id, cause=exc) from exc
```

#### Go Example — Idiomatic Error Wrapping:

```go
// [Bad: the original error and its context are both lost]
func LoadConfig(path string) (*Config, error) {
    data, err := os.ReadFile(path)
    if err != nil {
        return nil, errors.New("failed to load config")
    }
    return parseConfig(data)
}

// [Good: %w preserves the original error for errors.Is/As, while adding context]
func LoadConfig(path string) (*Config, error) {
    data, err := os.ReadFile(path)
    if err != nil {
        return nil, fmt.Errorf("loading config from %s: %w", path, err)
    }
    return parseConfig(data)
}
```

## Part IV — Comments & Documentation

_When to comment, when to refactor instead, and how the comments that remain should look._

### 11. Comment Philosophy: Why, Not What

Code tells the reader _what_ happens; a good comment tells them _why_. When a comment restates what the next line already says, it adds a maintenance burden without adding information — the two will eventually drift apart, and the comment will start lying.

- **Prefer refactoring to commenting.** If a block needs a comment to explain what it does, first ask whether extracting it into a well-named function would make the comment unnecessary. A comment reading `# Check if the user can edit this document` above a five-line boolean expression is a sign the expression should become `_can_edit_document(user, document)` instead.
- **A good comment explains a decision, not a mechanism.** Reserve comments for information the code cannot express: why a workaround exists, why the obvious approach was rejected, what invariant a caller must uphold, a link to the ticket or spec driving an odd requirement.
- **Comments this skill treats as defects, to be deleted on sight:**
  - **Commented-out code.** Version control already remembers deleted code; a commented-out block just adds noise and eventually confuses a reader about whether it's still relevant.
  - **Journal / changelog comments.** `# Modified by Alice, 2024-03-01` belongs in the commit history, not the file.
  - **Noise comments.** `i += 1  # increment i` repeats the line in English and teaches the reader nothing.
  - **Closing-brace / position-marker comments used to compensate for a function that's too long.** `# end of for loop` is a symptom that the function needs to be shorter, not a fix.
- **TODO comments must be attributable.** A bare `# TODO: fix this` rots into permanent background noise. Every `TODO` must name an owner or a ticket: `# TODO(username): revisit once the upstream API adds pagination (JIRA-4521)`.

#### Python Example:

```python
# [Bad: comment explains *what*, restating code that could just be self-explanatory]
# Loop through all orders and add up the total if they are paid
total = 0
for o in orders:
    if o.status == "PAID":  # check if paid
        total += o.amount  # add to total

# [Good: the code is self-explanatory; the one remaining comment explains *why*]
def calculate_paid_revenue(orders: list[Order]) -> Money:
    # Excludes REFUNDED orders on purpose — finance reconciles those separately (see FIN-4021).
    return sum(order.amount for order in orders if order.status == OrderStatus.PAID)
```

### 12. Three-Tier Comment Hierarchy & Formatting Standard

1. **Tier 1: Section Headers (`# [Section Name]` or `// [Section Name]`)**:
   - Used for major thematic divisions in files or classes.
   - Must have a blank line before and after the header.
2. **Tier 2: Block / Paragraph Comments**:
   - Explains the upcoming logical step.
   - Must be a full sentence (Capital letter, ending period).
   - Place a blank line **before** the comment, and attach it **directly above** (no blank line below) the statement or block it describes.
3. **Tier 3: Trailing Inline Comments (`statement  # Explanation`)**:
   - Used for brief, tightly coupled notes tied to a single line so they stay permanently attached during refactoring.
   - Must start with a Capital letter (period is optional for short fragments).

#### Python Example:

```python
# [1. Lexical Analysis Pipeline]

def tokenize_source(source: str) -> list[Token]:
    tokens: list[Token] = []
    cursor = 0

    # Advance through whitespace and collect valid tokens.
    while cursor < len(source):
        char = source[cursor]

        if char.isspace():
            cursor += 1  # Advance past whitespace character
            continue

        # Process multi-character operators or identifiers.
        token = extract_next_token(source=source, start_index=cursor)
        tokens.append(token)
        cursor = token.end_index

    return tokens
```

## Part V — Calling Conventions, Literals & Formatting

_The mechanical layer: arguments, literals, line breaks, whitespace, and emoji._

### 13. Universal Named Arguments & Explicit Parameter Structs

- Always use explicit parameter names or configuration structs when passing **2+ arguments**, boolean flags, or literal values.
- **Python**: Keyword arguments (`User(id=101, username="Alice", is_active=True)`).
- **Go**: Options / Config structs (`CreateUser(UserConfig{ID: 101, Username: "Alice", IsActive: true})`).
- **C**: Designated initializers (`User user = { .id = 101, .username = "Alice", .is_active = true };`).

#### Python Example:

```python
user = User(
    id=101,
    username="Alice",
    is_active=True,
    is_admin=False,
    retry_limit=DEFAULT_RETRY_LIMIT,
)
```

### 14. Zero Magic Literals & Single Source of Truth

- **Never hardcode raw magic values** (numbers, limits, thresholds, formatting bounds, regexes, or string literals) inside function bodies.
- Extract all domain constants, bounds, and string literals to typed top-level constants (`Final[T]`, `const`, `UPPER_SNAKE_CASE`) or **Enums**.
- If a value changes in the future, it must only ever require editing in **one single place**.

#### Python Example:

```python
MAX_USERNAME_LENGTH: Final[int] = 30

class UserRole(str, Enum):
    ADMIN = "admin"
    USER = "user"
    GUEST = "guest"

def validate_payload(data: dict[str, Any]) -> None:
    username = data.get("username", "")

    if len(username) > MAX_USERNAME_LENGTH:
        raise ValidationError(f"Username exceeds maximum length of {MAX_USERNAME_LENGTH}.")

    role = data.get("role")

    if role not in UserRole:
        valid_roles = ", ".join(r.value for r in UserRole)
        raise ValidationError(f"Invalid role '{role}'. Expected one of: {valid_roles}.")
```

### 15. Line-Length Trigger for Multi-Line Breaking

- Keep function calls and instantiations **inline** by default if they fit comfortably within standard line limits (~80–100 characters).
- When a statement exceeds the line threshold or contains complex nested expressions, expand vertically with **one argument per line** and trailing commas.

#### Python Example:

```python
# [Good: Fits line limit -> inline]
user = User(id=123, name="Alice", role=UserRole.ADMIN)

# [Good: Exceeds line limit -> expand vertically]
user = User(
    id=payload.metadata.author_identifier,
    name=payload.metadata.author_display_name,
    role=UserRole.ADMIN,
    scope=Scope.GLOBAL,
    is_active=True,
)
```

### 16. Vertical Distance & Declaration Proximity

Two pieces of code that are conceptually related should sit visually close together; two that are unrelated should not compete for the reader's attention in the same block. This governs _where within a file_ a line lives, complementing Rule 1 (which governs the file as a whole) and Rule 8 (which governs a single function's internal rhythm).

- **Declare variables as close as possible to their first use.** Do not declare every local variable at the top of a function (a legacy convention this skill does not carry forward); a reader should never have to scroll down to discover why a variable declared on line 4 was actually needed.
- **Keep tightly coupled private helpers adjacent.** If two helpers are always read together — one calls the other, or both serve the same caller — place them next to each other, even if it means breaking strict alphabetical order.
- **One blank line between unrelated concepts, zero between related ones.** A blank line is a visual signal that a new paragraph is starting (see Rule 8) — do not spend that signal on code that belongs together.

#### Python Example:

```python
# [Bad: cursor declared far from its first use, unrelated setup crammed in]
def tokenize(source: str) -> list[Token]:
    tokens = []
    cursor = 0
    line_number = 1
    debug_mode = os.environ.get("DEBUG") == "1"  # Unrelated to tokenizing; declared here anyway
    while cursor < len(source):
        ...


# [Good: each variable appears right where it becomes relevant]
def tokenize(source: str) -> list[Token]:
    tokens: list[Token] = []

    cursor = 0
    while cursor < len(source):
        ...
```

### 17. Strict Emoji Prohibition

- Avoid emojis at all costs across code, comments, log messages, test names, terminal outputs, and documentation.
- Use clean, standard text descriptors (e.g., `[INFO]`, `[ERROR]`, `[OK]`, `[Good]`, `[Bad]`, `PASS`, `FAIL`) instead of emoji icons.

#### Python Example:

```python
# Starting compiler pipeline...
logger.info("[SUCCESS] Compilation succeeded.")
```

## Part VI — Testing & Security-Sensitive Code

_Cross-cutting concerns that deserve extra scrutiny: tests, and anything touching a trust boundary._

### 18. Test Readability (F.I.R.S.T. & Arrange-Act-Assert)

A test suite is the most-read documentation in most codebases — it's the one place a new engineer can see exactly how a function is meant to be called and what it guarantees. A test that's hard to read undermines that role entirely.

- **F.I.R.S.T.**: every test should be **F**ast (milliseconds, not seconds — mock slow dependencies), **I**ndependent (no test depends on another having run first, or on shared mutable state), **R**epeatable (identical result in any environment — no reliance on real network calls, wall-clock time, or unseeded randomness), **S**elf-validating (a boolean pass/fail, never a human reading console output to decide), and **T**imely (written alongside the code it tests, not weeks later).
- **Arrange-Act-Assert (AAA).** Structure every test body into three visible paragraphs, in the spirit of Rule 8's Paragraph Rhythm: set up the preconditions, perform the one action under test, then assert the outcome. A single blank line between each paragraph makes the structure visible at a glance.
- **One behavior per test.** A test name should describe a single scenario and its expected outcome; if verifying it requires multiple unrelated assertions, split it into multiple tests.
- **Name tests as a sentence, not a label.** `test_1` and `test_discount` tell the reader nothing about what would make the test fail. Prefer `<method>_<scenario>_<expected_result>`, e.g. `calculate_discount_below_threshold_returns_zero`.

#### Python Example:

```python
# [Bad: unclear name, multiple unrelated assertions, no visible AAA structure]
def test_discount():
    order = Order(total=50, customer=Customer(is_member=True))
    assert calculate_discount(order) == 0
    order2 = Order(total=500, customer=Customer(is_member=True))
    assert calculate_discount(order2) == 50
    assert order2.customer.is_member is True


# [Good: descriptive name, one behavior, visible Arrange-Act-Assert paragraphs]
def calculate_discount_member_above_threshold_returns_ten_percent():
    # Arrange
    order = Order(total=Money(500), customer=Customer(is_member=True))

    # Act
    discount = calculate_discount(order=order)

    # Assert
    assert discount == Money(50)
```

### 19. Legibility for Security-Sensitive Code

Security-relevant code is read under different pressure than ordinary code: during an incident, during an audit, or by someone trying to determine whether a specific input can bypass a specific check. It cannot afford to make the reader guess. Every rule above still applies; these additions carry extra weight here.

- **Mark trust boundaries explicitly.** The line where untrusted input first enters validated, trusted territory should be visible in the code, not implicit. A short, consistent comment or a dedicated `validate_untrusted_input(...)` function name is enough — the point is that an auditor can find that line without reading everything above it.
- **Fail closed, not open.** When an error occurs mid-check, the default outcome must be _deny_, not _allow_. A `try`/`except` around an authorization check that falls through to `return True` on any exception is a vulnerability with a stack trace attached.
- **Never silently swallow an error in a security check** — this sharpens Rule 10 specifically for this context. A discarded exception during signature verification, permission checks, or input validation is not just a readability defect here; it's a silent bypass.
- **Use constant-time comparison for secrets.** Comparing a secret (a token, a password hash, an HMAC) with `==` leaks timing information proportional to how many leading bytes matched. Use the language's constant-time primitive instead: `hmac.compare_digest` in Python, `crypto/subtle.ConstantTimeCompare` in Go, an explicit fixed-length loop in C.
- **Never let a secret reach a log line.** Name sensitive fields so they're impossible to log by accident — a dedicated `Secret` wrapper type whose string representation prints a redacted placeholder is more reliable than trusting every call site to remember not to log it.

#### Python Example:

```python
# [Bad: fails open, swallows the real error, and compares a token with `==`]
def verify_webhook_signature(payload: bytes, signature: str, secret: str) -> bool:
    try:
        expected = compute_hmac(payload=payload, secret=secret)
        return True if signature == expected else False
    except Exception:
        return True  # Fails open on any unexpected error — silently insecure


# [Good: fails closed, surfaces errors, and compares in constant time]
def verify_webhook_signature(payload: bytes, signature: str, secret: Secret) -> bool:
    try:
        expected = compute_hmac(payload=payload, secret=secret)
    except HmacComputationError:
        return False  # Any failure to compute the expected value means: deny.

    return hmac.compare_digest(signature, expected)
```

## Quick Reference Checklist

**Structure & Architecture**

- [ ] Does the file follow the Stepdown Rule (Docstring → Imports → Invariants → Public API → Private Helpers)?
- [ ] Are public API boundaries explicit (`__all__`, capitalized exports, header files) and file size kept under ~300–500 lines?
- [ ] Do classes/structs follow the Member Ordering (Fields → Init → Properties → Public Methods → Private Helpers)?
- [ ] Does every dependency appear in the function's signature — no Law-of-Demeter chains, no hidden globals?

**Naming & Types**

- [ ] Do names reveal intention, avoid disinformation, and use one consistent verb per concept?
- [ ] Are booleans named as questions (`is_`, `has_`, `can_`)?
- [ ] Are public signatures fully typed, with no `Any` / `interface{}` / `void*` standing in for a domain value?

**Function & Control-Flow Design**

- [ ] Does every function sit at a single level of abstraction, with ≤2–3 parameters and no boolean flag arguments?
- [ ] Does every function either command or query, never both (CQS)?
- [ ] Are distinct logical phases separated by a blank line with a pre-return breath?
- [ ] Are guard clauses bordered by blank lines, with nesting kept to two or three levels via early returns?
- [ ] Does error handling avoid `null` returns, silent swallowing, and using exceptions for control flow?

**Comments & Documentation**

- [ ] Would refactoring remove the need for this comment? If not, does it explain _why_, not _what_?
- [ ] Is the file free of commented-out code, journal comments, and noise comments?
- [ ] Does comment hierarchy follow Section Header `[Section]` / Block Comment / Inline Trailing rules, with block comments Capitalized and ending in a period?

**Calling Conventions, Literals & Formatting**

- [ ] Do all multi-parameter calls and boolean/literal flags use named arguments or config structs?
- [ ] Are all magic numbers, thresholds, and strings extracted to typed Constants/Enums?
- [ ] Are long argument lists (>80–100 chars) broken into one parameter per line?
- [ ] Are variables declared close to first use, with related helpers kept physically adjacent?
- [ ] Are all emojis eliminated from code, comments, logs, and documentation?

**Testing & Security-Sensitive Code**

- [ ] Do tests follow F.I.R.S.T. and a visible Arrange-Act-Assert structure, with one behavior per test?
- [ ] In security-sensitive code: are trust boundaries marked, does every error path fail closed, and are secret comparisons constant-time?
