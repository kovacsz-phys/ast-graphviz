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



    def __init__(self, function_name):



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

            splines="spline",

            outputorder="edgesfirst",

            pad="0.4"

        )



        self.graph.attr(

            "node",

            fontname="Arial",

            margin="0.14,0.09"

        )



        self.graph.attr(

            "edge",

            fontname="Arial",

            fontsize="10",

            arrowsize="0.8"

        )



        self.counter = 0

        self.cluster_counter = 0

        self.cluster_stack = []



        self.graph.node(

            "entry", "START",

            shape="oval",

            style="filled",

            fillcolor="lightgreen"

        )



        self.graph.node(

            "exit", "END",

            shape="oval",

            style="filled",

            fillcolor="lightcoral"

        )



    # ----------------------------------------

    # CREATE A NEW GRAPH NODE

    # ----------------------------------------



    def new_node(self, label, shape="box", color="white"):



        node_id = f"node{self.counter}"

        self.counter += 1



        target = (

            self.cluster_stack[-1]

            if self.cluster_stack

            else self.graph

        )



        target.node(

            node_id,

            label,

            shape=shape,

            style="filled",

            fillcolor=color

        )



        return node_id



    # ----------------------------------------

    # CONNECT INCOMING EDGES

    # ----------------------------------------



    def connect(self, incoming, target):



        for source, label in incoming:



            self.graph.edge(

                source,

                target,

                label=label or ""

            )



    # ----------------------------------------

    # BUILD A VISUAL BRANCH CLUSTER

    # ----------------------------------------



    # ----------------------------------------

    # BUILD A VISUAL BRANCH CLUSTER

    # ----------------------------------------



    # ----------------------------------------

    # BUILD A VISUAL BRANCH CLUSTER

    # ----------------------------------------



    # ----------------------------------------

    # BUILD A VISUAL BRANCH CLUSTER

    # ----------------------------------------



    def build_cluster(

        self,

        statements,

        incoming,

        label,

        color,

        loop_context=None,

        entry_label=None,

        entry_color="lightblue"

    ):



        if not statements and entry_label is None:

            return incoming



        cluster_id = f"cluster_{self.cluster_counter}"

        self.cluster_counter += 1



        # Use a different palette for each nesting depth.

        palette = [

            ("#eaf8ea", "#398439"),  # Outer: green

            ("#eaf2ff", "#3973ac"),  # Nested: blue

            ("#fff5df", "#b88632"),  # Deeper: yellow

            ("#f3eaff", "#8050a0"),  # Deeper: purple

            ("#ffeaea", "#b34b4b"),  # Deeper: red

        ]



        depth = len(self.cluster_stack)

        fill_color, border_color = palette[

            min(depth, len(palette) - 1)

        ]



        parent = (

            self.cluster_stack[-1]

            if self.cluster_stack

            else self.graph

        )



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

                margin="24"

            )



            self.cluster_stack.append(cluster)



            try:



                if entry_label is not None:



                    entry_node = self.new_node(

                        entry_label,

                        color=entry_color

                    )



                    self.connect(incoming, entry_node)



                    exits = self.build_block(

                        statements,

                        [(entry_node, None)],

                        loop_context

                    )



                else:



                    exits = self.build_block(

                        statements,

                        incoming,

                        loop_context

                    )



            finally:

                self.cluster_stack.pop()



        return exits



    def build_block(self, statements, incoming, loop_context=None):



        for statement in statements:



            # --------------------------------

            # IF / ELIF / ELSE

            # --------------------------------



            if isinstance(statement, ast.If):



                condition = ast.unparse(statement.test)



                condition_node = self.new_node(

                    f"IF: {condition}",

                    shape="diamond",

                    color="lightyellow"

                )



                self.connect(incoming, condition_node)



                true_exits = self.build_cluster(

                    statement.body,

                    [(condition_node, "TRUE")],

                    f"TRUE: {condition}",

                    "honeydew",

                    loop_context

                )



                false_exits = self.build_cluster(

                    statement.orelse,

                    [(condition_node, "FALSE")],

                    f"FALSE: {condition}",

                    "mistyrose",

                    loop_context

                )



                incoming = true_exits + false_exits



            # --------------------------------

            # WHILE LOOP

            # --------------------------------



            elif isinstance(statement, ast.While):



                condition = ast.unparse(statement.test)



                condition_node = self.new_node(

                    f"WHILE: {condition}",

                    shape="diamond",

                    color="lightyellow"

                )



                self.connect(incoming, condition_node)



                current_loop = {

                    "breaks": [],

                    "continue_target": condition_node

                }



                body_exits = self.build_cluster(

                    statement.body,

                    [(condition_node, "TRUE")],

                    f"WHILE BODY: {condition}",

                    "honeydew",

                    current_loop

                )



                self.connect(body_exits, condition_node)



                false_exits = self.build_cluster(

                    statement.orelse,

                    [(condition_node, "FALSE")],

                    f"WHILE ELSE: {condition}",

                    "mistyrose",

                    loop_context

                )



                incoming = false_exits + current_loop["breaks"]



            # --------------------------------

            # FOR LOOP

            # --------------------------------



            elif isinstance(statement, ast.For):



                target = ast.unparse(statement.target)

                iterable = ast.unparse(statement.iter)



                iterator_node = self.new_node(

                    f"ITERATOR: iter({iterable})",

                    color="lightcyan"

                )



                self.connect(incoming, iterator_node)



                condition_node = self.new_node(

                    f"FOR: next item for {target}?",

                    shape="diamond",

                    color="lightyellow"

                )



                self.graph.edge(iterator_node, condition_node)



                current_loop = {

                    "breaks": [],

                    "continue_target": condition_node

                }



                body_exits = self.build_cluster(

                    statement.body,

                    [(condition_node, "TRUE")],

                    f"FOR BODY: {target} in {iterable}",

                    "honeydew",

                    current_loop,

                    entry_label=f"{target} = next item",

                    entry_color="lightblue"

                )



                self.connect(body_exits, condition_node)



                false_exits = self.build_cluster(

                    statement.orelse,

                    [(condition_node, "FALSE")],

                    f"FOR ELSE: {target} in {iterable}",

                    "mistyrose",

                    loop_context

                )



                incoming = false_exits + current_loop["breaks"]



            # --------------------------------

            # BREAK

            # --------------------------------



            elif isinstance(statement, ast.Break):



                if loop_context is None:

                    raise ValueError(

                        "'break' encountered outside a supported loop"

                    )



                node = self.new_node(

                    "BREAK",

                    color="lightcoral"

                )



                self.connect(incoming, node)



                loop_context["breaks"].append((node, None))



                incoming = []



            # --------------------------------

            # CONTINUE

            # --------------------------------



            elif isinstance(statement, ast.Continue):



                if loop_context is None:

                    raise ValueError(

                        "'continue' encountered outside a supported loop"

                    )



                node = self.new_node(

                    "CONTINUE",

                    color="lightblue"

                )



                self.connect(incoming, node)



                self.graph.edge(

                    node,

                    loop_context["continue_target"],

                    label="NEXT ITERATION"

                )



                incoming = []



            # --------------------------------

            # RETURN

            # --------------------------------



            elif isinstance(statement, ast.Return):



                value = (

                    ast.unparse(statement.value)

                    if statement.value is not None

                    else "None"

                )



                node = self.new_node(

                    f"RETURN: {value}",

                    color="lightblue"

                )



                self.connect(incoming, node)



                self.graph.edge(node, "exit")



                incoming = []



            # --------------------------------

            # OTHER STATEMENTS

            # --------------------------------



            else:



                label = ast.unparse(statement)



                node = self.new_node(

                    label,

                    color="white"

                )



                self.connect(incoming, node)



                incoming = [(node, None)]



        return incoming



    # ----------------------------------------

    # BUILD COMPLETE CONTROL-FLOW GRAPH

    # ----------------------------------------



    def build(self, function):



        remaining = self.build_block(

            function.body,

            [("entry", None)]

        )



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

            cleanup=True

        )

    

        print(f"Generated: {cfg_filename}.png")



    print("All AST graphs generated successfully.")





if __name__ == "__main__":

    main()

