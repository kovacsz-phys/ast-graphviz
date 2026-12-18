import ast

import re

from graphviz import Digraph





# --------------------------------------------------

# TYPE INFERENCE

# --------------------------------------------------



class TypeInferencer:



    def __init__(self):

        self.types = {}



    def annotation_type(self, annotation):



        if annotation is None:

            return "unknown"



        return ast.unparse(annotation)



    def infer(self, node):



        if node is None:

            return "None"



        # Constants: int, float, str, bool, None

        if isinstance(node, ast.Constant):

            return type(node.value).__name__



        # Variables

        if isinstance(node, ast.Name):

            return self.types.get(node.id, "unknown")



        # Lists

        if isinstance(node, ast.List):

            return "list"



        # Tuples

        if isinstance(node, ast.Tuple):

            return "tuple"



        # Dictionaries

        if isinstance(node, ast.Dict):

            return "dict"



        # Sets

        if isinstance(node, ast.Set):

            return "set"



        # Arithmetic operations

        if isinstance(node, ast.BinOp):



            left = self.infer(node.left)

            right = self.infer(node.right)



            if isinstance(node.op, ast.Div):

                return "float"



            if left == right:

                return left



            if "float" in (left, right):

                return "float"



            return "unknown"



        # Comparisons

        if isinstance(node, (ast.Compare, ast.BoolOp)):

            return "bool"



        # Unary operations

        if isinstance(node, ast.UnaryOp):

            return self.infer(node.operand)



        # Function calls

        if isinstance(node, ast.Call):



            if isinstance(node.func, ast.Name):



                name = node.func.id



                builtin_types = {

                    "int": "int",

                    "float": "float",

                    "str": "str",

                    "bool": "bool",

                    "list": "list",

                    "tuple": "tuple",

                    "dict": "dict",

                    "set": "set",

                    "len": "int",

                    "sum": "unknown",

                    "min": "unknown",

                    "max": "unknown",

                    "abs": "unknown",

                }



                if name in builtin_types:

                    return builtin_types[name]



            if isinstance(node.func, ast.Attribute):



                method = node.func.attr



                method_types = {

                    "split": "list[str]",

                    "upper": "str",

                    "lower": "str",

                    "append": "None",

                    "keys": "dict_keys",

                    "values": "dict_values",

                    "items": "dict_items",

                }



                if method in method_types:

                    return method_types[method]



            return "unknown"



        # Indexing

        if isinstance(node, ast.Subscript):

            return "unknown"



        # List comprehensions

        if isinstance(node, ast.ListComp):

            return "list"



        # Conditional expression

        if isinstance(node, ast.IfExp):

            left = self.infer(node.body)

            right = self.infer(node.orelse)



            return left if left == right else "unknown"



        return "unknown"



    def update_assignment(self, node):



        if isinstance(node, ast.Assign):



            inferred_type = self.infer(node.value)



            for target in node.targets:

                if isinstance(target, ast.Name):

                    self.types[target.id] = inferred_type



        elif isinstance(node, ast.AnnAssign):



            if isinstance(node.target, ast.Name):

                self.types[node.target.id] = (

                    self.annotation_type(node.annotation)

                )





# --------------------------------------------------

# AST GRAPH GENERATOR

# --------------------------------------------------



class ASTGraphBuilder:



    def __init__(self, function):



        self.function = function

        self.graph = Digraph(

            name=function.name,

            format="png"

        )



        self.graph.attr(

            rankdir="TB",

            labelloc="t",

            label=f"AST: {function.name}",

            nodesep="0.3",

            ranksep="0.5"

        )



        self.graph.attr(

            "node",

            shape="box",

            style="rounded,filled",

            fontname="Arial",

            fontsize="10"

        )



        self.graph.attr(

            "edge",

            fontname="Arial",

            fontsize="9"

        )



        self.counter = 0

        self.inferencer = TypeInferencer()



        self._register_arguments()



    def _register_arguments(self):



        arguments = self.function.args



        all_args = (

            arguments.posonlyargs

            + arguments.args

            + arguments.kwonlyargs

        )



        for argument in all_args:



            annotation = argument.annotation



            if annotation is not None:

                self.inferencer.types[argument.arg] = (

                    ast.unparse(annotation)

                )



    def new_node(self, label, node_type):



        node_id = f"node{self.counter}"

        self.counter += 1



        # Different visual categories

        if node_type in ("FunctionDef", "AsyncFunctionDef"):

            fill = "#D9EAF7"



        elif node_type in ("If", "For", "While"):

            fill = "#FFF2CC"



        elif node_type in ("Return",):

            fill = "#D9EAD3"



        elif node_type in (

            "List", "Tuple", "Dict", "Set", "Constant"

        ):

            fill = "#FCE4D6"



        else:

            fill = "#EEEEEE"



        self.graph.node(

            node_id,

            label,

            fillcolor=fill

        )



        return node_id



    def visit(self, node, parent=None, field_name=""):



        if not isinstance(node, ast.AST):

            return



        # Avoid clutter from contextual AST nodes.

        if isinstance(node, ast.expr_context):

            return



        node_type = type(node).__name__



        source = ast.get_source_segment(

            self.source,

            node

        )



        if source is None:

            source = node_type



        source = " ".join(source.split())



        if len(source) > 65:

            source = source[:62] + "..."



        inferred_type = self.inferencer.infer(node)



        # Display data types for expressions and variables.

        if isinstance(node, ast.expr):

            label = f"{node_type}\n{source}\nType: {inferred_type}"

        else:

            label = f"{node_type}\n{source}"



        node_id = self.new_node(label, node_type)



        if parent is not None:

            self.graph.edge(

                parent,

                node_id,

                label=field_name

            )



        # Update symbol information after assignments.

        self.inferencer.update_assignment(node)



        # Traverse children automatically.

        for field, value in ast.iter_fields(node):



            if field in ("ctx", "type_comment"):

                continue



            if isinstance(value, ast.AST):



                self.visit(value, node_id, field)



            elif isinstance(value, list):



                for index, item in enumerate(value):



                    if isinstance(item, ast.AST):



                        self.visit(

                            item,

                            node_id,

                            f"{field}[{index}]"

                        )



        return node_id



    def build(self, source):



        self.source = source



        self.visit(self.function)



        return self.graph







class CFGBuilder:

    def __init__(self, function_name, exception_level='standard'):
        valid_levels = {"basic", "standard", "comprehensive"}
        if exception_level not in valid_levels:
            raise ValueError(
                f"Invalid exception level {exception_level!r}. "
                f"Choose from {sorted(valid_levels)}."
            )

        self.exception_level = exception_level

        self.graph = Digraph(function_name, format="png")
        self.graph.attr(
            rankdir="TB",
            label=f"Control-flow graph: {function_name}",
            labelloc="t",
            fontsize="18",
            compound="true",
            newrank="true",
            nodesep="0.75",
            ranksep="1.0",
            splines="curved",
            outputorder="edgesfirst",
            pad="0.4",
        )
        self.graph.attr("node", fontname="Arial", margin="0.14,0.09")
        self.graph.attr(
            "edge", fontname="Arial", fontsize="10", arrowsize="0.8"
        )

        self.counter = 0
        self.cluster_counter = 0
        self.cluster_stack = []
        # Each frame represents one lexical finally suite.  Transfers leaving
        # that suite register here and are resumed after the shared suite runs.
        self.finally_stack = []
        # Each exception target is (node_id, finally_stack_depth).
        self.exception_stack = []
        self.exception_incoming = {}
        # Gateways are local collection points for exceptional paths.
        self.exception_gateways = set()
        self.unhandled_exception_node = None
        self.exception_exit_node = None
        # Track emitted CFG edges to avoid visually identical duplicates.
        self.emitted_edges = set()

        self.graph.node(
            "entry", "START", shape="oval", style="filled",
            fillcolor="lightgreen"
        )
        self.graph.node(
            "exit", "END", shape="oval", style="filled",
            fillcolor="lightcoral"
        )

    def new_node(
        self, label, shape="box", color="white", global_node=False
    ):
        node_id = f"node{self.counter}"
        self.counter += 1

        if global_node:
            target = self.graph
        else:
            target = self.cluster_stack[-1] if self.cluster_stack else self.graph

        target.node(
            node_id, label, shape=shape, style="filled", fillcolor=color
        )
        return node_id

    def connect(
        self, incoming, target, exceptional=False,
        layout_constraint=None,
    ):
        """Connect CFG nodes with distinct normal and exceptional routing."""
        for source, label in incoming:
            is_exceptional = exceptional or label in {
                "POSSIBLE EXCEPTION",
                "EXCEPTION",
                "NO MATCH",
            }

            # Multiple control-flow continuations can converge on the
            # same edge. Such an edge only needs to appear once in the CFG.
            edge_key = (source, target, label, is_exceptional)

            if edge_key in self.emitted_edges:
                continue

            self.emitted_edges.add(edge_key)

            attributes = {"label": label or ""}

            if is_exceptional:
                attributes.update(
                    color="#c0392b",
                    fontcolor="#c0392b",
                    style="dashed",
                    penwidth="1.5",
                    # Most exceptional edges should not affect node ranking.
                    # Local gateway connections help Graphviz place
                    # related exception nodes together. Long-range
                    # propagation edges stay outside the main ranks.
                    constraint=(
                        "true" if (
                            layout_constraint
                            if layout_constraint is not None
                            else target in self.exception_gateways
                        ) else "false"
                    ),
                    weight=(
                        "2" if (
                            layout_constraint
                            if layout_constraint is not None
                            else target in self.exception_gateways
                        ) else "0"
                    ),
                )

            self.graph.edge(source, target, **attributes)

    def build_cluster(
        self,
        statements,
        incoming,
        label,
        color,
        loop_context=None,
        entry_label=None,
        entry_color="lightblue",
        exception_gateway=None,
    ):
        if (
            not statements
            and entry_label is None
            and exception_gateway is None
        ):
            return incoming

        cluster_id = f"cluster_{self.cluster_counter}"
        self.cluster_counter += 1
        palette = [
            ("#eaf8ea", "#398439"),
            ("#eaf2ff", "#3973ac"),
            ("#fff5df", "#b88632"),
            ("#f3eaff", "#8050a0"),
            ("#ffeaea", "#b34b4b"),
        ]
        depth = len(self.cluster_stack)
        fill_color, border_color = palette[min(depth, len(palette) - 1)]
        parent = self.cluster_stack[-1] if self.cluster_stack else self.graph

        with parent.subgraph(name=cluster_id) as cluster:
            cluster.attr(
                label=label,
                labelloc="t",
                labeljust="l",
                style="rounded,filled",
                color=border_color,
                fillcolor=fill_color,
                penwidth="2",
                fontname="Arial",
                fontsize="12",
                margin="24",
            )
            self.cluster_stack.append(cluster)
            gateway_added = False
            try:
                # Create the exception collector inside its owning cluster.
                # All exceptions from this block converge here before being
                # forwarded to the try statement's dispatch node.
                if exception_gateway is not None:
                    gateway = self.new_node(
                        "EXCEPTION GATEWAY",
                        shape="diamond",
                        color="mistyrose",
                    )
                    exception_gateway.append(gateway)
                    self.exception_gateways.add(gateway)
                    self.exception_stack.append(
                        (gateway, len(self.finally_stack))
                    )
                    gateway_added = True

                if entry_label is not None:
                    entry_node = self.new_node(entry_label, color=entry_color)
                    self.connect(incoming, entry_node)
                    exits = self.build_block(
                        statements, [(entry_node, None)], loop_context
                    )
                else:
                    exits = self.build_block(statements, incoming, loop_context)
            finally:
                if gateway_added:
                    self.exception_stack.pop()
                self.cluster_stack.pop()
        return exits

    def _run_finalizers(self, incoming, target_depth, continuation):
        """Register a pending transfer at its innermost shared finally suite.

        The suite itself is built once, when its owning try statement has
        finished discovering all normal and abrupt exits.
        """
        if len(self.finally_stack) <= target_depth:
            continuation(incoming)
            return

        frame = self.finally_stack[-1]
        frame["requests"].append((list(incoming), target_depth, continuation))

    def _build_shared_finally(self, frame, loop_context):
        """Build one finally body for all transfers leaving its try statement."""
        requests = frame["requests"]
        if not requests:
            return

        combined_incoming = [
            edge
            for incoming, _, _ in requests
            for edge in incoming
        ]

        # Give all pending continuations one explicit visual entry point.
        finally_entry = self.new_node(
            "FINALLY ENTRY",
            shape="diamond",
            color="lemonchiffon",
        )
        self.connect(combined_incoming, finally_entry)

        # Exceptions raised inside this FINALLY suite first converge on
        # a gateway belonging to the FINALLY cluster.
        finally_exception_gateway = []

        saved_exception_stack = self.exception_stack
        outer_exception = frame["exception_target"]

        self.exception_stack = (
            [outer_exception] if outer_exception is not None else []
        )

        try:
            exits = self.build_cluster(
                frame["body"],
                [(finally_entry, None)],
                "FINALLY",
                "lemonchiffon",
                loop_context,
                exception_gateway=finally_exception_gateway,
            )
        finally:
            self.exception_stack = saved_exception_stack

        # Forward exceptional completion only if the FINALLY body can
        # actually raise. Preserve any enclosing finally suites.
        if finally_exception_gateway:
            gateway = finally_exception_gateway[0]

            if self.exception_incoming.get(gateway, False):
                if outer_exception is not None:
                    target, target_depth = outer_exception
                    self.exception_incoming[target] = True
                else:
                    target = self._unhandled_exception()
                    target_depth = 0

                self._run_finalizers(
                    [(gateway, "EXCEPTION")],
                    target_depth,
                    lambda pending: self.connect(
                        pending, target, exceptional=True
                    ),
                )

        # The shared cleanup may resume several possible continuations.
        # This remains a conservative, path-insensitive CFG approximation.
        for _, target_depth, continuation in requests:
            self._run_finalizers(exits, target_depth, continuation)

    def _unhandled_exception(self):
        """Return the shared gateway for exceptions leaving the function."""
        if self.exception_exit_node is None:
            self.exception_exit_node = self.new_node(
                "EXCEPTION EXIT",
                shape="diamond",
                color="mistyrose",
                global_node=True,
            )

        if self.unhandled_exception_node is None:
            self.unhandled_exception_node = self.new_node(
                "UNHANDLED EXCEPTION",
                color="lightcoral",
                global_node=True,
            )
            self.connect(
                [(self.exception_exit_node, None)],
                self.unhandled_exception_node,
            )

        return self.exception_exit_node

    def _route_raise(self, incoming):
        if self.exception_stack:
            target, target_depth = self.exception_stack[-1]
            self.exception_incoming[target] = True
        else:
            target, target_depth = self._unhandled_exception(), 0

        exceptional_incoming = [
            (source, label or "EXCEPTION")
            for source, label in incoming
        ]

        self._run_finalizers(
            exceptional_incoming,
            target_depth,
            lambda exits: self.connect(
                exits, target, exceptional=True
            ),
        )

    def _may_raise_implicitly(self, expressions):
        """
        Detect operations that may raise implicitly.

        basic:
            Only explicit raise statements are modelled.

        standard:
            Function calls, attribute access and subscription.

        comprehensive:
            Standard operations plus arithmetic, comparisons,
            comprehensions, generators and asynchronous expressions.
        """
        if self.exception_level == "basic":
            return False

        standard_nodes = (
            ast.Call,
            ast.Attribute,
            ast.Subscript,
        )

        comprehensive_nodes = standard_nodes + (
            ast.BinOp,
            ast.UnaryOp,
            ast.Compare,
            ast.Await,
            ast.YieldFrom,
            ast.ListComp,
            ast.SetComp,
            ast.DictComp,
            ast.GeneratorExp,
            ast.FormattedValue,
        )

        risky_nodes = (
            standard_nodes
            if self.exception_level == "standard"
            else comprehensive_nodes
        )

        for expression in expressions:
            if expression is None:
                continue

            if any(
                isinstance(node, risky_nodes)
                for node in ast.walk(expression)
            ):
                return True

        return False

    def _route_implicit_exception(self, source_node, expressions):
        """Add a possible exceptional path without removing normal flow."""
        if self._may_raise_implicitly(expressions):
            self._route_raise([(source_node, "POSSIBLE EXCEPTION")])

    def _statement_expressions(self, statement):
        """Extract direct expression fields from a simple statement."""
        expressions = []

        for _, value in ast.iter_fields(statement):
            if isinstance(value, ast.expr):
                expressions.append(value)
            elif isinstance(value, list):
                expressions.extend(
                    item for item in value if isinstance(item, ast.expr)
                )

        return expressions

    def _build_try(self, statement, incoming, loop_context):
        dispatch = self.new_node(
            "EXCEPTION DISPATCH", shape="diamond", color="mistyrose"
        )
        self.exception_incoming[dispatch] = False

        outer_exception = (
            self.exception_stack[-1] if self.exception_stack else None
        )
        has_finally = bool(statement.finalbody)
        frame = None
        if has_finally:
            frame = {
                "body": statement.finalbody,
                "exception_target": outer_exception,
                "requests": [],
            }
            self.finally_stack.append(frame)

        # Exceptions raised in the try body first converge on a gateway
        # inside the TRY cluster. A single edge then reaches the dispatcher.
        exception_gateway = []
        body_exits = self.build_cluster(
            statement.body,
            incoming,
            "TRY",
            "aliceblue",
            loop_context,
            exception_gateway=exception_gateway,
        )

        if exception_gateway:
            gateway = exception_gateway[0]
            if self.exception_incoming.get(gateway, False):
                self.exception_incoming[dispatch] = True
                self.connect(
                    [(gateway, "EXCEPTION")],
                    dispatch,
                    exceptional=True,
                    layout_constraint=True,
                )

        # The else suite is reached only by normal completion of the try body.
        if statement.orelse:
            else_exception_gateway = [] if has_finally else None

            if outer_exception is not None:
                self.exception_stack.append(outer_exception)

            try:
                normal_try_exits = self.build_cluster(
                    statement.orelse,
                    body_exits,
                    "TRY ELSE",
                    "honeydew",
                    loop_context,
                    exception_gateway=else_exception_gateway,
                )
            finally:
                if outer_exception is not None:
                    self.exception_stack.pop()

            # Aggregate exceptions locally before scheduling the shared
            # finally suite. Exceptions in TRY ELSE are not handled by
            # this try statement's except clauses.
            if (
                else_exception_gateway
                and self.exception_incoming.get(
                    else_exception_gateway[0], False
                )
            ):
                self._route_raise(
                    [(else_exception_gateway[0], "EXCEPTION")]
                )
        else:
            normal_try_exits = body_exits

        handler_exits = []
        has_bare_handler = False
        for handler in statement.handlers:
            if handler.type is None:
                handler_label = "EXCEPT"
                has_bare_handler = True
            else:
                handler_label = f"EXCEPT {ast.unparse(handler.type)}"
            if handler.name:
                handler_label += f" as {handler.name}"

            handler_entry = self.new_node(handler_label, color="mistyrose")
            self.connect(
                [(dispatch, handler_label)],
                handler_entry,
                exceptional=True,
                layout_constraint=True,
            )

            handler_exception_gateway = [] if has_finally else None

            if outer_exception is not None:
                self.exception_stack.append(outer_exception)

            try:
                exits = self.build_cluster(
                    handler.body,
                    [(handler_entry, None)],
                    f"HANDLER: {handler_label}",
                    "mistyrose",
                    loop_context,
                    exception_gateway=handler_exception_gateway,
                )
            finally:
                if outer_exception is not None:
                    self.exception_stack.pop()

            # Exceptions raised by a handler are not caught by sibling
            # handlers. Route its local gateway through the shared finally.
            if (
                handler_exception_gateway
                and self.exception_incoming.get(
                    handler_exception_gateway[0], False
                )
            ):
                self._route_raise(
                    [(handler_exception_gateway[0], "EXCEPTION")]
                )

            handler_exits.extend(exits)

        # A typed-handler dispatch may fail to match. That path still executes
        # this try statement's finally suite before propagating outward.
        if self.exception_incoming[dispatch] and not has_bare_handler:
            propagate = self.new_node(
                "PROPAGATE EXCEPTION", color="lightcoral"
            )
            self.connect(
                [(dispatch, "NO MATCH")],
                propagate,
                exceptional=True,
            )
            if outer_exception is not None:
                target, target_depth = outer_exception
                self.exception_incoming[target] = True
            else:
                target, target_depth = self._unhandled_exception(), 0
            self._run_finalizers(
                [(propagate, "EXCEPTION")],
                target_depth,
                lambda exits: self.connect(
                    exits, target, exceptional=True
                ),
            )

        normal_exits = normal_try_exits + handler_exits

        if has_finally:
            # Normal completion is another continuation of the same shared
            # cleanup suite.  Its result is captured for the enclosing block.
            normal_result = []
            if normal_exits:
                frame["requests"].append(
                    (
                        list(normal_exits),
                        len(self.finally_stack),
                        lambda exits: normal_result.extend(exits),
                    )
                )

            popped = self.finally_stack.pop()
            assert popped is frame
            self._build_shared_finally(frame, loop_context)
            normal_exits = normal_result

        return normal_exits

    def build_block(self, statements, incoming, loop_context=None):
        previous_loop = getattr(self, "_active_loop", None)
        self._active_loop = loop_context
        try:
            for statement in statements:
                if isinstance(statement, ast.If):
                    condition = ast.unparse(statement.test)
                    condition_node = self.new_node(
                        f"IF: {condition}", shape="diamond", color="lightyellow"
                    )
                    self.connect(incoming, condition_node)
                    self._route_implicit_exception(
                        condition_node, [statement.test]
                    )
                    true_exits = self.build_cluster(
                        statement.body, [(condition_node, "TRUE")],
                        f"TRUE: {condition}", "honeydew", loop_context
                    )
                    false_exits = self.build_cluster(
                        statement.orelse, [(condition_node, "FALSE")],
                        f"FALSE: {condition}", "mistyrose", loop_context
                    )
                    incoming = true_exits + false_exits

                elif isinstance(statement, ast.While):
                    condition = ast.unparse(statement.test)
                    condition_node = self.new_node(
                        f"WHILE: {condition}", shape="diamond", color="lightyellow"
                    )
                    self.connect(incoming, condition_node)
                    self._route_implicit_exception(
                        condition_node, [statement.test]
                    )
                    current_loop = {
                        "breaks": [],
                        "continue_target": condition_node,
                        "finally_depth": len(self.finally_stack),
                    }
                    body_exits = self.build_cluster(
                        statement.body, [(condition_node, "TRUE")],
                        f"WHILE BODY: {condition}", "honeydew", current_loop
                    )
                    self.connect(body_exits, condition_node)
                    false_exits = self.build_cluster(
                        statement.orelse, [(condition_node, "FALSE")],
                        f"WHILE ELSE: {condition}", "mistyrose", loop_context
                    )
                    incoming = false_exits + current_loop["breaks"]

                elif isinstance(statement, ast.For):
                    target = ast.unparse(statement.target)
                    iterable = ast.unparse(statement.iter)
                    iterator_node = self.new_node(
                        f"ITERATOR: iter({iterable})", color="lightcyan"
                    )
                    self.connect(incoming, iterator_node)
                    self._route_implicit_exception(
                        iterator_node, [statement.iter]
                    )
                    condition_node = self.new_node(
                        f"FOR: next item for {target}?",
                        shape="diamond", color="lightyellow"
                    )
                    self.graph.edge(iterator_node, condition_node)
                    current_loop = {
                        "breaks": [],
                        "continue_target": condition_node,
                        "finally_depth": len(self.finally_stack),
                    }
                    body_exits = self.build_cluster(
                        statement.body, [(condition_node, "TRUE")],
                        f"FOR BODY: {target} in {iterable}", "honeydew",
                        current_loop,
                        entry_label=f"{target} = next item",
                        entry_color="lightblue",
                    )
                    self.connect(body_exits, condition_node)
                    false_exits = self.build_cluster(
                        statement.orelse, [(condition_node, "FALSE")],
                        f"FOR ELSE: {target} in {iterable}", "mistyrose",
                        loop_context,
                    )
                    incoming = false_exits + current_loop["breaks"]

                elif isinstance(statement, ast.Try):
                    incoming = self._build_try(statement, incoming, loop_context)

                elif isinstance(statement, ast.Break):
                    if loop_context is None:
                        raise ValueError("'break' encountered outside a supported loop")
                    node = self.new_node("BREAK", color="lightcoral")
                    self.connect(incoming, node)
                    self._run_finalizers(
                        [(node, None)],
                        loop_context["finally_depth"],
                        lambda exits: loop_context["breaks"].extend(exits),
                    )
                    incoming = []

                elif isinstance(statement, ast.Continue):
                    if loop_context is None:
                        raise ValueError("'continue' encountered outside a supported loop")
                    node = self.new_node("CONTINUE", color="lightblue")
                    self.connect(incoming, node)
                    self._run_finalizers(
                        [(node, None)],
                        loop_context["finally_depth"],
                        lambda exits: self.connect(
                            [
                                (source, "NEXT ITERATION")
                                for source, _ in exits
                            ],
                            loop_context["continue_target"],
                        ),
                    )
                    incoming = []

                elif isinstance(statement, ast.Return):
                    value = (
                        ast.unparse(statement.value)
                        if statement.value is not None else "None"
                    )
                    node = self.new_node(f"RETURN: {value}", color="lightblue")
                    self.connect(incoming, node)
                    self._route_implicit_exception(
                        node, [statement.value]
                    )
                    self._run_finalizers(
                        [(node, None)], 0,
                        lambda exits: self.connect(exits, "exit"),
                    )
                    incoming = []

                elif isinstance(statement, ast.Raise):
                    value = ast.unparse(statement) if statement.exc else "raise"
                    node = self.new_node(f"RAISE: {value}", color="lightcoral")
                    self.connect(incoming, node)
                    self._route_raise([(node, None)])
                    incoming = []

                else:
                    label = ast.unparse(statement)
                    node = self.new_node(label, color="white")
                    self.connect(incoming, node)
                    self._route_implicit_exception(
                        node, self._statement_expressions(statement)
                    )
                    incoming = [(node, None)]
            return incoming
        finally:
            self._active_loop = previous_loop

    def build(self, function):
        remaining = self.build_block(function.body, [("entry", None)])
        self.connect(remaining, "exit")
        return self.graph


def find_functions(tree):



    functions = []



    def visit(statements, scope=""):



        for node in statements:



            if isinstance(node, ast.ClassDef):



                class_scope = (

                    f"{scope}.{node.name}"

                    if scope else node.name

                )



                visit(node.body, class_scope)



            elif isinstance(

                node,

                (ast.FunctionDef, ast.AsyncFunctionDef)

            ):



                name = (

                    f"{scope}.{node.name}"

                    if scope else node.name

                )



                functions.append((name, node))



                visit(node.body, name)



    visit(tree.body)



    return functions





# --------------------------------------------------

# MAIN PROGRAM

# --------------------------------------------------



def main():

    SOURCE_FILE = "example.py"



    with open(SOURCE_FILE, "r") as file:

        source = file.read()



    tree = ast.parse(source)



    functions = find_functions(tree)



    print(f"Found {len(functions)} functions.\n")



    for name, function in functions:



        print(f"Processing: {name}")



        builder = ASTGraphBuilder(function)



        graph = builder.build(source)

    

        cfg_builder = CFGBuilder(name)



        cfg_graph = cfg_builder.build(function)



        if name == "process_values":

            print("\\n===== PROCESS_VALUES DOT SOURCE =====")

            print(cfg_graph.source)





        filename = re.sub(

            r"[^a-zA-Z0-9_-]+",

            "_",

            name

        )



        output = graph.render(

            filename=filename + "_ast",

            cleanup=True

        )



        print(f"Generated: {output}\n")

    

        cfg_filename = re.sub(

            r"[^a-zA-Z0-9_-]+",

            "_",

            name   

        ) + "_cfg"



        cfg_graph.render(

            cfg_filename,

            cleanup=False

        )

    

        print(f"Generated: {cfg_filename}.png")



    print("All AST graphs generated successfully.")





if __name__ == "__main__":

    main()

