import pytest
from modelli_3d.esempi import triangolo_glb as glb
from forma.domain.models import Project, OrganicPlacement
from forma.services.organic_assets import OrganicArchive
from forma.services.organic_placement import OrganicPlacementService


def setup(tmp_path):
    a=OrganicArchive(tmp_path);p=Project(id='p')
    orig=a.add('p',glb(),name='Vaso',mm_per_unit=60,source='tripo')
    shell=a.add('p',glb(),name='Vaso cavo',mm_per_unit=60,stage='processed',parent_id=orig.id)
    cav=a.add('p',glb(),name='Vaso con vano',mm_per_unit=60,stage='processed',parent_id=shell.id)
    other=a.add('p',glb(),name='Altro',mm_per_unit=1)
    return a,p,orig,shell,cav,other


def test_create_and_project_validation(tmp_path):
    a,p,orig,*_=setup(tmp_path);s=OrganicPlacementService(a)
    pl=s.create(p,orig.id);assert pl.asset_id==orig.id and pl.name=='Vaso' and pl.visible
    p2=p.model_copy(update={'organic_placements':[pl]});Project.model_validate(p2.model_dump())
    with pytest.raises(ValueError):s.create(p,'0'*32)
    with pytest.raises(ValueError):Project.model_validate({**p.model_dump(),'organic_placements':[pl.model_dump(),pl.model_dump()]})
    with pytest.raises(ValueError):OrganicPlacement(asset_id=orig.id,rotation=(0,0,999))


def test_switch_only_to_descendants(tmp_path):
    a,p,orig,shell,cav,other=setup(tmp_path);s=OrganicPlacementService(a)
    assert [x.id for x in s.descendants('p',orig.id)]==[shell.id,cav.id]
    pl=s.create(p,orig.id);p=p.model_copy(update={'organic_placements':[pl]})
    moved=s.switch(p,pl.id,cav.id);assert moved.asset_id==cav.id and moved.id==pl.id and moved.name=='Vaso con vano'
    with pytest.raises(ValueError):s.switch(p,pl.id,other.id)
    with pytest.raises(ValueError):s.switch(p,'missing',cav.id)
