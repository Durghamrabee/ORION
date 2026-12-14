"""Non-executing Python syntax check. It is not a security or correctness proof."""
import ast


def check_python(source):
    if not isinstance(source,str) or not source.strip() or len(source)>12000 or "\x00" in source:
        raise ValueError("Invalid Python source")
    try:
        ast.parse(source,filename="<submitted>",mode="exec")
    except SyntaxError as exc:
        return {"valid":False,"line":exc.lineno,"column":exc.offset,
                "message":exc.msg,"executed":False}
    except (ValueError,RecursionError,MemoryError):
        return {"valid":False,"message":"Parser rejected input.","executed":False}
    return {"valid":True,"message":"Python AST parsing passed; no execution or semantic verification.",
            "executed":False}
