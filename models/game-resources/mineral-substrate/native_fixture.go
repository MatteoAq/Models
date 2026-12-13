// Standalone QA fixture for the Pixels Canvas API (not a change to Pixels).
// Raster routines and source glyphs adapted from the user's AxiomFall
// render.go and ui_icons.go at 6693cf386238314fde4a121b764d91d6a9f4dcaf.
package main

import (
	"fmt"
	"image"
	"image/color"
	"image/png"
	"math"
	"os"
	"path/filepath"
	"slices"
	"sort"
)

type Vec struct{ X, Y float64 }

func (a Vec) Sub(b Vec) Vec           { return Vec{a.X - b.X, a.Y - b.Y} }
func (a Vec) Add(b Vec) Vec           { return Vec{a.X + b.X, a.Y + b.Y} }
func (a Vec) Mul(k float64) Vec       { return Vec{a.X * k, a.Y * k} }
func (a Vec) Len() float64            { return math.Hypot(a.X, a.Y) }
func clamp(v, lo, hi float64) float64 { return max(lo, min(v, hi)) }

const uiBase uint32 = 0x12171c
const white uint32 = 0xeaf0e8

var materialColors = [6]uint32{0xe2e9f2, 0x68ff91, 0xffd65a, 0x52e6ff, 0xc799ff, 0xff7053}

func mix(a, b uint32, f float64) uint32 {
	f = clamp(f, 0, 1)
	var v uint32
	for _, s := range []uint{0, 8, 16} {
		x, y := float64(a>>s&255), float64(b>>s&255)
		v |= uint32(x+(y-x)*f) << s
	}
	return v
}
func blend(a, b uint32, alpha int) uint32 {
	if alpha >= 255 {
		return b
	}
	if alpha <= 0 {
		return a
	}
	i, j := uint32(alpha), uint32(255-alpha)
	rb := ((a&0xff00ff)*j + (b&0xff00ff)*i) >> 8 & 0xff00ff
	gg := ((a&0xff00)*j + (b&0xff00)*i) >> 8 & 0xff00
	return rb | gg
}

type Canvas struct {
	W, H int
	P    []uint32
}

func (c *Canvas) dot(x, y int, col uint32, a int) {
	if x >= 0 && y >= 0 && x < c.W && y < c.H {
		i := y*c.W + x
		c.P[i] = blend(c.P[i], col, a)
	}
}
func (c *Canvas) poly(ps []Vec, col uint32, a int) {
	if len(ps) < 3 {
		return
	}
	miny, maxy := ps[0].Y, ps[0].Y
	for _, p := range ps {
		miny = math.Min(miny, p.Y)
		maxy = math.Max(maxy, p.Y)
	}
	for y := max(0, int(miny)); y < min(c.H, int(maxy)+1); y++ {
		yy := float64(y) + .5
		xs := []float64{}
		for i, p := range ps {
			q := ps[(i+1)%len(ps)]
			if (p.Y <= yy && q.Y > yy) || (q.Y <= yy && p.Y > yy) {
				xs = append(xs, p.X+(q.X-p.X)*(yy-p.Y)/(q.Y-p.Y))
			}
		}
		sort.Float64s(xs)
		for j := 0; j+1 < len(xs); j += 2 {
			l, r := xs[j], xs[j+1]
			for x := max(0, int(l)); x < min(c.W, int(r)+1); x++ {
				c.dot(x, y, col, a)
			}
		}
	}
}
func (c *Canvas) disk(x, y, r float64, col uint32, a int) {
	if r < .6 {
		c.dot(int(x), int(y), col, a)
		return
	}
	for yy := max(0, int(y-r-1)); yy <= min(c.H-1, int(y+r+1)); yy++ {
		dy := float64(yy) + .5 - y
		rr := r*r - dy*dy
		if rr <= -r {
			continue
		}
		for xx := max(0, int(x-r-1)); xx <= min(c.W-1, int(x+r+1)); xx++ {
			dx := float64(xx) + .5 - x
			d2 := dx*dx + dy*dy
			cov := clamp((r*r-d2)/(2*r)+.5, 0, 1)
			if cov > 0 {
				c.dot(xx, yy, col, int(float64(a)*cov))
			}
		}
	}
}
func (c *Canvas) line(a, b Vec, w float64, col uint32, alpha int) {
	d := b.Sub(a)
	l := d.Len()
	if l < .01 {
		c.disk(a.X, a.Y, w/2, col, alpha)
		return
	}
	if w <= 1.1 {
		n := int(l) + 1
		for i := 0; i <= n; i++ {
			p := a.Add(d.Mul(float64(i) / float64(n)))
			x, y := int(p.X), int(p.Y)
			fx, fy := p.X-float64(x), p.Y-float64(y)
			c.dot(x, y, col, int(float64(alpha)*(1-fx)*(1-fy)))
			c.dot(x+1, y, col, int(float64(alpha)*fx*(1-fy)))
			c.dot(x, y+1, col, int(float64(alpha)*(1-fx)*fy))
			c.dot(x+1, y+1, col, int(float64(alpha)*fx*fy))
		}
		return
	}
	n := max(1, int(l/(w*.42)))
	for i := 0; i <= n; i++ {
		p := a.Add(d.Mul(float64(i) / float64(n)))
		c.disk(p.X, p.Y, w/2, col, alpha)
	}
}
func (c *Canvas) ring(x, y, r, w float64, col uint32, a int) {
	if r < 1 {
		return
	}
	n := max(12, int(r*2))
	last := Vec{x + r, y}
	for i := 1; i <= n; i++ {
		t := float64(i) * 2 * math.Pi / float64(n)
		p := Vec{x + r*math.Cos(t), y + r*math.Sin(t)}
		c.line(last, p, w, col, a)
		last = p
	}
}

// Source glyphs, retained only for visual/shape comparison with the new asset.
func (c *Canvas) componentIcon(cx, cy, r float64, m int) {
	if m < 0 || m >= len(materialColors) || r <= 0 {
		return
	}
	col := materialColors[m]
	shade := mix(uiBase, col, .55)
	light := mix(col, white, .28)
	p := func(x, y float64) Vec { return Vec{cx + x*r, cy + y*r} }
	fill := func(color uint32, xy ...float64) {
		a := make([]Vec, 0, len(xy)/2)
		for j := 0; j+1 < len(xy); j += 2 {
			a = append(a, p(xy[j], xy[j+1]))
		}
		c.poly(a, color, 255)
	}
	ln := func(x, y, x2, y2 float64, color uint32) { c.line(p(x, y), p(x2, y2), max(1, r*.14), color, 255) }
	switch m {
	case 0:
		fill(shade, -.86, -.24, 0, -.7, .86, -.24, .86, .37, 0, .82, -.86, .37)
		fill(col, -.86, -.24, 0, -.7, .86, -.24, 0, .24)
		ln(0, .24, 0, .82, light)
		ln(-.8, .12, 0, .53, col)
	case 1:
		fill(col, -.82, -.62, -.1, -.68, .22, -.08, -.32, .16, -.72, -.12)
		fill(shade, .08, .04, .45, -.66, .86, -.5, .75, .22, .2, .61)
		ln(-.52, -.37, .52, .49, light)
		ln(-.12, .09, .57, -.37, col)
		ln(.52, .49, .38, .84, col)
	case 2:
		fill(col, -.56, -.56, .56, -.56, .56, .56, -.56, .56)
		fill(uiBase, -.29, -.29, .29, -.29, .29, .29, -.29, .29)
		for _, v := range []float64{-.4, 0, .4} {
			ln(-.88, v, -.56, v, col)
			ln(.56, v, .88, v, col)
		}
		ln(0, -.9, 0, -.56, col)
		ln(0, .56, 0, .9, col)
	case 3:
		fill(shade, 0, -.93, .74, -.22, .44, .62, 0, .91, -.44, .62, -.74, -.22)
		fill(col, 0, -.93, .74, -.22, 0, .23, -.74, -.22)
		fill(light, 0, -.93, 0, .23, -.74, -.22)
		ln(0, .23, 0, .91, col)
	case 4:
		fill(col, -.85, -.35, -.4, -.79, .4, -.79, .85, -.35, .85, .35, .4, .79, -.4, .79, -.85, .35)
		fill(shade, -.59, -.23, -.27, -.55, .27, -.55, .59, -.23, .59, .23, .27, .55, -.27, .55, -.59, .23)
		ln(-.45, .29, .36, -.39, light)
		ln(-.13, .42, .49, -.13, col)
	case 5:
		c.ring(cx, cy, r*.79, max(1, r*.15), shade, 255)
		fill(col, -.52, .38, -.55, -.08, -.1, -.72, -.02, -.16, .33, -.43, .57, .13, .34, .58, 0, .72)
		fill(light, -.19, .44, .02, .02, .27, .42, .05, .6)
	}
}
func blank(n int) Canvas {
	c := Canvas{n, n, make([]uint32, n*n)}
	for i := range c.P {
		c.P[i] = uiBase
	}
	return c
}
func testPlacement() {
	for _, r := range []float64{6, 10, 12, 16, 6.5} {
		a, b := blank(80), blank(80)
		a.componentSubstrate(24, 24, r)
		b.componentSubstrate(35, 31, r)
		for y := 0; y < 60; y++ {
			for x := 0; x < 60; x++ {
				if a.P[y*80+x] != b.P[(y+7)*80+x+11] {
					panic("translation changes icon")
				}
			}
		}
		c := blank(80)
		c.componentSubstrate(24, 24, r)
		if !slices.Equal(c.P, a.P) {
			panic("cache changes icon")
		}
		z := blank(80)
		z.componentSubstrate(24, 24, 0)
		if !slices.Equal(z.P, blank(80).P) {
			panic("zero radius draws")
		}
		z.componentSubstrate(-2, -2, r)
		z.componentSubstrate(79.5, 79.5, r)
	}
	// Verify subpixel placement, not rounded-away positions.
	a, b := blank(80), blank(80)
	a.componentSubstrate(24.25, 24.5, 10)
	b.componentSubstrate(24, 24, 10)
	if slices.Equal(a.P, b.P) {
		panic("fractional centre discarded")
	}
}
func main() {
	testPlacement()
	if len(os.Args) != 2 {
		panic("output directory required")
	}
	dir := os.Args[1]
	if err := os.MkdirAll(dir, 0755); err != nil {
		panic(err)
	}
	for _, n := range []int{12, 20, 24, 32, 64, 256} {
		for m := 0; m <= 6; m++ {
			c := Canvas{n, n, make([]uint32, n*n)}
			for i := range c.P {
				c.P[i] = uiBase
			}
			if m == 6 {
				c.componentSubstrate(float64(n)/2, float64(n)/2, float64(n)/2)
			} else {
				c.componentIcon(float64(n)/2, float64(n)/2, float64(n)/2, m)
			}
			im := image.NewRGBA(image.Rect(0, 0, n, n))
			for y := 0; y < n; y++ {
				for x := 0; x < n; x++ {
					v := c.P[y*n+x]
					im.SetRGBA(x, y, color.RGBA{uint8(v >> 16), uint8(v >> 8), uint8(v), 255})
				}
			}
			f, err := os.Create(filepath.Join(dir, fmt.Sprintf("%d-%d.png", n, m)))
			if err != nil {
				panic(err)
			}
			if err = png.Encode(f, im); err != nil {
				panic(err)
			}
			f.Close()
		}
	}
}
