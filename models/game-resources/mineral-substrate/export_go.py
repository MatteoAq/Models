"""Translate the canonical polygon-only SVG into the Pixels Canvas API.
Usage: python export_go.py > component_substrate.go
The generated file is a derived artefact, not a second model source.
"""
from pathlib import Path
import re
import xml.etree.ElementTree as ET

SOURCE = Path(__file__).with_name('model.svg')
NS = '{http://www.w3.org/2000/svg}'


def polygons(source=SOURCE):
    root = ET.parse(source).getroot()
    if root.tag != NS+'svg' or root.get('viewBox') != '0 0 64 64':
        raise ValueError('Expected a 64-unit SVG')
    result = []
    for node in root.iter():
        if node.tag in (NS+'svg', NS+'title', NS+'g'):
            if node.tag == NS+'g' and node.attrib:
                raise ValueError('Unsupported group attributes')
            continue
        if node.tag != NS+'polygon' or set(node.attrib) != {'fill', 'points'}:
            raise ValueError(f'Unsupported SVG node: {node.tag}')
        color = node.get('fill')
        if not re.fullmatch(r'#[0-9a-fA-F]{6}', color):
            raise ValueError('Expected opaque RGB fill')
        points = [tuple(map(int, pair.split(','))) for pair in node.get('points').split()]
        if len(points)<3 or any(len(p)!=2 or not all(0<=v<=64 for v in p) for p in points):
            raise ValueError('Invalid polygon')
        area = sum(x*y2-y*x2 for (x,y),(x2,y2) in zip(points,points[1:]+points[:1]))
        if not area:
            raise ValueError('Degenerate polygon')
        result.append((color, points))
    if not result:
        raise ValueError('Empty SVG')
    return result


def generate(source=SOURCE):
    lines = ['package main', '', 'import "sync"', '',
             '// Generated from Models/R013/model.svg. Do not edit by hand.',
             'func (c *Canvas) substrateFacets(cx, cy, r float64) {',
             '\tp := func(x, y float64) Vec { return Vec{cx+(x-32)*r/32, cy+(y-32)*r/32} }']
    for color,points in polygons(source):
        lines.append('\tc.poly([]Vec{'+', '.join(f'p({x}, {y})' for x,y in points)+'}, 0x'+color[1:]+', 255)')
    lines.extend(['}', '', RASTER])
    return '\n'.join(lines)+"\n"


RASTER = """// The original Canvas.poly is a hard-edged scanline filler. At UI sizes,
// supersample the same geometry and cache only the common integer radii.
type substratePixel struct { col uint32; alpha int }
var substrateCache sync.Map

func substrateSamples(n int, cx, cy, r float64) []substratePixel {
    const scale = 4
    const empty uint32 = 0x1000000
    w := n*scale
    temp := Canvas{W:w, H:w, P:make([]uint32,w*w)}
    for i := range temp.P { temp.P[i] = empty }
    temp.substrateFacets(cx*scale,cy*scale,r*scale)
    pixels := make([]substratePixel,n*n)
    for y:=0; y<n; y++ { for x:=0; x<n; x++ {
        var red,green,blue,count uint32
        for sy:=0; sy<scale; sy++ { for sx:=0; sx<scale; sx++ {
            v:=temp.P[(y*scale+sy)*w+x*scale+sx]
            if v==empty { continue }
            count++; red+=(v>>16)&255; green+=(v>>8)&255; blue+=v&255
        } }
        if count>0 { pixels[y*n+x]=substratePixel{(red/count)<<16|(green/count)<<8|blue/count,int((count*255+8)/16)} }
    } }
    return pixels
}

func (c *Canvas) componentSubstrate(cx,cy,r float64) {
    if !(r>0) { return }
    if r>24 { c.substrateFacets(cx,cy,r); return }
    half:=int(r)+2; n:=2*half+1
    left,top:=int(cx)-half,int(cy)-half
    var pixels []substratePixel
    common:=cx==float64(int(cx)) && cy==float64(int(cy)) && r==float64(int(r))
    if common {
        if found,ok:=substrateCache.Load(int(r)); ok { pixels=found.([]substratePixel) } else {
            sample:=substrateSamples(n,float64(half),float64(half),r)
            actual,_:=substrateCache.LoadOrStore(int(r),sample); pixels=actual.([]substratePixel)
        }
    } else { pixels=substrateSamples(n,cx-float64(left),cy-float64(top),r) }
    for i,p:=range pixels { if p.alpha>0 { c.dot(left+i%n,top+i/n,p.col,p.alpha) } }
}"""


if __name__ == '__main__':
    print(generate(),end='')
