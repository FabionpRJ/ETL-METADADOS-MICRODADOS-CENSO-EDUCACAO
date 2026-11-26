"""Permite `python -m censo_etl`: repassa para `censo_etl.cli.main`."""
import sys

from censo_etl.cli import main

sys.exit(main())
