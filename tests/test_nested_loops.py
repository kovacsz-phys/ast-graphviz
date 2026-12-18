import ast
import re

from ast_to_graphviz import CFGBuilder


def build_graph(source):
    """Build a CFG from the first function in source."""

    tree = ast.parse(source)

    function = next(
        node
        for node in tree.body
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    )

    graph = CFGBuilder(function.name).build(function)

    labels = {}
    edges = []

    for line in graph.source.splitlines():

        node_match = re.match(
            r'\s*(node\d+)\s+\[label=(.+?)\s+fillcolor=',
            line
        )

        if node_match:
            node_id = node_match.group(1)
            raw_label = node_match.group(2).strip()

            if raw_label.startswith('"'):
                import json
                label = json.loads(raw_label)
            else:
                label = raw_label

            labels[node_id] = label
            continue

        edge_match = re.match(
            r'\s*(\w+)\s*->\s*(\w+)(?:\s+\[(.*?)\])?',
            line
        )

        if edge_match:
            source_id = edge_match.group(1)
            target_id = edge_match.group(2)
            attributes = edge_match.group(3) or ""

            label_match = re.search(
                r'label=(?:"([^"]*)"|([^,\]]+))',
                attributes
            )

            edge_label = None

            if label_match:
                edge_label = (
                    label_match.group(1)
                    if label_match.group(1) is not None
                    else label_match.group(2)
                )

                # Treat Graphviz label="" as an unlabeled edge.
                if edge_label == "":
                    edge_label = None

            edges.append(
                (source_id, target_id, edge_label)
            )

    return labels, edges


def node_id(labels, expected_label):
    """Find a node by its displayed label."""

    matches = [
        identifier
        for identifier, label in labels.items()
        if label == expected_label
    ]

    assert len(matches) == 1, (
        f"Expected exactly one node labelled "
        f"{expected_label!r}; found {matches}"
    )

    return matches[0]


def assert_edge(labels, edges, source, target, edge_label=None):
    """Assert that a directed CFG edge exists."""

    source_id = node_id(labels, source)
    target_id = node_id(labels, target)

    assert (
        source_id,
        target_id,
        edge_label
    ) in edges, (
        f"Missing edge: {source!r} -> {target!r} "
        f"with label {edge_label!r}"
    )


# --------------------------------------------------
# TEST 1: Nested FOR loops
# --------------------------------------------------

def test_inner_for_continue_targets_inner_loop():

    source = """
def nested_for(groups):
    result = 0

    for group in groups:
        for item in group:
            if item < 0:
                continue

            result += item

    return result
"""

    labels, edges = build_graph(source)

    assert_edge(
        labels,
        edges,
        "CONTINUE",
        "FOR: next item for item?",
        "NEXT ITERATION"
    )


def test_inner_for_break_exits_only_inner_loop():

    source = """
def nested_for(groups):
    result = 0

    for group in groups:
        for item in group:
            if item == 5:
                break

            result += item

        result += 1

    return result
"""

    labels, edges = build_graph(source)

    # The inner break must continue at the statement
    # immediately following the inner loop.
    assert_edge(
        labels,
        edges,
        "BREAK",
        "result += 1"
    )

    # It must not jump directly to the outer loop condition.
    break_id = node_id(labels, "BREAK")
    outer_condition_id = node_id(
        labels,
        "FOR: next item for group?"
    )

    assert not any(
        source_id == break_id and target_id == outer_condition_id
        for source_id, target_id, _ in edges
    )


# --------------------------------------------------
# TEST 2: WHILE nested inside FOR
# --------------------------------------------------

def test_inner_while_continue_targets_while_condition():

    source = """
def nested_while(items):
    total = 0

    for item in items:
        j = 0

        while j < item:
            if j == 1:
                continue

            j += 1

        total += j

    return total
"""

    labels, edges = build_graph(source)

    assert_edge(
        labels,
        edges,
        "CONTINUE",
        "WHILE: j < item",
        "NEXT ITERATION"
    )


def test_inner_while_break_exits_only_while():

    source = """
def nested_while(items):
    total = 0

    for item in items:
        j = 0

        while j < item:
            if j == 2:
                break

            j += 1

        total += j

    return total
"""

    labels, edges = build_graph(source)

    assert_edge(
        labels,
        edges,
        "BREAK",
        "total += j"
    )


# --------------------------------------------------
# TEST 3: Outer continue inside nested conditional
# --------------------------------------------------

def test_outer_continue_targets_outer_for():

    source = """
def outer_continue(items):
    total = 0

    for item in items:
        if item < 0:
            if item == -100:
                continue

        total += item

    return total
"""

    labels, edges = build_graph(source)

    assert_edge(
        labels,
        edges,
        "CONTINUE",
        "FOR: next item for item?",
        "NEXT ITERATION"
    )


# --------------------------------------------------
# TEST 4: Break inside nested conditional
# --------------------------------------------------

def test_break_inside_nested_if_exits_current_loop():

    source = """
def nested_break(items):
    total = 0

    for item in items:
        if item > 0:
            if item == 100:
                break

        total += item

    return total
"""

    labels, edges = build_graph(source)

    assert_edge(
        labels,
        edges,
        "BREAK",
        "RETURN: total"
    )


# --------------------------------------------------
# TEST 5: Outer and inner loops have separate contexts
# --------------------------------------------------

def test_nested_loops_have_distinct_continue_targets():

    source = """
def separate_contexts(groups):
    total = 0

    for group in groups:
        for item in group:
            if item < 0:
                continue

            total += item

        if total > 100:
            continue

    return total
"""

    labels, edges = build_graph(source)

    # Both continue nodes must target their own loop.
    # Both nodes have the same displayed label, so inspect
    # the complete set of CONTINUE destinations.
    continue_ids = [
        identifier
        for identifier, label in labels.items()
        if label == "CONTINUE"
    ]

    assert len(continue_ids) == 2

    destinations = {
        target_id
        for source_id, target_id, edge_label in edges
        if source_id in continue_ids
        and edge_label == "NEXT ITERATION"
    }

    expected_destinations = {
        node_id(labels, "FOR: next item for item?"),
        node_id(labels, "FOR: next item for group?")
    }

    assert destinations == expected_destinations


# --------------------------------------------------
# TEST 6: FOR loop ELSE clauses
# --------------------------------------------------

def test_for_else_runs_after_normal_completion():

    source = """
def for_else(items):
    total = 0

    for item in items:
        total += item
    else:
        total += 100

    return total
"""

    labels, edges = build_graph(source)

    assert_edge(
        labels,
        edges,
        "FOR: next item for item?",
        "total += 100",
        "FALSE"
    )

    assert_edge(
        labels,
        edges,
        "total += 100",
        "RETURN: total"
    )


def test_for_else_is_skipped_when_break_executes():

    source = """
def for_break_else(items):
    total = 0

    for item in items:
        if item == 5:
            break

        total += item
    else:
        total += 100

    return total
"""

    labels, edges = build_graph(source)

    # The break must bypass the ELSE block.
    assert_edge(
        labels,
        edges,
        "BREAK",
        "RETURN: total"
    )

    break_id = node_id(labels, "BREAK")
    else_id = node_id(labels, "total += 100")

    assert not any(
        source_id == break_id and target_id == else_id
        for source_id, target_id, _ in edges
    )

    # Normal loop termination must still enter ELSE.
    assert_edge(
        labels,
        edges,
        "FOR: next item for item?",
        "total += 100",
        "FALSE"
    )


def test_for_else_runs_after_continue_and_exhaustion():

    source = """
def for_continue_else(items):
    total = 0

    for item in items:
        if item < 0:
            continue

        total += item
    else:
        total += 100

    return total
"""

    labels, edges = build_graph(source)

    # Continue starts another iteration.
    assert_edge(
        labels,
        edges,
        "CONTINUE",
        "FOR: next item for item?",
        "NEXT ITERATION"
    )

    # Exhausting the loop eventually enters ELSE.
    assert_edge(
        labels,
        edges,
        "FOR: next item for item?",
        "total += 100",
        "FALSE"
    )


# --------------------------------------------------
# TEST 7: WHILE loop ELSE clauses
# --------------------------------------------------

def test_while_else_runs_after_normal_termination():

    source = """
def while_else(item):
    total = 0

    while item < 3:
        item += 1
        total += item
    else:
        total += 100

    return total
"""

    labels, edges = build_graph(source)

    assert_edge(
        labels,
        edges,
        "WHILE: item < 3",
        "total += 100",
        "FALSE"
    )

    assert_edge(
        labels,
        edges,
        "total += 100",
        "RETURN: total"
    )


def test_while_else_is_skipped_when_break_executes():

    source = """
def while_break_else(item):
    total = 0

    while item < 10:
        if item == 5:
            break

        item += 1
    else:
        total += 100

    return total
"""

    labels, edges = build_graph(source)

    # Break must bypass the ELSE block.
    assert_edge(
        labels,
        edges,
        "BREAK",
        "RETURN: total"
    )

    break_id = node_id(labels, "BREAK")
    else_id = node_id(labels, "total += 100")

    assert not any(
        source_id == break_id and target_id == else_id
        for source_id, target_id, _ in edges
    )

    # Normal termination enters ELSE.
    assert_edge(
        labels,
        edges,
        "WHILE: item < 10",
        "total += 100",
        "FALSE"
    )


def test_while_else_runs_after_continue_and_termination():

    source = """
def while_continue_else(item):
    total = 0

    while item < 3:
        item += 1

        if item == 2:
            continue

        total += item
    else:
        total += 100

    return total
"""

    labels, edges = build_graph(source)

    assert_edge(
        labels,
        edges,
        "CONTINUE",
        "WHILE: item < 3",
        "NEXT ITERATION"
    )

    assert_edge(
        labels,
        edges,
        "WHILE: item < 3",
        "total += 100",
        "FALSE"
    )


# --------------------------------------------------
# TEST 8: Nested FOR loop ELSE clauses
# --------------------------------------------------

def test_nested_for_else_clauses_are_independent():

    source = """
def nested_for_else(groups):
    total = 0

    for group in groups:
        for item in group:
            total += item
        else:
            total += 100

    else:
        total += 1000

    return total
"""

    labels, edges = build_graph(source)

    # Inner loop exhaustion enters the inner ELSE.
    assert_edge(
        labels,
        edges,
        "FOR: next item for item?",
        "total += 100",
        "FALSE"
    )

    # Outer loop exhaustion enters the outer ELSE.
    assert_edge(
        labels,
        edges,
        "FOR: next item for group?",
        "total += 1000",
        "FALSE"
    )

    # Both ELSE blocks eventually lead towards the return.
    assert_edge(
        labels,
        edges,
        "total += 1000",
        "RETURN: total"
    )


# --------------------------------------------------
# TEST 9: Nested WHILE loop ELSE and BREAK
# --------------------------------------------------

def test_inner_while_break_bypasses_only_inner_else():

    source = """
def nested_while_else():
    i = 0
    total = 0

    while i < 2:
        j = 0

        while j < 2:
            break
        else:
            total += 10

        total += 1
        i += 1

    else:
        total += 100

    return total
"""

    labels, edges = build_graph(source)

    # The inner loop's BREAK exits to the statement
    # following the inner loop.
    assert_edge(
        labels,
        edges,
        "BREAK",
        "total += 1"
    )

    break_id = node_id(labels, "BREAK")
    inner_else_id = node_id(labels, "total += 10")

    # BREAK must not enter the inner ELSE.
    assert not any(
        source_id == break_id and target_id == inner_else_id
        for source_id, target_id, _ in edges
    )

    # Normal termination of the inner loop enters its ELSE.
    assert_edge(
        labels,
        edges,
        "WHILE: j < 2",
        "total += 10",
        "FALSE"
    )

    # Normal termination of the outer loop enters its ELSE.
    assert_edge(
        labels,
        edges,
        "WHILE: i < 2",
        "total += 100",
        "FALSE"
    )
