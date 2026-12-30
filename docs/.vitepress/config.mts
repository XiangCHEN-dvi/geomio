import { defineConfig } from 'vitepress'
import { examples } from './project.json'
import apiSidebar from './api-sidebar.json'

const nav = [
  { text: 'Getting Started', link: '/getting-started' },
  { text: 'User Guide', link: '/guide/' },
  { text: 'Examples', link: '/examples/' },
  { text: 'API Reference', link: '/api', activeMatch: '^/api(?:/|$|\\.)' },
  { text: 'Contributing', link: '/contributing' }
]

export default defineConfig({
  title: 'geomio',
  description: 'Read, write, convert and visualize 3D geometry in Python.',
  base: '/geomio/',
  appearance: false,
  themeConfig: {
    nav,
    socialLinks: [{ icon: 'github', link: 'https://github.com/XiangCHEN-dvi/geomio' }],
    sidebar: {
      '/api': [{ text: 'API Reference', items: apiSidebar }],
      '/guide/': [{ text: 'User Guide', items: [
        { text: 'Geometry model', link: '/guide/' },
        { text: 'File formats', link: '/guide/formats' },
        { text: 'Conversion', link: '/guide/conversion' },
        { text: 'Visualization', link: '/guide/viewer' }
      ] }],
      '/examples/': [{ text: 'Examples', items: [{text:'Overview', link:'/examples/'}, ...examples] }]
    },
    outline: [2, 3],
    docFooter: { prev: false, next: false },
    footer: { copyright: 'Copyright © 2026 Xiang CHEN' }
  }
})
