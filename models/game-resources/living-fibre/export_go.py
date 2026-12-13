"""Generate a standalone Go Canvas adapter from the canonical SVG.
The embedded PNG is a derived premultiplied source, never a second editable asset.
"""
from pathlib import Path
import base64
import cairosvg

SOURCE = Path(__file__).with_name('model.svg')


def generate(source=SOURCE):
    texture = cairosvg.svg2png(bytestring=source.read_bytes(), output_width=512, output_height=512)
    encoded = base64.b64encode(texture).decode('ascii')
    return 'package main\n\nimport ("encoding/base64"; "image"; "image/png"; "math"; "strings"; "sync")\n\nconst fibrePNG = `'+encoded+'`\n'+RASTER


RASTER = r'''
// Generated from R014/model.svg; requires the original Canvas.dot method.
var fibreOnce sync.Once
var fibreImage *image.RGBA
var fibreCache sync.Map
type fibrePixel struct { col uint32; alpha int }

func fibreTexture() *image.RGBA {
    fibreOnce.Do(func() {
        raw, err := png.Decode(base64.NewDecoder(base64.StdEncoding, strings.NewReader(fibrePNG)))
        if err != nil { panic(err) }
        b := raw.Bounds()
        fibreImage = image.NewRGBA(b)
        for y := b.Min.Y; y < b.Max.Y; y++ { for x := b.Min.X; x < b.Max.X; x++ { fibreImage.Set(x,y,raw.At(x,y)) } }
    })
    return fibreImage
}

// Integrate premultiplied samples before unpremultiplication: no black fringes.
func fibreSample(im *image.RGBA, x, y int, left, top, size float64) fibrePixel {
    const ss = 4
    var red, green, blue, alpha uint32
    w, h := im.Bounds().Dx(), im.Bounds().Dy()
    for sy := 0; sy < ss; sy++ { for sx := 0; sx < ss; sx++ {
        u := (float64(x)+(float64(sx)+.5)/ss-left)/size
        v := (float64(y)+(float64(sy)+.5)/ss-top)/size
        if u < 0 || u >= 1 || v < 0 || v >= 1 { continue }
        o := im.PixOffset(int(u*float64(w)),int(v*float64(h)))
        red += uint32(im.Pix[o]); green += uint32(im.Pix[o+1]); blue += uint32(im.Pix[o+2]); alpha += uint32(im.Pix[o+3])
    } }
    if alpha == 0 { return fibrePixel{} }
    rgb := func(v uint32) uint32 { return min(uint32(255),(v*255+alpha/2)/alpha) }
    return fibrePixel{rgb(red)<<16|rgb(green)<<8|rgb(blue),int((alpha+ss*ss/2)/(ss*ss))}
}

func (c *Canvas) componentFibre(cx,cy,r float64) {
    if !(r>0) || math.IsInf(r,0) || math.IsNaN(cx) || math.IsNaN(cy) || math.IsInf(cx,0) || math.IsInf(cy,0) { return }
    if cx+r <= 0 || cy+r <= 0 || cx-r >= float64(c.W) || cy-r >= float64(c.H) { return }
    tex := fibreTexture()
    if r <= 32 && r == math.Trunc(r) && cx == math.Trunc(cx) && cy == math.Trunc(cy) {
        k := int(r); n := k*2
        value, ok := fibreCache.Load(k)
        if !ok {
            pix := make([]fibrePixel,n*n)
            for y:=0;y<n;y++ { for x:=0;x<n;x++ { pix[y*n+x]=fibreSample(tex,x,y,0,0,float64(n)) } }
            value,_=fibreCache.LoadOrStore(k,pix)
        }
        for i,p := range value.([]fibrePixel) { if p.alpha>0 { c.dot(int(cx)-k+i%n,int(cy)-k+i/n,p.col,p.alpha) } }
        return
    }
    left,top,size := cx-r,cy-r,r*2
    if math.IsInf(size,0) { return }
    x0 := int(math.Max(0,math.Floor(left))); y0 := int(math.Max(0,math.Floor(top)))
    x1 := int(math.Min(float64(c.W),math.Ceil(cx+r))); y1 := int(math.Min(float64(c.H),math.Ceil(cy+r)))
    for y:=y0;y<y1;y++ { for x:=x0;x<x1;x++ { p:=fibreSample(tex,x,y,left,top,size); if p.alpha>0 { c.dot(x,y,p.col,p.alpha) } } }
}
'''

if __name__ == '__main__':
    print(generate(),end='')
