"""Shared test setup: keep the CAD disk cache out of the user's data folder."""
import os
import tempfile

os.environ.setdefault('FORMA_CAD_CACHE_DIR', tempfile.mkdtemp(prefix='forma-cad-cache-'))
