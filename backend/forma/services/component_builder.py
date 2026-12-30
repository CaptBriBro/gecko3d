"""Coordinate component edits, pad generation, and parametric STEP assets."""
from ..domain.models import Component
from ..electronics.pad_arrays import PadArrayGenerator
from ..assembly.package import PackageGeometry

class ComponentBuilder:
    def __init__(self,library):self.library=library;self.arrays=PadArrayGenerator();self.geometry=PackageGeometry()
    def pads(self,component,spec):return self.arrays.generate(component,spec)
    def package(self,component,recipe):
        data=self.geometry.step_bytes(component,recipe)
        ref=self.library.import_step(data,'generated-component.step',0)
        return Component.model_validate({**component.model_dump(),'step_model':ref.model_dump(),'package_recipe':recipe.model_dump(),'verified':False})
