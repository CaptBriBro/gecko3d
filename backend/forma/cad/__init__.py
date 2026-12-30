"""CAD kernels (CadQuery / OpenCascade)."""
from .occ_fast import install as _install_occ_fast

_install_occ_fast()  # same results, ~100x cheaper Edges()/Faces()/Solids() (see occ_fast)
