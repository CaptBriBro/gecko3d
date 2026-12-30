"""Moved: the Tripo terminal now lives in mimir (``python -m tripo3d.cli``). Kept as a pointer only."""
if __name__ == '__main__':
    import asyncio
    from tripo3d.cli import main
    asyncio.run(main())
