# ESP32-C3 SuperMini — mm. Verify connector geometry on your board.
import bpy
cad.clear()
PCB_W, PCB_L, PCB_T = 18, 22.52, 1.0
CLEARANCE, WALL, FLOOR = .4, 1.8, 1.6
RAIL_H, RAIL_W, BODY_H = 1.2, .9, 10.8
USB_W, USB_H, USB_BOTTOM = 11.5, 5.2, 3.2
LID_T, LIP_H, LID_CLEARANCE = 1.8, 1.3, .25
IW, IL = PCB_W+2*CLEARANCE, PCB_L+2*CLEARANCE
OW, OL = IW+2*WALL, IL+2*WALL
PCB_Z = FLOOR+RAIL_H

def box(name,w,l,h,x,y,z,color='#829eb1'):
    return cad.color(cad.box(w,l,h,(x,y,z),name),color)
body = box('Corpo ESP32',OW,OL,BODY_H,0,0,BODY_H/2)
# cavity, support rails beneath the PCB
cad.subtract(body,box('Cavità',IW,IL,BODY_H+1-PCB_Z,0,0,(BODY_H+1+PCB_Z)/2))
cad.subtract(body,box('Spazio sotto PCB',IW-2*RAIL_W,IL,PCB_Z+.4-FLOOR,0,0,(FLOOR+PCB_Z+.4)/2))
cad.subtract(body,box('Apertura USB-C',USB_W,WALL+4,USB_H,0,-OL/2,USB_BOTTOM+USB_H/2))
# Lid next to body, lip down, printable after flipping as needed
LX=OW+6
lid=box('Coperchio',OW,OL,LID_T+LIP_H,LX,0,(LID_T+LIP_H)/2,'#acbdc9')
LW,LL=IW-2*LID_CLEARANCE,IL-2*LID_CLEARANCE
for side in (-1,1):
    cw=(OW-LW)/2+1
    cl=(OL-LL)/2+1
    cad.subtract(lid,box('Taglio labbro X',cw,OL+2,LIP_H+1,LX+side*(LW/2+cw/2),0,(LIP_H-1)/2))
    cad.subtract(lid,box('Taglio labbro Y',OW+2,cl,LIP_H+1,LX,side*(LL/2+cl/2),(LIP_H-1)/2))
pcb=box('PCB riferimento',PCB_W,PCB_L,PCB_T,0,0,PCB_Z+PCB_T/2,'#258456')
pcb.hide_set(True)
bpy.context.view_layer.objects.active=body
print(f'Case: {OW:.2f} × {OL:.2f} × {BODY_H+LID_T:.2f} mm assemblato')
print('Verifica connettore, componenti e tolleranze prima della stampa.')
