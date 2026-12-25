"""Post-processors: turn JCAD's generic G-code into the dialect of a specific controller. They never touch the motion
(G00-G03 lines are passed through unchanged); only headers, tool change, spindle/end codes, comments and numbering differ.
Dialects: generic, grbl (router/mill, no lathe), mach3, linuxcnc, fanuc. Check each program in your controller's simulator first."""
import re

DIALECTS = ("generic", "grbl", "mach3", "linuxcnc", "fanuc")

def _comment_ascii(s): return re.sub(r"[^A-Z0-9 .\-/+:,]", "", s.upper()).strip()[:60]

def convert(g, dialect="generic", kind="mill", program=1, number=None):
    if dialect not in DIALECTS: raise ValueError(f"unknown post dialect '{dialect}' ({', '.join(DIALECTS)})")
    lines = [l.strip() for l in g.splitlines() if l.strip()]
    if dialect == "generic": return "\n".join(lines) + "\n"
    if dialect == "grbl" and kind == "lathe": raise ValueError("GRBL has no lathe mode (no feed per revolution); use mach3, linuxcnc or fanuc for turning")
    out = []; title = "JCAD"; num = (dialect == "fanuc") if number is None else bool(number); head_done = False
    for ln in lines:
        if ln.startswith("(") and title == "JCAD": title = ln.strip("() ").strip(); 
        if re.match(r"^T\d+ M06$", ln):
            t = int(ln.split()[0][1:])
            ln = {"grbl": f"( manual tool change: load tool {t} )", "mach3": f"T{t} M6", "linuxcnc": f"T{t} M6"}.get(dialect, ln)
        elif ln.startswith("("): ln = f"({_comment_ascii(ln.strip('() '))})" if dialect == "fanuc" else ln
        elif dialect in ("grbl", "mach3", "linuxcnc"): ln = re.sub(r"\bM0([0-9])\b", r"M\1", ln)
        if dialect == "grbl" and ln == "M30": ln = "M2"
        if dialect == "fanuc" and kind == "mill" and ln == "M05": out += ["G91 G28 Z0", "G90"]
        out.append(ln)
        if not head_done and ln.startswith("G21"):
            head_done = True
            out += {"mach3": ["G40 G49 G80"], "linuxcnc": ["G40 G49 G80", "G64 P0.01"], "fanuc": ["G40 G49 G80" if kind == "mill" else "G40"]}.get(dialect, [])
    if dialect == "fanuc":
        out = [("N%d %s" % (10 * (i + 1), l) if num and not l.startswith("(") else l) for i, l in enumerate(out)]
        out = ["%", f"O{int(program):04d} ({_comment_ascii(title) or 'JCAD'})"] + out + ["%"]
    return "\n".join(out) + "\n"
