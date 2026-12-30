<script setup>
import { ref, onMounted } from 'vue'
import { withBase } from 'vitepress'
import { render } from './knot'
import { version, examples } from '../project.json'

const canvas = ref(null)
const mode = ref('Mesh')
let angle = 0.3
function draw(view) {
  mode.value = view
  render(canvas.value, angle, view)
}
let start
function rotate(e) {
  if (!canvas.value.hasPointerCapture(e.pointerId)) return
  angle = start + e.clientX / 110
  draw(mode.value)
}
function drag(e) {
  start = angle - e.clientX / 110
  canvas.value.setPointerCapture(e.pointerId)
}
onMounted(() => draw(mode.value))
const links = [
  ['User Guide', '/guide/', 'Choose a data model, check file support and plan conversions.', 'M3 5l9-3 9 3v14l-9 3-9-3zM12 8v14M3 5l9 3 9-3'],
  ['Examples', '/examples/', `Run ${examples.length} Python scripts with sample data from the repository.`, 'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z'],
  ['API Reference', '/api.html', 'Look up functions, parameters, return types and adapters.', 'M7 6l-5 6 5 6M17 6l5 6-5 6M14 3l-4 18']
]
</script>

<template>
  <main class="landing">
    <section class="hero">
      <div>
        <div class="eyebrow"><span></span> Python library · v{{ version }}</div>
        <h1>3D geometry,<br><em>one interface.</em></h1>
        <p>Read, write, convert and visualize point clouds, meshes, CAD models, grids and fields in Python.</p>
        <div class="actions">
          <a :href="withBase('/getting-started.html')">Getting Started <span>→</span></a>
          <a :href="withBase('/examples/')">Explore examples</a>
        </div>
      </div>
      <figure>
        <canvas ref="canvas" width="960" height="740" :aria-label="'Trefoil knot · ' + mode + '. Drag to rotate.'"
          @pointerdown="drag" @pointermove="rotate"></canvas>
        <figcaption>
          <button v-for="m in ['Mesh', 'Points', 'Voxels']" :key="m" :aria-pressed="mode === m" @click="draw(m)">{{ m }}</button>
        </figcaption>
      </figure>
    </section>
    <section class="cards">
      <a v-for="[title, url, text, icon] in links" :key="url" :href="withBase(url)">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linejoin="round" stroke-linecap="round"><path :d="icon"/></svg>
        <h2>{{ title }} <span>↗</span></h2>
        <p>{{ text }}</p>
      </a>
    </section>
  </main>
</template>

<style scoped>
.landing { max-width: 1180px; margin: auto; padding: 0 40px 64px; }
.hero { display: grid; grid-template-columns: 1fr 1fr; align-items: center; padding: 52px 0 60px; gap: 22px; }
.eyebrow { display:flex; align-items:center; gap:10px; color:var(--vp-c-text-2); font: 13px var(--vp-font-family-mono); }
.eyebrow span { width:8px; height:8px; border-radius:50%; background:#10b89e; }
h1 { margin:22px 0; font-size:clamp(48px,5.6vw,78px); line-height:1.04; font-weight:740; letter-spacing:-.062em; }
em { font-style:normal; color:var(--vp-c-brand-1); }
p { color: var(--vp-c-text-2); }
.hero p { font-size:19px; line-height:1.6; max-width:465px; }
.actions { display:flex; flex-wrap:wrap; gap:12px; margin-top:32px; }
.actions a { font-weight:600; font-size:15px; padding:11px 18px; border-radius:9px; background:var(--vp-c-default-soft); }
.actions a:first-child { background:var(--vp-c-brand-3); color:white; }
.actions a:hover { filter:brightness(.9); }
.actions span { margin-left:10px; }
figure { margin:0; text-align:center; background:radial-gradient(ellipse, #458aff14, transparent 69%); }
canvas { display:block; width:100%; cursor:grab; touch-action:pan-y; }
canvas:active { cursor:grabbing; }
figcaption { display:inline-flex; padding:3px; border-radius:10px; background:var(--vp-c-bg-soft); border:1px solid var(--vp-c-divider); }
button { padding:3px 16px; border-radius:7px; font-size:13px; color:var(--vp-c-text-2); font-weight:600; }
button[aria-pressed=true] { color:var(--vp-c-brand-1); background:var(--vp-c-bg); box-shadow:0 1px 4px #21305822; }
.cards { display:grid; grid-template-columns:repeat(3,1fr); gap:18px; }
.cards a { padding:26px; border:1px solid var(--vp-c-divider); border-radius:16px; }
.cards a:hover { border-color:var(--vp-c-brand-1); background:var(--vp-c-bg-soft); }
svg { width:25px; color:var(--vp-c-brand-1); }
h2 { margin:18px 0 8px; font-size:19px; font-weight:650; letter-spacing:-.025em; }
h2 span { float:right; color:var(--vp-c-text-3); }
.cards p { font-size:15px; line-height:1.6; }
@media(max-width:800px) {
  .landing { padding:0 24px 36px; }
  .hero,.cards { grid-template-columns:1fr; }
  .hero { padding:42px 0; }
  figure { max-width:440px; width:100%; margin:auto; }
  .actions a { font-size:14px; padding:10px 12px; }
  .hero p { font-size:17px; }
}
</style>
