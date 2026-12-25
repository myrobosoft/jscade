"""Safe expression evaluator for "=..." values in JCAD documents (no eval)."""
import ast, math, operator as op
_B = {ast.Add: op.add, ast.Sub: op.sub, ast.Mult: op.mul, ast.Div: op.truediv,
      ast.Pow: op.pow, ast.Mod: op.mod, ast.USub: op.neg, ast.UAdd: op.pos}
_F = {k: getattr(math, k) for k in ("sin", "cos", "tan", "sqrt", "radians", "degrees", "ceil", "floor")}

def evaluate(s, env):
    def ev(n):
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float)): return n.value
        if isinstance(n, ast.Name):
            if n.id in env: return env[n.id]
            if n.id == "pi": return math.pi
            raise NameError(f"unknown parameter '{n.id}'")
        if isinstance(n, ast.BinOp): return _B[type(n.op)](ev(n.left), ev(n.right))
        if isinstance(n, ast.UnaryOp): return _B[type(n.op)](ev(n.operand))
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in _F:
            return _F[n.func.id](*map(ev, n.args))
        raise ValueError(f"unsupported expression: {s}")
    return ev(ast.parse(s, mode="eval").body)

def resolve(v, env):
    if isinstance(v, str) and v.startswith("="): return evaluate(v[1:], env)
    if isinstance(v, list): return [resolve(x, env) for x in v]
    if isinstance(v, dict): return {k: resolve(x, env) for k, x in v.items()}
    return v
