export type Point={x:number;y:number};
export const NODE_WIDTH=220,NODE_HEIGHT=64,BOARD_WIDTH=820,BOARD_HEIGHT=820;
export function defaultPosition(index:number):Point{return {x:30+(index%3)*260,y:24+Math.floor(index/3)*130};}
export function movePosition(start:Point,dx:number,dy:number,zoom:number):Point{
 if(![start.x,start.y,dx,dy,zoom].every(Number.isFinite)||zoom<=0)throw Error('Posizione non valida');
 return {x:Math.max(0,Math.min(BOARD_WIDTH-NODE_WIDTH,start.x+dx/zoom)),y:Math.max(0,Math.min(BOARD_HEIGHT-NODE_HEIGHT,start.y+dy/zoom))};
}
export function zoomLevel(n:number){return Number.isFinite(n)?Math.max(.5,Math.min(1.5,n)):1;}
export function edgePath(a:Point,b:Point,offset=0){const x1=a.x+NODE_WIDTH/2+offset,y1=a.y+NODE_HEIGHT,x2=b.x+NODE_WIDTH/2+offset,y2=b.y;const middle=(y1+y2)/2;return `M${x1} ${y1} C${x1} ${middle} ${x2} ${middle} ${x2} ${y2}`;}
