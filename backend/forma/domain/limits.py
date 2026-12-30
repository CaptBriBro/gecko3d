"""App-wide limits. The frontend keeps the same value in ``lib/models/limits.ts``."""

# CAD objects in one project scene. A single generated set (track, castle, terrarium) is
# capped lower by its own module, so that several sets fit together.
MAX_SCENE_OBJECTS = 400

# A recipe part carries its whole command (~20 KB for a large terrarium): a full scene is ~8 MB.
MAX_PROJECT_BYTES = 16 * 1024 * 1024
# Portable file: the project again, escaped inside a JSON envelope.
MAX_PORTABLE_BYTES = 24 * 1024 * 1024
