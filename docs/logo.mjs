// Run node logo.mjs in docs/ to regenerate the two sizes of the trefoil mark.
import { mkdirSync, writeFileSync } from 'node:fs'
const { sin, cos, PI, hypot, round } = Math

// Orthographic projection of the homepage knot. Offset along the planar normal.
function point(degrees, offset = 0) {
  const t = degrees * PI / 180
  const dx = cos(t) + 4*cos(2*t), dy = sin(t) - 4*sin(2*t)
  const k = offset / hypot(dx, dy)
  return [160 + 46*(sin(t)+2*sin(2*t)) - dy*k,
          140 + 46*(2*cos(2*t)-cos(t)) + dx*k]
}
const xy = p => p.map(x => round(x * 10) / 10).join(' ')
const range = n => Array.from({length:n}, (_,i) => i)
const path = pts => 'M' + pts.map(xy).join('L')

// Evenly space marks along the offset curve, including the tight bends.
function sample(start, offset, spacing) {
  const result = []
  let prev = point(start, offset), d = spacing
  for (let i=0; i<=1200; i++) {
    const p = point(start+i/10, offset)
    d += hypot(p[0]-prev[0],p[1]-prev[1])
    if (d >= spacing) {
      result.push(p)
      d -= spacing
    }
    prev = p
  }
  return result
}

// Project the upper-left key light onto each side of the tube.
function mesh() {
  const faces = []
  const ring = t => [-26, 0, 26].map(r => point(t,r))
  let [a,b,c] = ring(16)
  const steps = 11
  for (let i=1;i<=steps;i++) {
    const [d,e,f] = ring(16+i*120/steps)
    const nx = c[0]-a[0]+f[0]-d[0], ny = c[1]-a[1]+f[1]-d[1]
    const light = (-0.6*nx-0.8*ny)/hypot(nx,ny)
    for (const [p,q,r,tone] of [
      [a,b,d,-light*.32-.06], [d,b,e,-light*.26+.09],
      [b,c,e,light*.26+.09], [c,f,e,light*.32-.06]
    ]) {
      const rgb = [59,130,246].map(v=>round(v+(tone>0 ? 255-v : v)*tone))
      const color = 'rgb('+rgb.join(',')+')'
      faces.push('<path fill="'+color+'" stroke="'+color+'" d="'+path([p,q,r])+'Z"/>')
    }
    ;[a,b,c] = [d,e,f]
  }
  return '<g stroke-width=".8" stroke-linejoin="round">'+faces.join('')+'</g>'
}

function cloud(small) {
  const crossings = [84,204].flatMap(t=>range(41).map(i=>point(t+i)))
  return [-14,14].map(offset => {
    const dots = sample(256,offset,small ? 36 : 27)
    const overlaps = ([x,y]) => crossings.some(([a,b]) => hypot(x-a,y-b) < (small ? 44 : 39))
    while (dots.length && overlaps(dots[0])) dots.shift()
    while (dots.length && overlaps(dots.at(-1))) dots.pop()
    return dots.map(([x,y]) => '<circle cx="'+round(x)+'" cy="'+round(y)+
      '" r="'+(small ? 13 : 11.8)+'" fill="'+(small ? '#06b6d4' : 'url(#dot)')+'"/>').join('')
  }).join('')
}

function voxels() {
  const line = sample(136,0,2)
  const cells = []
  // Projected cube centers lie on a staggered lattice.
  for (let row=0;row<24;row++) {
    for (let col=-8;col<=8;col++) {
      const x=160+col*30+(row%2)*15, y=85+row*17
      if (line.some(([a,b]) => hypot(x-a,y-b)<24))
        cells.push('<use href="#cube" x="'+x+'" y="'+y+'"/>')
    }
  }
  return cells.join('')
}

function logo(small) {
  const curve = (start,n) => path(range(n+1).map(i=>point(start+i*2)))
  const segments = [mesh(),voxels(),cloud(small)]
  const parts = segments.map((body,i) => {
    // Each arc passes over the next one. Cut away only the underpass.
    const over = [1,2].map(j=>curve(84+(i+j)%3*120,20)).join('')
    const mask = '<mask id="m'+i+'"><rect width="320" height="320" fill="white"/>'+
      '<path d="'+over+'" stroke="black" stroke-width="68" fill="none"/></mask>'
    if (small && i!==2)
      body = '<path d="'+curve(16+i*120,60)+'" fill="none" stroke="'+
        (i===0?'#3b82f6':'#8b5cf6')+'" stroke-width="55"/>'
    return i===2 ? body : mask+'<g mask="url(#m'+i+')">'+body+'</g>'
  })
  return [
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 320 320">',
    '<title>geomio</title>',
    small ? '' : '<defs><radialGradient id="dot" cx="30%" cy="23%" r="80%">'+
      '<stop stop-color="#76e6f5"/><stop offset=".55" stop-color="#06b6d4"/><stop offset="1" stop-color="#087f9e"/></radialGradient>'+
      '<g id="cube"><path fill="#bb9aff" d="M0 -17 15 -8.5 0 0 -15 -8.5Z"/>'+
      '<path fill="#8b5cf6" d="M-15 -8.5 0 0 0 17 -15 8.5Z"/>'+
      '<path fill="#6037c4" d="M0 0 15 -8.5 15 8.5 0 17Z"/></g></defs>',
    ...parts, '</svg>', ''
  ].join('\n')
}
mkdirSync('public', {recursive:true})
writeFileSync('public/geomio.svg',logo(false))
writeFileSync('public/favicon.svg',logo(true))
