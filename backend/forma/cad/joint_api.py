"""Python API for a reusable, target-independent printable joint prescription."""
from copy import deepcopy
from ..domain.joints import JointSettings

class PrintableJointPreset:
    def __init__(self,cad,**defaults):
        self._cad=cad
        if {'lower_id','upper_id','replace_joint_id'}.intersection(defaults):
            raise ValueError('Un preset non può riferirsi a corpi o giunti esistenti')
        self._defaults=JointSettings(lower_id='lower',upper_id='upper',**defaults).model_dump(exclude={'lower_id','upper_id','replace_joint_id'})
    @property
    def defaults(self):return deepcopy(self._defaults)
    def copy(self,**overrides):return PrintableJointPreset(self._cad,**{**self.defaults,**overrides})
    def __call__(self,lower,upper,**overrides):return self._cad.joint(lower,upper,**{**self.defaults,**overrides})
