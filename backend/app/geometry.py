"""Original geometry implementation using standard SE(2) transforms and graph routing."""
import math, heapq
NODES={'dock':(4.,11.),'entrance':(4.,4.),'corridor-a':(12.,11.),'lab':(20.,11.),'corridor-b':(28.,11.),'common':(28.,4.),'maintenance':(28.,18.)}
EDGES=[('dock','entrance'),('dock','corridor-a'),('corridor-a','lab'),('lab','corridor-b'),('corridor-b','common'),('corridor-b','maintenance')]

def walkable(x,y):
    return (2<=x<=34 and 9<=y<=13) or (2<=x<=6 and 2<=y<=13) or (26<=x<=30 and 2<=y<=20)

def world_to_pixel(x,y,width,height,resolution,origin):
    dx=x-origin[0];dy=y-origin[1];a=origin[2]
    return ((dx*math.cos(a)+dy*math.sin(a))/resolution,height-(-dx*math.sin(a)+dy*math.cos(a))/resolution)

def pixel_to_world(px,py,width,height,resolution,origin):
    x=px*resolution;y=(height-py)*resolution;a=origin[2]
    return (origin[0]+x*math.cos(a)-y*math.sin(a),origin[1]+x*math.sin(a)+y*math.cos(a))

def route_between(start,target):
    nearest=min(NODES,key=lambda n:math.dist(start,NODES[n]))
    # Simulation positions always lie on an edge: connect to both its endpoints,
    # preventing diagonal shortcuts through room walls after a failed mission.
    options=[]
    for a,b in EDGES:
        p,q=NODES[a],NODES[b]
        if abs(math.dist(p,start)+math.dist(start,q)-math.dist(p,q))<0.001:
            options.extend([a,b])
    if not options and math.dist(start,NODES[nearest])>.01:raise ValueError('Robot is outside the walkable waypoint graph')
    options=options or [nearest]
    graph={n:[] for n in NODES}
    for a,b in EDGES:
        graph[a].append(b);graph[b].append(a)
    queue=[(math.dist(start,NODES[n]),n,[n]) for n in set(options)];heapq.heapify(queue);best={}
    while queue:
        cost,n,path=heapq.heappop(queue)
        if n==target:
            result=[list(start)]+[list(NODES[k]) for k in path]
            return [p for i,p in enumerate(result) if i==0 or p!=result[i-1]]
        if n in best and best[n]<=cost:continue
        best[n]=cost
        for nxt in graph[n]:heapq.heappush(queue,(cost+math.dist(NODES[n],NODES[nxt]),nxt,path+[nxt]))
    raise ValueError('No walkable route')

def sample_route(points,distance):
    for a,b in zip(points,points[1:]):
        length=math.dist(a,b)
        if distance<=length:
            f=distance/length if length else 0
            return a[0]+(b[0]-a[0])*f,a[1]+(b[1]-a[1])*f,math.atan2(b[1]-a[1],b[0]-a[0])
        distance-=length
    p=points[-1]
    return p[0],p[1],0.
