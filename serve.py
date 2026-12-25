import sys
from jcad.server import serve
serve(int(sys.argv[1]) if len(sys.argv) > 1 else 8765)
