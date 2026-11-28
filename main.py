"""Launch Who Took the Sausages? by default or forward arguments to the Griductive CLI."""

import sys

from griductive.cli import main

if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:] or ["play"]))
