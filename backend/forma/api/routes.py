"""Route registration only."""
from fastapi import APIRouter
from .routers import projects, catalog, datasheets, electronics, enclosures, cad, design, layout, schematic, manufacturing, library, assistant, builder, placement, templates, organic, unified, bundles, tripo, tracks, terrarium, scenery, progress, firmware, robots

router = APIRouter(prefix='/api')
for module in (projects, catalog, datasheets, electronics, enclosures, cad, design, layout, schematic, manufacturing, library, assistant, builder, placement, templates, organic, unified, bundles, tripo, tracks, terrarium, scenery, progress, firmware, robots):
    router.include_router(module.router)
router.include_router(tracks.castle_router)
