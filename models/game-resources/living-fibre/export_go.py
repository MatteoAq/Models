"""Generate a standalone Go Canvas adapter from the canonical SVG.
The embedded PNG is a derived premultiplied source, never a second editable asset.
"""
from pathlib import Path
import base64
import io
from PIL import Image
import cairosvg

SOURCE = Path(__file__).with_name('model.svg')


def generate(source=SOURCE):
    svg = source.read_bytes()
    texture = cairosvg.svg2png(bytestring=svg, output_width=512, output_height=512)
    encoded = base64.b64encode(texture).decode('ascii')
    # Render common UI sizes directly, preserving the vector renderer's coverage.
    atlas = Image.new('RGBA', (64, 1056))
    for r in range(1, 33):
        n = r*2
        raw = cairosvg.svg2png(bytestring=svg, output_width=n, output_height=n)
        atlas.paste(Image.open(io.BytesIO(raw)).convert('RGBA'), (0, r*(r-1)))
    buf = io.BytesIO(); atlas.save(buf, format='PNG', optimize=True)
    small = base64.b64encode(buf.getvalue()).decode('ascii')
    return 'package main\n\nimport ("encoding/base64"; "image"; "image/png"; "math"; "strings"; "sync")\n\nconst fibrePNG = `'+encoded+'`\nconst fibreAtlasPNG = `'+small+'`\n'+RASTER


RASTER = r'''
// Generated from R014/model.svg; requires the original Canvas.dot method.
var fibreOnce sync.Once
var fibreImage *image.RGBA
var fibreCache sync.Map
var fibreIntegral []uint32
var fibreAtlas *image.NRGBA
type fibrePixel struct { col uint32; alpha int }

func fibreTexture() *image.RGBA {
    fibreOnce.Do(func() {
        raw, err := png.Decode(base64.NewDecoder(base64.StdEncoding, strings.NewReader(fibrePNG)))
        if err != nil { panic(err) }
        b := raw.Bounds()
        fibreImage = image.NewRGBA(b)
        for y := b.Min.Y; y < b.Max.Y; y++ { for x := b.Min.X; x < b.Max.X; x++ { fibreImage.Set(x,y,raw.At(x,y)) } }
        // Summed-area table of premultiplied RGBA. Fractional cell integrals
        // are interpolated exactly for the piecewise-constant texels.
        atlas, err := png.Decode(base64.NewDecoder(base64.StdEncoding, strings.NewReader(fibreAtlasPNG)))
        if err != nil { panic(err) }
        fibreAtlas = image.NewNRGBA(atlas.Bounds())
        for y:=0;y<atlas.Bounds().Dy();y++ {for x:=0;x<atlas.Bounds().Dx();x++ {fibreAtlas.Set(x,y,atlas.At(x,y))}}
        w,h := b.Dx(),b.Dy()
        stride := (w+1)*4
        fibreIntegral = make([]uint32,(h+1)*stride)
        for y:=1;y<=h;y++ { for x:=1;x<=w;x++ {
            dst := y*stride+x*4; o:=fibreImage.PixOffset(x-1,y-1)
            for k:=0;k<4;k++ { fibreIntegral[dst+k] = uint32(fibreImage.Pix[o+k])+fibreIntegral[dst+k-4]+fibreIntegral[dst+k-stride]-fibreIntegral[dst+k-stride-4] }
        } }
    })
    return fibreImage
}

// Integrate exact area coverage, including fractional and clipped texels.
// This avoids missing fine veins or silhouettes with a fixed sample grid.
func fibrePrefix(w,h int, x,y float64, k int) float64 {
    x=math.Max(0,math.Min(float64(w),x));y=math.Max(0,math.Min(float64(h),y))
    ix,iy:=int(x),int(y); nx,ny:=min(w,ix+1),min(h,iy+1)
    fx,fy:=x-float64(ix),y-float64(iy); stride:=(w+1)*4
    a:=float64(fibreIntegral[iy*stride+ix*4+k]);b:=float64(fibreIntegral[iy*stride+nx*4+k]);c:=float64(fibreIntegral[ny*stride+ix*4+k]);d:=float64(fibreIntegral[ny*stride+nx*4+k])
    return (a+(b-a)*fx)*(1-fy)+(c+(d-c)*fx)*fy
}
func fibreSample(im *image.RGBA, x, y int, left, top, size float64) fibrePixel {
    w,h:=im.Bounds().Dx(),im.Bounds().Dy()
    u0:=(float64(x)-left)*float64(w)/size; u1:=u0+float64(w)/size
    v0:=(float64(y)-top)*float64(h)/size; v1:=v0+float64(h)/size
    area:=(u1-u0)*(v1-v0)
    if !(area>0) || u1<=0 || v1<=0 || u0>=float64(w) || v0>=float64(h) { return fibrePixel{} }
    sum:=func(k int)float64{return fibrePrefix(w,h,u1,v1,k)-fibrePrefix(w,h,u0,v1,k)-fibrePrefix(w,h,u1,v0,k)+fibrePrefix(w,h,u0,v0,k)}
    alpha:=sum(3); if alpha<=0 { return fibrePixel{} }
    a:=int(math.Round(math.Min(255,alpha/area))); if a<=0 {return fibrePixel{}}
    rgb:=func(k int)uint32{return uint32(math.Round(math.Max(0,math.Min(255,sum(k)*255/alpha))))}
    return fibrePixel{rgb(0)<<16|rgb(1)<<8|rgb(2),a}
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
            for y:=0;y<n;y++ { for x:=0;x<n;x++ {
                o:=fibreAtlas.PixOffset(x,y+k*(k-1)); p:=fibreAtlas.Pix[o:o+4]
                pix[y*n+x]=fibrePixel{uint32(p[0])<<16|uint32(p[1])<<8|uint32(p[2]),int(p[3])}
            } }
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
