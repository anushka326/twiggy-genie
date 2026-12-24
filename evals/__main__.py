import asyncio
from .runner import parser, run

if __name__ == "__main__":
    args = parser()
    try:
        raise SystemExit(asyncio.run(run(args.parse_args())))
    except (ValueError, FileNotFoundError) as exc:
        args.error(str(exc))
