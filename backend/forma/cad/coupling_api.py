"""Reusable independent settings for planar face coupling."""
from copy import deepcopy
from ..domain.face import CouplingParameters

class FaceCouplingPreset:
    def __init__(self,cad,**settings):
        self._cad=cad
        self._defaults=CouplingParameters(**settings).model_dump(mode='json')
    @property
    def defaults(self):return deepcopy(self._defaults)
    def copy(self,**changes):return FaceCouplingPreset(self._cad,**{**self.defaults,**changes})
    def __call__(self,first,second,first_face,second_face,**changes):
        return self._cad.face_couple(first,second,first_face,second_face,**{**self.defaults,**changes})
