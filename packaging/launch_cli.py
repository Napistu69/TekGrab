import sys

from tekgrab.__main__ import cli, main

if __name__ == "__main__":
    args = sys.argv[1:]
    if args and args[0] in ("--version", "--cli"):
        sys.exit(main())
    sys.exit(cli(args))
