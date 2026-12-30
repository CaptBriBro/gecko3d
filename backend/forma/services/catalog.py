from ..domain.models import Component, Pin, Port, Project, Instance, Net, Endpoint

class ComponentCatalog:
    def samples(self):
        # Illustrative library. No claim of manufacturer-verified pin numbering or dimensions.
        esp=Component(id='esp32-c3-supermini',name='ESP32-C3 SuperMini (da verificare)',width=18,length=22.52,height=4.5,source='Datasheet ESP32-C3 SuperMini (ArtronShop); mechanical estimates and logical pin labels require confirmation.',pins=[Pin(number=n,name=n,kind=k,voltage=v,x=x,y=y) for n,k,v,x,y in [('3V3','power_out',3.3,-8,8),('GND','ground',0,-8,5.46),('GPIO8','bidirectional',3.3,8,8),('GPIO9','bidirectional',3.3,8,5.46),('GPIO4','bidirectional',3.3,8,2.92),('GPIO5','bidirectional',3.3,8,.38)]],ports=[Port(bottom=1)])
        sensor=Component(id='i2c-demo',name='Sensore I²C (modello demo)',width=15,length=12,height=3.5,source='Generic illustrative component; verify actual breakout.',pins=[Pin(number=n,name=n,kind=k,voltage=v,x=x,y=-4.5) for n,k,v,x in [('VCC','power_in',3.3,-3.81),('GND','ground',0,-1.27),('SDA','bidirectional',3.3,1.27),('SCL','input',3.3,3.81)]])
        return [esp,sensor]
    def parts(self):
        """Everything the library offers: the samples and the parts the ESP32 simulator knows."""
        from ..firmware.devices import MODELS,component
        return self.samples()+[component(m).model_copy(deep=True) for m in MODELS]
    def demo(self):
        esp,sensor=self.samples(); a=Instance(component_id=esp.id,label='U1 · ESP32',x=-10,y=0); b=Instance(component_id=sensor.id,label='U2 · I²C',x=12,y=1)
        nets=[Net(name=name,color=color,endpoints=[Endpoint(instance_id=a.id,pin=p),Endpoint(instance_id=b.id,pin=q)]) for name,p,q,color in [('3V3','3V3','VCC','#ed9c70'),('GND','GND','GND','#9da7bb'),('SDA','GPIO4','SDA','#65c5b2'),('SCL','GPIO5','SCL','#e4c676')]]
        return Project(name='Prototipo ESP32 + I²C',components=[esp,sensor],instances=[a,b],nets=nets)
