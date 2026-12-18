import ast
import json
import re


from ast_to_graphviz import CFGBuilder


def build_graph(source, exception_level='standard'):
    tree = ast.parse(source)
    function = next(
        node for node in tree.body if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
    )
    graph = CFGBuilder(function.name, exception_level=exception_level).build(function)
    labels = {}
    edges = []
    for line in graph.source.splitlines():
        node_match = re.match(r'\s*(node\d+)\s+\[label=(.+?)\s+fillcolor=', line)
        if node_match:
            raw = node_match.group(2)
            try:
                label = json.loads(raw)
            except json.JSONDecodeError:
                label = raw
            labels[node_match.group(1)] = label
        edge_match = re.match(r'\s*(\w+)\s*->\s*(\w+)(?:\s+\[(.*?)\])?', line)
        if edge_match:
            attrs = edge_match.group(3) or ''
            label_match = re.search(
                r'\blabel=(?:"(.*?)"|([^\s]+))',
                attrs,
            )
            label = None
            if label_match:
                label = label_match.group(1) or label_match.group(2)

            edges.append(
                (edge_match.group(1), edge_match.group(2), label)
            )
    return graph.source, labels, edges


def unique_node(labels, expected):
    found = [node for node, label in labels.items() if label == expected]
    assert len(found) == 1, (expected, found, labels)
    return found[0]


def has_path(edges, source, target):
    adjacency = {}
    for start, end, _ in edges:
        adjacency.setdefault(start, []).append(end)
    pending = [source]
    visited = set()
    while pending:
        node = pending.pop()
        if node == target:
            return True
        if node in visited:
            continue
        visited.add(node)
        pending.extend(adjacency.get(node, []))
    return False


def test_try_except_else_finally_are_all_represented():
    dot, labels, edges = build_graph('''
def f(value):
    try:
        value = parse(value)
    except ValueError:
        value = 0
    else:
        value += 1
    finally:
        cleanup()
    return value
''')
    assert 'EXCEPTION DISPATCH' in labels.values()
    assert 'EXCEPT ValueError' in labels.values()
    assert 'TRY ELSE' in dot
    assert 'FINALLY' in dot
    assert 'cleanup()' in labels.values()


def test_raise_in_try_routes_to_handler():
    _, labels, edges = build_graph('''
def f():
    try:
        raise ValueError("bad")
    except ValueError:
        recover()
''')
    raise_node = unique_node(labels, "RAISE: raise ValueError('bad')")
    dispatch = unique_node(labels, 'EXCEPTION DISPATCH')
    assert has_path(edges, raise_node, dispatch)


def test_bare_except_has_no_unmatched_propagation_path():
    dot, labels, edges = build_graph('''
def f():
    try:
        raise ValueError()
    except:
        recover()
''')
    dispatch = unique_node(labels, 'EXCEPTION DISPATCH')
    assert not any(a == dispatch and label == 'NO MATCH' for a, _, label in edges)


def test_typed_except_has_unmatched_propagation_path():
    _, labels, edges = build_graph('''
def f():
    try:
        raise ValueError()
    except TypeError:
        recover()
''')
    dispatch = unique_node(labels, 'EXCEPTION DISPATCH')
    assert any(a == dispatch and label == 'NO MATCH' for a, _, label in edges)


def test_try_else_is_only_on_normal_body_path():
    dot, labels, edges = build_graph('''
def f():
    try:
        work()
    except ValueError:
        recover()
    else:
        succeeded()
''')
    else_cluster_start = dot.index('label="TRY ELSE"')
    assert 'succeeded()' in labels.values()
    assert 'recover()' in labels.values()
    assert else_cluster_start >= 0


def test_return_runs_finally_before_exit():
    _, labels, edges = build_graph('''
def f():
    try:
        return 7
    finally:
        cleanup()
''')
    ret = unique_node(labels, 'RETURN: 7')
    cleanup = [n for n, label in labels.items() if label == 'cleanup()']
    exit_node = 'exit'
    assert len(cleanup) >= 1
    assert has_path(edges, ret, cleanup[0])
    assert has_path(edges, cleanup[0], exit_node)


def test_return_in_finally_overrides_original_return():
    _, labels, edges = build_graph('''
def f():
    try:
        return 1
    finally:
        return 2
''')
    first = unique_node(labels, 'RETURN: 1')
    second = unique_node(labels, 'RETURN: 2')
    assert has_path(edges, first, second)
    assert has_path(edges, second, 'exit')


def test_break_inside_try_runs_its_finally():
    _, labels, edges = build_graph('''
def f(items):
    for item in items:
        try:
            if item:
                break
        finally:
            cleanup()
    done()
''')
    br = unique_node(labels, 'BREAK')
    cleanup_nodes = [n for n, label in labels.items() if label == 'cleanup()']
    done = unique_node(labels, 'done()')
    assert any(has_path(edges, br, n) and has_path(edges, n, done) for n in cleanup_nodes)


def test_continue_inside_try_runs_finally_before_next_iteration():
    _, labels, edges = build_graph('''
def f(items):
    for item in items:
        try:
            if item:
                continue
        finally:
            cleanup()
''')
    cont = unique_node(labels, 'CONTINUE')
    cleanups = [n for n, label in labels.items() if label == 'cleanup()']
    iterator_condition = unique_node(labels, 'FOR: next item for item?')
    assert any(has_path(edges, cont, n) and has_path(edges, n, iterator_condition) for n in cleanups)


def test_break_does_not_run_finally_of_try_that_encloses_loop():
    _, labels, edges = build_graph('''
def f(items):
    try:
        for item in items:
            break
        after_loop()
    finally:
        cleanup()
''')
    br = unique_node(labels, 'BREAK')
    after = unique_node(labels, 'after_loop()')
    cleanups = [n for n, label in labels.items() if label == 'cleanup()']
    assert has_path(edges, br, after)
    assert any(has_path(edges, after, n) for n in cleanups)
    assert not any(a == br and b in cleanups for a, b, _ in edges)


def test_raise_in_handler_runs_finally_and_propagates():
    _, labels, edges = build_graph('''
def f():
    try:
        work()
    except ValueError:
        raise RuntimeError()
    finally:
        cleanup()
''')
    raise_node = unique_node(labels, 'RAISE: raise RuntimeError()')
    cleanup_nodes = [n for n, label in labels.items() if label == 'cleanup()']
    unhandled = unique_node(labels, 'UNHANDLED EXCEPTION')
    assert any(has_path(edges, raise_node, n) and has_path(edges, n, unhandled) for n in cleanup_nodes)


def test_nested_finally_runs_inner_then_outer_on_return():
    _, labels, edges = build_graph('''
def f():
    try:
        try:
            return 1
        finally:
            inner_cleanup()
    finally:
        outer_cleanup()
''')
    ret = unique_node(labels, 'RETURN: 1')
    inners = [n for n, label in labels.items() if label == 'inner_cleanup()']
    outers = [n for n, label in labels.items() if label == 'outer_cleanup()']
    assert any(
        has_path(edges, ret, inner)
        and has_path(edges, inner, outer)
        and has_path(edges, outer, 'exit')
        for inner in inners for outer in outers
    )


def test_raise_without_handler_reaches_unhandled_exit():
    _, labels, edges = build_graph('''
def f():
    raise RuntimeError()
''')
    raise_node = unique_node(labels, 'RAISE: raise RuntimeError()')
    unhandled = unique_node(labels, 'UNHANDLED EXCEPTION')
    assert has_path(edges, raise_node, unhandled)


def test_raise_in_finally_replaces_pending_return():
    _, labels, edges = build_graph('''
def f():
    try:
        return 1
    finally:
        raise RuntimeError()
''')
    ret = unique_node(labels, 'RETURN: 1')
    raise_nodes = [n for n, label in labels.items() if label == 'RAISE: raise RuntimeError()']
    unhandled = unique_node(labels, 'UNHANDLED EXCEPTION')
    assert any(has_path(edges, ret, n) and has_path(edges, n, unhandled) for n in raise_nodes)


def test_empty_finally_does_not_break_normal_flow():
    _, labels, edges = build_graph('''
def f():
    try:
        work()
    finally:
        pass
    return 3
''')
    work = unique_node(labels, 'work()')
    ret = unique_node(labels, 'RETURN: 3')
    assert has_path(edges, work, ret)


def test_for_else_remains_supported():
    _, labels, edges = build_graph('''
def f(items):
    for item in items:
        if item:
            break
    else:
        completed()
''')
    assert 'completed()' in labels.values()
    assert 'BREAK' in labels.values()


def test_nested_loop_continue_still_targets_inner_loop():
    _, labels, edges = build_graph('''
def f(groups):
    for group in groups:
        for item in group:
            if item:
                continue
''')
    continue_node = unique_node(labels, 'CONTINUE')
    conditions = [n for n, label in labels.items() if label.startswith('FOR: next item')]
    assert len(conditions) == 2
    direct_targets = [b for a, b, _ in edges if a == continue_node]
    assert conditions[1] in direct_targets
    assert conditions[0] not in direct_targets


def test_exception_from_inner_try_is_caught_by_outer_handler_after_inner_finally():
    _, labels, edges = build_graph('''
def f():
    try:
        try:
            raise ValueError()
        finally:
            inner_cleanup()
    except ValueError:
        recover()
''')
    raises = [n for n, label in labels.items() if label == 'RAISE: raise ValueError()']
    inner_cleanups = [n for n, label in labels.items() if label == 'inner_cleanup()']
    recover = unique_node(labels, 'recover()')
    assert any(
        has_path(edges, raise_node, cleanup)
        and has_path(edges, cleanup, recover)
        for raise_node in raises for cleanup in inner_cleanups
    )


def test_try_else_does_not_run_after_explicit_raise():
    _, labels, edges = build_graph('''
def f():
    try:
        raise ValueError()
    except ValueError:
        recovered()
    else:
        success_only()
''')
    raise_node = unique_node(labels, 'RAISE: raise ValueError()')
    success = unique_node(labels, 'success_only()')
    assert not has_path(edges, raise_node, success)


def test_return_from_try_runs_finally_then_outer_finally():
    _, labels, edges = build_graph('''
def f():
    try:
        try:
            return 9
        finally:
            inner_cleanup()
    finally:
        outer_cleanup()
''')
    ret = unique_node(labels, 'RETURN: 9')
    inners = [n for n, label in labels.items() if label == 'inner_cleanup()']
    outers = [n for n, label in labels.items() if label == 'outer_cleanup()']
    assert any(
        has_path(edges, ret, inner)
        and has_path(edges, inner, outer)
        and has_path(edges, outer, 'exit')
        for inner in inners for outer in outers
    )


def test_function_call_has_possible_exception_edge():
    _, labels, edges = build_graph('''
def f(value):
    try:
        result = parse(value)
    except ValueError:
        recover()
''')
    operation = unique_node(labels, 'result = parse(value)')
    dispatch = unique_node(labels, 'EXCEPTION DISPATCH')

    gateway = unique_node(labels, "EXCEPTION GATEWAY")

    assert (operation, gateway, "POSSIBLE EXCEPTION") in edges
    assert (gateway, dispatch, "EXCEPTION") in edges


def test_attribute_subscript_and_arithmetic_have_exception_edges():
    _, labels, edges = build_graph('''
def f(obj, index, divisor):
    try:
        result = obj.field[index] + 10 / divisor
    except Exception:
        recover()
''')
    operation = unique_node(
        labels,
        'result = obj.field[index] + 10 / divisor',
    )
    dispatch = unique_node(labels, 'EXCEPTION DISPATCH')

    gateway = unique_node(labels, "EXCEPTION GATEWAY")

    assert (operation, gateway, "POSSIBLE EXCEPTION") in edges
    assert (gateway, dispatch, "EXCEPTION") in edges


def test_if_condition_call_has_possible_exception_edge():
    _, labels, edges = build_graph('''
def f(value):
    try:
        if validate(value):
            accepted()
    except RuntimeError:
        recover()
''')
    condition = unique_node(labels, 'IF: validate(value)')
    dispatch = unique_node(labels, 'EXCEPTION DISPATCH')

    gateway = unique_node(labels, "EXCEPTION GATEWAY")

    assert (condition, gateway, "POSSIBLE EXCEPTION") in edges
    assert (gateway, dispatch, "EXCEPTION") in edges


def test_implicit_exception_from_inner_try_runs_finally_before_outer_handler():
    _, labels, edges = build_graph('''
def f():
    try:
        try:
            result = risky_operation()
        finally:
            inner_cleanup()
    except RuntimeError:
        recover()
''')
    operation = unique_node(
        labels,
        'result = risky_operation()',
    )
    cleanups = [
        node for node, label in labels.items()
        if label == 'inner_cleanup()'
    ]
    recover = unique_node(labels, 'recover()')

    assert any(
        has_path(edges, operation, cleanup)
        and has_path(edges, cleanup, recover)
        for cleanup in cleanups
    )


def test_basic_exception_level_only_models_explicit_raises():
    _, labels, edges = build_graph('''
def f(value):
    try:
        result = calculate(value)
    except Exception:
        recover()
''', exception_level="basic")

    operation = unique_node(labels, "result = calculate(value)")
    dispatch = unique_node(labels, "EXCEPTION DISPATCH")

    assert not any(
        source == operation
        and target == dispatch
        and label == "POSSIBLE EXCEPTION"
        for source, target, label in edges
    )


def test_standard_exception_level_models_calls_and_subscriptions():
    _, labels, edges = build_graph('''
def f(values, index):
    try:
        result = values[index]
    except Exception:
        recover()
''', exception_level="standard")

    operation = unique_node(labels, "result = values[index]")
    dispatch = unique_node(labels, "EXCEPTION DISPATCH")

    gateway = unique_node(labels, "EXCEPTION GATEWAY")

    assert (operation, gateway, "POSSIBLE EXCEPTION") in edges
    assert (gateway, dispatch, "EXCEPTION") in edges


def test_standard_level_does_not_model_arithmetic_only():
    _, labels, edges = build_graph('''
def f(left, right):
    try:
        result = left / right
    except Exception:
        recover()
''', exception_level="standard")

    operation = unique_node(labels, "result = left / right")
    dispatch = unique_node(labels, "EXCEPTION DISPATCH")

    assert not any(
        source == operation and target == dispatch
        and label == "POSSIBLE EXCEPTION"
        for source, target, label in edges
    )


def test_comprehensive_exception_level_models_arithmetic():
    _, labels, edges = build_graph('''
def f(left, right):
    try:
        result = left / right
    except Exception:
        recover()
''', exception_level="comprehensive")

    operation = unique_node(labels, "result = left / right")
    dispatch = unique_node(labels, "EXCEPTION DISPATCH")

    gateway = unique_node(labels, "EXCEPTION GATEWAY")

    assert (operation, gateway, "POSSIBLE EXCEPTION") in edges
    assert (gateway, dispatch, "EXCEPTION") in edges


def test_invalid_exception_level_is_rejected():
    tree = ast.parse("def f(): pass")
    function = tree.body[0]

    try:
        CFGBuilder(function.name, exception_level="unknown")
    except ValueError as error:
        assert "Invalid exception level" in str(error)
    else:
        raise AssertionError("Invalid exception level was accepted.")


def test_shared_finally_is_built_once_for_multiple_return_paths():
    _, labels, edges = build_graph('''
def f(flag):
    try:
        if flag:
            return 1
        return 2
    finally:
        cleanup()
''')
    cleanup_nodes = [node for node, label in labels.items() if label == 'cleanup()']
    assert len(cleanup_nodes) == 1
    assert has_path(edges, unique_node(labels, 'RETURN: 1'), cleanup_nodes[0])
    assert has_path(edges, unique_node(labels, 'RETURN: 2'), cleanup_nodes[0])
    assert has_path(edges, cleanup_nodes[0], 'exit')


def test_shared_finally_is_built_once_for_normal_and_exceptional_paths():
    _, labels, edges = build_graph('''
def f(flag):
    try:
        if flag:
            raise ValueError()
        work()
    except ValueError:
        recover()
    finally:
        cleanup()
''')
    cleanup_nodes = [node for node, label in labels.items() if label == 'cleanup()']
    assert len(cleanup_nodes) == 1
    assert has_path(edges, cleanup_nodes[0], 'exit')


def test_shared_finally_is_built_once_for_break_and_continue_paths():
    _, labels, edges = build_graph('''
def f(items):
    for item in items:
        try:
            if item < 0:
                continue
            if item == 0:
                break
            process(item)
        finally:
            cleanup()
''')
    cleanup_nodes = [node for node, label in labels.items() if label == 'cleanup()']
    assert len(cleanup_nodes) == 1
    assert has_path(edges, cleanup_nodes[0], 'exit') or any(
        target == cleanup_nodes[0] for _, target, _ in edges
    )


def test_implicit_exception_in_try_else_runs_finally_before_propagating():
    _, labels, edges = build_graph('''
def f():
    try:
        work()
    except ValueError:
        recover()
    else:
        succeed()
    finally:
        cleanup()
''')

    succeed = unique_node(labels, "succeed()")
    recover = unique_node(labels, "recover()")
    cleanup = unique_node(labels, "cleanup()")
    unhandled = unique_node(labels, "UNHANDLED EXCEPTION")

    # The try-else exception must enter the shared finally suite.
    assert has_path(edges, succeed, cleanup)

    # Cleanup must complete before the exception propagates.
    assert has_path(edges, cleanup, unhandled)

    # The original try's except handler must not catch this exception.
    assert not has_path(edges, succeed, recover)

    # There must not be a direct exceptional edge bypassing cleanup.
    assert not any(
        source == succeed and target == unhandled
        for source, target, _ in edges
    )


def test_unhandled_exception_node_is_outside_try_else_cluster():
    dot, labels, _ = build_graph('''
def f():
    try:
        work()
    except ValueError:
        recover()
    else:
        succeed()
''')

    unhandled = unique_node(labels, "UNHANDLED EXCEPTION")

    # Locate the terminal node declaration and verify that it is
    # at graph level rather than inside a nested Graphviz subgraph.
    depth = 0
    declaration_found = False

    for line in dot.splitlines():
        stripped = line.strip()

        if stripped.startswith(f"{unhandled} ["):
            declaration_found = True
            assert depth == 1, (
                "UNHANDLED EXCEPTION must be declared directly "
                "inside the root graph, not inside a cluster."
            )
            break

        depth += line.count("{") - line.count("}")

    assert declaration_found, "UNHANDLED EXCEPTION node declaration not found."


def test_exception_edges_use_distinct_visual_styling():
    dot, labels, edges = build_graph('''
def f():
    try:
        process()
    except ValueError:
        recover()
    finally:
        cleanup()
''')

    # The graph should use the new routing mode.
    assert 'splines=curved' in dot or 'splines=curved' in dot

    # Exceptional edges should have a distinct red dashed style.
    assert 'color="#c0392b"' in dot
    assert 'fontcolor="#c0392b"' in dot
    assert 'style=dashed' in dot

    # The expected control-flow nodes and connections must remain.
    assert unique_node(labels, "process()")
    assert unique_node(labels, "recover()")
    assert unique_node(labels, "cleanup()")
    assert unique_node(labels, "EXCEPTION DISPATCH")

    assert edges


def test_exception_edges_use_distinct_visual_styling():
    dot, labels, edges = build_graph('''
def f():
    try:
        process()
    except ValueError:
        recover()
    finally:
        cleanup()
''')

    # The graph should use the new routing mode.
    assert 'splines=curved' in dot

    # Exceptional edges should have a distinct red dashed style.
    assert 'color="#c0392b"' in dot
    assert 'fontcolor="#c0392b"' in dot
    assert 'style=dashed' in dot

    # The expected control-flow nodes and connections must remain.
    assert unique_node(labels, "process()")
    assert unique_node(labels, "recover()")
    assert unique_node(labels, "cleanup()")
    assert unique_node(labels, "EXCEPTION DISPATCH")

    assert edges


def test_shared_finally_uses_one_explicit_entry_gateway():
    _, labels, edges = build_graph('''
def f(flag):
    try:
        if flag:
            return 1
        work()
    finally:
        cleanup()
''')

    finally_entries = [
        node for node, label in labels.items()
        if label == "FINALLY ENTRY"
    ]
    cleanup_nodes = [
        node for node, label in labels.items()
        if label == "cleanup()"
    ]

    assert len(finally_entries) == 1
    assert len(cleanup_nodes) == 1

    finally_entry = finally_entries[0]
    cleanup = cleanup_nodes[0]

    # Both normal and return continuations enter the same gateway.
    assert has_path(
        edges, unique_node(labels, "RETURN: 1"), finally_entry
    )
    assert has_path(
        edges, unique_node(labels, "work()"), finally_entry
    )

    # The gateway leads into the single shared cleanup body.
    assert has_path(edges, finally_entry, cleanup)

def test_unhandled_exceptions_share_one_exit_gateway():
    _, labels, edges = build_graph("""
def f(flag):
    if flag:
        first()
    else:
        second()
""")

    gateways = [
        node for node, label in labels.items()
        if label == "EXCEPTION EXIT"
    ]
    terminals = [
        node for node, label in labels.items()
        if label == "UNHANDLED EXCEPTION"
    ]

    assert len(gateways) == 1
    assert len(terminals) == 1

    gateway = gateways[0]
    terminal = terminals[0]

    # Both possible exceptional paths converge on the same gateway.
    assert has_path(edges, unique_node(labels, "first()"), gateway)
    assert has_path(edges, unique_node(labels, "second()"), gateway)

    # The gateway leads to the single unhandled-exception terminal.
    assert has_path(edges, gateway, terminal)



def test_finally_implicit_exceptions_use_local_gateway():
    _, labels, edges = build_graph("""
def f():
    try:
        pass
    finally:
        cleanup()
""")

    cleanup = unique_node(labels, "cleanup()")
    exception_exit = unique_node(labels, "EXCEPTION EXIT")

    gateways = [
        target
        for start, target, label in edges
        if start == cleanup and label == "POSSIBLE EXCEPTION"
    ]

    assert len(gateways) == 1
    finally_gateway = gateways[0]

    assert labels[finally_gateway] == "EXCEPTION GATEWAY"
    assert (finally_gateway, exception_exit, "EXCEPTION") in edges


def test_finally_explicit_raise_uses_local_gateway():
    _, labels, edges = build_graph("""
def f():
    try:
        pass
    finally:
        raise RuntimeError()
""")

    raise_nodes = [
        node
        for node, label in labels.items()
        if label.startswith("RAISE:")
    ]
    assert len(raise_nodes) == 1

    raise_node = raise_nodes[0]
    exception_exit = unique_node(labels, "EXCEPTION EXIT")

    gateways = [
        target
        for start, target, label in edges
        if start == raise_node and label == "EXCEPTION"
    ]

    assert len(gateways) == 1
    finally_gateway = gateways[0]

    assert labels[finally_gateway] == "EXCEPTION GATEWAY"
    assert (finally_gateway, exception_exit, "EXCEPTION") in edges


def test_exception_from_inner_finally_reaches_outer_finally():
    _, labels, edges = build_graph("""
def f():
    try:
        try:
            work()
        finally:
            raise RuntimeError()
    finally:
        outer_cleanup()
""")

    raise_nodes = [
        node
        for node, label in labels.items()
        if label.startswith("RAISE:")
    ]
    assert len(raise_nodes) == 1

    outer_cleanup = unique_node(labels, "outer_cleanup()")

    # An exception from the inner FINALLY must propagate through the
    # enclosing TRY and execute its FINALLY suite.
    assert has_path(edges, raise_nodes[0], outer_cleanup)

    # The exception must propagate only after the outer cleanup completes.
    unhandled = unique_node(labels, "UNHANDLED EXCEPTION")
    assert has_path(edges, outer_cleanup, unhandled)

    # The inner exception must not bypass the outer FINALLY suite.
    assert not any(
        source == raise_nodes[0] and target == unhandled
        for source, target, _ in edges
    )




def test_shared_finally_does_not_emit_duplicate_edges():
    _, labels, edges = build_graph("""
def process_file(filename):
    file = None
    try:
        file = open(filename, "r")
        content = file.read()
    except FileNotFoundError:
        print("File not found")
        raise
    else:
        print("File processed successfully")
    finally:
        if file is not None:
            file.close()
        print("Processing finished")
    return content
""")

    cleanup = unique_node(labels, "print('Processing finished')")
    exception_exit = unique_node(labels, "EXCEPTION EXIT")

    # Several pending continuations may converge on the same edge.
    # The rendered CFG must contain that edge only once.
    matching_edges = [
        edge
        for edge in edges
        if edge[0] == cleanup and edge[1] == exception_exit
    ]

    assert len(matching_edges) == 1
