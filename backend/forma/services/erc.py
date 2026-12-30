"""Conservative logical ERC, independent of physical carrier."""
from collections import Counter
from ..domain.models import Project

class ERCService:
    def check(self,p:Project):
        p=Project.model_validate(p.model_dump()); cs={c.id:c for c in p.components}; ins={i.id:i for i in p.instances}
        issues=[]; connected=set()
        def add(code,message,severity='warning',net_id=None,pins=()):
            issues.append(dict(code=code,message=message,severity=severity,net_id=net_id,pins=[dict(instance_id=i,pin=k) for i,k in pins]))
        names=Counter(n.name.strip().casefold() for n in p.nets)
        for n in p.nets:
            keys=[(e.instance_id,e.pin) for e in n.endpoints]; connected.update(keys)
            pins=[next(pin for pin in cs[ins[i].component_id].pins if pin.number==k) for i,k in keys]
            kinds={pin.kind for pin in pins}
            def report(code,msg,severity='warning'):add(code,f'{n.name}: {msg}',severity,n.id,keys)
            if not n.name.strip() or names[n.name.strip().casefold()]>1: report('NET_NAME','nome vuoto o ambiguo; gli ID restano separati.')
            if sum(pin.kind=='output' for pin in pins)>1:report('OUTPUT_CONFLICT','più uscite attive sulla stessa rete.','error')
            if 'ground' in kinds and any(pin.kind in ('power_out','power_in') and (pin.voltage or 0)>0 for pin in pins):report('POWER_GROUND','possibile corto alimentazione/massa.','error')
            if sum(pin.kind=='power_out' for pin in pins)>1:report('MULTIPLE_SUPPLIES','più sorgenti di alimentazione; verificare se possono essere unite.')
            volts=[pin.voltage for pin in pins if pin.voltage is not None]
            if volts and max(volts)-min(volts)>.35:report('VOLTAGE_MISMATCH','livelli nominali diversi, verificare compatibilità.')
            if 'unknown' in kinds:report('UNKNOWN_PIN','tipo elettrico non noto.')
            if kinds=={'input'}:report('NO_DRIVER','rete composta solo da ingressi dichiarati.')
            if 'power_in' in kinds and not kinds & {'power_out','ground'}:report('SUPPLY_UNCONFIRMED','sorgente di alimentazione non dichiarata; può essere esterna.')
        for i in p.instances:
            c=cs[i.component_id]
            if not c.verified:add('UNVERIFIED_COMPONENT',f'{i.label}: specifiche non confermate.')
            for pin in c.pins:
                if (i.id,pin.number) not in connected and pin.kind in ('power_in','ground'):
                    add('UNCONNECTED_POWER',f'{i.label}/{pin.name}: alimentazione o massa non collegata nello schema.',pins=[(i.id,pin.number)])
        return dict(issues=issues,net_count=len(p.nets),pin_count=len(connected),error_count=sum(i['severity']=='error' for i in issues),warning_count=sum(i['severity']=='warning' for i in issues),note='ERC nominale, non simulazione: nessun modello di corrente, limiti assoluti o comportamento dinamico.')
