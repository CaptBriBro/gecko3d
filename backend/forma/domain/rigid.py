"""Rigid rotations for CAD's Rz Ry Rx Euler convention, radians internally."""
import math

def unit(axis):
    n=math.hypot(*axis)
    if not math.isfinite(n) or n<1e-9:raise ValueError('Asse nullo o non valido')
    return tuple(x/n for x in axis)

def matmul(a,b):return tuple(tuple(sum(a[i][k]*b[k][j] for k in range(3)) for j in range(3)) for i in range(3))
def apply(a,v):return tuple(sum(x*y for x,y in zip(row,v)) for row in a)
def matrix(axis,angle):
    x,y,z=unit(axis);c=math.cos(angle);s=math.sin(angle);t=1-c
    return ((c+x*x*t,x*y*t-z*s,x*z*t+y*s),(y*x*t+z*s,c+y*y*t,y*z*t-x*s),(z*x*t-y*s,z*y*t+x*s,c+z*z*t))
def euler_matrix(angles):
    x,y,z=angles
    return matmul(matrix((0,0,1),z),matmul(matrix((0,1,0),y),matrix((1,0,0),x)))
def euler(m):
    c=math.hypot(m[0][0],m[1][0]);y=math.atan2(-m[2][0],c)
    if c>1e-10:return (math.atan2(m[2][1],m[2][2]),y,math.atan2(m[1][0],m[0][0]))
    return (0.,y,math.atan2(-m[0][1],m[1][1]))
def rotate_point(point,pivot,axis,angle):
    return tuple(a+b for a,b in zip(pivot,apply(matrix(axis,angle),tuple(x-y for x,y in zip(point,pivot)))))
def rotate_pose(pose,pivot,axis,angle):
    if not angle:return
    pose['position']=list(rotate_point(pose['position'],pivot,axis,angle))
    pose['rotation']=list(euler(matmul(matrix(axis,angle),euler_matrix(pose['rotation']))))
