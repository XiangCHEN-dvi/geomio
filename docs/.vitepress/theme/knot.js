// Parametric trefoil with a circular cross section in the tangent's normal plane.
const { sin, cos, PI, hypot } = Math
const rows = 150, cols = 24
const radius = .56
const spine = []
export const vertices = []
for (let i = 0; i < rows; i++) {
  const t = 2 * PI * i / rows
  const x = sin(t) + 2*sin(2*t), y = cos(t) - 2*cos(2*t), z = -sin(3*t)
  spine.push([x,y,z])
  const dx = cos(t) + 4*cos(2*t), dy = -sin(t) + 4*sin(2*t), dz = -3*cos(3*t)
  const r = hypot(dx,dy), h = hypot(r,dz)
  for (let j = 0; j < cols; j++) {
    const a = 2 * PI * j / cols
    const u = -dy/r*cos(a) - dx/r*dz/h*sin(a)
    const v = dx/r*cos(a) - dy/r*dz/h*sin(a)
    const w = r/h*sin(a)
    vertices.push([x+radius*u, y+radius*v, z+radius*w, u,v,w])
  }
}

// Only the mesh needs connectivity. Reuse it across camera changes.
let triangles
function topology() {
  const faces = []
  const at = (i,j) => (i%rows)*cols + j%cols
  for (let i = 0; i < rows; i++) {
    for (let j = 0; j < cols; j++) {
      const a = at(i,j), b = at(i+1,j), d = at(i,j+1), e = at(i+1,j+1)
      faces.push([a,b,d], [b,e,d])
    }
  }
  return faces
}

// Fill the tube on a cubic lattice and cache only exposed faces.
const step = .21
let shell
function voxelShell() {
  const cells = new Map()
  const reach = Math.ceil(radius / step)
  for (const [x,y,z] of spine) {
    const [i,j,k] = [x,y,z].map(v => Math.round(v / step))
    for (let a=i-reach; a<=i+reach; a++)
      for (let b=j-reach; b<=j+reach; b++)
        for (let d=k-reach; d<=k+reach; d++) {
          if (hypot(a*step-x,b*step-y,d*step-z) <= radius)
            cells.set([a,b,d].join(), [a,b,d])
        }
  }
  const faces = []
  for (const cell of cells.values()) {
    for (let axis=0; axis<3; axis++) {
      for (const sign of [-1,1]) {
        const neighbor = cell.slice()
        neighbor[axis] += sign
        if (cells.has(neighbor.join())) continue
        const center = cell.slice()
        center[axis] += sign / 2
        faces.push({center,axis,sign})
      }
    }
  }
  return faces
}

function color(y,light) {
  return 'hsl(' + (175+y*.115) + ',78%,' + (31+38*light) + '%)'
}

// Fixed framing leaves room for voxel corners through a full turn.
const scale = 102
function camera(angle) {
  const c = cos(angle), s = sin(angle)
  const h = cos(.23), v = sin(.23)
  function rotate(x,y,z) {
    const depth = z*c-x*s
    return [x*c+z*s, depth*v-y*h, depth*h+y*v]
  }
  function project(x,y,z) {
    const [u,w,depth] = rotate(x,y,z)
    return [480+scale*u,342+scale*w,depth]
  }
  return {rotate,project}
}

function drawVoxels(ctx,{rotate,project}) {
  shell ??= voxelShell()
  const basis = [rotate(1,0,0),rotate(0,1,0),rotate(0,0,1)]
  const half = step*scale/2
  const visible = []
  for (const {center,axis,sign} of shell) {
    const normal = basis[axis]
    if (normal[2]*sign <= 1e-6) continue
    const [x,y,z] = project(center[0]*step,center[1]*step,center[2]*step)
    visible.push({x,y,z,axis,light:sign*(-.4*normal[0]-.7*normal[1]+.58*normal[2])})
  }
  visible.sort((a,b) => a.z-b.z)
  ctx.save()
  ctx.lineWidth = 1
  ctx.strokeStyle = '#10295877'
  for (const {x,y,z,axis,light} of visible) {
    const u = basis[(axis+1)%3], w = basis[(axis+2)%3]
    const depth = Math.tanh(z)
    ctx.fillStyle = color(y, Math.max(0, Math.min(1, light+.2*depth)))
    ctx.beginPath()
    for (const [a,b] of [[-1,-1],[1,-1],[1,1],[-1,1]])
      ctx.lineTo(x+half*(a*u[0]+b*w[0]), y+half*(a*u[1]+b*w[1]))
    ctx.closePath()
    ctx.fill()
    ctx.stroke()
  }
  ctx.restore()
}

export function render(canvas, angle, mode) {
  const ctx = canvas.getContext('2d')
  ctx.clearRect(0,0,960,740)
  const view = camera(angle)
  if (mode === 'Voxels') return drawVoxels(ctx,view)
  const points = vertices.map(([x,y,z,u,v,w]) => {
    const [nx,ny,nz] = view.rotate(u,v,w)
    const light = Math.max(0, -.4*nx - .6*ny + .65*nz)
    return [...view.project(x,y,z), light]
  })
  if (mode === 'Points') {
    for (const p of points.sort((a,b) => a[2]-b[2])) {
      ctx.fillStyle = color(p[1],p[3])
      ctx.beginPath()
      ctx.arc(p[0],p[1],3+p[2]*.55,0,2*PI)
      ctx.fill()
    }
    return
  }
  triangles ??= topology()
  const depth = ([i,j,k]) => points[i][2]+points[j][2]+points[k][2]
  for (const [i,j,k] of triangles.slice().sort((a,b) => depth(a)-depth(b))) {
    const a = points[i], b = points[j], d = points[k]
    ctx.fillStyle = color(a[1],(a[3]+b[3]+d[3])/3)
    ctx.strokeStyle = '#10295877'
    ctx.beginPath()
    ctx.moveTo(a[0],a[1])
    ctx.lineTo(b[0],b[1])
    ctx.lineTo(d[0],d[1])
    ctx.closePath()
    ctx.fill()
    ctx.stroke()
  }
}
