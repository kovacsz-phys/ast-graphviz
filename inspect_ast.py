import ast

with open("example.py", "r") as file:
    source = file.read()

tree = ast.parse(source)

print(ast.dump(tree, indent=4))
